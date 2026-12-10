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
        }
      } catch (_err) {
        form.submit();
      }
    });
  });
});
