const sizePriceOptions = "[data-size-price-options]";

function syncSizePrices(options) {
  for (const row of options.querySelectorAll(".product-size-row")) {
    const checkbox = row.querySelector("[name=size_key]");
    const price = row.querySelector("[data-size-price]");
    if (row.hasAttribute("data-existing")) {
      price.required = row.hasAttribute("data-existing-price");
      continue;
    }
    const selected = !checkbox || (checkbox.checked && !checkbox.disabled);
    price.disabled = !selected;
    price.required = selected;
  }
}

document.addEventListener("change", (event) => {
  if (event.target.matches("[name=size_key]")) {
    const options = event.target.closest(sizePriceOptions);
    if (options) syncSizePrices(options);
  }
});

document.addEventListener("htmx:afterSwap", (event) => {
  if (event.target.matches(sizePriceOptions)) syncSizePrices(event.target);
  for (const options of event.target.querySelectorAll(sizePriceOptions)) syncSizePrices(options);
});

for (const options of document.querySelectorAll(sizePriceOptions)) syncSizePrices(options);
