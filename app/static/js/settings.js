(() => {
  "use strict";

  function getNode(selector) {
    return document.querySelector(selector);
  }

  function setValue(selector, value) {
    const node = getNode(selector);

    if (node) {
      node.value = value ?? "";
    }
  }

  function setChecked(selector, value) {
    const node = getNode(selector);

    if (node) {
      node.checked = Boolean(Number(value));
    }
  }

  function setReadOnly(selector, value) {
    const node = getNode(selector);

    if (node) {
      node.readOnly = Boolean(value);
    }
  }

  document.addEventListener("click", (event) => {
    const statusButton = event.target.closest("[data-settings-fill-status]");
    const sourceButton = event.target.closest("[data-settings-fill-source]");
    const resetStatusButton = event.target.closest("[data-settings-reset-status]");
    const resetSourceButton = event.target.closest("[data-settings-reset-source]");

    if (statusButton) {
      setValue("#status_id", statusButton.dataset.id);
      setValue("#status_key", statusButton.dataset.key);
      setReadOnly("#status_key", true);
      setValue("#status_title", statusButton.dataset.title);
      setValue("#status_color", statusButton.dataset.color);
      setValue("#status_sort_order", statusButton.dataset.sortOrder);
      setChecked("#status_is_final", statusButton.dataset.isFinal);

      getNode("#status_title")?.focus();
    }

    if (sourceButton) {
      setValue("#source_id", sourceButton.dataset.id);
      setValue("#source_key", sourceButton.dataset.key);
      setReadOnly("#source_key", true);
      setValue("#source_title", sourceButton.dataset.title);
      setValue("#source_color", sourceButton.dataset.color);

      getNode("#source_title")?.focus();
    }

    if (resetStatusButton) {
      setValue("#status_id", "");
      setValue("#status_key", "");
      setReadOnly("#status_key", false);
      setValue("#status_title", "");
      setValue("#status_color", "#6ee7b7");
      setValue("#status_sort_order", "100");
      setChecked("#status_is_final", false);
    }

    if (resetSourceButton) {
      setValue("#source_id", "");
      setValue("#source_key", "");
      setReadOnly("#source_key", false);
      setValue("#source_title", "");
      setValue("#source_color", "#60a5fa");
    }
  });
})();