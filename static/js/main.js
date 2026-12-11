/* Shared UI interactions: mobile menu, dismissible alerts, demo quick-fill */

document.addEventListener("DOMContentLoaded", () => {
  const toggleBtn = document.querySelector("[data-menu-toggle]");
  const navMenu = document.querySelector("[data-top-nav]");
  if (toggleBtn && navMenu) {
    toggleBtn.addEventListener("click", () => {
      navMenu.classList.toggle("open");
    });
  }

  document.querySelectorAll("[data-dismiss-alert]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const alertEl = btn.closest(".alert");
      if (alertEl) alertEl.remove();
    });
  });

  // Demo quick-fill buttons on Login page
  document.querySelectorAll("[data-demo-email]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const emailInput = document.getElementById("login-email");
      const passwordInput = document.getElementById("login-password");
      if (emailInput && passwordInput) {
        const email = (btn.getAttribute("data-demo-email") || "").trim();
        if (!email) return;
        emailInput.value = email;
        passwordInput.value = btn.getAttribute("data-demo-password") || "";
        emailInput.focus();
      }
    });
  });

  // Role option styling on Register page
  const roleRadios = document.querySelectorAll('input[name="role"]');
  const shopFields = document.getElementById("shop-owner-fields");
  const syncRoleFields = () => {
    roleRadios.forEach((radio) => {
      const card = radio.closest(".role-option");
      if (card) card.classList.toggle("selected", radio.checked);
      if (radio.checked && shopFields) {
        shopFields.style.display = radio.value === "shop_owner" ? "block" : "none";
      }
    });
  };
  if (roleRadios.length) {
    roleRadios.forEach((r) => r.addEventListener("change", syncRoleFields));
    syncRoleFields();
  }
});


/* Guard against accidental double-submission on POST forms */
document.addEventListener("submit", (event) => {
  const form = event.target;
  if (!form || form.method?.toLowerCase() !== "post") return;
  const submitBtn = form.querySelector('button[type="submit"]:not([data-allow-repeat])');
  if (submitBtn && !submitBtn.disabled) {
    window.setTimeout(() => {
      submitBtn.disabled = true;
    }, 10);
  }
});
