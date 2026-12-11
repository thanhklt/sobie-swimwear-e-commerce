"use strict";

(() => {
  const header = document.getElementById("portal-header");
  if (!header) return;

  const search = header.querySelector(".portal-search");
  const input = search.querySelector('input[type="search"]');
  const user = header.querySelector(".portal-user");
  const summary = user.querySelector("summary");

  search.addEventListener("submit", event => event.preventDefault());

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
