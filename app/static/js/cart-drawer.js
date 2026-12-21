"use strict";

(() => {
  const root = document.querySelector(".cart-drawer-root");
  const drawer = document.getElementById("cart-drawer");
  const backdrop = document.getElementById("cart-drawer-backdrop");
  const openBtn = document.getElementById("cart-drawer-open");
  const closeBtn = document.getElementById("cart-drawer-close");
  const body = document.getElementById("cart-drawer-body");
  const foot = document.getElementById("cart-drawer-foot");
  const subtotalEl = document.getElementById("cart-drawer-subtotal");
  const productDiscountRow = document.getElementById("cart-drawer-product-discount-row");
  const productDiscountEl = document.getElementById("cart-drawer-product-discount");
  const discountRow = document.getElementById("cart-drawer-discount-row");
  const discountEl = document.getElementById("cart-drawer-discount");
  const totalEl = document.getElementById("cart-drawer-total");
  const voucherForm = document.getElementById("cart-drawer-voucher");
  const voucherInput = document.getElementById("cart-voucher-input");
  const voucherMsg = document.getElementById("cart-voucher-msg");
  const checkoutLink = document.getElementById("cart-drawer-checkout");
  if (!root || !drawer || !openBtn) return;

  const money = new Intl.NumberFormat("vi-VN");
  const formatPrice = (n) => money.format(n) + "₫";
  const isCustomer = root.dataset.isCustomer === "1";
  const {
    readGuestCart, guestQuantity, totalQuantity, setCount: setBadge, loginUrl,
    storeGuestQuantity, setGuestQuantity, removeGuestItems,
  } = window.SobieCart;
  const voucherKey = "sobie.voucher";
  let cartRequest = 0;
  let voucherRequest = 0;
  let updatingCart = false;
  let cartData;
  let guestView;

  function readVoucher() {
    try {
      return (sessionStorage.getItem(voucherKey) || "").trim();
    } catch {
      return "";
    }
  }

  function saveVoucher(code) {
    try {
      if (code) sessionStorage.setItem(voucherKey, code);
      else sessionStorage.removeItem(voucherKey);
    } catch {}
  }

  function syncCheckoutLink(code) {
    if (!checkoutLink) return;
    const base = root.dataset.checkoutUrl || checkoutLink.getAttribute("href") || "";
    const url = new URL(base, location.origin);
    if (code) url.searchParams.set("voucher", code);
    else url.searchParams.delete("voucher");
    checkoutLink.href = url.pathname + url.search;
  }

  function openDrawer() {
    const wish = document.getElementById("wishlist-drawer");
    if (wish?.classList.contains("is-open")) {
      wish.classList.remove("is-open");
      wish.setAttribute("aria-hidden", "true");
      document.getElementById("wishlist-drawer-open")?.setAttribute("aria-expanded", "false");
      document.getElementById("wishlist-drawer-backdrop")?.setAttribute("hidden", "");
      document.body.classList.remove("wishlist-drawer-open");
    }
    drawer.classList.add("is-open");
    drawer.setAttribute("aria-hidden", "false");
    openBtn.setAttribute("aria-expanded", "true");
    if (backdrop) backdrop.hidden = false;
    document.body.classList.add("cart-drawer-open");
    if (voucherInput) voucherInput.value = readVoucher();
    loadCart();
  }

  function closeDrawer() {
    drawer.classList.remove("is-open");
    drawer.setAttribute("aria-hidden", "true");
    openBtn.setAttribute("aria-expanded", "false");
    if (backdrop) backdrop.hidden = true;
    document.body.classList.remove("cart-drawer-open");
    window.dispatchEvent(new Event("sobie:cart-closed"));
  }

  function updateGuestBadge() {
    const items = readGuestCart();
    const count = guestView?.snapshot === JSON.stringify(items)
      ? guestView.count
      : totalQuantity(items);
    setBadge(count);
  }

  function postCart(url, data) {
    return fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
  }

  function resetFooter() {
    foot.hidden = true;
    renderSubtotal({ original_subtotal: 0, subtotal: 0, product_discount: 0 });
    if (discountRow) discountRow.hidden = true;
    if (discountEl) discountEl.textContent = formatPrice(0);
    if (voucherMsg) {
      voucherMsg.textContent = "";
      voucherMsg.hidden = true;
    }
    syncCheckoutLink(readVoucher());
  }

  async function loadCart() {
    const request = ++cartRequest;
    ++voucherRequest;
    body.innerHTML = "<p class='cart-drawer__empty'>Đang tải…</p>";
    resetFooter();
    const items = isCustomer ? null : readGuestCart();
    if (items && !items.length) {
      renderCart({ items, subtotal: 0, cart_count: 0 });
      return;
    }
    try {
      const res = items
        ? await postCart(root.dataset.guestViewUrl, { items })
        : await fetch(root.dataset.cartUrl, { credentials: "same-origin" });
      if (isCustomer && res.status === 401) {
        location.assign(loginUrl(root.dataset.loginUrl));
        return;
      }
      if (!res.ok) throw new Error("cart");
      const data = await res.json();
      if (request !== cartRequest) return;
      if (items) {
        const known = new Set(data.items.map(item => item.variant_key));
        if (JSON.stringify(items) !== JSON.stringify(readGuestCart())) return loadCart();
        removeGuestItems(items.map(item => item.variant_key).filter(key => !known.has(key)));
        guestView = {snapshot: JSON.stringify(readGuestCart()), count: data.cart_count};
      }
      renderCart(data);
    } catch {
      if (request === cartRequest) {
        body.innerHTML = "<p class='cart-drawer__empty'>Không tải được giỏ hàng.</p>";
      }
      return;
    }
    if (!foot.hidden) await applyVoucher(readVoucher(), { silentEmpty: true });
  }

  function renderCart(data) {
    cartData = data;
    setBadge(data.cart_count || 0);
    if (!data.items?.length) {
      saveVoucher("");
      body.innerHTML = "<p class='cart-drawer__empty'>Giỏ hàng trống.</p>";
      resetFooter();
      return;
    }
    const list = document.createElement("ul");
    list.className = "cart-drawer__list";
    for (const item of data.items) {
      const li = document.createElement("li");
      li.className = "cart-drawer__item";
      const img = item.image_url
        ? "<img class='cart-drawer__thumb' alt='' loading='lazy'>"
        : "<div class='cart-drawer__thumb cart-drawer__thumb--ph' aria-hidden='true'></div>";
      li.innerHTML =
        "<div class='cart-drawer__main'>" +
        img +
        "<div class='cart-drawer__info'>" +
        "<strong></strong>" +
        "<div class='cart-drawer__meta'></div>" +
        "<div class='cart-drawer__row'>" +
        "<div class='cart-drawer__qty'>" +
        "<button type='button' data-act='dec' aria-label='Giảm'>−</button>" +
        "<span data-qty></span>" +
        "<button type='button' data-act='inc' aria-label='Tăng'>+</button>" +
        "</div>" +
        "<strong data-line></strong>" +
        "</div>" +
        "<button type='button' class='cart-drawer__remove' data-act='remove'>Xóa</button>" +
        "</div></div>";
      li.querySelector("strong").textContent = item.name;
      if (item.image_url) li.querySelector("img").src = item.image_url;
      const size = item.size === "OSFA" ? "Một cỡ (OSFA)" : item.size;
      const meta = li.querySelector(".cart-drawer__meta");
      meta.textContent = "Size " + size + " · " + formatPrice(item.unit_price);
      if (item.product_promotion_key) {
        const originalPrice = document.createElement("del");
        originalPrice.textContent = formatPrice(item.original_unit_price);
        meta.append(" ", originalPrice);
      }
      if (item.sellable === false || item.in_stock === false || item.quantity > item.available) {
        const status = document.createElement("span");
        if (item.sellable === false) status.textContent = " · Ngừng bán";
        else if (item.in_stock === false) status.textContent = " · Hết hàng";
        else status.textContent = " · Chỉ còn " + item.available;
        meta.appendChild(status);
      }
      li.querySelector("[data-qty]").textContent = String(item.quantity);
      li.querySelector("[data-line]").textContent = formatPrice(item.line_total);
      if (item.sellable === false) {
        li.querySelector("[data-act='dec']").remove();
        li.querySelector("[data-act='inc']").remove();
      } else {
        li.querySelector("[data-act='dec']").addEventListener("click", () => updateQty(item, -1));
        li.querySelector("[data-act='inc']").addEventListener("click", () => updateQty(item, 1));
      }
      li.querySelector("[data-act='remove']").addEventListener("click", () =>
        removeItem(item.variant_key)
      );
      list.appendChild(li);
    }
    body.replaceChildren(list);
    renderSubtotal(data);
    foot.hidden = false;
    syncCheckoutLink(readVoucher());
  }

  function renderSubtotal(data) {
    subtotalEl.textContent = formatPrice(data.original_subtotal ?? data.subtotal ?? 0);
    const productDiscount = data.product_discount || 0;
    productDiscountRow.hidden = productDiscount <= 0;
    productDiscountEl.textContent = "-" + formatPrice(productDiscount);
    renderTotal(data.subtotal ?? 0, 0);
  }

  function renderTotal(subtotal, discount) {
    totalEl.textContent = formatPrice(Math.max(0, subtotal - discount));
  }

  async function applyVoucher(code, { silentEmpty } = {}) {
    if (!root.dataset.discountUrl) return;
    const request = ++voucherRequest;
    const trimmed = (code || "").trim();
    const bodyForm = new URLSearchParams();
    if (trimmed) bodyForm.set("voucher_code", trimmed);
    if (!isCustomer) {
      for (const { variant_key, quantity } of readGuestCart()) {
        bodyForm.append("variant_key", variant_key);
        bodyForm.append("quantity", quantity);
      }
    }
    let data;
    try {
      const res = await fetch(root.dataset.discountUrl, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: bodyForm,
      });
      if (isCustomer && res.status === 401) {
        location.assign(loginUrl(root.dataset.loginUrl));
        return;
      }
      if (!res.ok) throw new Error("discount");
      data = await res.json();
    } catch {
      if (request !== voucherRequest) return;
      if (cartData) renderSubtotal(cartData);
      if (discountRow) discountRow.hidden = true;
      if (voucherMsg) {
        voucherMsg.replaceChildren();
        voucherMsg.classList.remove("is-applied", "is-mixed");
        if (trimmed) {
          voucherMsg.classList.add("is-error");
          voucherMsg.textContent = "Không áp dụng được mã. Vui lòng thử lại.";
        } else {
          voucherMsg.classList.remove("is-error");
        }
        voucherMsg.hidden = !trimmed;
      }
      return;
    }
    if (request !== voucherRequest) return;
    renderSubtotal(data);
    const amount = Number(data.discount_amount) || 0;
    renderTotal(data.subtotal, amount);
    if (discountRow && discountEl) {
      if (amount > 0) {
        discountRow.hidden = false;
        discountEl.textContent = "-" + formatPrice(amount);
      } else {
        discountRow.hidden = true;
      }
    }
    if (voucherMsg) {
      const label = amount > 0 ? (data.discount_label || "") : "";
      const notice = data.discount_notice || "";
      voucherMsg.replaceChildren();
      voucherMsg.classList.remove("is-applied", "is-error", "is-mixed");
      if (notice && label) {
        voucherMsg.classList.add("is-mixed");
        const warnSpan = document.createElement("span");
        warnSpan.className = "cart-drawer__voucher-warn";
        warnSpan.textContent = notice;
        const appliedSpan = document.createElement("span");
        appliedSpan.className = "cart-drawer__voucher-applied";
        appliedSpan.textContent = label;
        voucherMsg.append(warnSpan, appliedSpan);
      } else if (notice) {
        voucherMsg.classList.add("is-error");
        voucherMsg.textContent = notice;
      } else if (label) {
        voucherMsg.classList.add("is-applied");
        voucherMsg.textContent = label;
      } else if (trimmed && !silentEmpty) {
        voucherMsg.textContent = "Chưa có chương trình khuyến mãi phù hợp cho giỏ hàng hiện tại.";
      }
      voucherMsg.hidden = !voucherMsg.textContent;
    }
    saveVoucher(trimmed);
    syncCheckoutLink(trimmed);
  }

  async function updateCart(postUpdate) {
    if (updatingCart) return;
    updatingCart = true;
    const fallback = "Không cập nhật được giỏ hàng. Vui lòng thử lại.";
    let error;
    try {
      const res = await postUpdate();
      if (res?.status === 401 && isCustomer) {
        location.assign(loginUrl(root.dataset.loginUrl));
        return;
      }
      if (res && !res.ok) error = (await res.json()).message || fallback;
    } catch {
      error = fallback;
    } finally {
      updatingCart = false;
    }
    await loadCart();
    if (error) {
      const message = document.createElement("p");
      message.className = "cart-drawer__empty";
      message.setAttribute("role", "alert");
      message.textContent = error;
      body.prepend(message);
    } else if (isCustomer) {
      window.dispatchEvent(new Event("sobie:cart-changed"));
    }
  }

  function updateQty(item, delta) {
    const variantKey = item.variant_key;
    if (isCustomer) {
      const quantity = Math.max(0, item.quantity + delta);
      return updateCart(() => postCart(root.dataset.setQtyUrl, { variant_key: variantKey, quantity }));
    }
    if (delta < 0) {
      return updateCart(() => {
        const current = guestQuantity(readGuestCart(), variantKey);
        setGuestQuantity(variantKey, Math.max(0, current + delta));
      });
    }
    return updateCart(async () => {
      const previous = guestQuantity(readGuestCart(), variantKey);
      const res = await postCart(root.dataset.cartAddUrl, {
        variant_key: variantKey, quantity: 1, guest_quantity: previous,
      });
      if (res.ok) {
        const data = await res.json();
        storeGuestQuantity(variantKey, data.quantity, previous);
      }
      return res;
    });
  }

  function removeItem(variantKey) {
    return updateCart(() => isCustomer
      ? postCart(root.dataset.removeUrl, { variant_key: variantKey })
      : removeGuestItems([variantKey]));
  }

  voucherForm?.addEventListener("submit", (e) => {
    e.preventDefault();
    applyVoucher(voucherInput?.value || "");
  });

  openBtn.addEventListener("click", openDrawer);
  closeBtn?.addEventListener("click", closeDrawer);
  backdrop?.addEventListener("click", closeDrawer);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeDrawer();
  });
  window.addEventListener("sobie:open-cart", openDrawer);
  if (!isCustomer) updateGuestBadge();

  async function refreshCustomerBadge() {
    try {
      const response = await fetch(root.dataset.cartUrl, { credentials: "same-origin" });
      if (!response.ok) return;
      const data = await response.json();
      if (typeof data.cart_count === "number") setBadge(data.cart_count);
    } catch {
      /* keep previous count */
    }
  }

  window.addEventListener("sobie:cart-merged", () => {
    if (drawer.classList.contains("is-open")) loadCart();
    else refreshCustomerBadge();
  });

  window.addEventListener("pageshow", (event) => {
    if (!event.persisted) return;
    if (voucherInput) voucherInput.value = readVoucher();
    syncCheckoutLink(readVoucher());
    if (drawer.classList.contains("is-open")) loadCart();
    else if (isCustomer) refreshCustomerBadge();
    else updateGuestBadge();
  });
})();
