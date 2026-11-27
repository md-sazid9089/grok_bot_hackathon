import json
import re
import time
import anthropic
import requests
from flask import current_app

_LOCAL_PIPELINE = None
_LOCAL_PIPELINE_KIND = None


def _call_gemini(full_prompt: str, max_tokens: int) -> str:
    """Call Google Gemini as primary provider with exponential backoff for 429s."""
    api_key = current_app.config.get('GEMINI_API_KEY')
    if not api_key:
        raise RuntimeError('GEMINI_API_KEY is not configured.')

    model = current_app.config.get('GEMINI_MODEL', 'gemini-2.0-flash')
    url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}'

    payload = {
        'contents': [{'parts': [{'text': full_prompt}]}],
        'generationConfig': {
            'maxOutputTokens': max_tokens,
            'temperature': 0.2,
        },
    }

    max_retries = 1
    base_delay = 1  # seconds

    for attempt in range(max_retries + 1):
        try:
            resp = requests.post(url, json=payload, timeout=60)
            
            if resp.status_code == 429:
                if attempt < max_retries:
                    sleep_time = base_delay * (2 ** attempt)
                    current_app.logger.warning(f'[AI] Gemini rate limit hit. Retrying in {sleep_time}s (attempt {attempt+1}/{max_retries})')
                    time.sleep(sleep_time)
                    continue
                else:
                    raise RuntimeError('Gemini rate limit reached after retries. Please try again later.')
            
            if resp.status_code in (503, 529):
                if attempt < max_retries:
                    time.sleep(base_delay)
                    continue
                raise RuntimeError('Gemini service temporarily unavailable.')
            
            resp.raise_for_status()
            data = resp.json()

            try:
                return data['candidates'][0]['content']['parts'][0]['text']
            except (KeyError, IndexError) as exc:
                raise ValueError(f'Unexpected Gemini response structure: {exc}') from exc
        except requests.exceptions.RequestException as e:
            if attempt < max_retries:
                time.sleep(base_delay)
                continue
            raise e

    raise RuntimeError('Gemini call failed after multiple retries.')


def _clean_json(raw: str) -> str:
    """Strip markdown code fences if Claude wraps its JSON output."""
    raw = raw.strip()
    raw = re.sub(r'^```json\s*', '', raw)
    raw = re.sub(r'^```\s*', '', raw)
    raw = re.sub(r'\s*```$', '', raw)
    return raw.strip()


def _extract_json_object(raw: str):
    cleaned = _clean_json(raw)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Be resilient to local models that prepend/append commentary.
        # Parse the first valid JSON document from the first object/array char.
        start = None
        for i, ch in enumerate(cleaned):
            if ch in '{[':
                start = i
                break
        if start is None:
            raise
        decoder = json.JSONDecoder()
        obj, _end = decoder.raw_decode(cleaned[start:])
        return obj


def _call_anthropic(full_prompt: str, max_tokens: int) -> str:
    if not current_app.config.get('ANTHROPIC_ENABLED', True):
        raise RuntimeError('Anthropic disabled by config.')
    try:
        client = anthropic.Anthropic(api_key=current_app.config['ANTHROPIC_API_KEY'])
        message = client.messages.create(
            model=current_app.config['ANTHROPIC_MODEL'],
            max_tokens=max_tokens,
            messages=[{'role': 'user', 'content': full_prompt}],
        )
        return message.content[0].text
    except anthropic.RateLimitError:
        raise RuntimeError('Anthropic rate limit reached. Please try again later.')
    except anthropic.APIStatusError as exc:
        if exc.status_code in (503, 529):
            raise RuntimeError('Anthropic service temporarily unavailable. Please try again later.')
        raise


