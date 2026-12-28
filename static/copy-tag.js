(() => {
  const SUCCESS_MS = 2000;
  const ERROR_MS = 4000;
  const timers = new WeakMap();

  function showFeedback(button, message, isError) {
    const container = button.closest(".copy-control");
    const feedback = container ? container.querySelector(".copy-feedback") : null;
    const existing = timers.get(button);
    if (existing) {
      clearTimeout(existing);
    }
    button.textContent = isError ? "Copy" : "Copied";
    if (feedback) {
      feedback.textContent = message;
      feedback.className = isError ? "copy-feedback error" : "copy-feedback notice";
      feedback.hidden = false;
    }
    const timer = setTimeout(() => {
      button.textContent = "Copy";
      if (feedback) {
        feedback.textContent = "";
        feedback.className = "copy-feedback";
        feedback.hidden = true;
      }
      timers.delete(button);
    }, isError ? ERROR_MS : SUCCESS_MS);
    timers.set(button, timer);
  }

  async function copyEquipmentTag(button, clipboard) {
    const tag = button.getAttribute("data-tag");
    if (!tag) {
      showFeedback(button, "Tag unavailable. Copy manually.", true);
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
      await api.writeText(tag);
      showFeedback(button, `Copied ${tag}`, false);
      return true;
    } catch {
      showFeedback(button, "Copy failed. Copy the tag manually.", true);
      return false;
    }
  }

  if (typeof document !== "undefined" && typeof document.addEventListener === "function") {
    document.addEventListener("click", (event) => {
      const target = event.target;
      if (!target || typeof target.closest !== "function") return;
      const button = target.closest("button.copy-tag");
      if (!button) return;
      copyEquipmentTag(button);
    });
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { copyEquipmentTag, showFeedback, SUCCESS_MS, ERROR_MS };
  }
})();
