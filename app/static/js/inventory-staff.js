(() => {
  const root = document.getElementById('inventory-content');
  root.querySelectorAll('#stock-category, #stock-sort, #stock-low').forEach(control => {
    control.addEventListener('change', () => control.form.requestSubmit());
  });
  const dialog = root.querySelector('#inventory-confirmation');
  let pendingForm = null;
  let pendingButton = null;
  dialog.querySelector('[data-confirm-cancel]').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => { pendingButton?.focus(); pendingForm = null; pendingButton = null; });
  dialog.querySelector('[data-confirm-accept]').addEventListener('click', () => {
    const form = pendingForm;
    const button = pendingButton;
    dialog.close();
    if (form) { form.dataset.confirmed = 'true'; form.requestSubmit(button); }
  });
  root.addEventListener('submit', event => {
    const form = event.target;
    if (form.method.toLowerCase() !== 'post') return;
    if (form.dataset.submitting === 'true') { event.preventDefault(); return; }
    if (form.dataset.confirmMessage && form.dataset.confirmed !== 'true') {
      event.preventDefault();
      pendingForm = form;
      pendingButton = event.submitter || form.querySelector('button[type=submit]');
      dialog.querySelector('#confirmation-title').textContent = form.dataset.confirmTitle;
      dialog.querySelector('#confirmation-message').textContent = form.dataset.confirmMessage;
      const accept = dialog.querySelector('[data-confirm-accept]');
      accept.textContent = form.dataset.confirmLabel;
      accept.className = 'button ' + (form.hasAttribute('data-confirm-danger') ? 'button-danger' : 'button-primary');
      dialog.showModal();
      return;
    }
    form.dataset.submitting = 'true';
    form.setAttribute('aria-busy', 'true');
    event.submitter?.setAttribute('aria-disabled', 'true');
    // Keep the native submitter enabled so confirm=yes remains in the request.
  });
  window.addEventListener('pageshow', () => {
    root.querySelectorAll('form[data-submitting]').forEach(form => {
      delete form.dataset.submitting;
      delete form.dataset.confirmed;
      form.removeAttribute('aria-busy');
      form.querySelectorAll('button[aria-disabled]').forEach(button => button.removeAttribute('aria-disabled'));
    });
  });
})();
