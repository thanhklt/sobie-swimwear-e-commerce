(() => {
  function isoToDisplay(iso) {
    if (!iso || !/^\d{4}-\d{2}-\d{2}$/.test(iso)) return "";
    return `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}`;
  }

  function formatVndDigits(digits) {
    if (!digits) return "";
    return String(digits).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  }

  function syncSelected(form) {
    const selected = form.querySelector("[data-selected-input]");
    if (!selected) return;
    const row = document.querySelector(".invoice-row.is-selected");
    if (row && row.dataset.orderCode) {
      selected.value = row.dataset.orderCode;
    }
  }

  function closeAllPopovers(form) {
    form.querySelectorAll("[data-popover]").forEach((panel) => {
      panel.hidden = true;
      panel.classList.remove("is-anchored-end");
      panel.style.maxWidth = "";
    });
    form.dataset.openPopover = "";
  }

  function positionPopover(wrap, panel) {
    panel.classList.remove("is-anchored-end");
    panel.style.maxWidth = "";
    const rect = panel.getBoundingClientRect();
    if (rect.right > window.innerWidth - 8) {
      panel.classList.add("is-anchored-end");
    }
    const after = panel.getBoundingClientRect();
    if (after.left < 8) {
      panel.classList.remove("is-anchored-end");
      panel.style.maxWidth = `${Math.max(240, window.innerWidth - 24)}px`;
    }
  }

  function openPopover(form, kind) {
    closeAllPopovers(form);
    const wrap = form
      .querySelector(`[data-popover-wrap] [data-popover-trigger="${kind}"]`)
      ?.closest("[data-popover-wrap]");
    const panel = form.querySelector(`[data-popover="${kind}"]`);
    if (!panel) return;
    panel.hidden = false;
    form.dataset.openPopover = kind;
    requestAnimationFrame(() => positionPopover(wrap, panel));
  }

  function refreshCustomLabels(form) {
    const preset = form.querySelector('[name="preset"]');
    const amountPreset = form.querySelector('[name="amount_preset"]');
    const dateOpt = preset && preset.querySelector('option[value="custom"]');
    const amountOpt = amountPreset && amountPreset.querySelector('option[value="custom"]');
    const dateFrom = form.querySelector('[name="date_from"]');
    const dateTo = form.querySelector('[name="date_to"]');
    const amountFrom = form.querySelector('[name="amount_from"]');
    const amountTo = form.querySelector('[name="amount_to"]');

    if (dateOpt) {
      const from = dateFrom ? dateFrom.value : "";
      const to = dateTo ? dateTo.value : "";
      if (preset.value === "custom" && from && to) {
        dateOpt.textContent = `${isoToDisplay(from)} – ${isoToDisplay(to)}`;
      } else {
        dateOpt.textContent = dateOpt.dataset.defaultLabel || "Thời gian tùy chỉnh";
      }
    }
    if (amountOpt) {
      const from = amountFrom ? amountFrom.value : "";
      const to = amountTo ? amountTo.value : "";
      if (amountPreset.value === "custom" && from !== "" && to !== "") {
        amountOpt.textContent = `${formatVndDigits(from)} – ${formatVndDigits(to)} đ`;
      } else {
        amountOpt.textContent = amountOpt.dataset.defaultLabel || "Tổng tiền tùy chỉnh";
      }
    }
  }

  function elementUnderPopover(event, openPanel) {
    const prev = openPanel.style.pointerEvents;
    openPanel.style.pointerEvents = "none";
    const under = document.elementFromPoint(event.clientX, event.clientY);
    openPanel.style.pointerEvents = prev;
    return under;
  }

  function initForm(form) {
    if (!form || form.dataset.invoiceFiltersReady === "1") return;
    form.dataset.invoiceFiltersReady = "1";

    if (window.OrderingStaffFilters) {
      window.OrderingStaffFilters.init(form);
    }

    const dateOpt = form.querySelector('[name="preset"] option[value="custom"]');
    const amountOpt = form.querySelector('[name="amount_preset"] option[value="custom"]');
    if (dateOpt && !dateOpt.dataset.defaultLabel) {
      dateOpt.dataset.defaultLabel = dateOpt.textContent.trim() || "Thời gian tùy chỉnh";
    }
    if (amountOpt && !amountOpt.dataset.defaultLabel) {
      amountOpt.dataset.defaultLabel = amountOpt.textContent.trim() || "Tổng tiền tùy chỉnh";
    }

    function submitFilters() {
      if (typeof htmx !== "undefined") htmx.trigger(form, "submit");
      else form.requestSubmit();
    }

    form.addEventListener("change", (event) => {
      const el = event.target;
      if (!el) return;
      if (el.name === "preset") {
        if (el.value === "custom") {
          openPopover(form, "date");
        } else {
          if (form.dataset.openPopover === "date") closeAllPopovers(form);
          submitFilters();
        }
        refreshCustomLabels(form);
      }
      if (el.name === "amount_preset") {
        if (el.value === "custom") {
          openPopover(form, "amount");
        } else {
          if (form.dataset.openPopover === "amount") closeAllPopovers(form);
          submitFilters();
        }
        refreshCustomLabels(form);
      }
    });

    // Đóng popover ngay khi tương tác control khác (tránh popover thời gian che dropdown tổng tiền).
    form.querySelectorAll("[data-popover-trigger]").forEach((select) => {
      select.addEventListener("pointerdown", () => {
        const kind = select.getAttribute("data-popover-trigger");
        if (form.dataset.openPopover && form.dataset.openPopover !== kind) {
          closeAllPopovers(form);
        }
      });
      select.addEventListener("focus", () => {
        const kind = select.getAttribute("data-popover-trigger");
        if (form.dataset.openPopover && form.dataset.openPopover !== kind) {
          closeAllPopovers(form);
        }
      });
    });

    function revertIncompleteOtherCustom(applyingKind) {
      const preset = form.querySelector('[name="preset"]');
      const amountPreset = form.querySelector('[name="amount_preset"]');
      const dateFrom = form.querySelector('[name="date_from"]');
      const dateTo = form.querySelector('[name="date_to"]');
      const amountFrom = form.querySelector('[name="amount_from"]');
      const amountTo = form.querySelector('[name="amount_to"]');
      if (applyingKind === "amount" && preset && preset.value === "custom") {
        if (!(dateFrom && dateFrom.value && dateTo && dateTo.value)) {
          preset.value = "all";
          if (dateFrom) dateFrom.value = "";
          if (dateTo) dateTo.value = "";
          form.querySelectorAll("[data-date-text]").forEach((el) => {
            el.value = "";
          });
        }
      }
      if (applyingKind === "date" && amountPreset && amountPreset.value === "custom") {
        if (!(amountFrom && amountFrom.value !== "" && amountTo && amountTo.value !== "")) {
          amountPreset.value = "all";
          if (amountFrom) amountFrom.value = "";
          if (amountTo) amountTo.value = "";
          const fromText = form.querySelector("[data-amount-from-text]");
          const toText = form.querySelector("[data-amount-to-text]");
          if (fromText) fromText.value = "";
          if (toText) toText.value = "";
        }
      }
    }

    form.querySelectorAll("[data-apply-custom]").forEach((button) => {
      button.addEventListener("click", () => {
        const kind = button.getAttribute("data-apply-custom");
        form.dataset.openPopover = kind || "";
        revertIncompleteOtherCustom(kind);
        if (typeof htmx !== "undefined") htmx.trigger(form, "submit");
        else form.requestSubmit();
        form.addEventListener(
          "htmx:afterRequest",
          () => {
            if (form.dataset.openPopover === kind) closeAllPopovers(form);
            refreshCustomLabels(form);
          },
          { once: true },
        );
        setTimeout(() => {
          const dateError = form.querySelector("[data-date-error]");
          const amountError = form.querySelector("[data-amount-error]");
          const blocked =
            (kind === "date" && dateError && !dateError.hidden && dateError.textContent) ||
            (kind === "amount" && amountError && !amountError.hidden && amountError.textContent);
          if (!blocked && form.dataset.openPopover === kind) {
            closeAllPopovers(form);
            refreshCustomLabels(form);
          }
        }, 0);
      });
    });

    form.addEventListener("htmx:configRequest", (event) => {
      syncSelected(form);
      // Cho phép đổi dropdown / mở popover mà không bị chặn bởi custom còn thiếu giá trị.
      const trigger = event.detail && event.detail.elt;
      const sourceEvent = event.detail && event.detail.requestConfig && event.detail.requestConfig.triggeringEvent;
      const fromSelect =
        (sourceEvent && sourceEvent.target && sourceEvent.target.matches && sourceEvent.target.matches("select[data-auto-submit]")) ||
        (trigger && trigger.matches && trigger.matches("select[data-auto-submit]"));
      if (fromSelect) {
        const select = (sourceEvent && sourceEvent.target) || trigger;
        if (select && select.value === "custom") {
          event.preventDefault();
        }
      }
    });

    document.addEventListener(
      "pointerdown",
      (event) => {
        if (!form.dataset.openPopover) return;
        const openKind = form.dataset.openPopover;
        const openPanel = form.querySelector(`[data-popover="${openKind}"]`);
        if (!openPanel || openPanel.hidden) return;

        // Click đúng trong nội dung popover đang mở → giữ.
        if (openPanel.contains(event.target)) {
          // Nếu popover đang đè lên control khác, ưu tiên control bên dưới.
          const under = elementUnderPopover(event, openPanel);
          if (under && form.contains(under) && !openPanel.contains(under)) {
            closeAllPopovers(form);
            const select = under.closest("select");
            if (select) {
              requestAnimationFrame(() => {
                select.focus();
                if (typeof select.showPicker === "function") {
                  try {
                    select.showPicker();
                  } catch (_) {
                    /* ignore */
                  }
                }
              });
            }
          }
          return;
        }

        // Click trigger/select của chính popover đang mở → giữ.
        const ownWrap = openPanel.closest("[data-popover-wrap]");
        if (ownWrap && ownWrap.contains(event.target) && event.target.closest("select")) {
          return;
        }

        // Mọi chỗ khác (kể cả dropdown tổng tiền / sắp xếp / tìm kiếm) → đóng.
        closeAllPopovers(form);
      },
      true,
    );

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && form.dataset.openPopover) {
        closeAllPopovers(form);
      }
    });

    closeAllPopovers(form);
    refreshCustomLabels(form);
  }

  function bindPrint(root) {
    root.querySelectorAll("[data-print-invoice]").forEach((button) => {
      if (button.dataset.printBound === "1" || button.disabled) return;
      button.dataset.printBound = "1";
      button.addEventListener("click", () => {
        window.print();
      });
    });
  }

  // Chỉ chỉnh scrollTop của vùng danh sách; scrollIntoView sẽ kéo theo cả trang.
  function revealSelectedRow(previousScrollTop) {
    const wrap = document.querySelector("[data-invoice-list-scroll]");
    if (!wrap) return;
    if (typeof previousScrollTop === "number") wrap.scrollTop = previousScrollTop;
    const row = wrap.querySelector(".invoice-row.is-selected");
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

  function boot(root) {
    const scope = root || document;
    scope.querySelectorAll("form[data-invoice-filters]").forEach(initForm);
    bindPrint(scope);
  }

  // Sự kiện error của <img> không nổi bọt nên phải nghe ở pha capture; ảnh lỗi đổi sang ô placeholder.
  document.addEventListener(
    "error",
    (event) => {
      const img = event.target;
      if (!(img instanceof HTMLImageElement) || !img.hasAttribute("data-invoice-thumb")) return;
      const placeholder = document.createElement("span");
      placeholder.className = "invoice-line-thumb invoice-line-thumb--empty";
      placeholder.setAttribute("aria-hidden", "true");
      img.replaceWith(placeholder);
    },
    true,
  );

  let listScrollBeforeSwap = null;

  document.addEventListener("DOMContentLoaded", () => {
    boot(document);
    revealSelectedRow();
  });
  document.body.addEventListener("htmx:beforeSwap", (event) => {
    const wrap = document.querySelector("[data-invoice-list-scroll]");
    const isRowClick = event.detail && event.detail.requestConfig
      && event.detail.requestConfig.elt && event.detail.requestConfig.elt.classList
      && event.detail.requestConfig.elt.classList.contains("invoice-row");
    listScrollBeforeSwap = wrap && isRowClick ? wrap.scrollTop : null;
  });
  document.body.addEventListener("htmx:afterSwap", (event) => {
    boot(event.target);
    revealSelectedRow(listScrollBeforeSwap);
    listScrollBeforeSwap = null;
    const form = document.querySelector("form[data-invoice-filters]");
    if (form) {
      syncSelected(form);
      refreshCustomLabels(form);
    }
  });
})();
