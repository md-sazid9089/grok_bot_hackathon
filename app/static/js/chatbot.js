/**
 * chatbot.js — Chatbot UI logic for LaunchPad business advisor.
 * Handles message sending (AJAX), document upload, history load, and rendering.
 */
(function () {
  'use strict';

  const form        = document.getElementById('chatbot-form');
  const input       = document.getElementById('chatbot-input');
  const messages    = document.getElementById('chatbot-messages');
  const uploadBtn   = document.getElementById('upload-btn');
  const uploadInput = document.getElementById('upload-input');
  const modeLabel   = document.getElementById('chatbot-mode');
  const completePct = document.getElementById('chatbot-completeness');

  if (!form || !messages) return;

  const messageUrl  = form.dataset.messageUrl;
  const uploadUrl   = form.dataset.uploadUrl;
  const historyUrl  = form.dataset.historyUrl;
  const csrfTokenEl = document.getElementById('chatbot-csrf-token');
  const csrfToken   = csrfTokenEl ? csrfTokenEl.value : '';

  // ── Load history on page open ──────────────────────────────────────────────
  async function loadHistory() {
    try {
      const resp = await fetch(historyUrl);
      const data = await resp.json();
      data.messages.forEach(m => appendBubble(m.role, m.content, m.fields_updated));
      updateMode(data.mode);
      scrollBottom();
    } catch (_) {}
  }

  // ── Send a message ─────────────────────────────────────────────────────────
  form.addEventListener('submit', async e => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text) return;

    appendBubble('user', text);
    input.value = '';
    input.disabled = true;
    scrollBottom();

    const thinking = appendThinking();

    try {
      const resp = await fetch(messageUrl, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': csrfToken,
        },
        body: JSON.stringify({ message: text }),
      });
      let data = null;
      let rawText = '';
      try {
        data = await resp.json();
      } catch (_) {
        rawText = await resp.text();
      }
      thinking.remove();

      console.debug('[chatbot] message response', { status: resp.status, data, rawText });

      if (data && data.ok) {
        const replyText = data.reply || data.response || data.message || 'Received, but no reply text was returned.';
        appendBubble('assistant', replyText, data.fields_updated);
        updateMode(data.mode);
        updateCompleteness(data.completeness);
        if (Array.isArray(data.fields_updated) && data.fields_updated.length > 0) {
          showFieldsUpdatedBanner(data.fields_updated);
        }
      } else if (!data && resp.ok && rawText) {
        appendBubble('assistant', rawText.slice(0, 2000));
      } else {
        const err = (data && (data.error || data.message)) || `Request failed (${resp.status}).`;
        appendBubble('assistant', err);
      }
    } catch (_) {
      thinking.remove();
      appendBubble('assistant', 'Connection error. Please try again.');
    }

    input.disabled = false;
    input.focus();
    scrollBottom();
  });

  // ── Document upload ────────────────────────────────────────────────────────
  // Wire both the strip upload button and the attach icon in the input bar
  const attachBtn = document.getElementById('attach-btn');
  if (attachBtn && uploadInput) {
    attachBtn.addEventListener('click', () => uploadInput.click());
  }

  if (uploadBtn && uploadInput) {
    uploadBtn.addEventListener('click', () => uploadInput.click());

    uploadInput.addEventListener('change', async () => {
      const file = uploadInput.files[0];
      if (!file) return;

      appendBubble('user', `📄 Uploading: ${file.name}`);
      const thinking = appendThinking();
      scrollBottom();

      const fd = new FormData();
      fd.append('document', file);

      try {
        const resp = await fetch(uploadUrl, {
          method: 'POST',
          headers: { 'X-CSRFToken': csrfToken },
          body: fd,
        });
        const data = await resp.json();
        thinking.remove();

        if (data.ok) {
          if (data.count > 0) {
            appendBubble('assistant',
              `I read your document and filled in ${data.count} field(s). Your profile is getting stronger!`
            );
            updateCompleteness(null);  // trigger page completeness refresh
          } else {
            appendBubble('assistant',
              "I read your document but couldn't find clear values for any profile fields. "
              + "Try uploading a business plan or pitch deck."
            );
          }
        } else {
          appendBubble('assistant', data.error || 'Could not process that document.');
        }
      } catch (_) {
        thinking.remove();
        appendBubble('assistant', 'Upload failed. Please try again.');
      }

      uploadInput.value = '';
      scrollBottom();
    });
  }

  // ── Rendering helpers ──────────────────────────────────────────────────────
  function appendBubble(role, content, fieldsUpdated) {
    const wrap = document.createElement('div');
    wrap.className = 'chat-row chat-row--' + role;

    const bubble = document.createElement('div');
    bubble.className = 'chat-bubble chat-bubble--' + role;
    bubble.textContent = content;
    wrap.appendChild(bubble);

    if (fieldsUpdated && fieldsUpdated.length > 0) {
      const tag = document.createElement('div');
      tag.className = 'chat-fields-tag';
      tag.textContent = `✓ Updated: ${fieldsUpdated.join(', ')}`;
      wrap.appendChild(tag);
    }

    messages.appendChild(wrap);
    return wrap;
  }

  function appendThinking() {
    const wrap = document.createElement('div');
    wrap.className = 'chat-row chat-row--assistant';
    wrap.innerHTML = '<div class="chat-bubble chat-bubble--assistant chat-bubble--thinking">…</div>';
    messages.appendChild(wrap);
    scrollBottom();
    return wrap;
  }

  function scrollBottom() {
    messages.scrollTop = messages.scrollHeight;
  }

  function updateMode(mode) {
    if (!modeLabel) return;
    modeLabel.textContent = mode === 'suggestion' ? 'Advice Mode' : 'Profile Builder';
    modeLabel.className = 'chatbot-mode-badge chatbot-mode-badge--' + (mode === 'suggestion' ? 'suggestion' : 'collection');
  }

  function updateCompleteness(pct) {
    if (!completePct) return;
    if (pct !== null) {
      completePct.textContent = Math.round(pct) + '%';
    }
    // Also update the info page progress bar if it's present in the DOM (same tab scenario)
    const fill = document.getElementById('completeness-fill');
    if (fill && pct !== null) {
      fill.style.width = pct + '%';
    }
  }

  function showFieldsUpdatedBanner(fields) {
    const existing = document.getElementById('fields-updated-banner');
    if (existing) existing.remove();

    const banner = document.createElement('div');
    banner.id = 'fields-updated-banner';
    banner.className = 'chat-update-banner';
    banner.innerHTML = `Profile updated — <strong>${fields.length}</strong> field(s) saved.
      <a href="#" onclick="location.reload()">Refresh page</a> to see changes.`;
    messages.parentElement.insertBefore(banner, messages.nextSibling);

    setTimeout(() => banner.remove(), 8000);
  }

  // ── Init ───────────────────────────────────────────────────────────────────
  loadHistory();
})();
