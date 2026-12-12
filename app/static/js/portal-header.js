"use strict";

(() => {
  const header = document.getElementById("portal-header");
  if (!header) return;

  const search = header.querySelector(".portal-search");
  const input = search.querySelector('input[type="search"]');
  const user = header.querySelector(".portal-user");
  const summary = user.querySelector("summary");

  const panel = search.querySelector("#portal-search-panel");
  const status = search.querySelector('[role="status"]');
  let timer;
  let pending;
  let selected = -1;

  function closeSearch() {
    clearTimeout(timer);
    timer = null;
    pending?.abort();
    pending = null;
    selected = -1;
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
    panel.hidden = true;
    panel.replaceChildren();
    status.textContent = "";
  }

  async function suggest(query) {
    const controller = new AbortController();
    pending = controller;
    const url = new URL(search.dataset.suggest, location.origin);
    url.searchParams.set("q", query);
    try {
      const response = await fetch(url, {
        signal: controller.signal, redirect: "error", cache: "no-store",
      });
      if (!response.ok) throw new Error("Search failed");
      const html = await response.text();
      if (controller.signal.aborted || !html.trim()) return;
      panel.innerHTML = html;
      status.textContent = panel.querySelector("[data-summary]")?.dataset.summary || panel.textContent.trim();
    } catch {
      if (controller.signal.aborted) return;
      const message = document.createElement("p");
      message.className = "ps-message";
      message.textContent = "Không tải được gợi ý. Nhấn Enter để xem kết quả.";
      panel.replaceChildren(message);
      status.textContent = panel.textContent;
    }
    panel.hidden = false;
    panel.scrollTop = 0;
    input.setAttribute("aria-expanded", "true");
  }

  function schedule() {
    closeSearch();
    const query = input.value.trim().replace(/\s+/g, " ");
    if (Array.from(query).length >= 2) timer = setTimeout(() => suggest(query), 250);
  }

  input.addEventListener("input", event => {
    if (event.isComposing) closeSearch();
    else schedule();
  });
  input.addEventListener("compositionend", schedule);
  input.addEventListener("focus", schedule);
  input.addEventListener("click", () => {
    if (panel.hidden && !pending) schedule();
  });
  input.addEventListener("keydown", event => {
    if (event.isComposing) return;
    if (event.key === "Escape") {
      event.preventDefault();
      if (panel.hidden && !pending && !timer) input.value = "";
      closeSearch();
      return;
    }
    const options = panel.querySelectorAll('[role="option"]');
    if (!options.length) return;
    if (event.key === "Enter" && selected >= 0) {
      event.preventDefault();
      options[selected].click();
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      options[selected]?.setAttribute("aria-selected", "false");
      const next = event.key === "ArrowDown" ? selected + 1 : selected - 1;
      selected = next < 0 ? options.length - 1 : next % options.length;
      const option = options[selected];
      option.setAttribute("aria-selected", "true");
      input.setAttribute("aria-activedescendant", option.id);
      option.scrollIntoView({ block: "nearest" });
    }
  });
  search.addEventListener("focusout", event => {
    if (!search.contains(event.relatedTarget)) closeSearch();
  });
  document.addEventListener("click", event => {
    if (!search.contains(event.target)) closeSearch();
  });
  window.addEventListener("pagehide", closeSearch);

  // Đồng hồ header: luôn theo Asia/Ho_Chi_Minh, cập nhật đúng mốc mỗi giây.
  const clock = header.querySelector(".portal-header__clock");
  if (clock) {
    const dateText = clock.querySelector("[data-clock-date]");
    const timeText = clock.querySelector("[data-clock-time]");
    const weekdays = { Mon: "Thứ Hai", Tue: "Thứ Ba", Wed: "Thứ Tư", Thu: "Thứ Năm", Fri: "Thứ Sáu", Sat: "Thứ Bảy", Sun: "Chủ Nhật" };
    const format = new Intl.DateTimeFormat("en-GB", {
      timeZone: "Asia/Ho_Chi_Minh", weekday: "short", day: "2-digit", month: "2-digit", year: "numeric",
      hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23",
    });
    const tick = () => {
      const now = Date.now();
      const part = Object.fromEntries(format.formatToParts(now).map(({ type, value }) => [type, value]));
      dateText.textContent = `${weekdays[part.weekday]}, ${part.day}/${part.month}/${part.year}`;
      timeText.textContent = `${part.hour}:${part.minute}:${part.second}`;
      clock.dateTime = `${part.year}-${part.month}-${part.day}T${part.hour}:${part.minute}:${part.second}+07:00`;
      setTimeout(tick, 1000 - (now % 1000));
    };
    tick();
  }

  document.addEventListener("keydown", event => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      user.open = false;
      input.focus();
    }
    if (event.key === "Escape" && user.open) {
      user.open = false;
      summary.focus();
    }
  });

  document.addEventListener("click", event => {
    if (user.open && !user.contains(event.target)) {
      user.open = false;
    }
  });
})();
