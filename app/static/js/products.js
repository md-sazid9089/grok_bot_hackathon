/* products.js — Product modal + dismiss suggestion logic */

function openModal(id) {
  const el = document.getElementById(id);
  if (el) el.classList.add('modal--open');
}

function closeModal(id) {
  const el = document.getElementById(id);
  if (el) el.classList.remove('modal--open');
}

function openEditModal(productId, btn) {
  const card = btn.closest('.product-card');
  const data = card.querySelector('.product-data');
  if (!data) return;

  document.getElementById('edit_name').value = data.dataset.name || '';
  const typeSelect = document.getElementById('edit_type');
  typeSelect.value = data.dataset.type || 'product';
  document.getElementById('edit_category').value = data.dataset.category || '';
  document.getElementById('edit_description').value = data.dataset.description || '';
  document.getElementById('edit_cost').value = data.dataset.cost || '';
  document.getElementById('edit_price').value = data.dataset.price || '';
  document.getElementById('edit_sales').value = data.dataset.sales || '';

  const form = document.getElementById('editProductForm');
  form.action = '/research/products/' + productId + '/edit';
  openModal('editProductModal');
}

function initSuggestionsDropdown(container) {
  if (!container) return;
  const pageSize = parseInt(container.dataset.pageSize || '5', 10);
  const toggle = container.querySelector('.suggestions-toggle');
  const menu = container.querySelector('.product-suggestions-menu');
  const list = container.querySelector('.product-suggestions-list');
  const status = container.querySelector('.suggestion-pager__status');
  const prevBtn = container.querySelector('.suggestions-prev');
  const nextBtn = container.querySelector('.suggestions-next');
  if (!toggle || !menu || !list || !status || !prevBtn || !nextBtn) return;

  let page = 0;
  const items = () => Array.from(list.querySelectorAll('.suggestion-item'));

  function renderPage() {
    const currentItems = items();
    const totalPages = Math.max(1, Math.ceil(currentItems.length / pageSize));
    if (page >= totalPages) page = totalPages - 1;
    const start = page * pageSize;
    const end = start + pageSize;
    currentItems.forEach((item, idx) => {
      item.style.display = (idx >= start && idx < end) ? 'flex' : 'none';
    });
    status.textContent = `${totalPages === 0 ? 0 : page + 1} / ${totalPages}`;
    prevBtn.disabled = page <= 0;
    nextBtn.disabled = page >= totalPages - 1;
  }

  toggle.addEventListener('click', () => {
    const hidden = menu.classList.toggle('is-hidden');
    toggle.setAttribute('aria-expanded', hidden ? 'false' : 'true');
  });
  prevBtn.addEventListener('click', () => {
    page = Math.max(0, page - 1);
    renderPage();
  });
  nextBtn.addEventListener('click', () => {
    const totalPages = Math.max(1, Math.ceil(items().length / pageSize));
    page = Math.min(totalPages - 1, page + 1);
    renderPage();
  });

  container._renderSuggestionsPage = renderPage;
  renderPage();
}

function initAllSuggestionDropdowns() {
  document.querySelectorAll('.product-suggestions-dropdown').forEach(initSuggestionsDropdown);
}

// Dismiss suggestion via AJAX
document.addEventListener('click', function(e) {
  const btn = e.target.closest('.dismiss-suggestion');
  if (!btn) return;
  e.preventDefault();

  const suggestionId = btn.dataset.id;
  const productId = btn.dataset.product;
  const csrf = document.querySelector('input[name=csrf_token]').value;

  fetch('/research/products/suggestions/' + suggestionId + '/dismiss', {
    method: 'POST',
    headers: { 'X-CSRFToken': csrf, 'Content-Type': 'application/json' },
  })
    .then(r => r.json())
    .then(data => {
      if (data.error) return;
      const container = document.getElementById('suggestions-' + productId);
      if (!container) return;
      const list = container.querySelector('.product-suggestions-list');
      const status = container.querySelector('.suggestion-pager__status');
      const menu = container.querySelector('.product-suggestions-menu');
      const toggle = container.querySelector('.suggestions-toggle');
      if (!list || !status || !menu || !toggle) return;
      list.innerHTML = '';
      if (data.suggestions && data.suggestions.length > 0) {
        data.suggestions.forEach(s => {
          const div = document.createElement('div');
          div.className = 'suggestion-item';
          div.id = 'suggestion-' + s.id;
          div.innerHTML = `
            <p class="suggestion-item__text">${escapeHtml(s.text)}</p>
            <button class="btn btn--xs btn--muted dismiss-suggestion"
                    data-id="${s.id}" data-product="${productId}">Dismiss</button>`;
          list.appendChild(div);
        });
        const count = data.suggestions.length;
        toggle.textContent = `AI Suggestions (${count})`;
      } else {
        toggle.textContent = 'AI Suggestions (0)';
        list.innerHTML = '<p class="form-hint">No more suggestions right now.</p>';
        status.textContent = '0 / 0';
        menu.classList.add('is-hidden');
      }
      if (typeof container._renderSuggestionsPage === 'function') {
        container._renderSuggestionsPage();
      }
    })
    .catch(() => {});
});

function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

// Close modals on Escape
document.addEventListener('keydown', function(e) {
  if (e.key === 'Escape') {
    document.querySelectorAll('.modal--open').forEach(m => m.classList.remove('modal--open'));
  }
});

initAllSuggestionDropdowns();
