// Small progressive enhancements for the record form and dialogs.
(() => {
  const BASE_CURRENCY = "PYG";

  function formatGs(value) {
    return "Gs. " + Math.round(value).toLocaleString("es-PY");
  }

  function setupTransactionForm(root) {
    const form = root.querySelector(".tx-form");
    if (!form) return;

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

  // Kind toggles: reflect the checked radio as the Material "active" state.
  document.addEventListener("change", (event) => {
    const toggle = event.target.closest(".kind-toggle");
    if (!toggle) return;
    toggle.querySelectorAll("label").forEach((label) => {
      label.classList.toggle("active", label.querySelector("input").checked);
    });
  });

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

  // Dashboard trend: tapping/hovering a month shows its values in the readout.
  function setupTrend(root) {
    const readout = root.querySelector(".trend-readout");
    if (!readout) return;
    const months = root.querySelectorAll(".trend-month");
    const show = (button) => {
      months.forEach((m) => m.classList.toggle("selected", m === button));
      for (const key of ["label", "income", "expense"]) {
        readout.querySelector(`[data-readout="${key}"]`).textContent = button.dataset[key];
      }
    };
    months.forEach((button) => {
      button.addEventListener("click", () => show(button));
      button.addEventListener("focus", () => show(button));
      button.addEventListener("pointerenter", (e) => e.pointerType === "mouse" && show(button));
    });
  }

  // Snackbars disappear after a few seconds.
  function hideSnackbars() {
    document.querySelectorAll(".app-snackbar.active").forEach((el) => {
      setTimeout(() => el.classList.remove("active"), 4000);
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    setupTransactionForm(document);
    setupTrend(document);
    hideSnackbars();
  });
})();
