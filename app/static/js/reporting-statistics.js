(() => {
  function syncStartMonthOptions(monthCountSelect, startMonthSelect) {
    if (!monthCountSelect || !startMonthSelect) return;
    const count = Number.parseInt(monthCountSelect.value, 10) || 3;
    const maxStart = Math.max(1, 13 - count);
    const previous = Number.parseInt(startMonthSelect.value, 10) || 1;
    const nextValue = Math.min(previous, maxStart);

    startMonthSelect.replaceChildren();
    for (let m = 1; m <= maxStart; m += 1) {
      const option = document.createElement("option");
      option.value = String(m);
      option.textContent = `Tháng ${m}`;
      if (m === nextValue) option.selected = true;
      startMonthSelect.appendChild(option);
    }
  }

  function triggerFilterSubmit(form) {
    if (window.htmx) {
      window.htmx.trigger(form, "filter-change");
    } else {
      form.requestSubmit();
    }
  }

  function initStatisticsFilters(root) {
    if (!root) return;
    const form = root.matches?.("#statistics-filter-form")
      ? root
      : root.querySelector?.("#statistics-filter-form");
    if (!form || form.dataset.statsBound === "1") return;
    form.dataset.statsBound = "1";

    const periodSelect = form.querySelector("#report-period-type");
    const yearSelect = form.querySelector("#report-year");
    const limitSelect = form.querySelector("#report-limit");
    const monthCountSelect = form.querySelector("#report-month-count");
    const startMonthSelect = form.querySelector("#report-start-month");
    const monthFields = form.querySelectorAll(".filter-field--month");

    function updateVisibility() {
      const mode = periodSelect?.value || "quarter";
      const isMonth = mode === "month";
      form.classList.toggle("stats-filter-bar--monthly", isMonth);
      for (const field of monthFields) {
        field.hidden = !isMonth;
      }
      if (monthCountSelect) monthCountSelect.disabled = !isMonth;
      if (startMonthSelect) startMonthSelect.disabled = !isMonth;
      if (yearSelect) yearSelect.disabled = mode === "year";
    }

    form.addEventListener("change", event => {
      const target = event.target;
      if (!(target instanceof HTMLSelectElement)) return;
      if (target === periodSelect) {
        updateVisibility();
        if (periodSelect.value === "month") {
          syncStartMonthOptions(monthCountSelect, startMonthSelect);
        }
      } else if (target === monthCountSelect) {
        syncStartMonthOptions(monthCountSelect, startMonthSelect);
      }
      triggerFilterSubmit(form);
    });

    const section = form.closest(".period-section");
    if (section) {
      for (const btn of section.querySelectorAll("[data-set-limit]")) {
        btn.addEventListener("click", () => {
          if (!limitSelect) return;
          limitSelect.value = btn.dataset.setLimit;
          triggerFilterSubmit(form);
        });
      }
    }
  }

  document.addEventListener("htmx:load", event => initStatisticsFilters(event.detail.elt));
  initStatisticsFilters(document);
})();
