/**
 * inline_edit.js — Auto-saves individual fields on change via AJAX.
 * Applies to elements with class="editable" and data-field="<column_name>".
 * Reads data-business-id and data-inline-url from the <form> element.
 */
(function () {
  'use strict';

  const form = document.getElementById('biz-form');
  if (!form) return;

  const inlineUrl = form.dataset.inlineUrl;
  const saveBtn   = document.getElementById('save-btn');
  const saveBars  = [
    document.getElementById('unsaved-warning'),
    document.getElementById('save-bar'),
  ];

  let dirty = false;

  function markDirty() {
    if (dirty) return;
    dirty = true;
    if (saveBtn) saveBtn.disabled = false;
    saveBars.forEach(el => { if (el) el.style.display = ''; });
  }

  function markClean() {
    dirty = false;
    if (saveBtn) saveBtn.disabled = true;
    saveBars.forEach(el => { if (el) el.style.display = 'none'; });
  }

  // Called after a full form save to clear dirty state
  form.addEventListener('submit', () => markClean());

  // --- Inline save helper ---
  async function inlineSave(field, value) {
    try {
      const resp = await fetch(inlineUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ field, value }),
      });
      if (!resp.ok) return;
      const data = await resp.json();
      if (!data.ok) return;
      updateCompleteness(data.completeness);
    } catch (_) {
      // silently ignore network errors; full form save still works
    }
  }

  // Update the progress bar + percentage text
  function updateCompleteness(pct) {
    const fill = document.getElementById('completeness-fill');
    const banner = document.querySelector('.completeness-banner__text strong');
    if (fill) {
      fill.style.width = pct + '%';
      fill.className = 'progress-bar__fill ' + (
        pct >= 80 ? 'progress-bar__fill--success' :
        pct >= 40 ? 'progress-bar__fill--warning' :
                    'progress-bar__fill--danger'
      );
    }
    if (banner) banner.textContent = Math.round(pct) + '%';
  }

  // Debounce helper — waits 800ms after last keystroke before saving
  function debounce(fn, delay) {
    let t;
    return function (...args) {
      clearTimeout(t);
      t = setTimeout(() => fn.apply(this, args), delay);
    };
  }

  const debouncedSave = debounce(inlineSave, 800);

  // Attach listeners to all .editable elements
  document.querySelectorAll('.editable').forEach(el => {
    const field = el.dataset.field;
    if (!field) return;

    if (el.type === 'checkbox') {
      el.addEventListener('change', () => {
        markDirty();
        inlineSave(field, el.checked);
      });
    } else if (el.tagName === 'SELECT') {
      el.addEventListener('change', () => {
        markDirty();
        inlineSave(field, el.value);
      });
    } else {
      // Text inputs & textareas
      el.addEventListener('input', () => {
        markDirty();
        debouncedSave(field, el.value);
      });
    }
  });

})();
