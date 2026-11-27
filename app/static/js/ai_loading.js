(() => {
  const overlay = document.getElementById('ai-loading-overlay');
  if (!overlay) return;

  const card = overlay.querySelector('.ai-loading-card');
  const messageEl = document.getElementById('ai-loading-message');
  const fillEl = document.getElementById('ai-loading-progress-fill');
  const mode = (card?.dataset.loadingMode || document.body?.dataset.aiLoadingMode || 'generic').toLowerCase();

  let timer = null;
  let progress = 6;
  let step = 0;
  let activeRequests = 0;

  const AI_PATH_PATTERNS = [
    /^\/branding\/logo\/generate$/,
    /^\/branding\/naming\/generate$/,
    /^\/branding\/advertising\/generate$/,
    /^\/planning\/swot\/suggest$/,
    /^\/planning\/risk\/generate$/,
    /^\/planning\/action-items\/generate$/,
    /^\/planning\/investment\/generate$/,
    /^\/research\/marketing\/generate$/,
    /^\/research\/saturation\/generate$/,
    /^\/research\/products\/create$/,
    /^\/research\/products\/suggestions\/\d+\/dismiss$/,
    /^\/businesses\/autofill\/\d+$/,
    /^\/businesses\/chatbot\/\d+\/message$/,
    /^\/businesses\/chatbot\/\d+\/upload$/,
  ];

  const localSteps = [
    { pct: 10, text: 'Preparing profile context and missing fields.' },
    { pct: 28, text: 'Initializing local model and loading weights.' },
    { pct: 48, text: 'Running local inference for business profile values.' },
    { pct: 68, text: 'Validating generated values and field types.' },
    { pct: 84, text: 'Applying updates and recalculating completeness.' },
    { pct: 92, text: 'Finalizing and saving data to the database.' },
  ];

  const genericSteps = [
    { pct: 12, text: 'Starting AI request.' },
    { pct: 35, text: 'Generating business profile values.' },
    { pct: 58, text: 'Validating field formats and consistency.' },
    { pct: 78, text: 'Saving generated values.' },
    { pct: 92, text: 'Finalizing profile updates.' },
  ];

  const hybridSteps = [
    { pct: 8, text: 'Attempting primary AI provider.' },
    { pct: 25, text: 'Waiting for provider response.' },
    { pct: 44, text: 'If needed, switching to local fallback.' },
    { pct: 66, text: 'Generating and validating profile values.' },
    { pct: 90, text: 'Saving updates to the database.' },
  ];

  function getSteps() {
    if (mode === 'local') return localSteps;
    if (mode === 'hybrid') return hybridSteps;
    return genericSteps;
  }

  function render() {
    fillEl.style.width = `${Math.max(0, Math.min(progress, 95))}%`;
  }

  function tick() {
    const steps = getSteps();
    if (step < steps.length) {
      const target = steps[step];
      progress = Math.max(progress, target.pct);
      messageEl.textContent = target.text;
      render();
      step += 1;
      return;
    }

    // Continue slow rotation so the UI doesn't look frozen on longer requests.
    progress = Math.min(95, progress + 1);
    messageEl.textContent = mode === 'local'
      ? 'Model is still generating. Finishing up...'
      : 'Still processing request. Finishing up...';
    render();
  }

  function startLoading() {
    if (activeRequests <= 0) {
      progress = 6;
      step = 0;
      render();
      tick();
      if (timer) window.clearInterval(timer);
      timer = window.setInterval(tick, 1300);
    }
    activeRequests += 1;
    overlay.classList.add('is-visible');
    overlay.setAttribute('aria-hidden', 'false');
    document.body.classList.add('page-loading');
  }

  function stopLoading() {
    activeRequests = Math.max(0, activeRequests - 1);
    if (activeRequests > 0) return;
    if (timer) {
      window.clearInterval(timer);
      timer = null;
    }
    overlay.classList.remove('is-visible');
    overlay.setAttribute('aria-hidden', 'true');
    document.body.classList.remove('page-loading');
  }

  function normalizePath(inputUrl) {
    try {
      return new URL(inputUrl, window.location.origin).pathname;
    } catch (_err) {
      return '';
    }
  }

  function isAiPath(pathname) {
    if (!pathname) return false;
    return AI_PATH_PATTERNS.some((re) => re.test(pathname));
  }

  document.addEventListener('submit', (e) => {
    const form = e.target;
    if (!(form instanceof HTMLFormElement)) return;
    const path = normalizePath(form.action || window.location.href);
    if (!isAiPath(path)) return;
    const submitter = e.submitter || form.querySelector('button[type="submit"]');
    if (submitter && submitter.disabled) return;
    startLoading();
  }, true);

  const originalFetch = window.fetch.bind(window);
  window.fetch = function(input, init) {
    const inputUrl = typeof input === 'string' ? input : (input && input.url) || '';
    const path = normalizePath(inputUrl);
    const method = ((init && init.method) || (typeof input !== 'string' && input && input.method) || 'GET').toUpperCase();
    const shouldTrack = isAiPath(path) && method !== 'GET';

    if (shouldTrack) startLoading();

    return originalFetch(input, init)
      .finally(() => {
        if (shouldTrack) stopLoading();
      });
  };

  window.addEventListener('beforeunload', () => {
    if (timer) window.clearInterval(timer);
  });
})();
