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

  function setBadge(count) {
    if (!badge) return;
    const n = Number(count) || 0;
    badge.textContent = String(n);
    badge.hidden = n <= 0;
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
      const res = await fetch(root.dataset.wishlistUrl, { credentials: "same-origin" });
      if (res.status === 401) {
        location.assign(root.dataset.loginUrl);
        return;
      }
      if (!res.ok) throw new Error("wishlist");
      const data = await res.json();
      setBadge(data.wishlist_count || 0);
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
        unlike(item.product_id)
      );
      list.appendChild(row);
    }
    body.replaceChildren(list);
  }

  async function unlike(productId) {
    const res = await fetch(root.dataset.wishlistBase + "/" + encodeURIComponent(productId), {
      method: "DELETE",
      credentials: "same-origin",
    });
    if (res.status === 401) {
      location.assign(root.dataset.loginUrl);
      return;
    }
    const data = await res.json().catch(() => ({}));
    if (typeof data.wishlist_count === "number") setBadge(data.wishlist_count);
    document
      .querySelectorAll('[data-wishlist-toggle][data-product-id="' + productId + '"]')
      .forEach((btn) => {
        btn.setAttribute("aria-pressed", "false");
        btn.classList.remove("is-on");
      });
    await loadWishlist();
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
    setCount: setBadge,
    reload: loadWishlist,
  };

  if (isCustomer) {
    fetch(root.dataset.wishlistUrl, { credentials: "same-origin" })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data && typeof data.wishlist_count === "number") setBadge(data.wishlist_count);
      })
      .catch(() => {});
  }

  document.addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-wishlist-toggle]");
    if (!btn) return;
    e.preventDefault();
    if (!isCustomer) {
      location.assign(root.dataset.loginUrl);
      return;
    }
    const productId = btn.getAttribute("data-product-id");
    if (!productId) return;
    const liked = btn.getAttribute("aria-pressed") === "true";
    btn.disabled = true;
    try {
      const res = await fetch(root.dataset.wishlistBase + "/" + encodeURIComponent(productId), {
        method: liked ? "DELETE" : "PUT",
        credentials: "same-origin",
      });
      if (res.status === 401) {
        location.assign(root.dataset.loginUrl);
        return;
      }
      if (!res.ok) throw new Error("wish");
      const data = await res.json();
      btn.setAttribute("aria-pressed", String(!!data.liked));
      btn.classList.toggle("is-on", !!data.liked);
      if (typeof data.wishlist_count === "number") setBadge(data.wishlist_count);
    } catch {
      /* keep previous state */
    } finally {
      btn.disabled = false;
    }
  });
})();
