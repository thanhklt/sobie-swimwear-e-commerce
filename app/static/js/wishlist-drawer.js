"use strict";

(() => {
  const root = document.querySelector(".wishlist-drawer-root");
  const drawer = document.getElementById("wishlist-drawer");
  const backdrop = document.getElementById("wishlist-drawer-backdrop");
  const openBtn = document.getElementById("wishlist-drawer-open");
  const closeBtn = document.getElementById("wishlist-drawer-close");
  const body = document.getElementById("wishlist-drawer-body");
  const badge = document.getElementById("wishlist-count");
  if (!root || !drawer || !openBtn || !body) return;

  const isCustomer = root.dataset.isCustomer === "1";
  const cardSelector = "[data-wishlist-toggle][data-product-id]";
  const pendingProducts = new Set();
  let likedProductIds = null;
  let wishlistRequest = null;
  let wishlistRevision = 0;

  function setBadge(count) {
    if (!badge) return;
    const n = Number(count) || 0;
    badge.textContent = String(n);
    badge.hidden = n <= 0;
  }

  function syncCardHearts() {
    if (!likedProductIds) return;
    for (const button of document.querySelectorAll(cardSelector)) {
      const liked = likedProductIds.has(button.dataset.productId);
      button.setAttribute("aria-pressed", String(liked));
      button.setAttribute("aria-label", liked ? "Bỏ khỏi yêu thích" : "Thêm vào yêu thích");
      button.classList.toggle("is-on", liked);
    }
  }

  async function readWishlist() {
    while (true) {
      const revision = wishlistRevision;
      const res = await fetch(root.dataset.wishlistUrl, { credentials: "same-origin" });
      if (res.status === 401) return null;
      if (!res.ok) throw new Error("wishlist");
      const data = await res.json();
      // A write completed while this snapshot was being read. Fetch the current list.
      if (revision !== wishlistRevision) continue;
      likedProductIds = new Set(data.items.map((item) => item.product_id));
      syncCardHearts();
      setBadge(data.wishlist_count);
      return data;
    }
  }

  function getWishlist() {
    wishlistRequest ??= readWishlist().finally(() => { wishlistRequest = null; });
    return wishlistRequest;
  }

  function openDrawer() {
    const cart = document.getElementById("cart-drawer");
    if (cart?.classList.contains("is-open")) {
      cart.classList.remove("is-open");
      cart.setAttribute("aria-hidden", "true");
      document.getElementById("cart-drawer-open")?.setAttribute("aria-expanded", "false");
      document.getElementById("cart-drawer-backdrop")?.setAttribute("hidden", "");
      document.body.classList.remove("cart-drawer-open");
    }
    drawer.classList.add("is-open");
    drawer.setAttribute("aria-hidden", "false");
    openBtn.setAttribute("aria-expanded", "true");
    if (backdrop) backdrop.hidden = false;
    document.body.classList.add("wishlist-drawer-open");
    loadWishlist();
  }

  function closeDrawer() {
    drawer.classList.remove("is-open");
    drawer.setAttribute("aria-hidden", "true");
    openBtn.setAttribute("aria-expanded", "false");
    if (backdrop) backdrop.hidden = true;
    document.body.classList.remove("wishlist-drawer-open");
  }

  async function loadWishlist() {
    body.innerHTML = "<p class='cart-drawer__empty'>Đang tải…</p>";
    if (!isCustomer) {
      body.innerHTML =
        "<p class='cart-drawer__empty'><a href='" +
        root.dataset.loginUrl +
        "'>Đăng nhập</a> để xem danh sách yêu thích.</p>";
      setBadge(0);
      return;
    }
    try {
      const data = await getWishlist();
      if (!data) {
        location.assign(root.dataset.loginUrl);
        return;
      }
      render(data);
    } catch {
      body.innerHTML = "<p class='cart-drawer__empty'>Không tải được danh sách yêu thích.</p>";
    }
  }

  function render(data) {
    if (!data.items?.length) {
      body.innerHTML = "<p class='cart-drawer__empty'>Chưa có sản phẩm yêu thích.</p>";
      return;
    }
    const list = document.createElement("div");
    list.className = "wish-drawer__list";
    for (const item of data.items) {
      const row = document.createElement("article");
      row.className = "wish-drawer__line";
      const img = item.image_url
        ? "<img src='" + item.image_url + "' alt='' loading='lazy'>"
        : "<div class='wish-drawer__ph' aria-hidden='true'></div>";
      row.innerHTML =
        "<a class='wish-drawer__img' href='" +
        item.detail_url +
        "'>" +
        img +
        "</a>" +
        "<div class='wish-drawer__body'>" +
        "<a class='wish-drawer__name' href='" +
        item.detail_url +
        "'></a>" +
        "<button type='button' class='wish-drawer__unlike' data-id='" +
        item.product_id +
        "'>Bỏ thích</button>" +
        "</div>";
      row.querySelector(".wish-drawer__name").textContent = item.name;
      row.querySelector(".wish-drawer__unlike").addEventListener("click", () =>
        changeProduct(item.product_id, "DELETE")
      );
      list.appendChild(row);
    }
    body.replaceChildren(list);
  }

  async function changeProduct(productId, method) {
    if (pendingProducts.has(productId)) return;
    pendingProducts.add(productId);
    try {
      if (!likedProductIds && !(await getWishlist())) {
        location.assign(root.dataset.loginUrl);
        return;
      }
      const res = await fetch(root.dataset.wishlistBase + "/" + encodeURIComponent(productId), {
        method: method ?? (likedProductIds.has(productId) ? "DELETE" : "PUT"),
        credentials: "same-origin",
      });
      if (res.status === 401) {
        location.assign(root.dataset.loginUrl);
        return;
      }
      if (!res.ok) return;
      const data = await res.json();
      wishlistRevision += 1;
      if (data.liked) likedProductIds.add(productId);
      else likedProductIds.delete(productId);
      syncCardHearts();
      if (typeof data.wishlist_count === "number") setBadge(data.wishlist_count);
      if (drawer.classList.contains("is-open")) loadWishlist();
    } catch {
      /* keep previous state */
    } finally {
      pendingProducts.delete(productId);
    }
  }

  openBtn.addEventListener("click", openDrawer);
  closeBtn?.addEventListener("click", closeDrawer);
  backdrop?.addEventListener("click", closeDrawer);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeDrawer();
  });
  window.addEventListener("sobie:open-wishlist", openDrawer);
  window.SobieWishlist = {
    open: openDrawer,
    close: closeDrawer,
    setCount(count) {
      wishlistRevision += 1;
      setBadge(count);
    },
    reload: loadWishlist,
  };

  if (isCustomer) {
    getWishlist().catch(() => {});
  }

  document.addEventListener("click", async (e) => {
    const btn = e.target.closest(cardSelector);
    if (!btn) return;
    e.preventDefault();
    if (!isCustomer) {
      location.assign(root.dataset.loginUrl);
      return;
    }
    const productId = btn.dataset.productId;
    if (!productId) return;
    btn.disabled = true;
    try {
      await changeProduct(productId);
    } finally {
      btn.disabled = false;
    }
  });
})();
