"use strict";

// Giỏ khách vãng lai trong localStorage và số trên biểu tượng giỏ (UC-18 2a).
// Dùng chung cho cart-drawer.js, product-detail.js và quick-add.js.
window.SobieCart = (() => {
  const storageKey = "sobie.guest-cart";

  function readGuestCart() {
    try {
      const cart = JSON.parse(localStorage.getItem(storageKey));
      return (Array.isArray(cart?.items) ? cart.items : []).filter(
        item => typeof item?.variant_key === "string" && Number.isSafeInteger(item.quantity) && item.quantity > 0
      );
    } catch {
      return [];
    }
  }

  function guestQuantity(items, key) {
    return items.find(item => item.variant_key === key)?.quantity ?? 0;
  }

  function totalQuantity(items = readGuestCart()) {
    return items.reduce((total, item) => total + item.quantity, 0);
  }

  function setCount(count) {
    const badge = document.getElementById("cart-count");
    if (!badge) return;
    badge.value = count || 0;
    badge.hidden = !count;
  }

  // Ghi số lượng mới nếu giỏ local chưa bị tab khác sửa từ lúc gửi request; trả false khi đã bị sửa.
  function storeGuestQuantity(key, quantity, previous) {
    const items = readGuestCart();
    if (guestQuantity(items, key) !== previous) return false;
    const updated = items.filter(item => item.variant_key !== key);
    updated.push({ variant_key: key, quantity });
    localStorage.setItem(storageKey, JSON.stringify({ items: updated }));
    setCount(totalQuantity(updated));
    return true;
  }

  return Object.freeze({ readGuestCart, guestQuantity, totalQuantity, setCount, storeGuestQuantity });
})();
