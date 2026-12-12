(() => {
  const dismissTooltips = new WeakMap();

  function initBarChart(chart) {
    if (dismissTooltips.has(chart)) return;

    const tooltip = chart.querySelector(".chart-tooltip");
    let hovered = null;
    let focused = null;
    let pinned = null;

    function drawTooltip() {
      const active = hovered ?? focused ?? pinned;
      tooltip.hidden = !active;
      if (!active) return;

      const { tipTitle, tipName, tipValue } = active.dataset;
      tooltip.textContent = [tipTitle, tipName, tipValue].filter(Boolean).join("\n");

      const bounds = chart.getBoundingClientRect();
      const fillEl = active.querySelector(".bar-fill") || active;
      const fill = fillEl.getBoundingClientRect();
      const center = fill.left - bounds.left + fill.width / 2;
      const width = tooltip.offsetWidth;
      const left = Math.max(0, Math.min(center - width / 2, bounds.width - width));
      const arrow = Math.max(8, Math.min(center - left, width - 8));
      const fillTop = fill.top - bounds.top;
      const above = fillTop - tooltip.offsetHeight - 8;

      tooltip.style.left = `${left}px`;
      tooltip.style.top = `${above >= 0 ? above : fillTop + 8}px`;
      tooltip.style.setProperty("--tooltip-arrow-x", `${arrow}px`);
      tooltip.classList.toggle("chart-tooltip--below", above < 0);
    }

    for (const bar of chart.querySelectorAll(".bar-col, .pie-slice")) {
      bar.addEventListener("pointerenter", event => {
        if (event.pointerType === "touch") return;
        hovered = bar;
        drawTooltip();
      });
      bar.addEventListener("pointerleave", event => {
        if (event.pointerType === "touch") return;
        hovered = null;
        drawTooltip();
      });
      bar.addEventListener("focus", () => {
        focused = bar.matches(":focus-visible") ? bar : null;
        drawTooltip();
      });
      bar.addEventListener("blur", () => {
        focused = null;
        drawTooltip();
      });
      bar.addEventListener("click", event => {
        if (event.pointerType === "mouse") return;
        pinned = pinned === bar ? null : bar;
        drawTooltip();
      });
    }

    dismissTooltips.set(chart, () => {
      hovered = focused = pinned = null;
      drawTooltip();
    });
  }

  function initBarTooltips(root) {
    if (!root) return;
    if (root.matches?.(".bar-chart, [data-pie-chart]")) initBarChart(root);
    for (const chart of root.querySelectorAll(".bar-chart, [data-pie-chart]")) initBarChart(chart);
  }

  document.addEventListener("keydown", event => {
    if (event.key !== "Escape") return;
    for (const chart of document.querySelectorAll(".bar-chart, [data-pie-chart]")) {
      dismissTooltips.get(chart)?.();
    }
  });
  document.addEventListener("htmx:load", event => initBarTooltips(event.detail.elt));
  initBarTooltips(document);
})();
