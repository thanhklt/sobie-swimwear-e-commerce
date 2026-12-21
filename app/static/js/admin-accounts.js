"use strict";

(() => {
  const page = document.querySelector(".admin-accounts");
  if (!page) return;
  const filters = page.querySelector(".accounts-filters");
  filters.querySelectorAll("select").forEach(select => {
    select.addEventListener("change", () => filters.requestSubmit());
  });
  const scroll = page.querySelector(".account-list-scroll");
  const selected = scroll?.querySelector(".is-selected");
  if (selected) {
    const row = selected.getBoundingClientRect();
    const frame = scroll.getBoundingClientRect();
    const header = scroll.querySelector("thead").getBoundingClientRect().height;
    if (row.bottom > frame.bottom) scroll.scrollTop += row.bottom - frame.bottom;
    else if (row.top < frame.top + header) scroll.scrollTop += row.top - frame.top - header;
  }

  let editor;
  let submitting = false;
  let selectionRequest;
  const isDirty = () => editor && Array.from(editor.querySelectorAll("[data-original-value]"))
    .some(field => field.value !== field.dataset.originalValue);

  function bindEditor() {
    editor = page.querySelector("[data-account-editor]");
    submitting = false;
    if (!editor) return;
    const discard = editor.querySelector("[data-discard-edits]");
    const save = editor.querySelector('button[type="submit"]');
    const updateActions = () => {
      const changed = isDirty();
      discard.hidden = !changed;
      save.disabled = !changed;
    };
    editor.addEventListener("input", updateActions);
    editor.addEventListener("change", updateActions);
    updateActions();
    editor.addEventListener("submit", () => { submitting = true; });
    discard.addEventListener("click", () => { submitting = true; });
  }

  async function selectAccount(link) {
    if (submitting) return;
    if (isDirty() && !window.confirm("Bạn có thay đổi chưa lưu. Bỏ thay đổi để chọn tài khoản khác?")) return;
    selectionRequest?.abort();
    const request = new AbortController();
    selectionRequest = request;
    const panel = page.querySelector(".account-detail-panel");
    panel.querySelector("[data-selection-error]")?.remove();
    panel.setAttribute("aria-busy", "true");
    panel.inert = true;
    try {
      const response = await fetch(link.href, { signal: request.signal });
      if (selectionRequest !== request) return;
      if (response.redirected || response.status === 401 || response.status === 403) {
        submitting = true;
        window.location.assign(response.url);
        return;
      }
      if (!response.ok) throw new Error("Account request failed");
      const responseDocument = new DOMParser().parseFromString(await response.text(), "text/html");
      const detail = responseDocument.querySelector(".account-detail-panel");
      if (!detail) throw new Error("Account detail missing");
      if (selectionRequest !== request) return;
      const selectedLink = responseDocument.querySelector(".account-picker a[aria-current='true']");
      const selectedUrl = new URL(selectedLink?.getAttribute("href") || link.href, link.href).href;
      const position = { x: window.scrollX, y: window.scrollY };
      panel.replaceChildren(...detail.childNodes);
      page.querySelectorAll("[data-account-row]").forEach(row => {
        const anchor = row.querySelector("a");
        const active = anchor.href === selectedUrl;
        row.classList.toggle("is-selected", active);
        if (active) anchor.setAttribute("aria-current", "true");
        else anchor.removeAttribute("aria-current");
      });
      history.replaceState(null, "", selectedUrl);
      bindEditor();
      window.scrollTo(position.x, position.y);
    } catch (error) {
      if (error.name !== "AbortError" && selectionRequest === request) {
        const notice = window.document.createElement("p");
        notice.className = "notice notice-error";
        notice.setAttribute("role", "alert");
        notice.dataset.selectionError = "";
        notice.textContent = "Không tải được tài khoản. Vui lòng thử lại.";
        panel.prepend(notice);
      }
    } finally {
      if (selectionRequest === request) {
        panel.inert = false;
        panel.removeAttribute("aria-busy");
        selectionRequest = undefined;
      }
    }
  }

  const list = page.querySelector(".account-list-panel");
  list.addEventListener("click", event => {
    const row = event.target.closest("[data-account-row]");
    if (!row || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    selectAccount(row.querySelector("a"));
  });

  // Giữ nguyên form sửa khi popup tạo thành công và còn bản nháp.
  document.addEventListener("htmx:beforeOnLoad", async event => {
    const { target, xhr } = event.detail;
    if (target?.id !== "account-create-content" || !isDirty() || xhr.status !== 200) return;
    const redirect = xhr.getResponseHeader("HX-Redirect");
    if (!redirect || new URL(redirect, location.href).searchParams.get("notice") !== "created") return;
    event.preventDefault();
    const notice = page.querySelector("[data-create-success]");
    notice.hidden = false;
    notice.textContent = "Tạo tài khoản thành công. Các thay đổi trong hồ sơ vẫn chưa được lưu.";
    notice.focus();
    const url = location.href;
    try {
      const response = await fetch(url);
      if (!response.ok || response.redirected) throw new Error();
      const doc = new DOMParser().parseFromString(await response.text(), "text/html");
      const updated = doc.querySelector(".account-list-panel");
      if (!updated) throw new Error();
      if (location.href === url) list.replaceChildren(...updated.childNodes);
    } catch {
      notice.textContent += " Chưa tải lại được danh sách.";
    }
  });
  bindEditor();
  window.addEventListener("beforeunload", event => {
    if (!submitting && isDirty()) {
      event.preventDefault();
      event.returnValue = "";
    }
  });
})();
