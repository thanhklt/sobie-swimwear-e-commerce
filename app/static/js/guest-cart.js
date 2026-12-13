"use strict";

// Giỏ khách vãng lai trong localStorage và số trên biểu tượng giỏ (UC-18 2a).
// Dùng chung cho cart-drawer.js, product-detail.js và quick-add.js.
window.SobieCart = (() => {
  const storageKey = "sobie.guest-cart";
  const maxLines = 100;
  const maxQuantity = 2147483647;
  const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
  const guestCartFullMessage = "Giỏ hàng chỉ chứa tối đa 100 dòng sản phẩm.";

  function readGuestCart(raw) {
    try {
      const cart = JSON.parse(raw ?? localStorage.getItem(storageKey));
      const quantities = new Map();
      for (const item of Array.isArray(cart?.items) ? cart.items : []) {
        if (typeof item?.variant_key !== "string" || !uuidPattern.test(item.variant_key)
            || !Number.isSafeInteger(item.quantity) || item.quantity <= 0 || item.quantity > maxQuantity) continue;
        const key = item.variant_key.toLowerCase();
        if (quantities.size >= maxLines && !quantities.has(key)) continue;
        quantities.set(key, Math.min((quantities.get(key) ?? 0) + item.quantity, maxQuantity));
      }
      return Array.from(quantities, ([variant_key, quantity]) => ({ variant_key, quantity }));
    } catch {
      return [];
    }
  }

  function guestQuantity(items, key) {
    return items.find(item => item.variant_key === key)?.quantity ?? 0;
  }

  function canAddGuestLine(items, key) {
    return items.length < maxLines || items.some(item => item.variant_key === key);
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

  function loginUrl(path) {
    const url = new URL(path, location.origin);
    url.searchParams.set("return_url", location.pathname + location.search);
    return url.pathname + url.search;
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
    const items = readGuestCart();
    if (!canAddGuestLine(items, key) || guestQuantity(items, key) !== previous) return false;
    setGuestQuantity(key, quantity);
    return true;
  }

  return Object.freeze({
    readGuestCart, guestQuantity, totalQuantity, setCount, storeGuestQuantity,
    setGuestQuantity, removeGuestItems, canAddGuestLine, guestCartFullMessage, loginUrl,
  });
})();

(() => {
  const root = document.querySelector(".cart-drawer-root");
  const status = document.getElementById("cart-merge-status");
  if (root?.dataset.isCustomer !== "1" || !status) return;

  const key = "sobie.guest-cart";
  const noticeKey = "sobie.cart-merge-adjusted";
  const adjustedMessage = "Một số sản phẩm đã được điều chỉnh theo tồn kho.";
  let reloading = false;

  function showStatus(message) {
    status.textContent = message;
    status.hidden = !message;
  }

  async function merge() {
    const raw = localStorage.getItem(key);
    if (!raw) return;
    const items = window.SobieCart.readGuestCart(raw);
    if (!items.length) return;

    showStatus("Đang gộp giỏ hàng…");
    const snapshot = JSON.parse(raw);
    let submitted = raw;
    if (!snapshot.merge_key) {
      snapshot.merge_key = crypto.randomUUID();
      submitted = JSON.stringify(snapshot);
      localStorage.setItem(key, submitted);
    }
    const body = new URLSearchParams({merge_key: snapshot.merge_key});
    for (const {variant_key, quantity} of items) {
      body.append("variant_key", variant_key);
      body.append("quantity", quantity);
    }
    const response = await fetch(root.dataset.mergeUrl, {method: "POST", body, credentials: "same-origin"});
    if (!response.ok) throw new Error("merge");
    const result = await response.json();
    const adjusted = result.items.some(item => item.status === "limited" || item.status === "unavailable");
    if (localStorage.getItem(key) === submitted) localStorage.removeItem(key);

    if (location.pathname === root.dataset.checkoutUrl) {
      const url = new URL(location.href);
      if (!url.searchParams.get("voucher") && !url.searchParams.get("voucher_code")) {
        const voucher = sessionStorage.getItem("sobie.voucher");
        if (voucher) url.searchParams.set("voucher", voucher);
      }
      if (adjusted) {
        try {
          sessionStorage.setItem(noticeKey, "1");
        } catch {
          window.alert(adjustedMessage);
        }
      }
      reloading = true;
      location.replace(url);
      return;
    }
    showStatus(adjusted ? adjustedMessage : "");
    window.dispatchEvent(new Event("sobie:cart-merged"));
  }

  async function run() {
    if (reloading) return;
    try {
      if (sessionStorage.getItem(noticeKey)) {
        sessionStorage.removeItem(noticeKey);
        showStatus(adjustedMessage);
      }
    } catch {}
    try {
      if (navigator.locks) await navigator.locks.request(key, merge);
      else await merge();
    } catch {
      showStatus("Chưa thể cập nhật giỏ hàng.");
    }
  }

  document.addEventListener("DOMContentLoaded", run, {once: true});
  window.addEventListener("pageshow", event => {
    if (event.persisted) run();
  });
})();
