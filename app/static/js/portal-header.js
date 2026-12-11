"use strict";

(() => {
  const header = document.getElementById("portal-header");
  if (!header) return;

  const search = header.querySelector(".portal-search");
  const input = search.querySelector('input[type="search"]');
  const user = header.querySelector(".portal-user");
  const summary = user.querySelector("summary");

  search.addEventListener("submit", event => event.preventDefault());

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
