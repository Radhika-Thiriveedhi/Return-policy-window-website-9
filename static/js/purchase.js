/* Add/Edit Purchase Dynamic Shop Policy Preview & Mode Switching */

document.addEventListener("DOMContentLoaded", () => {
  const modeButtons = document.querySelectorAll("[data-seller-mode]");
  const modeInput = document.getElementById("seller-mode-input");
  const directoryPanel = document.getElementById("directory-seller-panel");
  const customPanel = document.getElementById("custom-seller-panel");
  const shopSelect = document.getElementById("shop-select");
  const productSelect = document.getElementById("product-select");
  const priceInput = document.getElementById("price-input");
  const purchaseDateInput = document.getElementById("purchase-date-input");
  const policyPreview = document.getElementById("policy-snapshot-preview");

  let shopProducts = [];

  const switchMode = (mode) => {
    if (modeInput) modeInput.value = mode;
    modeButtons.forEach((b) =>
      b.classList.toggle("active", b.getAttribute("data-seller-mode") === mode)
    );
    if (directoryPanel && customPanel) {
      directoryPanel.style.display = mode === "directory" ? "block" : "none";
      customPanel.style.display = mode === "custom" ? "block" : "none";
    }
  };

  modeButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      switchMode(btn.getAttribute("data-seller-mode"));
    });
  });

  if (modeInput && modeInput.value) {
    switchMode(modeInput.value);
  }

  const updatePolicyPreview = (policy) => {
    if (!policyPreview || !policy) return;
    const pDateStr = purchaseDateInput?.value;
    let deadlineHint = `${policy.return_days} ${policy.day_type} days`;
    if (pDateStr && policy.day_type === "calendar") {
      const dt = new Date(`${pDateStr}T00:00:00`);
      if (!Number.isNaN(dt.getTime())) {
        dt.setDate(dt.getDate() + Number(policy.return_days || 0));
        deadlineHint = `${dt.toISOString().slice(0, 10)} (${policy.return_days} calendar days)`;
      }
    }
    policyPreview.replaceChildren();

    const headerRow = document.createElement("div");
    headerRow.style.cssText = "display:flex;justify-content:space-between;align-items:center;gap:.5rem;margin-bottom:.4rem;";
    const titleEl = document.createElement("strong");
    titleEl.textContent = policy.title || "Standard Return Policy";
    const daysBadge = document.createElement("span");
    daysBadge.className = "badge badge-eligible";
    daysBadge.textContent = `${policy.return_days} ${policy.day_type}d`;
    headerRow.append(titleEl, daysBadge);

    const cutoffRow = document.createElement("div");
    cutoffRow.className = "field-hint";
    cutoffRow.style.marginBottom = ".35rem";
    cutoffRow.append("Estimated cutoff: ");
    const cutoffSpan = document.createElement("span");
    cutoffSpan.className = "mono";
    cutoffSpan.textContent = deadlineHint;
    cutoffRow.append(cutoffSpan, ` · TZ: ${policy.timezone || "Asia/Kolkata"}`);

    const condRow = document.createElement("div");
    condRow.style.cssText = "font-size:.86rem;color:var(--text-secondary);";
    condRow.textContent = policy.conditions || "Standard return rules apply.";

    policyPreview.append(headerRow, cutoffRow, condRow);
  };

  const setSelectPlaceholder = (selectEl, label) => {
    const opt = document.createElement("option");
    opt.value = "";
    opt.textContent = label;
    selectEl.replaceChildren(opt);
  };

  const loadShopProducts = async (shopId) => {
    if (!shopId || !productSelect) return;
    shopProducts = [];
    setSelectPlaceholder(productSelect, "Loading products...");
    try {
      const res = await fetch(`/customer/api/shop-data/${encodeURIComponent(shopId)}`);
      if (!res.ok) return;
      const data = await res.json();
      shopProducts = data.products || [];
      setSelectPlaceholder(productSelect, "Select a product...");
      shopProducts.forEach((prod) => {
        const opt = document.createElement("option");
        opt.value = prod.id;
        opt.textContent = `${prod.name} ($${Number(prod.unit_price).toFixed(2)})`;
        productSelect.appendChild(opt);
      });
      if (data.default_policy) {
        updatePolicyPreview(data.default_policy);
      }
    } catch (_err) {
      setSelectPlaceholder(productSelect, "Unable to load products");
    }
  };

  if (shopSelect) {
    shopSelect.addEventListener("change", () => {
      loadShopProducts(shopSelect.value);
    });
    if (shopSelect.value) {
      loadShopProducts(shopSelect.value);
    }
  }

  if (productSelect) {
    productSelect.addEventListener("change", () => {
      const selected = shopProducts.find((p) => String(p.id) === String(productSelect.value));
      if (selected) {
        if (priceInput && (!priceInput.value || Number(priceInput.value) === 0)) {
          priceInput.value = Number(selected.unit_price).toFixed(2);
        }
        updatePolicyPreview(selected.policy);
      }
    });
  }

  if (purchaseDateInput && productSelect) {
    purchaseDateInput.addEventListener("change", () => {
      const selected = shopProducts.find((p) => String(p.id) === String(productSelect.value));
      if (selected) updatePolicyPreview(selected.policy);
    });
  }
});
