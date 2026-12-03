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
  const discountRow = document.getElementById("cart-drawer-discount-row");
  const discountEl = document.getElementById("cart-drawer-discount");
  const voucherForm = document.getElementById("cart-drawer-voucher");
  const voucherInput = document.getElementById("cart-voucher-input");
  const voucherMsg = document.getElementById("cart-voucher-msg");
  const checkoutLink = document.getElementById("cart-drawer-checkout");
  if (!root || !drawer || !openBtn) return;

  const money = new Intl.NumberFormat("vi-VN");
  const formatPrice = (n) => money.format(n) + "₫";
  const isCustomer = root.dataset.isCustomer === "1";
  const { readGuestCart, totalQuantity, setCount: setBadge } = window.SobieCart;
  const voucherKey = "sobie.voucher";

  function readVoucher() {
    try {
      return (localStorage.getItem(voucherKey) || "").trim();
    } catch {
      return "";
    }
  }

  function saveVoucher(code) {
    try {
      if (code) localStorage.setItem(voucherKey, code);
      else localStorage.removeItem(voucherKey);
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
  }

  function updateGuestBadge(items = readGuestCart()) {
    setBadge(totalQuantity(items));
  }

  async function loadCart() {
    body.innerHTML = "<p class='cart-drawer__empty'>Đang tải…</p>";
    foot.hidden = true;
    if (discountRow) discountRow.hidden = true;
    if (voucherMsg) voucherMsg.hidden = true;
    if (!isCustomer) {
      const items = readGuestCart();
      updateGuestBadge(items);
      if (!items.length) {
        body.innerHTML =
          "<p class='cart-drawer__empty'>Giỏ hàng trống. <a href='" +
          root.dataset.loginUrl +
          "'>Đăng nhập</a> để đồng bộ giỏ.</p>";
        return;
      }
      body.innerHTML =
        "<p class='cart-drawer__empty'>Bạn đang mua với tư cách khách. <a href='" +
        root.dataset.loginUrl +
        "'>Đăng nhập</a> để xem chi tiết và thanh toán.</p>";
      foot.hidden = false;
      subtotalEl.textContent = "—";
      syncCheckoutLink(readVoucher());
      return;
    }
    try {
      const res = await fetch(root.dataset.cartUrl, { credentials: "same-origin" });
      if (res.status === 401) {
        location.assign(root.dataset.loginUrl);
        return;
      }
      if (!res.ok) throw new Error("cart");
      const data = await res.json();
      renderCart(data);
      await applyVoucher(readVoucher(), { silentEmpty: true });
    } catch {
      body.innerHTML = "<p class='cart-drawer__empty'>Không tải được giỏ hàng.</p>";
    }
  }

  function renderCart(data) {
    setBadge(data.cart_count || 0);
    if (!data.items?.length) {
      body.innerHTML = "<p class='cart-drawer__empty'>Giỏ hàng trống.</p>";
      foot.hidden = true;
      return;
    }
    const list = document.createElement("ul");
    list.className = "cart-drawer__list";
    for (const item of data.items) {
      const li = document.createElement("li");
      li.className = "cart-drawer__item";
      const img = item.image_url
        ? "<img class='cart-drawer__thumb' src='" + item.image_url + "' alt='' loading='lazy'>"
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
      const size = item.size === "OSFA" ? "Một cỡ (OSFA)" : item.size;
      const meta = li.querySelector(".cart-drawer__meta");
      meta.textContent = "Size " + size + " · " + formatPrice(item.unit_price);
      if (item.product_promotion_key) {
        const originalPrice = document.createElement("del");
        originalPrice.textContent = formatPrice(item.original_unit_price);
        meta.append(" ", originalPrice);
      }
      if (item.sellable === false) {
        const status = document.createElement("span");
        status.textContent = " · Ngừng bán";
        meta.appendChild(status);
      }
      li.querySelector("[data-qty]").textContent = String(item.quantity);
      li.querySelector("[data-line]").textContent = formatPrice(item.line_total);
      li.querySelector("[data-act='dec']").addEventListener("click", () =>
        updateQty(item.variant_key, Math.max(0, item.quantity - 1))
      );
      li.querySelector("[data-act='inc']").addEventListener("click", () =>
        updateQty(item.variant_key, item.quantity + 1)
      );
      li.querySelector("[data-act='remove']").addEventListener("click", () =>
        removeItem(item.variant_key)
      );
      list.appendChild(li);
    }
    body.replaceChildren(list);
    subtotalEl.textContent = formatPrice(data.subtotal || 0);
    foot.hidden = false;
    syncCheckoutLink(readVoucher());
  }

  async function applyVoucher(code, { silentEmpty } = {}) {
    if (!isCustomer || !root.dataset.discountUrl) return;
    const trimmed = (code || "").trim();
    if (!trimmed && silentEmpty) {
      if (discountRow) discountRow.hidden = true;
      syncCheckoutLink("");
      return;
    }
    const bodyForm = new URLSearchParams();
    if (trimmed) bodyForm.set("voucher_code", trimmed);
    const res = await fetch(root.dataset.discountUrl, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: bodyForm,
    });
    if (res.status === 401) {
      location.assign(root.dataset.loginUrl);
      return;
    }
    if (!res.ok) throw new Error("discount");
    const data = await res.json();
    subtotalEl.textContent = formatPrice(data.subtotal || 0);
    const amount = Number(data.discount_amount) || 0;
    if (discountRow && discountEl) {
      if (amount > 0) {
        discountRow.hidden = false;
        discountEl.textContent = "-" + formatPrice(amount);
      } else {
        discountRow.hidden = true;
      }
    }
    if (voucherMsg) {
      const msg = data.discount_notice || (amount > 0 ? data.discount_label : "");
      if (msg) {
        voucherMsg.hidden = false;
        voucherMsg.textContent = msg;
      } else if (!silentEmpty) {
        voucherMsg.hidden = false;
        voucherMsg.textContent = trimmed ? "Không có mức giảm áp dụng." : "";
        if (!trimmed) voucherMsg.hidden = true;
      } else {
        voucherMsg.hidden = true;
      }
    }
    saveVoucher(trimmed);
    syncCheckoutLink(trimmed);
  }

  async function updateQty(variantKey, quantity) {
    const res = await fetch(root.dataset.setQtyUrl, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ variant_key: variantKey, quantity }),
    });
    if (res.status === 401) {
      location.assign(root.dataset.loginUrl);
      return;
    }
    if (!res.ok) {
      const error = await res.json().catch(() => null);
      await loadCart();
      const message = document.createElement("p");
      message.className = "cart-drawer__empty";
      message.setAttribute("role", "alert");
      message.textContent = error?.message || "Không cập nhật được số lượng. Vui lòng thử lại.";
      body.prepend(message);
      return;
    }
    await loadCart();
  }

  async function removeItem(variantKey) {
    const res = await fetch(root.dataset.removeUrl, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ variant_key: variantKey }),
    });
    if (res.status === 401) {
      location.assign(root.dataset.loginUrl);
      return;
    }
    await loadCart();
  }

  voucherForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await applyVoucher(voucherInput?.value || "");
    } catch {
      if (voucherMsg) {
        voucherMsg.hidden = false;
        voucherMsg.textContent = "Không áp dụng được mã. Vui lòng thử lại.";
      }
    }
  });

  openBtn.addEventListener("click", openDrawer);
  closeBtn?.addEventListener("click", closeDrawer);
  backdrop?.addEventListener("click", closeDrawer);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeDrawer();
  });
  window.addEventListener("sobie:open-cart", openDrawer);
  if (!isCustomer) updateGuestBadge();

  window.addEventListener("pageshow", async (event) => {
    if (!event.persisted) return;
    if (!isCustomer) {
      updateGuestBadge();
      return;
    }
    try {
      const response = await fetch(root.dataset.cartUrl, { credentials: "same-origin" });
      if (!response.ok) return;
      const data = await response.json();
      if (typeof data.cart_count === "number") setBadge(data.cart_count);
    } catch {
      /* keep previous count */
    }
  });
})();
