(() => {
  const board = document.querySelector('.action-board');
  if (!board) return;

  const csrfToken = board.dataset.csrfToken;

  const toggleItem = async (checkbox) => {
    const url = checkbox.dataset.toggleUrl;
    if (!url) return;

    checkbox.disabled = true;
    try {
      const payload = new URLSearchParams();
      payload.append('csrf_token', csrfToken);

      const response = await fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
          'X-Requested-With': 'XMLHttpRequest',
          'X-CSRFToken': csrfToken,
        },
        body: payload.toString(),
      });
      const data = await response.json();
      if (!response.ok || !data.ok) throw new Error('Toggle failed');
      window.location.reload();
    } catch (_err) {
      checkbox.checked = !checkbox.checked;
      alert('Could not update this action item right now.');
    } finally {
      checkbox.disabled = false;
    }
  };

  document.querySelectorAll('.action-item__check').forEach((checkbox) => {
    checkbox.addEventListener('change', () => {
      toggleItem(checkbox);
    });
  });
})();
