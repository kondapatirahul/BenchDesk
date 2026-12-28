(() => {
  const SUCCESS_MS = 2000;
  const ERROR_MS = 4000;
  const timers = new WeakMap();
  const defaultLabels = new WeakMap();

  function showFeedback(button, message, isError) {
    if (!defaultLabels.has(button)) {
      defaultLabels.set(button, button.textContent);
    }
    const resetLabel = defaultLabels.get(button);
    const container = button.closest(".copy-control");
    const feedback = container ? container.querySelector(".copy-feedback") : null;
    const existing = timers.get(button);
    if (existing) {
      clearTimeout(existing);
    }
    button.textContent = isError ? resetLabel : "Copied";
    if (feedback) {
      feedback.textContent = message;
      feedback.className = isError ? "copy-feedback error" : "copy-feedback notice";
      feedback.hidden = false;
    }
    const timer = setTimeout(() => {
      button.textContent = resetLabel;
      if (feedback) {
        feedback.textContent = "";
        feedback.className = "copy-feedback";
        feedback.hidden = true;
      }
      timers.delete(button);
    }, isError ? ERROR_MS : SUCCESS_MS);
    timers.set(button, timer);
  }

  async function copyValue(button, clipboard, options) {
    const value = button.getAttribute(options.attribute);
    if (!value || !value.trim()) {
      showFeedback(button, options.missingMessage, true);
      return false;
    }
    const api =
      clipboard !== undefined
        ? clipboard
        : typeof navigator !== "undefined"
          ? navigator.clipboard
          : null;
    if (!api || typeof api.writeText !== "function") {
      showFeedback(button, "Clipboard unavailable. Copy manually.", true);
      return false;
    }
    try {
      await api.writeText(value);
      showFeedback(button, options.successMessage(value), false);
      return true;
    } catch {
      showFeedback(button, options.errorMessage, true);
      return false;
    }
  }

  function copyEquipmentTag(button, clipboard) {
    return copyValue(button, clipboard, {
      attribute: "data-tag",
      missingMessage: "Tag unavailable. Copy manually.",
      errorMessage: "Copy failed. Copy the tag manually.",
      successMessage: (tag) => `Copied ${tag}`,
    });
  }

  function copyEquipmentLocation(button, clipboard) {
    return copyValue(button, clipboard, {
      attribute: "data-location",
      missingMessage: "Location unavailable. Copy manually.",
      errorMessage: "Copy failed. Copy the location manually.",
      successMessage: (location) => `Copied ${location}`,
    });
  }

  function copyLoanDueDate(button, clipboard) {
    return copyValue(button, clipboard, {
      attribute: "data-due-date",
      missingMessage: "Due date unavailable. Copy manually.",
      errorMessage: "Copy failed. Copy the due date manually.",
      successMessage: (due) => `Copied ${due}`,
    });
  }

  if (typeof document !== "undefined" && typeof document.addEventListener === "function") {
    document.addEventListener("click", (event) => {
      const target = event.target;
      if (!target || typeof target.closest !== "function") return;
      const tagButton = target.closest("button.copy-tag");
      if (tagButton) {
        copyEquipmentTag(tagButton);
        return;
      }
      const locationButton = target.closest("button.copy-location");
      if (locationButton) {
        copyEquipmentLocation(locationButton);
        return;
      }
      const dueDateButton = target.closest("button.copy-due-date");
      if (dueDateButton) {
        copyLoanDueDate(dueDateButton);
      }
    });
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = {
      copyEquipmentTag,
      copyEquipmentLocation,
      copyLoanDueDate,
      showFeedback,
      SUCCESS_MS,
      ERROR_MS,
    };
  }
})();
