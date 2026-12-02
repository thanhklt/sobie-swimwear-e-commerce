document.addEventListener("htmx:beforeSwap", (event) => {
  const { xhr, target } = event.detail;
  if (xhr.status === 404 && target?.id === "main-content") {
    event.detail.shouldSwap = true;
    event.detail.isError = false;
  }
});
