"use strict";

(() => {
  const menus = Array.from(document.querySelectorAll(".store-nav__trigger"), trigger => ({
    trigger,
    panel: document.getElementById(trigger.getAttribute("aria-controls")),
    loaded: false,
    loading: null,
  }));
  let activeMenu;
  let closeTimer;
  let navigation;

  function loadNavigation(url) {
    if (!navigation) {
      navigation = fetch(url, { headers: { Accept: "application/json" } })
        .then(response => {
          if (!response.ok) throw new Error("Catalog navigation unavailable");
          return response.json();
        })
        .catch(error => {
          navigation = null;
          throw error;
        });
    }
    return navigation;
  }

  function populate(menu) {
    const { panel } = menu;
    const { menuKind, navigationUrl } = panel.dataset;
    if (!menuKind || menu.loaded) return Promise.resolve();
    if (menu.loading) return menu.loading;

    const status = panel.querySelector("[role='status']");
    const list = panel.querySelector("[data-menu-links]");
    status.textContent = "Đang tải…";
    list.setAttribute("aria-busy", "true");
    menu.loading = loadNavigation(navigationUrl)
      .then(result => {
        const entries = result[menuKind];
        list.replaceChildren(...entries.map(({ name, url }) => {
          const row = document.createElement("li");
          const link = document.createElement("a");
          link.href = url;
          link.textContent = name;
          row.append(link);
          return row;
        }));
        status.textContent = entries.length ? "" : "Hiện chưa có nhóm sản phẩm đang bán.";
        menu.loaded = true;
      })
      .catch(() => { status.textContent = "Chưa tải được các lựa chọn. Vui lòng mở lại menu để thử lại."; })
      .finally(() => {
        menu.loading = null;
        list.removeAttribute("aria-busy");
      });
    return menu.loading;
  }

  function menuLinks(menu) {
    return Array.from(menu.panel.querySelectorAll("a")).filter(link => link.getClientRects().length);
  }

  function closeMenu() {
    clearTimeout(closeTimer);
    if (!activeMenu) return;
    activeMenu.panel.hidden = true;
    activeMenu.trigger.setAttribute("aria-expanded", "false");
    activeMenu = null;
  }

  async function openMenu(menu, focusFirst = false) {
    clearTimeout(closeTimer);
    if (activeMenu !== menu) {
      closeMenu();
      activeMenu = menu;
      menu.panel.hidden = false;
      menu.trigger.setAttribute("aria-expanded", "true");
    }
    await populate(menu);
    if (focusFirst && activeMenu === menu && document.activeElement === menu.trigger) {
      menuLinks(menu)[0]?.focus();
    }
  }

  function scheduleClose(menu, event) {
    if (event.pointerType !== "mouse") return;
    clearTimeout(closeTimer);
    closeTimer = setTimeout(() => {
      if (activeMenu === menu && !menu.panel.contains(document.activeElement)) closeMenu();
    }, 180);
  }

  for (const menu of menus) {
    const { trigger, panel } = menu;
    trigger.addEventListener("pointerenter", event => {
      if (event.pointerType === "mouse") openMenu(menu);
    });
    trigger.addEventListener("pointerleave", event => scheduleClose(menu, event));
    panel.addEventListener("pointerenter", () => clearTimeout(closeTimer));
    panel.addEventListener("pointerleave", event => scheduleClose(menu, event));

    trigger.addEventListener("click", event => {
      if (activeMenu === menu && event.detail !== 0) closeMenu();
      else openMenu(menu, event.detail === 0);
    });
    trigger.addEventListener("keydown", event => {
      const enterOpenMenu = event.key === "Tab" && !event.shiftKey && menuLinks(menu).length;
      if (event.key === "ArrowDown" || enterOpenMenu) {
        event.preventDefault();
        openMenu(menu, true);
      }
    });
    panel.addEventListener("keydown", event => {
      if (event.key !== "Tab") return;
      const links = menuLinks(menu);
      if (event.shiftKey && document.activeElement === links[0]) {
        event.preventDefault();
        trigger.focus();
      } else if (!event.shiftKey && document.activeElement === links.at(-1)) {
        event.preventDefault();
        const next = trigger.nextElementSibling;
        closeMenu();
        next?.focus();
      }
    });
  }

  function closeFromOutside(event) {
    if (activeMenu && !activeMenu.trigger.contains(event.target) && !activeMenu.panel.contains(event.target)) {
      closeMenu();
    }
  }

  document.addEventListener("pointerdown", closeFromOutside);
  document.addEventListener("focusin", closeFromOutside);
  document.addEventListener("keydown", event => {
    if (event.key !== "Escape" || !activeMenu) return;
    const { trigger, panel } = activeMenu;
    const focusInMenu = panel.contains(document.activeElement);
    closeMenu();
    if (focusInMenu) trigger.focus();
  });
})();

