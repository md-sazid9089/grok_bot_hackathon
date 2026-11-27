(() => {
  const grid = document.getElementById('swot-grid');
  if (!grid) return;

  const saveBtn = document.getElementById('save-swot-btn');
  const suggestBtn = document.getElementById('suggest-btn');
  const banner = document.getElementById('ai-suggestion-banner');
  const bannerMsg = document.getElementById('ai-banner-msg');

  const saveUrl = grid.dataset.saveUrl;
  const suggestUrl = grid.dataset.suggestUrl;
  const csrfToken = grid.dataset.csrfToken;

  const quadrants = ['strengths', 'weaknesses', 'opportunities', 'threats'];
  let dirty = false;

  const setBanner = (message, kind = 'info') => {
    if (!banner || !bannerMsg) return;
    banner.style.display = 'flex';
    banner.classList.remove('swot-ai-banner--success', 'swot-ai-banner--danger', 'swot-ai-banner--warning');
    if (kind === 'success') banner.classList.add('swot-ai-banner--success');
    if (kind === 'danger') banner.classList.add('swot-ai-banner--danger');
    if (kind === 'warning') banner.classList.add('swot-ai-banner--warning');
    bannerMsg.textContent = message;
  };

  const hideBannerSoon = () => {
    if (!banner) return;
    setTimeout(() => {
      banner.style.display = 'none';
    }, 2200);
  };

  const makeItem = (text) => {
    const li = document.createElement('li');
    li.className = 'swot-item';

    const span = document.createElement('span');
    span.className = 'swot-item__text';
    span.textContent = text;

    const removeBtn = document.createElement('button');
    removeBtn.type = 'button';
    removeBtn.className = 'swot-item__remove';
    removeBtn.setAttribute('aria-label', 'Remove item');
    removeBtn.textContent = '\u00D7';

    removeBtn.addEventListener('click', () => {
      li.remove();
      dirty = true;
    });

    li.appendChild(span);
    li.appendChild(removeBtn);
    return li;
  };

  const getList = (quadrant) => document.getElementById(`list-${quadrant}`);

  const quadrantValues = (quadrant) => {
    const list = getList(quadrant);
    if (!list) return [];
    return Array.from(list.querySelectorAll('.swot-item__text'))
      .map((el) => el.textContent.trim())
      .filter(Boolean);
  };

  const payload = () => ({
    strengths: quadrantValues('strengths'),
    weaknesses: quadrantValues('weaknesses'),
    opportunities: quadrantValues('opportunities'),
    threats: quadrantValues('threats'),
  });

  const addItem = (quadrant, rawValue) => {
    const value = (rawValue || '').trim();
    if (!value) return false;
    const list = getList(quadrant);
    if (!list) return false;

    const existing = new Set(quadrantValues(quadrant).map((v) => v.toLowerCase()));
    if (existing.has(value.toLowerCase())) return false;

    list.appendChild(makeItem(value));
    dirty = true;
    return true;
  };

  document.querySelectorAll('.swot-item__remove').forEach((btn) => {
    btn.addEventListener('click', () => {
      btn.closest('.swot-item')?.remove();
      dirty = true;
    });
  });

  document.querySelectorAll('.swot-add-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const quadrant = btn.dataset.quadrant;
      const input = document.querySelector(`.swot-input[data-quadrant="${quadrant}"]`);
      if (!input) return;
      if (addItem(quadrant, input.value)) input.value = '';
    });
  });

  document.querySelectorAll('.swot-input').forEach((input) => {
    input.addEventListener('keydown', (event) => {
      if (event.key !== 'Enter') return;
      event.preventDefault();
      const quadrant = input.dataset.quadrant;
      if (addItem(quadrant, input.value)) input.value = '';
    });
  });

  if (saveBtn) {
    saveBtn.addEventListener('click', async () => {
      saveBtn.disabled = true;
      setBanner('Saving SWOT analysis...');
      try {
        const response = await fetch(saveUrl, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrfToken,
          },
          body: JSON.stringify(payload()),
        });
        if (!response.ok) throw new Error('Save failed');
        dirty = false;
        setBanner('Saved.', 'success');
      } catch (_err) {
        setBanner('Could not save SWOT right now.', 'danger');
      } finally {
        saveBtn.disabled = false;
        hideBannerSoon();
      }
    });
  }

  if (suggestBtn) {
    suggestBtn.addEventListener('click', async () => {
      suggestBtn.disabled = true;
      setBanner('Generating AI suggestions...');
      try {
        const response = await fetch(suggestUrl, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrfToken,
          },
          body: JSON.stringify({}),
        });
        const data = await response.json();
        if (!response.ok || !data.ok) {
          throw new Error(data.error || 'Suggestion failed');
        }

        let added = 0;
        quadrants.forEach((quadrant) => {
          const values = Array.isArray(data[quadrant]) ? data[quadrant] : [];
          values.forEach((value) => {
            if (addItem(quadrant, value)) added += 1;
          });
        });

        if (added > 0) {
          setBanner(`Added ${added} suggestion(s). Save to keep them.`, 'success');
        } else {
          setBanner('No new suggestions to add.', 'warning');
        }
      } catch (_err) {
        setBanner('AI suggestions failed. Try again.', 'danger');
      } finally {
        suggestBtn.disabled = false;
        hideBannerSoon();
      }
    });
  }

  window.addEventListener('beforeunload', (event) => {
    if (!dirty) return;
    event.preventDefault();
    event.returnValue = '';
  });
})();
