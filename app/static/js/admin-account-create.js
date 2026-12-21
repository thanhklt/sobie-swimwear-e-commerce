"use strict";

(() => {
  const dialog = document.querySelector(".account-create-dialog");
  if (!dialog || !window.htmx) return;
  const content = dialog.querySelector("[data-account-create-content]");
  const notice = dialog.querySelector("[data-account-create-error]");
  const close = dialog.querySelector("[data-account-create-close]");
  const retry = dialog.querySelector("[data-account-create-retry]");
  let pending;

  document.addEventListener("htmx:beforeRequest", event => {
    if (event.detail.target !== content) return;
    pending = { xhr: event.detail.xhr, source: event.detail.elt, posting: event.detail.requestConfig.verb === "post" };
    if (!dialog.open) dialog.showModal();
    if (!pending.posting) content.textContent = "Đang tải biểu mẫu...";
    content.setAttribute("aria-busy", "true");
    close.disabled = pending.posting;
    notice.hidden = true;
    retry.hidden = true;
  });
  document.addEventListener("htmx:beforeOnLoad", event => {
    if (event.detail.target === content && event.detail.xhr.getResponseHeader("HX-Redirect")) dialog.close();
  });
  document.addEventListener("htmx:beforeSwap", event => {
    if (event.detail.target !== content) return;
    if (!dialog.open) { event.preventDefault(); return; }
    if (event.detail.xhr.status === 400) {
      event.detail.shouldSwap = true;
      event.detail.isError = false;
    }
  });
  document.addEventListener("htmx:afterSwap", event => {
    if (event.detail.target !== content) return;
    const form = content.querySelector("form");
    const field = form?.querySelector('[role="alert"]')?.previousElementSibling || form?.querySelector("input");
    field?.focus();
  });
  document.addEventListener("htmx:afterRequest", event => {
    if (event.detail.target !== content || pending?.xhr !== event.detail.xhr) return;
    const posting = pending.posting;
    pending = undefined;
    close.disabled = false;
    content.removeAttribute("aria-busy");
    // Lỗi mạng có thể không có cờ failed trong sự kiện HTMX.
    if (!dialog.open || (!event.detail.failed && event.detail.xhr.status !== 0)) return;
    if (!posting) content.replaceChildren();
    notice.textContent = posting
      ? "Chưa xác nhận được kết quả tạo tài khoản. Vui lòng kiểm tra danh sách trước khi thử lại."
      : "Không tải được biểu mẫu. Vui lòng thử lại.";
    notice.hidden = false;
    retry.hidden = posting;
  });
  close.addEventListener("click", () => dialog.close());
  dialog.addEventListener("cancel", event => { if (pending?.posting) event.preventDefault(); });
  dialog.addEventListener("close", () => {
    if (pending && !pending.posting) htmx.trigger(pending.source, "htmx:abort");
    content.replaceChildren();
    notice.hidden = true;
    retry.hidden = true;
  });
})();
