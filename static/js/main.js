/**
 * Client-side form validation, password confirmation check, and UI helpers
 * for Blood Donation Management System.
 */

document.addEventListener("DOMContentLoaded", () => {
  // Bootstrap custom validation on forms with .needs-validation
  const forms = document.querySelectorAll(".needs-validation");
  forms.forEach((form) => {
    form.addEventListener("submit", (event) => {
      const passwordInput = form.querySelector("#password");
      const confirmInput = form.querySelector("#confirm_password");

      if (passwordInput && confirmInput) {
        if (passwordInput.value !== confirmInput.value) {
          confirmInput.setCustomValidity("Passwords do not match.");
        } else {
          confirmInput.setCustomValidity("");
        }
      }

      if (!form.checkValidity()) {
        event.preventDefault();
        event.stopPropagation();
      }
      form.classList.add("was-validated");
    });
  });

  // Live password match feedback on registration form
  const passwordEl = document.getElementById("password");
  const confirmEl = document.getElementById("confirm_password");
  if (passwordEl && confirmEl) {
    const syncValidity = () => {
      if (confirmEl.value && passwordEl.value !== confirmEl.value) {
        confirmEl.setCustomValidity("Passwords do not match.");
      } else {
        confirmEl.setCustomValidity("");
      }
    };
    passwordEl.addEventListener("input", syncValidity);
    confirmEl.addEventListener("input", syncValidity);
  }

  // Confirm dialogs for destructive admin actions
  const confirmForms = document.querySelectorAll("[data-confirm]");
  confirmForms.forEach((form) => {
    form.addEventListener("submit", (event) => {
      const message = form.getAttribute("data-confirm") || "Are you sure?";
      if (!window.confirm(message)) {
        event.preventDefault();
      }
    });
  });

  // Auto-dismiss non-error alerts after 5 seconds
  const autoAlerts = document.querySelectorAll(".alert.auto-dismiss");
  autoAlerts.forEach((alertEl) => {
    setTimeout(() => {
      if (window.bootstrap && window.bootstrap.Alert) {
        const instance = window.bootstrap.Alert.getOrCreateInstance(alertEl);
        instance.close();
      }
    }, 5000);
  });

  // Dynamic time-slot availability loader on Donor Appointment Booking page
  const bookingForm = document.getElementById("appointmentBookingForm");
  if (bookingForm) {
    const dateInput = document.getElementById("appointment_date");
    const centreSelect = document.getElementById("donation_centre_id");
    const slotsGrid = document.getElementById("timeSlotsGrid");
    const statusHint = document.getElementById("slotStatusHint");
    const slotsApi = bookingForm.getAttribute("data-slots-api");

    const renderSlots = (slots, dateVal) => {
      if (!slotsGrid) return;
      slotsGrid.innerHTML = "";
      if (!slots || slots.length === 0) {
        slotsGrid.innerHTML = '<div class="col-12 small text-muted">No active time slots configured.</div>';
        return;
      }

      slots.forEach((slot) => {
        const col = document.createElement("div");
        col.className = "col-sm-6";

        const label = document.createElement("label");
        label.className = `bdms-slot-option w-100${slot.is_available ? "" : " disabled"}`;
        label.setAttribute("for", `slot_${slot.id}`);

        const radio = document.createElement("input");
        radio.type = "radio";
        radio.className = "form-check-input me-2 slot-radio";
        radio.id = `slot_${slot.id}`;
        radio.name = "time_slot_id";
        radio.value = String(slot.id);
        radio.required = true;
        if (!slot.is_available) {
          radio.disabled = true;
        }

        const info = document.createElement("div");
        info.className = "d-flex justify-content-between align-items-center w-100";

        const timeSpan = document.createElement("span");
        timeSpan.className = "fw-semibold small";
        timeSpan.textContent = slot.label;

        const badge = document.createElement("span");
        if (slot.is_past) {
          badge.className = "badge bg-secondary-subtle text-secondary border";
          badge.textContent = "Past";
        } else if (slot.is_full) {
          badge.className = "badge bg-danger-subtle text-danger border border-danger-subtle";
          badge.textContent = "Full";
        } else {
          badge.className = "badge bg-success-subtle text-success border border-success-subtle";
          badge.textContent = `${slot.remaining}/${slot.max_capacity} left`;
        }

        info.appendChild(timeSpan);
        info.appendChild(badge);
        label.appendChild(radio);
        label.appendChild(info);
        col.appendChild(label);
        slotsGrid.appendChild(col);
      });

      if (statusHint) {
        statusHint.textContent = `Showing availability for ${dateVal}`;
      }
    };

    const refreshSlots = async () => {
      if (!dateInput || !centreSelect || !slotsApi) return;
      const dateVal = dateInput.value;
      const centreVal = centreSelect.value;
      if (!dateVal || !centreVal) return;

      try {
        const resp = await fetch(
          `${slotsApi}?date=${encodeURIComponent(dateVal)}&centre_id=${encodeURIComponent(centreVal)}`,
          { headers: { Accept: "application/json" } }
        );
        if (!resp.ok) return;
        const data = await resp.json();
        renderSlots(data.slots, dateVal);
      } catch (_err) {
        // Keep server-rendered slots if fetch fails
      }
    };

    if (dateInput) dateInput.addEventListener("change", refreshSlots);
    if (centreSelect) centreSelect.addEventListener("change", refreshSlots);
  }
});
