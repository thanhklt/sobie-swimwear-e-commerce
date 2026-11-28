(() => {
  const navigation = document.getElementById("dashboard-nav");
  const links = [...navigation.querySelectorAll("a")];
  const overview = links[0];
  const panels = document.querySelector(".panels");
  const summary = document.querySelector(".metrics");
  const heading = document.querySelector(".overview-header h1");
  const overviewTitle = heading.textContent;
  const periodFilter = document.querySelector(".period-filter");
  const periodCaption = document.querySelector(".period-caption");
  const form = periodFilter.querySelector("form");
  const periodLinks = periodFilter.querySelectorAll("a");
  const reportDate = form.dataset.reportDate;

  if (reportDate) {
    const displayedDate = reportDate.split("-").reverse().join("/");
    form.addEventListener("formdata", ({formData}) => {
      if (formData.get("from_date") === displayedDate && formData.get("to_date") === displayedDate) {
        formData.delete("from_date");
        formData.delete("to_date");
        formData.set("report_date", reportDate);
      }
    });
  }

  function showCurrentReport() {
    const activeLink = links.find(link => link.hash === window.location.hash) ?? overview;
    const isOverview = activeLink === overview;
    const activeHash = isOverview ? "" : activeLink.hash;
    const isStockReport = activeHash === "#ton-kho";

    for (const link of links) {
      if (link === activeLink) {
        link.setAttribute("aria-current", "location");
      } else {
        link.removeAttribute("aria-current");
      }
    }
    summary.hidden = !isOverview;
    periodFilter.hidden = isStockReport;
    if (periodCaption) periodCaption.hidden = isStockReport;
    panels.classList.toggle("single-report", !isOverview);
    panels.classList.toggle("report-overview", isOverview);
    for (const panel of panels.children) {
      panel.hidden = !isOverview && panel.id !== activeHash.slice(1);
    }
    heading.textContent = isOverview ? overviewTitle : "Báo cáo bán hàng";

    const navigationBounds = navigation.getBoundingClientRect();
    const linkBounds = activeLink.getBoundingClientRect();
    const offsetLeft = Math.floor(Math.min(0, linkBounds.left - navigationBounds.left));
    const offsetRight = Math.ceil(Math.max(0, linkBounds.right - navigationBounds.right));
    navigation.scrollLeft += offsetLeft + offsetRight;

    const action = new URL(form.action);
    action.hash = activeHash;
    form.action = action.href;
    for (const link of periodLinks) {
      link.hash = activeHash;
    }
  }

  document.addEventListener("click", event => {
    const link = event.target.closest("a[data-report-link]");
    if (!link || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) {
      return;
    }
    event.preventDefault();
    if (window.location.hash !== link.hash) {
      history.pushState(null, "", link.hash);
    }
    showCurrentReport();
    if (panels.contains(link)) {
      navigation.querySelector('[aria-current="location"]').focus({preventScroll: true});
    }
    window.scrollTo(0, 0);
  });

  document.querySelector(".skip-link").addEventListener("click", event => {
    event.preventDefault();
    document.getElementById("main-content").focus();
  });

  for (const image of document.querySelectorAll(".product-thumbnail img")) {
    image.addEventListener("error", () => { image.hidden = true; });
    if (image.complete && image.naturalWidth === 0) image.hidden = true;
  }

  for (const field of document.querySelectorAll(".date-control")) {
    const input = field.querySelector("input[name]");
    const picker = field.querySelector(".date-picker");
    const trigger = field.querySelector(".date-picker-trigger");
    if (!picker.showPicker) continue;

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

  window.addEventListener("hashchange", showCurrentReport);
  showCurrentReport();
})();
