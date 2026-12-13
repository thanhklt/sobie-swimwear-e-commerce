function setupGallery(picker) {
  if (typeof DataTransfer === "undefined") return;

  const input = picker.querySelector("[name=gallery_image]");
  const list = picker.querySelector("[data-gallery-list]");
  const template = picker.querySelector("template");
  const count = picker.querySelector("[data-gallery-count]");
  const empty = picker.querySelector("[data-gallery-empty]");
  const uploads = new Map();
  let dragged = null;
  let dropTarget = null;

  function refresh() {
    const files = new DataTransfer();
    const rows = Array.from(list.children);
    rows.forEach((row, index) => {
      const order = row.querySelector("[data-gallery-order]");
      if (order) order.value = String(index + 1);
      row.querySelector("[data-gallery-cover]").hidden = index !== 0;
      row.querySelector("[data-gallery-handle]").draggable = rows.length > 1;
      row.querySelector("[data-gallery-action=up]").disabled = index === 0;
      row.querySelector("[data-gallery-action=down]").disabled = index === rows.length - 1;
      row.querySelector("[data-gallery-action=remove]").disabled = false;
      const upload = uploads.get(row);
      if (upload) files.items.add(upload.file);
    });
    input.files = files.files;
    count.textContent = rows.length + " ảnh";
    empty.hidden = rows.length > 0;
    list.hidden = rows.length === 0;
  }

  function setPreview(row, upload) {
    upload.url = URL.createObjectURL(upload.file);
    row.querySelector("img").src = upload.url;
  }

  function addFiles(files) {
    for (const file of files) {
      const row = template.content.firstElementChild.cloneNode(true);
      const upload = { file };
      setPreview(row, upload);
      row.querySelector("[data-gallery-name]").textContent = file.name;
      row.querySelector("[data-gallery-size]").textContent =
        Math.max(1, Math.ceil(file.size / 1024)).toLocaleString("vi-VN") + " KB";
      uploads.set(row, upload);
      list.append(row);
    }
    refresh();
  }

  input.addEventListener("click", () => { input.value = ""; });
  input.addEventListener("change", () => addFiles(input.files));
  input.addEventListener("cancel", refresh);
  picker.closest("form").addEventListener("submit", refresh);

  list.addEventListener("click", (event) => {
    const button = event.target.closest("[data-gallery-action]");
    if (!button || button.disabled) return;
    const row = button.closest("li");
    const { galleryAction } = button.dataset;
    if (galleryAction === "remove") {
      const next = row.nextElementSibling || row.previousElementSibling;
      const upload = uploads.get(row);
      if (upload) URL.revokeObjectURL(upload.url);
      uploads.delete(row);
      row.remove();
      (next?.querySelector("[data-gallery-action=remove]") || input).focus();
    } else if (galleryAction === "up") {
      row.previousElementSibling.before(row);
    } else {
      row.nextElementSibling.after(row);
    }
    refresh();
    if (galleryAction !== "remove") {
      const opposite = galleryAction === "up" ? "down" : "up";
      (button.disabled ? row.querySelector('[data-gallery-action="' + opposite + '"]') : button).focus();
    }
  });

  function highlight(row) {
    dropTarget?.classList.remove("is-drop-target");
    dropTarget = row;
    dropTarget?.classList.add("is-drop-target");
  }

  list.addEventListener("dragstart", (event) => {
    const handle = event.target.closest("[data-gallery-handle]");
    if (!handle?.draggable) return;
    dragged = handle.closest("li");
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", dragged.textContent.trim());
  });
  list.addEventListener("dragover", (event) => {
    const row = event.target.closest("li");
    if (!dragged || !row || row === dragged) {
      highlight(null);
      return;
    }
    event.preventDefault();
    event.dataTransfer.dropEffect = "move";
    highlight(row);
  });
  list.addEventListener("dragleave", (event) => {
    if (!list.contains(event.relatedTarget)) highlight(null);
  });
  list.addEventListener("drop", (event) => {
    if (!dragged || !dropTarget) return;
    event.preventDefault();
    if (dragged.compareDocumentPosition(dropTarget) & Node.DOCUMENT_POSITION_FOLLOWING) {
      dropTarget.after(dragged);
    } else {
      dropTarget.before(dragged);
    }
    highlight(null);
    refresh();
  });
  list.addEventListener("dragend", () => {
    dragged = null;
    highlight(null);
  });

  const controller = new AbortController();
  function release() {
    for (const upload of uploads.values()) URL.revokeObjectURL(upload.url);
  }
  document.addEventListener("htmx:beforeCleanupElement", event => {
    if (event.detail.elt.contains(picker)) {
      release();
      controller.abort();
    }
  }, {signal: controller.signal});
  window.addEventListener("pagehide", release, {signal: controller.signal});
  window.addEventListener("pageshow", (event) => {
    if (!event.persisted) return;
    for (const [row, upload] of uploads) setPreview(row, upload);
    refresh();
  }, {signal: controller.signal});
  addFiles(input.files);
}

function setupGalleries(root) {
  root.querySelectorAll("[data-gallery-picker]:not([disabled])").forEach(setupGallery);
}

setupGalleries(document);
document.addEventListener("htmx:afterSwap", event => {
  if (event.target.id === "products") setupGalleries(event.target);
});
