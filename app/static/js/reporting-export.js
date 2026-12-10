(() => {
  const xlsxType = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
  const errorMessage = "Không xuất được file Excel. Vui lòng thử lại.";

  document.addEventListener("click", async event => {
    const link = event.target.closest("#statistics-export");
    if (!link || typeof window.showSaveFilePicker !== "function") return;

    event.preventDefault();
    const errorRegion = document.getElementById("statistics-export-error");
    errorRegion.textContent = "";
    let fileHandle;
    let writable;
    try {
      fileHandle = await window.showSaveFilePicker({
        suggestedName: link.dataset.filename,
        types: [{ description: "Sổ làm việc Excel", accept: { [xlsxType]: [".xlsx"] } }],
      });
      const response = await fetch(link.href, { credentials: "same-origin" });
      if (!response.ok || !response.headers.get("Content-Type")?.startsWith(xlsxType)) {
        throw new Error(errorMessage);
      }
      const blob = await response.blob();
      writable = await fileHandle.createWritable();
      await writable.write(blob);
      await writable.close();
    } catch (error) {
      if (!fileHandle && error.name === "AbortError") return;
      if (writable) await writable.abort().catch(() => {});
      errorRegion.textContent = errorMessage;
    }
  });
})();
