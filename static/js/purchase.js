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
    policyPreview.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:.5rem;margin-bottom:.4rem;">
        <strong>${policy.title}</strong>
        <span class="badge badge-eligible">${policy.return_days} ${policy.day_type}d</span>
      </div>
      <div class="field-hint" style="margin-bottom:.35rem;">
        Estimated cutoff: <span class="mono">${deadlineHint}</span> · TZ: ${policy.timezone}
      </div>
      <div style="font-size:.86rem;color:var(--text-secondary);">${policy.conditions || "Standard return rules apply."}</div>
    `;
  };

  const loadShopProducts = async (shopId) => {
    if (!shopId || !productSelect) return;
    productSelect.innerHTML = '<option value="">Loading products...</option>';
    try {
      const res = await fetch(`/customer/api/shop-data/${shopId}`);
      if (!res.ok) return;
      const data = await res.json();
      shopProducts = data.products || [];
      productSelect.innerHTML = '<option value="">Select a product...</option>';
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
      productSelect.innerHTML = '<option value="">Unable to load products</option>';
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
