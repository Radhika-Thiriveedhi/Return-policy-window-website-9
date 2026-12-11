/* Policy Form Live Preview & Refund Type Guardrails */

document.addEventListener("DOMContentLoaded", () => {
  const refundTypeSelect = document.getElementById("refund-type-select");
  const returnDaysInput = document.getElementById("return-days-input");
  const policySummaryOut = document.getElementById("policy-live-summary");
  const dayTypeSelect = document.getElementById("day-type-select");
  const inclusiveBox = document.getElementById("inclusive-checkbox");

  const syncPolicyUI = () => {
    if (!refundTypeSelect || !returnDaysInput) return;
    const isFinalSale = refundTypeSelect.value === "non_returnable";
    if (isFinalSale && Number(returnDaysInput.value) > 0) {
      returnDaysInput.value = 0;
    }
    if (policySummaryOut) {
      const days = Math.max(0, Number(returnDaysInput.value || 0));
    if (Number(returnDaysInput.value) < 0) returnDaysInput.value = 0;
      const dayType = dayTypeSelect ? dayTypeSelect.value : "calendar";
      const incText = inclusiveBox && !inclusiveBox.checked ? "strict before-date cutoff" : "inclusive until 23:59";
      policySummaryOut.textContent = isFinalSale || days === 0
        ? "Summary: Final sale (non-returnable unless defective)."
        : `Summary: ${days} ${dayType} days (${incText}), resolution via ${refundTypeSelect.options[refundTypeSelect.selectedIndex]?.text}.`;
    }
  };

  [refundTypeSelect, returnDaysInput, dayTypeSelect, inclusiveBox].forEach((el) => {
    if (el) el.addEventListener("change", syncPolicyUI);
    if (el) el.addEventListener("input", syncPolicyUI);
  });
  syncPolicyUI();
});
