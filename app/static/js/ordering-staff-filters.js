(() => {
  function todayHcm() {
    return new Intl.DateTimeFormat("en-CA", {
      timeZone: "Asia/Ho_Chi_Minh",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).format(new Date());
  }

  function isoToDisplay(iso) {
    if (!iso || !/^\d{4}-\d{2}-\d{2}$/.test(iso)) return "";
    return `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}`;
  }

  function displayToIso(text) {
    const match = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec((text || "").trim());
    if (!match) return null;
    const day = Number(match[1]);
    const month = Number(match[2]);
    const year = Number(match[3]);
    const dt = new Date(Date.UTC(year, month - 1, day));
    if (
      dt.getUTCFullYear() !== year ||
      dt.getUTCMonth() !== month - 1 ||
      dt.getUTCDate() !== day
    ) {
      return null;
    }
    return `${String(year).padStart(4, "0")}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
  }

  function digitsOnly(value) {
    return String(value || "").replace(/[^\d]/g, "");
  }

  function formatVnd(digits) {
    if (!digits) return "";
    return digits.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  }

  function parseAmountInput(raw) {
    const text = String(raw || "").trim();
    if (!text) return { ok: true, value: null, empty: true };
    if (text.includes(",") || text.includes("đ") || text.includes("Đ")) {
      return { ok: false, code: "invalid" };
    }
    if (text.startsWith("-")) return { ok: false, code: "negative" };
    const cleaned = text.replace(/\./g, "");
    if (!/^\d+$/.test(cleaned)) return { ok: false, code: "invalid" };
    return { ok: true, value: Number(cleaned), empty: false };
  }

  function setError(el, message) {
    if (!el) return;
    if (!message) {
      el.textContent = "";
      el.hidden = true;
      return;
    }
    el.textContent = message;
    el.hidden = false;
  }

  function syncDateLimits(fromHidden, toHidden, fromPicker, toPicker) {
    const today = todayHcm();
    const fromVal = fromHidden.value || "";
    const toVal = toHidden.value || "";
    if (fromPicker) {
      fromPicker.max = toVal && toVal < today ? toVal : today;
      fromPicker.min = "";
    }
    if (toPicker) {
      toPicker.max = today;
      toPicker.min = fromVal || "";
    }
  }

  function bindDateField(box, hidden, onChange) {
    const text = box.querySelector("[data-date-text]");
    const picker = box.querySelector("[data-date-picker]");
    const button = box.querySelector("[data-date-button]");
    if (!text || !picker || !hidden) return;

    function applyIso(iso) {
      hidden.value = iso || "";
      text.value = iso ? isoToDisplay(iso) : text.value;
      picker.value = iso || "";
      onChange();
    }

    function commitText() {
      const raw = text.value.trim();
      if (!raw) {
        applyIso("");
        return;
      }
      const iso = displayToIso(raw);
      if (!iso) {
        hidden.value = "";
        picker.value = "";
        onChange();
        return;
      }
      text.value = isoToDisplay(iso);
      applyIso(iso);
    }

    text.addEventListener("change", commitText);
    text.addEventListener("blur", commitText);

    if (button && typeof picker.showPicker === "function") {
      button.hidden = false;
      button.addEventListener("click", () => {
        picker.value = hidden.value || "";
        picker.showPicker();
      });
    }

    picker.addEventListener("change", () => {
      applyIso(picker.value || "");
      text.focus();
    });
  }

  function init(form) {
    if (!form || form.dataset.filtersReady === "1") return;
    form.dataset.filtersReady = "1";

    const customPanel = form.querySelector("[data-filters-custom]");
    const dateGroup = form.querySelector("[data-date-group]");
    const amountGroup = form.querySelector("[data-amount-group]");
    const dateError = form.querySelector("[data-date-error]");
    const amountError = form.querySelector("[data-amount-error]");
    const preset = form.querySelector('[name="preset"]');
    const amountPreset = form.querySelector('[name="amount_preset"]');
    const dateFrom = form.querySelector('[name="date_from"]');
    const dateTo = form.querySelector('[name="date_to"]');
    const amountFrom = form.querySelector('[name="amount_from"]');
    const amountTo = form.querySelector('[name="amount_to"]');
    const amountFromText = form.querySelector("[data-amount-from-text]");
    const amountToText = form.querySelector("[data-amount-to-text]");
    const paymentCombo = form.querySelector("[data-payment-combo]");
    const paymentMethodHidden = form.querySelector("[data-payment-method]");
    const paymentStatusHidden = form.querySelector("[data-payment-status]");
    const paymentMethodSelect = form.querySelector('select[name="payment_method"]');
    const paymentStatusSelect = form.querySelector('select[name="payment_status"]');

    function paymentSelection() {
      // Combo (cũ) hoặc hai select riêng — cùng map ra payment_method / payment_status.
      if (paymentCombo) {
        const option = paymentCombo.options[paymentCombo.selectedIndex];
        return {
          method: option ? (option.getAttribute("data-method") || "") : "",
          status: option ? (option.getAttribute("data-status") || "") : "",
        };
      }
      return {
        method: paymentMethodSelect ? (paymentMethodSelect.value || "") : "",
        status: paymentStatusSelect ? (paymentStatusSelect.value || "") : "",
      };
    }

    function syncPaymentFields(parameters) {
      const { method, status } = paymentSelection();
      if (paymentMethodHidden) paymentMethodHidden.value = method;
      if (paymentStatusHidden) paymentStatusHidden.value = status;
      if (parameters) {
        if (method) parameters.payment_method = method;
        else delete parameters.payment_method;
        // Trang đơn hàng không còn lọc payment_status; luôn bỏ param khỏi request.
        if (paymentStatusSelect && status) parameters.payment_status = status;
        else delete parameters.payment_status;
      }
    }

    function clearDates() {
      if (dateFrom) dateFrom.value = "";
      if (dateTo) dateTo.value = "";
      form.querySelectorAll("[data-date-text]").forEach((el) => { el.value = ""; });
      form.querySelectorAll("[data-date-picker]").forEach((el) => { el.value = ""; });
      setError(dateError, "");
    }

    function clearAmounts() {
      if (amountFrom) amountFrom.value = "";
      if (amountTo) amountTo.value = "";
      if (amountFromText) amountFromText.value = "";
      if (amountToText) amountToText.value = "";
      setError(amountError, "");
    }

    function setGroupEnabled(group, enabled) {
      if (!group) return;
      group.querySelectorAll("input, button").forEach((el) => {
        el.disabled = !enabled;
      });
    }

    function updateVisibility() {
      const showDate = preset && preset.value === "custom";
      const showAmount = amountPreset && amountPreset.value === "custom";
      if (dateGroup) dateGroup.hidden = !showDate;
      if (amountGroup) amountGroup.hidden = !showAmount;
      if (customPanel) customPanel.hidden = !(showDate || showAmount);
      if (!showDate) clearDates();
      if (!showAmount) clearAmounts();
      setGroupEnabled(dateGroup, showDate);
      setGroupEnabled(amountGroup, showAmount);
      if (dateFrom && dateTo) {
        const fromPicker = form.querySelector('[data-date-from] [data-date-picker]');
        const toPicker = form.querySelector('[data-date-to] [data-date-picker]');
        syncDateLimits(dateFrom, dateTo, fromPicker, toPicker);
      }
    }

    function dateTextValues() {
      const texts = form.querySelectorAll("[data-date-text]");
      return {
        fromText: texts[0] ? texts[0].value.trim() : "",
        toText: texts[1] ? texts[1].value.trim() : "",
      };
    }

    function validateDates() {
      if (!preset || preset.value !== "custom") {
        setError(dateError, "");
        return true;
      }
      const { fromText, toText } = dateTextValues();
      if ((fromText && !displayToIso(fromText)) || (toText && !displayToIso(toText))) {
        setError(dateError, "Vui lòng nhập ngày theo định dạng DD/MM/YYYY.");
        return false;
      }
      const from = dateFrom ? dateFrom.value : "";
      const to = dateTo ? dateTo.value : "";
      if (!from || !to) {
        if (!fromText && !toText) setError(dateError, "");
        return false;
      }
      const today = todayHcm();
      if (from > today || to > today) {
        setError(dateError, "Không được chọn ngày trong tương lai.");
        return false;
      }
      if (from > to) {
        setError(dateError, "Từ ngày không được lớn hơn Đến ngày.");
        return false;
      }
      setError(dateError, "");
      return true;
    }

    function amountErrorMessage(parsed) {
      if (parsed.code === "negative") return "Giá trị không được là số âm.";
      return "Vui lòng nhập số tiền nguyên hợp lệ.";
    }

    function validateAmounts() {
      if (!amountPreset || amountPreset.value !== "custom") {
        setError(amountError, "");
        return true;
      }
      const left = parseAmountInput(amountFromText ? amountFromText.value : "");
      const right = parseAmountInput(amountToText ? amountToText.value : "");
      if (!left.ok) {
        setError(amountError, amountErrorMessage(left));
        return false;
      }
      if (!right.ok) {
        setError(amountError, amountErrorMessage(right));
        return false;
      }
      if (amountFrom) amountFrom.value = left.empty ? "" : String(left.value);
      if (amountTo) amountTo.value = right.empty ? "" : String(right.value);
      if (left.empty || right.empty) {
        setError(amountError, "");
        return false;
      }
      if (left.value > right.value) {
        setError(amountError, "Giá trị từ không được lớn hơn Giá trị đến.");
        return false;
      }
      setError(amountError, "");
      return true;
    }

    function onDateChange() {
      const fromPicker = form.querySelector('[data-date-from] [data-date-picker]');
      const toPicker = form.querySelector('[data-date-to] [data-date-picker]');
      syncDateLimits(dateFrom, dateTo, fromPicker, toPicker);
      // Form hóa đơn: chỉ lọc khi bấm Áp dụng trên popover.
      if (form.hasAttribute("data-invoice-filters")) {
        validateDates();
        return;
      }
      if (validateDates()) {
        if (typeof htmx !== "undefined") htmx.trigger(form, "submit");
        else form.requestSubmit();
      }
    }

    form.querySelectorAll("[data-date-field]").forEach((box) => {
      const hidden = box.parentElement.querySelector('input[type="hidden"]');
      bindDateField(box, hidden, onDateChange);
    });

    function bindAmountText(textEl, hiddenEl) {
      if (!textEl || !hiddenEl) return;
      textEl.addEventListener("input", () => {
        const digits = digitsOnly(textEl.value);
        hiddenEl.value = digits;
      });
      textEl.addEventListener("blur", () => {
        const parsed = parseAmountInput(textEl.value);
        if (parsed.ok && !parsed.empty) {
          textEl.value = formatVnd(String(parsed.value));
          hiddenEl.value = String(parsed.value);
        } else if (parsed.empty) {
          textEl.value = "";
          hiddenEl.value = "";
        }
        validateAmounts();
      });
    }

    bindAmountText(amountFromText, amountFrom);
    bindAmountText(amountToText, amountTo);

    // Capture: sync hidden trước khi HTMX bắt change từ data-auto-submit.
    form.addEventListener("change", (event) => {
      const el = event.target;
      if (!el) return;
      if (el.matches && el.matches("[data-payment-combo]")) {
        syncPaymentFields();
      }
    }, true);

    form.addEventListener("change", (event) => {
      const el = event.target;
      if (!el) return;
      if (el.name === "preset" || el.name === "amount_preset") {
        updateVisibility();
      }
    });

    form.addEventListener("htmx:configRequest", (event) => {
      const parameters = event.detail && event.detail.parameters;
      syncPaymentFields(parameters || null);
      updateVisibility();
      const datesOk = validateDates();
      const amountsOk = validateAmounts();
      const invoiceForm = form.hasAttribute("data-invoice-filters");
      const openPopover = form.dataset.openPopover || "";
      // Hóa đơn: chỉ chặn theo popover đang mở / đang áp dụng, không khóa cả form
      // khi custom còn thiếu ở chiều còn lại.
      if (preset && preset.value === "custom" && !datesOk) {
        if (!invoiceForm || openPopover === "date") {
          event.preventDefault();
          return;
        }
      }
      if (amountPreset && amountPreset.value === "custom" && !amountsOk) {
        if (!invoiceForm || openPopover === "amount") {
          event.preventDefault();
        }
      }
    });

    syncPaymentFields();
    updateVisibility();
    if (amountFrom && amountFrom.value && amountFromText) {
      amountFromText.value = formatVnd(amountFrom.value);
    }
    if (amountTo && amountTo.value && amountToText) {
      amountToText.value = formatVnd(amountTo.value);
    }
    form.querySelectorAll("[data-date-field]").forEach((box) => {
      const hidden = box.parentElement.querySelector('input[type="hidden"]');
      const text = box.querySelector("[data-date-text]");
      if (hidden && text && hidden.value) text.value = isoToDisplay(hidden.value);
    });
  }

  window.OrderingStaffFilters = { init };
  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("form[data-staff-filters]").forEach(init);
  });
})();
