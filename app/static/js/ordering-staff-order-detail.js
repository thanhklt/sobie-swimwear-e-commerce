(function () {
  var host = document.getElementById("staff-order-detail-host");
  if (!host) return;

  var lastTrigger = null;
  var loadingCode = null;

  function dialogEl() {
    return document.getElementById("order-detail-dialog");
  }

  function lockScroll(lock) {
    document.documentElement.classList.toggle("order-detail-open", lock);
    document.body.classList.toggle("order-detail-open", lock);
  }

  function closeDialog() {
    var dialog = dialogEl();
    if (dialog && dialog.open) dialog.close();
  }

  function restoreFocus() {
    var trigger = lastTrigger;
    lastTrigger = null;
    if (trigger && typeof trigger.focus === "function") {
      try {
        trigger.focus({ preventScroll: true });
      } catch (_err) {
        trigger.focus();
      }
    }
  }

  function bindDialogChrome(dialog) {
    if (!dialog || dialog.getAttribute("data-bound") === "1") return;
    dialog.setAttribute("data-bound", "1");
    dialog.addEventListener("click", function (event) {
      if (event.target === dialog) dialog.close();
    });
  }

  function openLoadedDialog() {
    var dialog = dialogEl();
    if (!dialog) return;
    bindDialogChrome(dialog);
    if (!dialog.open) dialog.showModal();
    lockScroll(true);
    var closeBtn = dialog.querySelector("[data-close-order-detail]");
    if (closeBtn) closeBtn.focus();
  }

  function setLoading(code) {
    loadingCode = code;
    host.innerHTML =
      '<dialog id="order-detail-dialog" class="order-detail-dialog" aria-busy="true">' +
      '<div class="order-detail-shell order-detail-shell--loading">' +
      '<p class="muted">Đang tải chi tiết đơn #' +
      String(code).replace(/[<>&]/g, "") +
      "…</p>" +
      '<button type="button" class="order-detail-close" data-close-order-detail aria-label="Đóng">×</button>' +
      "</div></dialog>";
    openLoadedDialog();
  }

  host.addEventListener("click", function (event) {
    if (event.target.closest("[data-close-order-detail]")) {
      event.preventDefault();
      closeDialog();
    }
  });

  host.addEventListener("close", function (event) {
    if (event.target && event.target.id === "order-detail-dialog") {
      lockScroll(false);
      host.innerHTML = "";
      restoreFocus();
    }
  }, true);

  document.addEventListener("click", function (event) {
    var trigger = event.target.closest("[data-open-order-detail]");
    if (!trigger) return;
    if (event.defaultPrevented) return;
    if (event.button !== 0) return;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    lastTrigger = trigger;
    var code = trigger.getAttribute("data-order-code") || "";
    var url = trigger.getAttribute("data-detail-url") || trigger.getAttribute("href");
    if (!url) return;
    var sep = url.indexOf("?") >= 0 ? "&" : "?";
    var modalUrl = url + sep + "modal=1";
    setLoading(code || "…");
    fetch(modalUrl, {
      headers: {
        Accept: "text/html",
        "HX-Request": "true",
      },
      credentials: "same-origin",
    })
      .then(function (response) {
        if (response.redirected) {
          window.location.assign(response.url);
          return null;
        }
        return response.text().then(function (html) {
          return { ok: response.ok, status: response.status, html: html };
        });
      })
      .then(function (result) {
        if (!result) return;
        if (loadingCode !== null && code && loadingCode !== code) return;
        host.innerHTML = result.html;
        openLoadedDialog();
      })
      .catch(function () {
        host.innerHTML =
          '<dialog id="order-detail-dialog" class="order-detail-dialog">' +
          '<div class="order-detail-shell">' +
          '<header class="order-detail-header"><h2 id="order-detail-title">Chi tiết đơn hàng</h2>' +
          '<button type="button" class="order-detail-close" data-close-order-detail aria-label="Đóng">×</button></header>' +
          '<div class="order-detail-body"><p class="alert" role="alert">Không tải được chi tiết đơn hàng.</p></div>' +
          '<footer class="order-detail-footer"><button type="button" class="order-detail-footer__close" data-close-order-detail>Đóng</button></footer>' +
          "</div></dialog>";
        openLoadedDialog();
      })
      .finally(function () {
        loadingCode = null;
      });
  });
})();
