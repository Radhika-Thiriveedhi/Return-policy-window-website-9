/* Interactive Return Deadline Calculator & Live Countdown Helpers */

document.addEventListener("DOMContentLoaded", () => {
  const simForm = document.getElementById("deadline-simulator-form");
  if (!simForm) return;

  const csrfToken =
    document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";
  const resultBox = document.getElementById("simulator-result");

  const runSimulation = async () => {
    const payload = {
      purchase_date: simForm.querySelector('[name="purchase_date"]')?.value,
      return_days: Math.max(0, parseInt(simForm.querySelector('[name="return_days"]')?.value || "7", 10) || 0),
      day_type: simForm.querySelector('[name="day_type"]')?.value,
      timezone: simForm.querySelector('[name="timezone"]')?.value,
      inclusive_deadline: simForm.querySelector('[name="inclusive_deadline"]')?.checked
        ? "true"
        : "false",
    };

    try {
      const res = await fetch("/api/simulate-deadline", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken,
        },
        body: JSON.stringify(payload),
      });
      if (!res.ok) return;
      const data = await res.json();
      if (!resultBox) return;

      const statusBadge = document.getElementById("sim-status-badge");
      const deadlineDateEl = document.getElementById("sim-deadline-date");
      const countdownEl = document.getElementById("sim-countdown-label");
      const cutoffDetailEl = document.getElementById("sim-cutoff-detail");

      if (statusBadge) {
        statusBadge.textContent = data.status_label;
        statusBadge.className = `badge badge-${data.window_status}`;
      }
      if (deadlineDateEl) {
        deadlineDateEl.textContent = data.deadline_date;
      }
      if (countdownEl) {
        countdownEl.textContent = data.countdown_label;
      }
      if (cutoffDetailEl) {
        cutoffDetailEl.textContent = data.inclusive_deadline
          ? `Valid through 23:59 (${data.timezone_name}) · ${data.day_type} days`
          : `Strict cutoff before 00:00 on ${data.deadline_date} (${data.timezone_name})`;
      }
    } catch (_err) {
      if (countdownEl) countdownEl.textContent = "Offline — recalculates when reconnected";
    }
  };

  simForm.addEventListener("input", runSimulation);
  simForm.addEventListener("change", runSimulation);
  simForm.addEventListener("submit", (e) => {
    e.preventDefault();
    runSimulation();
  });
  runSimulation();
});