def _extract_backup_text(data: dict) -> str:
    # Chat Completions shape: {"choices":[{"message":{"content":"..."}}]}
    if isinstance(data.get('choices'), list) and data['choices']:
        first = data['choices'][0] or {}
        msg = first.get('message') or {}
        content = msg.get('content')
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            text_parts = []
            for part in content:
                if isinstance(part, dict) and isinstance(part.get('text'), str):
                    text_parts.append(part['text'])
            if text_parts:
                return '\n'.join(text_parts)

    # Responses shape fallback: {"output":[{"content":[{"text":"..."}]}]}
    if isinstance(data.get('output'), list):
        text_parts = []
        for block in data['output']:
            if not isinstance(block, dict):
                continue
            for part in block.get('content', []) or []:
                if isinstance(part, dict) and isinstance(part.get('text'), str):
                    text_parts.append(part['text'])
        if text_parts:
            return '\n'.join(text_parts)

    raise ValueError('Backup AI response did not include textual content.')


def _call_backup_llm(full_prompt: str, max_tokens: int) -> str:
    api_key = current_app.config.get('BACKUP_AI_API_KEY')
    if not api_key:
        raise RuntimeError('BACKUP_AI_API_KEY is not configured.')

    base_url = (current_app.config.get('BACKUP_AI_BASE_URL') or 'https://openrouter.ai/api/v1').rstrip('/')
    model = current_app.config.get('BACKUP_AI_MODEL') or 'openai/gpt-4o-mini'
    timeout = current_app.config.get('BACKUP_AI_TIMEOUT_SECONDS', 60)
    http_referer = current_app.config.get('BACKUP_AI_HTTP_REFERER')
    app_name = current_app.config.get('BACKUP_AI_APP_NAME')

    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json',
    }
    if http_referer:
        headers['HTTP-Referer'] = http_referer
    if app_name:
        headers['X-Title'] = app_name

    resp = requests.post(
        f'{base_url}/chat/completions',
        headers=headers,
        json={
            'model': model,
            'messages': [{'role': 'user', 'content': full_prompt}],
            'max_tokens': max_tokens,
            'temperature': 0.2,
        },
        timeout=timeout,
    )
    if resp.status_code == 429:
        raise RuntimeError('Backup LLM rate limit reached. Please try again later.')
    if resp.status_code in (503, 529):
        raise RuntimeError('Backup LLM service temporarily unavailable. Please try again later.')
    if not resp.ok:
        try:
            err_body = resp.json()
        except Exception:
            err_body = resp.text[:300]
        current_app.logger.error(f'[HF] {resp.status_code} response body: {err_body}')
        resp.raise_for_status()
    data = resp.json()
    return _extract_backup_text(data)


def _init_local_pipeline():
    global _LOCAL_PIPELINE, _LOCAL_PIPELINE_KIND
    if _LOCAL_PIPELINE is not None:
        return _LOCAL_PIPELINE, _LOCAL_PIPELINE_KIND

    model_id = current_app.config.get('LOCAL_AI_MODEL_ID') or 'TinyLlama/TinyLlama-1.1B-Chat-v1.0'
    try:
        from transformers import pipeline
    except Exception as exc:
        raise RuntimeError(
            'Local AI fallback requires transformers (and a backend like torch). '
            f'Install dependencies first. Original error: {exc}'
        ) from exc

    # Try causal text generation first.
    try:
        _LOCAL_PIPELINE = pipeline('text-generation', model=model_id)
        _LOCAL_PIPELINE_KIND = 'text-generation'
        return _LOCAL_PIPELINE, _LOCAL_PIPELINE_KIND
    except Exception:
        pass

    # Then try seq2seq/text2text models.
    _LOCAL_PIPELINE = pipeline('text2text-generation', model=model_id)
    _LOCAL_PIPELINE_KIND = 'text2text-generation'
    return _LOCAL_PIPELINE, _LOCAL_PIPELINE_KIND


