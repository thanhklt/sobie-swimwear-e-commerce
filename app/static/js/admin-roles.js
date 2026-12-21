"use strict";

(() => {
  const page = document.querySelector("[data-role-list]");
  if (!page) return;
  const search = page.querySelector("#role-search");
  const sort = page.querySelector("#role-sort");
  const table = page.querySelector("[data-role-table]");
  const body = table.querySelector("tbody");
  const rows = Array.from(body.querySelectorAll("[data-role-row]"));
  const empty = page.querySelector("[data-role-empty]");

  function update() {
    const query = search.value.trim().toLocaleLowerCase("vi");
    const direction = sort.value === "desc" ? -1 : 1;
    rows.sort((a, b) => direction * a.dataset.roleName.localeCompare(b.dataset.roleName, "vi"));
    let visible = 0;
    rows.forEach(row => {
      row.hidden = ![row.dataset.roleName, row.dataset.roleCode]
        .some(value => value.toLocaleLowerCase("vi").includes(query));
      if (!row.hidden) visible += 1;
      body.append(row);
    });
    table.hidden = visible === 0;
    empty.hidden = visible !== 0;
    empty.textContent = rows.length ? "Không tìm thấy vai trò." : "Chưa có vai trò.";
  }

  search.addEventListener("input", update);
  sort.addEventListener("change", update);
  update();
})();
