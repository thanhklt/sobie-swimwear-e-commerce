(() => {
  function initStatusChart(chart) {
    if (!chart || chart.dataset.bound) return;
    chart.dataset.bound = "1";

    const ring = chart.querySelector(".ring");
    const legend = chart.querySelector(".legend");
    const buttons = [...legend.querySelectorAll("button")];
    const connector = chart.querySelector(".status-connector");
    const line = connector.querySelector(".status-connector-line");
    const fullCircle = 2 * Math.PI;
    const counts = buttons.map(button => Number(button.dataset.orderCount));
    const total = counts.reduce((sum, count) => sum + count, 0);
    const midpoints = new Map();
    let offset = 0;
    for (const [index, button] of buttons.entries()) {
      const count = counts[index];
      if (count > 0) midpoints.set(button, (offset + count / 2) * fullCircle / total);
      offset += count;
    }

    let hovered = null;
    let focused = null;
    let pinned = null;

    function drawConnector() {
      const active = hovered ?? focused ?? pinned;
      for (const button of buttons) {
        button.classList.toggle("is-highlighted", button === active);
        button.setAttribute("aria-pressed", String(button === pinned));
      }

      const ringBounds = ring.getBoundingClientRect();
      const hideConnector = !midpoints.has(active) || ringBounds.width === 0;
      connector.toggleAttribute("hidden", hideConnector);
      if (hideConnector) return;

      const bounds = chart.getBoundingClientRect();
      const dot = active.querySelector(".legend-dot").getBoundingClientRect();
      const centerX = ringBounds.left - bounds.left + ringBounds.width / 2;
      const centerY = ringBounds.top - bounds.top + ringBounds.height / 2;
      const radius = ringBounds.width / 2;
      const outerRadius = radius + 6;
      const startX = dot.left - bounds.left - 3;
      const startY = dot.top - bounds.top + dot.height / 2;
      const angle = midpoints.get(active);
      const stacked = legend.getBoundingClientRect().top >= ringBounds.bottom;
      const entryAngle = stacked ? Math.PI : Math.PI / 2;
      const entryX = centerX + Math.sin(entryAngle) * outerRadius;
      const entryY = centerY - Math.cos(entryAngle) * outerRadius;

      // Đi vòng ngoài để đường nối không cắt qua tổng số đơn nằm giữa biểu đồ.
      const curveX = (startX + entryX) / 2;
      const entry = stacked
        ? `M ${startX} ${startY} H -5 V ${entryY} H ${entryX}`
        : `M ${startX} ${startY} C ${curveX} ${startY}, ${curveX} ${entryY}, ${entryX} ${entryY}`;
      const turn = (angle - entryAngle + 3 * Math.PI) % fullCircle - Math.PI;
      const sweep = turn > 0 ? 1 : 0;
      const outerX = centerX + Math.sin(angle) * outerRadius;
      const outerY = centerY - Math.cos(angle) * outerRadius;
      const tipX = centerX + Math.sin(angle) * radius * 0.84;
      const tipY = centerY - Math.cos(angle) * radius * 0.84;
      line.setAttribute("d", `${entry} A ${outerRadius} ${outerRadius} 0 0 ${sweep} ${outerX} ${outerY} L ${tipX} ${tipY}`);
      connector.style.setProperty("--connector-color", active.style.getPropertyValue("--status-color"));
    }

    for (const button of buttons) {
      button.addEventListener("pointerenter", event => {
        if (event.pointerType !== "touch") {
          hovered = button;
          drawConnector();
        }
      });
      button.addEventListener("pointerleave", event => {
        if (event.pointerType !== "touch") {
          hovered = null;
          drawConnector();
        }
      });
      button.addEventListener("focus", () => {
        focused = button.matches(":focus-visible") ? button : null;
        drawConnector();
      });
      button.addEventListener("blur", () => {
        focused = null;
        drawConnector();
      });
      button.addEventListener("click", () => {
        pinned = pinned === button ? null : button;
        drawConnector();
      });
    }

    chart.addEventListener("keydown", event => {
      if (event.key === "Escape") {
        hovered = focused = pinned = null;
        drawConnector();
      }
    });
    new ResizeObserver(drawConnector).observe(chart);
  }

  function initChartsIn(root) {
    if (!root) return;
    if (root.matches?.(".status-chart")) initStatusChart(root);
    for (const chart of root.querySelectorAll?.(".status-chart") ?? []) {
      initStatusChart(chart);
    }
  }

  document.addEventListener("htmx:load", event => {
    initChartsIn(event.detail.elt);
  });

  initChartsIn(document);
})();
