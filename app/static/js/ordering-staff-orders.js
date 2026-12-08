(() => {
  // Chỉ chỉnh scrollTop của vùng danh sách; scrollIntoView sẽ kéo theo cả trang.
  function revealSelectedRow(previousScrollTop) {
    const wrap = document.querySelector("[data-order-list-scroll]");
    if (!wrap) return;
    if (typeof previousScrollTop === "number") wrap.scrollTop = previousScrollTop;
    const row = wrap.querySelector(".order-row.is-selected");
    if (!row) return;
    const head = wrap.querySelector("thead");
    const headHeight = head ? head.getBoundingClientRect().height : 0;
    const wrapRect = wrap.getBoundingClientRect();
    const rowRect = row.getBoundingClientRect();
    const visibleTop = wrapRect.top + headHeight;
    if (rowRect.top < visibleTop) {
      wrap.scrollTop -= visibleTop - rowRect.top;
    } else if (rowRect.bottom > wrapRect.bottom) {
      wrap.scrollTop += rowRect.bottom - wrapRect.bottom;
    }
  }

  function selectedCode() {
    const detail = document.querySelector("[data-order-detail-scroll]");
    return detail ? detail.dataset.selectedOrder || "" : "";
  }

  function resetDetailScroll() {
    const detail = document.querySelector("[data-order-detail-scroll]");
    if (detail) detail.scrollTop = 0;
    if (!detail) return;
    // Khi hai khung xếp dọc (màn hẹp), đưa đầu khung chi tiết vào tầm nhìn nếu nó đang nằm trên viewport.
    const rect = detail.getBoundingClientRect();
    if (rect.top < 0) window.scrollBy(0, rect.top - 12);
  }

  // Link mã đơn chỉ để mở tab mới / không có JS; click thường để hàng (hx-get) xử lý.
  document.addEventListener("click", (event) => {
    const link = event.target.closest("[data-order-row-link]");
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.button !== 0) return;
    if (typeof htmx === "undefined") return;
    event.preventDefault();
  });

  let listScrollBeforeSwap = null;
  let codeBeforeSwap = "";

  document.addEventListener("DOMContentLoaded", () => revealSelectedRow());
  document.body.addEventListener("htmx:beforeSwap", (event) => {
    const elt = event.detail && event.detail.requestConfig && event.detail.requestConfig.elt;
    const isRowClick = !!(elt && elt.classList && elt.classList.contains("order-row"));
    const wrap = document.querySelector("[data-order-list-scroll]");
    listScrollBeforeSwap = wrap && isRowClick ? wrap.scrollTop : null;
    codeBeforeSwap = selectedCode();
  });
  document.body.addEventListener("htmx:afterSwap", (event) => {
    if (!event.target || event.target.id !== "staff-order-results") return;
    revealSelectedRow(listScrollBeforeSwap);
    listScrollBeforeSwap = null;
    if (selectedCode() !== codeBeforeSwap) resetDetailScroll();
  });
})();
