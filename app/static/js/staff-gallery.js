document.getElementById("gallery-rows")?.addEventListener("click", (event) => {
  const button = event.target.closest("[data-remove-gallery]");
  if (button) button.closest(".actions").remove();
});