def _call_local_llm(full_prompt: str, max_tokens: int) -> str:
    pipe, kind = _init_local_pipeline()
    if kind == 'text-generation':
        result = pipe(
            full_prompt,
            max_new_tokens=max_tokens,
            do_sample=False,
            return_full_text=False,
        )
        if isinstance(result, list) and result and isinstance(result[0], dict):
            text = result[0].get('generated_text')
            if isinstance(text, str) and text.strip():
                return text
    else:
        result = pipe(
            full_prompt,
            max_new_tokens=max_tokens,
            do_sample=False,
        )
        if isinstance(result, list) and result and isinstance(result[0], dict):
            text = result[0].get('generated_text')
            if isinstance(text, str) and text.strip():
                return text

    raise RuntimeError('Local AI model returned no text output.')


def call_ai(prompt: str, max_tokens: int = 1024, expect_json: bool = True) -> dict | str:
    """
    Primary AI entry point.
    Provider order: Gemini → Anthropic → Backup LLM (openrouter/local).
    If expect_json=True, appends a JSON instruction and parses the response.
    If expect_json=False, returns raw text (for chatbot conversational replies).
    Raises if all providers fail.
    """
    full_prompt = prompt
    if expect_json:
        full_prompt += '\n\nIMPORTANT: Respond ONLY with valid JSON. No markdown fences, no explanation, no extra text.'

    errors = []
    raw = None
    provider = (current_app.config.get('BACKUP_AI_PROVIDER') or 'openrouter').lower()

    # ── 1. Gemini (primary) ───────────────────────────────────────────────────
    gemini_key = current_app.config.get('GEMINI_API_KEY')
    if gemini_key:
        try:
            current_app.logger.warning('[AI] trying Gemini (primary)')
            raw = _call_gemini(full_prompt, max_tokens)
            current_app.logger.warning('[AI] Gemini success')
        except Exception as exc:
            errors.append(f'Gemini failed: {exc}')
            current_app.logger.warning('[AI] Gemini failed: %s', exc)
    else:
        errors.append('Gemini skipped: no API key.')
        current_app.logger.warning('[AI] skipping Gemini (no key)')

    # ── 2. Anthropic (secondary) ──────────────────────────────────────────────
    if raw is None:
        anthropic_enabled = current_app.config.get('ANTHROPIC_ENABLED', True)
        if anthropic_enabled:
            try:
                current_app.logger.warning('[AI] trying Anthropic (secondary)')
                raw = _call_anthropic(full_prompt, max_tokens)
                current_app.logger.warning('[AI] Anthropic success')
            except Exception as exc:
                errors.append(f'Anthropic failed: {exc}')
                current_app.logger.exception('[AI] Anthropic failed')
        else:
            errors.append('Anthropic skipped: disabled by config.')
            current_app.logger.warning('[AI] skipping Anthropic (disabled by config)')

    # ── 3. Backup LLM (tertiary) ──────────────────────────────────────────────
    if raw is None:
        if current_app.config.get('AI_FALLBACK_ENABLED', True):
            try:
                if provider in ('local', 'library', 'transformers'):
                    current_app.logger.warning(
                        '[AI] trying LOCAL fallback model=%s',
                        current_app.config.get('LOCAL_AI_MODEL_ID'),
                    )
                    raw = _call_local_llm(full_prompt, max_tokens)
                    current_app.logger.warning('[AI] LOCAL fallback success')
                else:
                    current_app.logger.warning(
                        '[AI] trying API fallback base=%s model=%s',
                        current_app.config.get('BACKUP_AI_BASE_URL'),
                        current_app.config.get('BACKUP_AI_MODEL'),
                    )
                    raw = _call_backup_llm(full_prompt, max_tokens)
                    current_app.logger.warning('[AI] API fallback success')
            except Exception as backup_exc:
                errors.append(f'Backup LLM failed: {backup_exc}')
                current_app.logger.exception('[AI] Backup fallback failed')
        else:
            errors.append('Fallback disabled.')
            current_app.logger.warning('[AI] fallback disabled')

    if raw is None:
        raise RuntimeError(' | '.join(errors))

    if expect_json:
        return _extract_json_object(raw)

    return raw.strip()


# Backward-compat alias — all existing callers using call_claude() continue to work
call_claude = call_ai
