function syncSizePrices(options) {
  for (const row of options.querySelectorAll(".product-size-row")) {
    const checkbox = row.querySelector("[name=size_key]");
    const price = row.querySelector("[data-size-price]");
    const selected = !checkbox || checkbox.checked;
    price.disabled = !selected;
    price.required = selected;
  }
}

document.addEventListener("change", (event) => {
  if (event.target.matches("#product-size-options [name=size_key]")) {
    syncSizePrices(event.target.closest("#product-size-options"));
  }
});

document.addEventListener("htmx:afterSwap", (event) => {
  if (event.target.matches("#product-size-options")) syncSizePrices(event.target);
});

const sizeOptions = document.getElementById("product-size-options");
if (sizeOptions) syncSizePrices(sizeOptions);
