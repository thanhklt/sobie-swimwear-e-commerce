function setupProductBatch(form, closeModal) {
  const modal = form.closest('.modal-box');
  const find = selector => modal.querySelector(selector);
  const picker = find('#batch-picker');
  const review = find('#batch-review');
  const all = find('#batch-all');
  const only = find('#batch-only');
  const search = find('.batch-filters input');
  const [category, collection] = picker.querySelectorAll('select');
  const next = find('[type=submit]');
  const back = find('#create-cancel');
  const title = find('#create-modal-title');
  const discount = find('#discount-input');
  const kind = find('#kind');
  const total = find('#batch-total');
  const discard = document.querySelector('#batch-discard');
  const fallback = '/static/images/products/placeholder.svg';
  for (const image of picker.querySelectorAll('img')) {
    function replaceBrokenImage() {
      if (image.getAttribute('src') !== fallback) image.src = fallback;
    }
    image.addEventListener('error', replaceBrokenImage, {once:true});
    if (image.complete && !image.naturalWidth) replaceBrokenImage();
  }
  function updateTotal(count) {
    total.textContent = 'Đã chọn ' + count + ' sản phẩm'
      + (discount.value ? ' · Giảm ' + discount.value + '%' : '');
  }
  discount.addEventListener('input', () => {
    updateTotal(selected().length);
    for (const button of modal.querySelectorAll('[data-pct-preset]')) {
      button.classList.toggle('selected', button.dataset.pctPreset === discount.value);
    }
  });
  const fold = text => text.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/g, 'd');
  const windowsNode = document.querySelector('#product-windows-data');
  let productWindows = [];
  if (windowsNode) {
    try { productWindows = JSON.parse(windowsNode.textContent || '[]') || []; } catch { productWindows = []; }
  }
  const products = [...picker.querySelectorAll('tr[data-category]')].map(row => {
    const input = row.querySelector('input');
    const name = row.querySelector('.batch-name').textContent;
    return {
      row, input, name, id: input.value, blocked: input.hasAttribute('data-blocked'),
      category: row.dataset.category, collections: JSON.parse(row.dataset.collections),
      keywords: fold(name + ' ' + input.value),
    };
  });
  function syncCampaign(startIso, endIso) {
    if (!startIso || !endIso || !windowsNode) return;
    for (const p of products) {
      if (p.row.classList.contains('batch-conflict')) continue;
      const matches = productWindows.filter(w => w.product_id === p.id);
      const overlap = matches.find(w => w.start_date <= endIso && startIso <= w.end_date);
      const statusCell = p.row.cells[4];
      p.blocked = Boolean(overlap);
      if (overlap) {
        p.input.setAttribute('data-blocked', '');
        p.input.checked = false;
        if (statusCell) {
          statusCell.replaceChildren();
          const tag = document.createElement('span');
          tag.className = 'batch-tag warn';
          const pct = String(overlap.discount_percentage || '').replace(/\.?0+$/, '');
          tag.textContent = `Trùng lịch ${overlap.campaign_id} (-${pct}%)`;
          const small = document.createElement('small');
          small.textContent = overlap.promotion_id;
          statusCell.append(tag, small);
        }
      } else {
        p.input.removeAttribute('data-blocked');
        if (statusCell) {
          statusCell.replaceChildren();
          const tag = document.createElement('span');
          tag.className = 'batch-tag';
          tag.textContent = 'Có thể chọn';
          statusCell.append(tag);
          if (matches.length) {
            const small = document.createElement('small');
            small.textContent = `Khác lịch ${matches[0].campaign_id}`;
            statusCell.append(small);
          }
        }
      }
      p.input.disabled = kind.value !== 'PRODUCT' || step > 0 || p.blocked;
    }
    update();
  }
  function options(field, values) {
    for (const value of [...new Set(values.filter(Boolean))].sort((a,b) => a.localeCompare(b, 'vi'))) {
      field.add(new Option(value, value));
    }
  }
  options(category, products.map(p => p.category));
  options(collection, products.flatMap(p => p.collections));
  const selected = () => products.filter(p => p.input.checked && !p.blocked);
  const visible = () => products.filter(p => !p.row.hidden && !p.blocked);
  function update() {
    const q = fold(search.value.trim());
    for (const filter of [search, category, collection]) filter.disabled = only.checked;
    for (const p of products) {
      p.row.hidden = only.checked ? !p.input.checked : !p.keywords.includes(q) || (category.value && category.value !== p.category)
        || (collection.value && !p.collections.includes(collection.value));
    }
    const choices = visible();
    const count = choices.filter(p => p.input.checked).length;
    const blocked = products.filter(p => !p.row.hidden && p.input.hasAttribute('data-blocked'));
    all.disabled = !choices.length;
    all.checked = choices.length > 0 && count === choices.length;
    all.indeterminate = count > 0 && count < choices.length;
    const chosen = selected().length;
    find('#batch-count').textContent = 'Đã chọn ' + chosen;
    updateTotal(chosen);
    find('#batch-empty td').textContent = only.checked ? 'Chưa chọn sản phẩm nào.' : 'Không tìm thấy sản phẩm phù hợp.';
    find('#batch-empty').hidden = products.some(p => !p.row.hidden);
    const warning = find('#batch-warning');
    warning.hidden = !blocked.length;
    warning.textContent = (blocked.length === 1 ? blocked[0].name : blocked.length + ' sản phẩm')
      + ' đang có khuyến mãi. Hãy kết thúc chương trình hiện tại trước khi chọn.';
    picker.querySelector('.field-error').hidden = true;
  }
  picker.addEventListener('input', () => {
    // Bulk selection affects only the current filter. Individual selections persist.
    update();
  });
  all.addEventListener('click', () => {
    for (const p of visible()) p.input.checked = all.checked;
    update();
  });
  find('#batch-clear').onclick = () => {
    only.checked = false;
    for (const p of products) p.input.checked = false;
    update();
  };
  let step = 0;
  let preview = [];
  let generation = 0;
  const money = value => value == null ? 'Chưa có giá bán' : value.toLocaleString('vi-VN') + '₫';
  function line(parent, cells, tag = 'td') {
    const row = parent.insertRow();
    for (const value of cells) {
      const cell = document.createElement(tag);
      cell.textContent = value;
      row.append(cell);
    }
  }
  function renderReview(confirm) {
    const head = review.querySelector('thead');
    const body = review.querySelector('tbody');
    head.replaceChildren();
    body.replaceChildren();
    line(head, confirm ? ['Mã sản phẩm','Tên sản phẩm','Giá sau giảm']
      : ['Sản phẩm','Kích cỡ','Giá gốc','Giá sau giảm','Tiết kiệm'], 'th');
    const names = new Map(selected().map(p => [p.id, p.name]));
    for (const item of preview) {
      const name = names.get(item.product_id);
      const low = item.discounted_min_price;
      const high = item.discounted_max_price;
      if (confirm) {
        line(body, [item.product_id, name, low === high ? money(low) : money(low) + ' – ' + money(high)]);
        continue;
      }
      const groups = new Map();
      for (const size of item.size_prices) {
        const group = groups.get(size.original_price) || {sizes: [], sale: size.discounted_price};
        group.sizes.push(size.size);
        groups.set(size.original_price, group);
      }
      const label = name + ' · ' + item.product_id;
      if (!groups.size) line(body, [label,'—','Chưa có giá bán','—','—']);
      for (const [original, group] of groups) {
        line(body, [label, group.sizes.join(', '), money(original), money(group.sale), money(original - group.sale)]);
      }
    }
    const campaign = find('#campaign-select').selectedOptions[0];
    find('#batch-campaign-name').textContent = campaign.value + ' · ' + campaign.dataset.name;
    find('#batch-campaign-dates').textContent = find('#campaign-context-dates').textContent;
    find('#batch-campaign-budget').textContent = find('#campaign-context-budget').textContent;
    find('#batch-summary').textContent = 'Giảm ' + discount.value + '% cho ' + preview.length + ' sản phẩm';
    find('#batch-info').textContent = confirm
      ? 'Khuyến mãi chỉ áp dụng trong thời gian chiến dịch và khi còn đủ hạn mức. Sau khi tạo, bạn chỉ có thể kết thúc từng chương trình, không thể chỉnh sửa.'
      : 'Số tiền tiết kiệm tính trên một sản phẩm theo từng kích cỡ. Các kích cỡ cùng giá được gộp trên một dòng.';
    find('#batch-info').classList.toggle('warn', confirm);
  }
  function show(n) {
    step = n;
    const product = kind.value === 'PRODUCT';
    find('label[for=discount-input]').textContent = product ? 'Mức giảm chung' : 'Phần trăm giảm';
    modal.classList.toggle('batch-mode', product);
    modal.classList.toggle('batch-reviewing', n > 0);
    total.hidden = !product;
    find('.batch-steps').hidden = !product;
    modal.querySelectorAll('.batch-steps span').forEach((node, index) => node.classList.toggle('current', index === n));
    picker.hidden = !product || n > 0;
    review.hidden = !n;
    form.elements.product_batch.disabled = !product;
    for (const p of products) p.input.disabled = !product || p.blocked;
    if (n) renderReview(n === 2);
    title.textContent = ['Tạo chương trình khuyến mãi','Kiểm tra giá sau giảm','Xác nhận tạo ' + preview.length + ' chương trình'][n];
    back.textContent = n ? 'Quay lại' : 'Hủy';
    next.textContent = product ? ['Xem giá sau giảm →','Tiếp tục →','Xác nhận tạo ' + preview.length + ' chương trình'][n] : 'Lưu chương trình →';
    modal.scrollTop = 0;
  }
  back.addEventListener('click', e => {
    if (!step) return;
    e.stopImmediatePropagation();
    show(step - 1);
  });
  find('#batch-edit').onclick = () => show(0);
  function reset() {
    generation++;
    next.disabled = false;
    preview = [];
    show(0);
    update();
  }
  function showConflicts(conflicts) {
    const affected = products.filter(p => Object.hasOwn(conflicts, p.id));
    for (const p of affected) {
      p.blocked = true;
      p.input.checked = false;
      p.input.disabled = true;
      p.row.classList.add('batch-conflict');
      const status = p.row.cells[4];
      status.textContent = 'Không còn hợp lệ';
      status.title = conflicts[p.id];
    }
    only.checked = false;
    search.value = category.value = collection.value = '';
    update();
    const alert = find('#batch-conflicts');
    alert.hidden = false;
    alert.textContent = 'Chưa tạo chương trình nào. Đã bỏ chọn ' +
      affected.map(p => p.name + ' (' + p.id + ')').join(', ') +
      '. Các lựa chọn hợp lệ vẫn được giữ. ' + Object.values(conflicts)[0];
    alert.scrollIntoView({block: 'nearest'});
    affected[0]?.row.scrollIntoView({block: 'nearest'});
  }
  async function submit(errors) {
    if (next.disabled) return;
    if (step === 1) return show(2);
    const saving = step === 2;
    const fields = new URLSearchParams(new FormData(form));
    const token = generation;
    next.disabled = true;
    find('#batch-conflicts').hidden = true;
    if (saving) modal.inert = true;
    try {
      const response = await fetch(saving ? '/portal/promotion/promotions/new' : '/api/v1/portal/promotion/promotions/validate', {
        method: 'POST', body: fields, headers: {Accept: 'application/json'},
      });
      if (response.redirected) return window.location.assign(response.url);
      const data = await response.json();
      if (token !== generation || fields.toString() !== new URLSearchParams(new FormData(form)).toString()) return;
      if (!response.ok) {
        show(0);
        if (data.conflicts) return showConflicts(data.conflicts);
        return errors(data.errors || {product_id: 'Không thể kiểm tra sản phẩm.'});
      }
      if (saving) return window.location.assign(data.redirect);
      preview = data.products;
      show(1);
    } catch {
      if (token === generation) {
        show(0);
        errors({product_id: saving ? 'Chưa xác định được kết quả lưu. Kiểm tra danh sách trước khi thử lại.'
          : 'Không thể kiểm tra sản phẩm. Vui lòng thử lại.'});
      }
    } finally {
      modal.inert = false;
      if (token === generation) next.disabled = false;
    }
  }
  function confirmDiscard() {
    const count = selected().length;
    if (kind.value !== 'PRODUCT' || !count) return false;
    generation++;
    next.disabled = false;
    document.querySelector('#discard-summary').textContent = 'Bạn đã chọn ' + count + ' sản phẩm'
      + (discount.value ? ' với mức giảm ' + discount.value + '%.' : '.');
    discard.showModal();
    return true;
  }
  document.querySelector('#discard-no').onclick = () => discard.close();
  document.querySelector('#discard-yes').onclick = () => {
    discard.close();
    for (const p of products) p.input.checked = false;
    only.checked = false;
    search.value = category.value = collection.value = discount.value = '';
    discount.dispatchEvent(new Event('input'));
    find('#batch-conflicts').hidden = true;
    reset();
    closeModal();
  };
  return {reset, submit, confirmDiscard, syncCampaign};
}
