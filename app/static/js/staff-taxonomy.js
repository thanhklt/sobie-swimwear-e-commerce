(() => {
  const sortSelect = document.getElementById('taxonomy-sort');
  sortSelect?.addEventListener('change', () => sortSelect.form.requestSubmit());

  const showImage = image => {
    if (image?.matches?.('[data-taxonomy-image]')) image.classList.toggle('loaded', image.naturalWidth > 0);
  };
  document.addEventListener('load', event => showImage(event.target), true);
  document.addEventListener('error', event => showImage(event.target), true);
  document.querySelectorAll('[data-taxonomy-image]').forEach(showImage);

  for (const button of document.querySelectorAll('[data-taxonomy-toggle]')) {
    const panel = document.getElementById(button.getAttribute('aria-controls'));
    const row = button.closest('[data-taxonomy-row]');
    button.addEventListener('click', () => {
      panel.hidden = !panel.hidden;
      if (row) row.hidden = !panel.hidden;
      button.setAttribute('aria-expanded', String(!panel.hidden));
      if (!panel.hidden) panel.querySelector('[name="name"]').focus();
    });
    panel.querySelector('[data-taxonomy-close]').addEventListener('click', () => {
      panel.hidden = true;
      if (row) row.hidden = false;
      button.setAttribute('aria-expanded', 'false');
      button.focus();
    });
  }

  const removeForm = document.getElementById('taxonomy-remove-selected');
  if (removeForm) {
    const removeButton = removeForm.querySelector('button[type="submit"]');
    const refreshRemove = () => {
      removeButton.disabled = !Array.from(removeForm.elements).some(input => input.checked);
    };
    document.addEventListener('change', event => {
      if (event.target.form === removeForm) refreshRemove();
    });
    refreshRemove();
  }

  const drawer = document.getElementById('taxonomy-drawer');
  if (!drawer) return;
  const search = document.getElementById('taxonomy-candidate-search');
  const results = document.getElementById('taxonomy-candidates');
  const chips = document.getElementById('taxonomy-selection');
  const count = document.getElementById('taxonomy-selection-count');
  const add = document.getElementById('taxonomy-add-products');
  const addButton = add.querySelector('button[type="submit"]');
  const selected = new Map();

  function refreshResultChecks() {
    for (const input of results.querySelectorAll('[data-candidate-code]')) {
      input.checked = selected.has(input.value);
    }
  }

  function refreshSelection() {
    chips.replaceChildren();
    for (const [key, code] of selected) {
      const chip = document.createElement('button');
      chip.type = 'button';
      chip.className = 'taxonomy-chip';
      chip.dataset.key = key;
      chip.setAttribute('aria-label', 'Bỏ chọn ' + code);
      chip.textContent = code + ' ×';
      const input = document.createElement('input');
      input.type = 'hidden';
      input.name = 'product_key';
      input.value = key;
      input.setAttribute('form', add.id);
      chips.append(chip, input);
    }
    count.textContent = 'Đã chọn ' + selected.size + ' sản phẩm';
    addButton.textContent = selected.size ? 'Thêm ' + selected.size + ' sản phẩm' : 'Thêm sản phẩm';
    addButton.disabled = !selected.size;
  }

  for (const button of document.querySelectorAll('[data-taxonomy-drawer-open]')) {
    button.addEventListener('click', () => {
      drawer.showModal();
      search.querySelector('input').focus();
      if (window.htmx) window.htmx.trigger(search, 'submit');
      else results.textContent = 'Không tải được danh sách. Vui lòng tải lại trang.';
    });
  }
  drawer.querySelector('[data-taxonomy-drawer-close]').addEventListener('click', () => drawer.close());
  drawer.addEventListener('close', () => {
    selected.clear();
    search.reset();
    refreshSelection();
    refreshResultChecks();
  });
  results.addEventListener('change', event => {
    const input = event.target.closest('[data-candidate-code]');
    if (!input) return;
    if (input.checked) selected.set(input.value, input.dataset.candidateCode);
    else selected.delete(input.value);
    refreshSelection();
  });
  chips.addEventListener('click', event => {
    const chip = event.target.closest('button[data-key]');
    if (!chip) return;
    selected.delete(chip.dataset.key);
    refreshSelection();
    refreshResultChecks();
    search.querySelector('input').focus();
  });
  document.addEventListener('htmx:beforeSwap', event => {
    if (event.detail.target === results && event.detail.xhr.status >= 400) {
      event.detail.shouldSwap = true;
    }
  });
  results.addEventListener('htmx:afterSwap', () => {
    refreshResultChecks();
    results.querySelectorAll('[data-taxonomy-image]').forEach(showImage);
  });
})();
