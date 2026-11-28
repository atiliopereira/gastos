// Small progressive enhancements for the record form and dialogs.
(() => {
  const BASE_CURRENCY = "PYG";

  function formatGs(value) {
    return "Gs. " + Math.round(value).toLocaleString("es-PY");
  }

  function setupTransactionForm(root) {
    const form = root.querySelector(".tx-form");
    if (!form) return;

    // Kind toggle: reflect the checked radio as Material "active" state.
    const kindLabels = form.querySelectorAll(".kind-toggle label");
    kindLabels.forEach((label) => {
      label.querySelector("input").addEventListener("change", () => {
        kindLabels.forEach((l) => l.classList.toggle("active", l.querySelector("input").checked));
      });
    });

    // Exchange rate: only for foreign currencies, prefilled with the last used rate.
    const currency = form.querySelector("#id_currency");
    const amount = form.querySelector("#id_amount");
    const rate = form.querySelector("#id_exchange_rate");
    const rateField = form.querySelector("#rate-field");
    const ratesScript = document.getElementById("last-rates");
    const lastRates = ratesScript ? JSON.parse(ratesScript.textContent) : {};
    const preview = form.querySelector("#rate-preview");
    const defaultHelp = preview ? preview.textContent : "";

    function updatePreview() {
      if (!preview) return;
      const a = parseFloat(amount.value);
      const r = parseFloat(rate.value);
      preview.textContent = a > 0 && r > 0 ? "≈ " + formatGs(a * r) : defaultHelp;
    }

    function updateCurrency() {
      const foreign = currency.value !== BASE_CURRENCY;
      rateField.hidden = !foreign;
      if (foreign && !rate.value && lastRates[currency.value]) {
        rate.value = lastRates[currency.value];
      }
      if (foreign && !rate.value) rate.focus();
      updatePreview();
    }

    if (currency && rate && rateField) {
      currency.addEventListener("change", updateCurrency);
      amount.addEventListener("input", updatePreview);
      rate.addEventListener("input", updatePreview);
      updatePreview();
    }
  }

  // Dialogs: <button data-open-dialog="id"> and <button data-close-dialog>.
  document.addEventListener("click", (event) => {
    const opener = event.target.closest("[data-open-dialog]");
    if (opener) {
      document.getElementById(opener.dataset.openDialog)?.showModal();
      return;
    }
    const closer = event.target.closest("[data-close-dialog]");
    if (closer) closer.closest("dialog")?.close();
  });

  // Snackbars disappear after a few seconds.
  function hideSnackbars() {
    document.querySelectorAll(".app-snackbar.active").forEach((el) => {
      setTimeout(() => el.classList.remove("active"), 4000);
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    setupTransactionForm(document);
    hideSnackbars();
  });
})();
