/**
 * unsaved_warning.js — Intercepts page navigation when there are unsaved edits.
 * Works alongside inline_edit.js. Reads dirty state from the form's own 'data-dirty'
 * attribute, which inline_edit.js sets, OR via a shared module event.
 *
 * Simple approach: listen for the 'beforeunload' event and show a browser confirmation
 * if the form has been touched but not yet saved via full-page submit.
 */
(function () {
  'use strict';

  const form = document.getElementById('biz-form');
  if (!form) return;

  let isDirty = false;

  // inline_edit.js dispatches a custom event whenever the form becomes dirty/clean
  document.addEventListener('formDirty', () => { isDirty = true; });
  document.addEventListener('formClean', () => { isDirty = false; });

  // Also hook into the inline_edit markDirty / markClean logic by watching
  // the save button disabled attribute via MutationObserver
  const saveBtn = document.getElementById('save-btn');
  if (saveBtn) {
    const observer = new MutationObserver(() => {
      isDirty = !saveBtn.disabled;
    });
    observer.observe(saveBtn, { attributes: true, attributeFilter: ['disabled'] });
  }

  // On full form save, mark clean
  form.addEventListener('submit', () => { isDirty = false; });

  window.addEventListener('beforeunload', e => {
    if (isDirty) {
      e.preventDefault();
      e.returnValue = 'You have unsaved changes. Leave anyway?';
    }
  });
})();
