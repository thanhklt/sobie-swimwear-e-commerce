(() => {
  let dirty = false;
  const priceSelector = "#product-variants [data-size-price]";

  function formatPrice(input) {
    // Keep invalid server values intact. Never parse user-supplied separators.
    if (/^[0-9]{1,12}$/.test(input.value)) {
      input.dataset.raw = input.value;
      input.value = input.value.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    }
  }

  function initialize() {
    for (const image of document.querySelectorAll(".product-thumb img")) {
      const reveal = () => image.classList.add("loaded");
      if (image.naturalWidth) reveal();
      else image.addEventListener("load", reveal, {once: true});
    }
    dirty = !!document.querySelector("#products[data-invalid]");
    document.querySelectorAll(priceSelector).forEach(formatPrice);
    const selected = document.querySelector(".product-rows [aria-current]");
    if (selected) {
      const list = selected.parentElement;
      list.scrollTop = Math.max(0, selected.offsetTop - list.offsetTop - list.clientHeight / 2);
    }
  }

  document.addEventListener("focusin", ({target}) => {
    if (target.matches(priceSelector) && target.dataset.raw !== undefined) {
      target.value = target.dataset.raw;
      target.select();
      delete target.dataset.raw;
    }
  });
  document.addEventListener("focusout", ({target}) => {
    if (target.matches(priceSelector)) formatPrice(target);
  });
  document.addEventListener("formdata", ({target, formData}) => {
    if (!target.closest("#product-variants")) return;
    for (const input of target.querySelectorAll("[data-size-price]:enabled")) {
      const raw = input.dataset.raw ?? input.value;
      if (input.closest("[data-existing]") && raw === input.dataset.saved) formData.delete(input.name);
      else formData.set(input.name, raw);
    }
  });
  document.addEventListener("input", ({target}) => {
    if (target.closest("#editor form") && target.id !== "show-sizes") dirty = true;
  });
  document.addEventListener("click", ({target}) => {
    if (target.closest("#editor [data-gallery-action]")) dirty = true;
    if (target.closest(".variant-actions a")) dirty = false;
  });
  document.addEventListener("drop", ({target}) => {
    if (target.closest("#editor [data-gallery-list]")) dirty = true;
  });
  document.addEventListener("submit", ({target}) => {
    if (target.closest("#editor")) dirty = false;
  });
  window.addEventListener("beforeunload", event => {
    if (dirty) {
      event.preventDefault();
      event.returnValue = true;
    }
  });
  document.addEventListener("htmx:beforeRequest", event => {
    if (event.detail.target.id === "products" && dirty && !confirm("Bỏ các thay đổi chưa lưu?")) {
      event.preventDefault();
    }
  });
  document.addEventListener("htmx:afterSwap", event => {
    if (event.detail.target.id !== "products") return;
    initialize();
    if (matchMedia("(max-width: 1080px)").matches && location.hash === "#editor") {
      document.querySelector("#editor")?.scrollIntoView();
    }
  });
  document.addEventListener("htmx:responseError", event => {
    if (event.detail.target.id === "products") location.assign(event.detail.xhr.responseURL);
  });
  initialize();
  if (matchMedia("(max-width: 1080px)").matches &&
      (dirty || document.querySelector("#editor .success"))) {
    document.querySelector("#editor")?.scrollIntoView();
  }
})();
