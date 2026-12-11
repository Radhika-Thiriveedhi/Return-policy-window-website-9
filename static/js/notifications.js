/* Async Notification Read-State Helper */

document.addEventListener("DOMContentLoaded", () => {
  const csrfToken =
    document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";

  document.querySelectorAll("[data-mark-read-form]").forEach((form) => {
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const res = await fetch(form.action, {
          method: "POST",
          headers: {
            "X-Requested-With": "XMLHttpRequest",
            "X-CSRFToken": csrfToken,
          },
        });
        if (res.ok) {
          const card = form.closest("[data-notif-card]");
          if (card) {
            card.classList.remove("unread");
            card.style.opacity = "0.78";
          }
          form.remove();
          const navBadge = document.querySelector('.sidebar-link[href*="notifications"] .badge');
          if (navBadge) {
            const nextVal = Math.max(0, (parseInt(navBadge.textContent || "0", 10) || 0) - 1);
            if (nextVal === 0) navBadge.remove();
            else navBadge.textContent = String(nextVal);
          }
        }
      } catch (_err) {
        form.submit();
      }
    });
  });
});
