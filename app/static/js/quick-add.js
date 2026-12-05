"use strict";

(() => {
  const cartRoot = document.querySelector(".cart-drawer-root");
  if (!cartRoot?.dataset.cartAddUrl) return;

  const isCustomer = cartRoot.dataset.isCustomer === "1";
  const { readGuestCart, guestQuantity, setCount: setCartCount, storeGuestQuantity,
    canAddGuestLine, guestCartFullMessage } = window.SobieCart;

  function setBusy(card, busy) {
    card.setAttribute("aria-busy", String(busy));
    for (const button of card.querySelectorAll("button[data-variant-key]")) {
      if (busy || button.hasAttribute("data-sold-out")) button.setAttribute("aria-disabled", "true");
      else button.removeAttribute("aria-disabled");
    }
  }

  async function addToCart(card, button) {
    const key = button.dataset.variantKey;
    const status = card.querySelector(".quick-add__status");
    const items = isCustomer ? [] : readGuestCart();
    if (!isCustomer && !canAddGuestLine(items, key)) {
      status.textContent = guestCartFullMessage;
      return;
    }
    const previous = guestQuantity(items, key);
    const successMessage = button.dataset.size ? "Đã thêm size " + button.dataset.size : "Đã thêm vào giỏ hàng";
    let message = successMessage;
    let added = false;
    setBusy(card, true);
    status.textContent = "";

    try {
      const response = await fetch(cartRoot.dataset.cartAddUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "same-origin",
        body: JSON.stringify({ variant_key: key, quantity: 1, guest_quantity: previous })
      });
      const result = await response.json();
      if (!response.ok) {
        message = result.message || "Vui lòng thử lại.";
        if (response.status === 409 && result.available === 0) {
          button.dataset.soldOut = "";
          button.tabIndex = -1;
        }
      } else if (result.cart_count !== null) {
        setCartCount(result.cart_count);
        added = true;
      } else if (isCustomer) {
        message = "Phiên đăng nhập đã hết hạn. Vui lòng tải lại trang.";
      } else if (storeGuestQuantity(key, result.quantity, previous)) {
        added = true;
      } else {
        message = "Giỏ hàng vừa thay đổi. Vui lòng thử lại.";
      }
    } catch {
      message = "Không thể cập nhật giỏ hàng. Vui lòng thử lại.";
    } finally {
      setBusy(card, false);
      status.textContent = message;
    }
    if (added) window.dispatchEvent(new Event("sobie:open-cart"));
  }

  function setOpen(card, open) {
    card.toggleAttribute("data-open", open);
    card.querySelector("[data-quick-add-toggle]").setAttribute("aria-expanded", String(open));
  }

  document.addEventListener("click", event => {
    const card = event.target.closest("[data-quick-add]");
    for (const openCard of document.querySelectorAll("[data-quick-add][data-open]")) {
      if (openCard !== card) setOpen(openCard, false);
    }
    if (!card) return;
    if (event.target.closest("[data-quick-add-toggle]")) {
      setOpen(card, !card.hasAttribute("data-open"));
      return;
    }
    const button = event.target.closest("button[data-variant-key]");
    if (button && !button.disabled && button.getAttribute("aria-disabled") !== "true") {
      addToCart(card, button);
    }
  });
})();
