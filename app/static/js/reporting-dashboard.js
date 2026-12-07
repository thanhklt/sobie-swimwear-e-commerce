(() => {
  let pendingReportHash = "";

  function getDashboardElements() {
    const navigation = document.getElementById("dashboard-nav");
    const panels = document.querySelector(".panels");
    const summary = document.querySelector(".metrics");
    const heading = document.querySelector(".overview-header h1");
    const periodFilter = document.getElementById("period-filter");
    if (!navigation || !panels || !summary || !heading || !periodFilter) {
      return null;
    }
    return {
      navigation,
      links: [...navigation.querySelectorAll("a")],
      panels,
      summary,
      heading,
      periodFilter,
      periodCaption: document.querySelector(".period-caption"),
      form: periodFilter.querySelector("form"),
      periodLinks: periodFilter.querySelectorAll("a"),
    };
  }

  function showCurrentReport() {
    const els = getDashboardElements();
    if (!els) return;

    const overview = els.links[0];
    const activeLink = els.links.find(link => link.hash === window.location.hash) ?? overview;
    const isOverview = activeLink === overview;
    const activeHash = isOverview ? "" : activeLink.hash;
    const isStockReport = activeHash === "#ton-kho";

    for (const link of els.links) {
      if (link === activeLink) {
        link.setAttribute("aria-current", "location");
      } else {
        link.removeAttribute("aria-current");
      }
    }
    els.summary.hidden = !isOverview;
    els.periodFilter.hidden = isStockReport;
    if (els.periodCaption) els.periodCaption.hidden = isStockReport;
    els.panels.classList.toggle("single-report", !isOverview);
    els.panels.classList.toggle("report-overview", isOverview);
    for (const panel of els.panels.children) {
      panel.hidden = !isOverview && panel.id !== activeHash.slice(1);
    }
    els.heading.textContent = isOverview ? "Tổng quan bán hàng" : "Báo cáo bán hàng";

    const navigationBounds = els.navigation.getBoundingClientRect();
    const linkBounds = activeLink.getBoundingClientRect();
    const offsetLeft = Math.floor(Math.min(0, linkBounds.left - navigationBounds.left));
    const offsetRight = Math.ceil(Math.max(0, linkBounds.right - navigationBounds.right));
    els.navigation.scrollLeft += offsetLeft + offsetRight;

    const action = new URL(els.form.action);
    action.hash = activeHash;
    els.form.action = action.href;
    for (const link of els.periodLinks) {
      link.hash = activeHash;
    }
  }

  function initReportingFragment(root) {
    if (!root || !root.querySelectorAll) return;

    const form = root.matches?.("#period-filter form")
      ? root
      : root.querySelector("#period-filter form");
    if (form && !form.dataset.bound && form.dataset.reportDate) {
      form.dataset.bound = "1";
      const reportDate = form.dataset.reportDate;
      const displayedDate = reportDate.split("-").reverse().join("/");
      form.addEventListener("formdata", ({formData}) => {
        if (formData.get("from_date") === displayedDate && formData.get("to_date") === displayedDate) {
          formData.delete("from_date");
          formData.delete("to_date");
          formData.set("report_date", reportDate);
        }
      });
    }

    for (const image of root.querySelectorAll(".product-thumbnail img")) {
      if (image.dataset.bound) continue;
      image.dataset.bound = "1";
      image.addEventListener("error", () => { image.hidden = true; });
      if (image.complete && image.naturalWidth === 0) image.hidden = true;
    }

    for (const field of root.querySelectorAll(".date-control")) {
      if (field.dataset.bound) continue;
      field.dataset.bound = "1";
      const input = field.querySelector("input[name]");
      const picker = field.querySelector(".date-picker");
      const trigger = field.querySelector(".date-picker-trigger");
      if (!picker || !picker.showPicker) continue;

      trigger.hidden = false;
      trigger.addEventListener("click", () => {
        const value = input.value.trim();
        const parts = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(value);
        picker.value = parts ? `${parts[3]}-${parts[2].padStart(2, "0")}-${parts[1].padStart(2, "0")}` : value;
        picker.showPicker();
      });
      picker.addEventListener("change", () => {
        input.value = picker.value.split("-").reverse().join("/");
      });
    }

    showCurrentReport();
  }

  document.addEventListener("click", event => {
    const skip = event.target.closest(".skip-link");
    if (skip) {
      event.preventDefault();
      document.getElementById("main-content")?.focus();
      return;
    }

    const link = event.target.closest("a[data-report-link]");
    if (!link || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) {
      return;
    }
    const els = getDashboardElements();
    if (!els) return;

    event.preventDefault();
    if (window.location.hash !== link.hash) {
      history.pushState(null, "", link.hash);
    }
    showCurrentReport();
    if (els.panels.contains(link)) {
      els.navigation.querySelector('[aria-current="location"]')?.focus({preventScroll: true});
    }
    window.scrollTo(0, 0);
  });

  document.addEventListener("htmx:beforeRequest", event => {
    const source = event.detail?.elt;
    if (source && source.closest("#period-filter")) {
      pendingReportHash = window.location.hash;
    }
  });

  document.addEventListener("htmx:beforeSwap", event => {
    const { xhr, target } = event.detail;
    if (xhr.status === 400 && (target?.id === "dashboard-errors" || target?.id === "statistics-errors")) {
      event.detail.shouldSwap = true;
      event.detail.isError = false;
      if (target.id === "dashboard-errors") {
        for (const id of ["from-date", "to-date"]) {
          const input = document.getElementById(id);
          if (input) {
            input.setAttribute("aria-invalid", "true");
            input.setAttribute("aria-describedby", "dashboard-errors");
          }
        }
      }
    }
  });

  document.addEventListener("htmx:afterSettle", () => {
    if (pendingReportHash && document.getElementById("dashboard-results")) {
      if (window.location.hash !== pendingReportHash) {
        history.replaceState(null, "", window.location.pathname + window.location.search + pendingReportHash);
      }
      pendingReportHash = "";
      showCurrentReport();
    }
  });

  document.addEventListener("htmx:load", event => {
    initReportingFragment(event.detail.elt);
  });

  window.addEventListener("hashchange", showCurrentReport);
  initReportingFragment(document);
})();
