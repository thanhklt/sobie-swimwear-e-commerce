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
    return Math.min(totalQuantity(items.filter(item => item.variant_key === key)), 2147483647);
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

  function saveGuestCart(items) {
    localStorage.setItem(storageKey, JSON.stringify({ items }));
    setCount(totalQuantity(items));
  }

  function setGuestQuantity(key, quantity) {
    // Giữ vị trí dòng cũ để thứ tự trong ngăn giỏ không đổi khi bấm +/−.
    const current = readGuestCart();
    const index = current.findIndex(item => item.variant_key === key);
    const items = current.filter(item => item.variant_key !== key);
    if (quantity > 0) items.splice(index < 0 ? items.length : index, 0, { variant_key: key, quantity });
    saveGuestCart(items);
  }

  function removeGuestItems(keys) {
    const removed = new Set(keys);
    const items = readGuestCart();
    const remaining = items.filter(item => !removed.has(item.variant_key));
    if (remaining.length !== items.length) saveGuestCart(remaining);
  }

  // Ghi số lượng mới nếu giỏ local chưa bị tab khác sửa từ lúc gửi request; trả false khi đã bị sửa.
  function storeGuestQuantity(key, quantity, previous) {
    if (guestQuantity(readGuestCart(), key) !== previous) return false;
    setGuestQuantity(key, quantity);
    return true;
  }

  return Object.freeze({
    readGuestCart, guestQuantity, totalQuantity, setCount, storeGuestQuantity,
    setGuestQuantity, removeGuestItems,
  });
})();
