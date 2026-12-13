(() => {
  const showImage = image => {
    if (image?.matches?.('[data-taxonomy-image]')) image.classList.toggle('loaded', image.naturalWidth > 0);
  };
  document.addEventListener('load', event => showImage(event.target), true);
  document.addEventListener('error', event => showImage(event.target), true);
  document.querySelectorAll('[data-taxonomy-image]').forEach(showImage);

  const createDialog = document.getElementById('category-create-dialog');
  if (createDialog) {
    const form = document.getElementById('category-create-form');
    const banner = form.querySelector('[name="banner_image"]');
    const bannerUpload = form.querySelector('[data-banner-upload]');
    if (banner && bannerUpload) {
      let previewUrl = null;
      let bannerPreview = null;
      const releasePreview = () => {
        if (previewUrl) URL.revokeObjectURL(previewUrl);
        previewUrl = null;
        bannerPreview?.remove();
        bannerPreview = null;
      };
      banner.addEventListener('change', () => {
        releasePreview();
        const file = banner.files[0];
        if (!file) return;
        const image = new Image();
        const imageUrl = URL.createObjectURL(file);
        previewUrl = imageUrl;
        image.className = 'collection-banner-preview';
        image.dataset.bannerPreview = '';
        image.alt = 'Ảnh banner: ' + file.name;
        image.onload = () => {
          if (previewUrl !== imageUrl) return;
          bannerUpload.prepend(image);
          bannerPreview = image;
        };
        image.onerror = () => { if (previewUrl === imageUrl) releasePreview(); };
        image.src = imageUrl;
      });
      window.addEventListener('pagehide', () => { if (previewUrl) URL.revokeObjectURL(previewUrl); });
    }
    const name = document.getElementById('category-create-name');
    const open = () => {
      createDialog.showModal();
      name.focus();
    };
    document.querySelector('[data-category-create-open]').addEventListener('click', open);
    createDialog.querySelectorAll('[data-category-create-close]').forEach(button => {
      button.addEventListener('click', () => createDialog.close());
    });

    const search = document.getElementById('category-product-search');
    const category = document.getElementById('category-product-filter');
    const collection = document.getElementById('category-collection-filter');
    const matchesCount = document.getElementById('category-product-matches');
    const empty = document.getElementById('category-products-empty');
    const selectionCount = document.getElementById('category-selection-count');
    if (search && category && collection && matchesCount && empty && selectionCount) {
      const rows = Array.from(createDialog.querySelectorAll('[data-category-product]'));
      const fold = value => value.toLowerCase().replaceAll('đ', 'd').normalize('NFD').replace(/[\u0300-\u036f]/g, '');
      const searchable = rows.map(row => ({ row, text: fold(row.dataset.search), categories: row.dataset.categories.split(',').filter(Boolean), collections: row.dataset.collections.split(',').filter(Boolean) }));
      const matchesTaxonomy = (keys, value) => value === '' || (value === 'none' ? keys.length === 0 : keys.includes(value));
      const refresh = () => {
        const keyword = fold(search.value.trim());
        let matches = 0;
        for (const { row, text, categories, collections } of searchable) {
          row.hidden = !text.includes(keyword)
            || !matchesTaxonomy(categories, category.value)
            || !matchesTaxonomy(collections, collection.value);
          if (!row.hidden) matches++;
        }
        matchesCount.textContent = matches + ' sản phẩm';
        empty.hidden = matches !== 0;
        selectionCount.textContent = 'Đã chọn ' + form.querySelectorAll('[name="product_key"]:checked').length + ' sản phẩm';
      };
      search.addEventListener('input', refresh);
      search.addEventListener('keydown', event => {
        if (event.key === 'Enter') event.preventDefault();
      });
      category.addEventListener('change', refresh);
      collection.addEventListener('change', refresh);
      form.addEventListener('change', refresh);
      refresh();
    }
    if (createDialog.dataset.reopen === 'true') open();
  }

  document.addEventListener('htmx:beforeSwap', event => {
    if (event.detail.target?.id === 'taxonomy-candidates' && event.detail.xhr.status >= 400) {
      event.detail.shouldSwap = true;
    }
  });

  // Khung hai bên được HTMX thay mới khi đổi mục, lọc hoặc chuyển trang: gắn lại sự kiện cho khung mới.
  let workspaceListeners = null;
  const initWorkspace = categoryWorkspace => {
    workspaceListeners?.abort();
    workspaceListeners = new AbortController();
    const { signal } = workspaceListeners;
    const syncBusy = () => {
      const busy = categoryWorkspace.classList.contains('htmx-request');
      categoryWorkspace.setAttribute('aria-busy', String(busy));
      for (const control of categoryWorkspace.querySelectorAll(
        '[data-category-select-all], [form="taxonomy-remove-selected"], .category-selection-bar button'
      )) control.disabled = busy;
      const confirm = categoryWorkspace.querySelector('#taxonomy-remove-selected button[type="submit"]');
      if (confirm) confirm.disabled = busy || !categoryWorkspace.querySelector('[form="taxonomy-remove-selected"]:checked');
    };
    const observer = new MutationObserver(syncBusy);
    observer.observe(categoryWorkspace, { attributeFilter: ['class'] });
    signal.addEventListener('abort', () => observer.disconnect());
    syncBusy();
    initFilters(categoryWorkspace);
    initMenu(categoryWorkspace, signal);
    initSelection(categoryWorkspace, signal);
    initDrawer(categoryWorkspace);
  };

  // Các form ngoài khung (thêm mục, lưu thứ tự trang chủ) mang trạng thái hai khung trong URL.
  const syncStateForms = categoryWorkspace => {
    const query = categoryWorkspace.dataset.taxonomyQuery;
    for (const form of document.querySelectorAll('#category-create-form, #collection-home-order')) {
      form.action = form.action.split('?')[0] + (query ? '?' + query : '');
    }
  };

  const initFilters = categoryWorkspace => {
    for (const select of categoryWorkspace.querySelectorAll('#taxonomy-sort, #taxonomy-home')) {
      select.addEventListener('change', () => select.form.requestSubmit());
    }
  };

  const initMenu = (categoryWorkspace, signal) => {
    const categoryMenu = categoryWorkspace.querySelector('.category-menu');
    if (categoryMenu) {
      const summary = categoryMenu.querySelector('summary');
      document.addEventListener('click', event => {
        if (!categoryMenu.contains(event.target)) categoryMenu.open = false;
      }, { signal });
      categoryMenu.addEventListener('keydown', event => {
        if (event.key === 'Escape' && categoryMenu.open) {
          event.preventDefault();
          categoryMenu.open = false;
          summary.focus();
        }
      });
      for (const button of categoryWorkspace.querySelectorAll('[data-category-dialog-open]')) {
        const dialog = document.getElementById(button.dataset.categoryDialogOpen);
        button.addEventListener('click', () => {
          if (button.closest('.category-selection-bar') && categoryWorkspace.classList.contains('htmx-request')) return;
          if (categoryMenu.contains(button)) {
            categoryMenu.open = false;
            summary.focus();
          }
          dialog.showModal();
        });
      }
      for (const button of categoryWorkspace.querySelectorAll('[data-category-dialog-close], .category-action-dialog [data-taxonomy-close]')) {
        button.addEventListener('click', () => button.closest('dialog').close());
      }
      categoryWorkspace.querySelector('[data-category-dialog-reopen]')?.showModal();
    }
  };

  const initSelection = (categoryWorkspace, signal) => {
    const removeForm = categoryWorkspace.querySelector('#taxonomy-remove-selected');
    const selectAll = categoryWorkspace.querySelector('[data-category-select-all]');
    if (removeForm && selectAll) {
      // Form gỡ dùng POST thường vì dialog tắt hx-boost.
      removeForm.addEventListener('submit', event => {
        if (categoryWorkspace.classList.contains('htmx-request')) event.preventDefault();
      });
      const checkboxes = Array.from(removeForm.elements).filter(input => input.matches('[name="product_key"]'));
      const selectionBar = categoryWorkspace.querySelector('.category-selection-bar');
      const count = selectionBar.querySelector('[data-category-selection-count]');
      const removeButton = removeForm.querySelector('button[type="submit"]');
      const refreshRemove = () => {
        let selected = 0;
        for (const checkbox of checkboxes) {
          checkbox.closest('tr').classList.toggle('is-selected', checkbox.checked);
          if (checkbox.checked) selected++;
        }
        count.textContent = selected;
        selectAll.checked = selected === checkboxes.length;
        selectAll.indeterminate = selected > 0 && !selectAll.checked;
        selectionBar.hidden = removeButton.disabled = selected === 0;
      };
      const clearSelection = () => {
        for (const checkbox of checkboxes) checkbox.checked = false;
        refreshRemove();
      };
      selectAll.addEventListener('change', () => {
        for (const checkbox of checkboxes) checkbox.checked = selectAll.checked;
        refreshRemove();
      });
      for (const checkbox of checkboxes) checkbox.addEventListener('change', refreshRemove);
      selectionBar.querySelector('[data-category-clear-selection]').addEventListener('click', () => {
        clearSelection();
        selectAll.focus();
      });
      window.addEventListener('pageshow', event => {
        if (event.persisted) clearSelection();
      }, { signal });
      clearSelection();
    }
  };

  const initDrawer = categoryWorkspace => {
    const drawer = categoryWorkspace.querySelector('#taxonomy-drawer');
    if (!drawer) return;
    const search = drawer.querySelector('#taxonomy-candidate-search');
    const results = drawer.querySelector('#taxonomy-candidates');
    const chips = drawer.querySelector('#taxonomy-selection');
    const count = drawer.querySelector('#taxonomy-selection-count');
    const add = drawer.querySelector('#taxonomy-add-products');
    const addButton = add.querySelector('button[type="submit"]');
    const verb = addButton.dataset.selectionVerb;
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
      addButton.textContent = selected.size ? verb + ' ' + selected.size + ' sản phẩm' : verb + ' sản phẩm';
      addButton.disabled = !selected.size;
    }

    for (const button of categoryWorkspace.querySelectorAll('[data-taxonomy-drawer-open]')) {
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
    results.addEventListener('htmx:afterSwap', () => {
      refreshResultChecks();
      results.querySelectorAll('[data-taxonomy-image]').forEach(showImage);
    });
  };

  const initialWorkspace = document.querySelector('.category-workspace');
  if (initialWorkspace) initWorkspace(initialWorkspace);
  document.addEventListener('htmx:load', event => {
    const categoryWorkspace = event.target;
    if (!categoryWorkspace.matches?.('.category-workspace')) return;
    initWorkspace(categoryWorkspace);
    syncStateForms(categoryWorkspace);
    categoryWorkspace.querySelectorAll('[data-taxonomy-image]').forEach(showImage);
  });
})();
