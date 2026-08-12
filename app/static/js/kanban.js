(() => {
  "use strict";

  const board = document.querySelector("[data-kanban-board]");
  const toast = document.querySelector("[data-kanban-toast]");
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || "";

  if (!board) {
    return;
  }

  let draggedCard = null;
  let sourceColumn = null;

  function showToast(message, type = "success") {
    if (!toast) {
      return;
    }

    toast.textContent = message;
    toast.dataset.type = type;
    toast.classList.add("kanban-toast--visible");

    window.clearTimeout(showToast.timeoutId);
    showToast.timeoutId = window.setTimeout(() => {
      toast.classList.remove("kanban-toast--visible");
    }, 2600);
  }

  function updateColumnCounts() {
    const columns = board.querySelectorAll(".kanban-column");

    columns.forEach((column) => {
      const countNode = column.querySelector("[data-column-count]");
      const cards = column.querySelectorAll(".kanban-card");

      if (countNode) {
        countNode.textContent = String(cards.length);
      }
    });
  }

  function setCardLoading(card, isLoading) {
    card.classList.toggle("kanban-card--loading", isLoading);
    card.setAttribute("aria-busy", isLoading ? "true" : "false");
  }

  async function persistMove(card, targetColumn) {
    const moveUrl = card.dataset.moveUrl;
    const statusId = targetColumn.dataset.statusId;

    if (!moveUrl || statusId == null) {
      return false;
    }

    setCardLoading(card, true);

    try {
      const response = await fetch(moveUrl, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken
        },
        body: JSON.stringify({
          status_id: statusId === "0" ? null : Number(statusId)
        })
      });

      const data = await response.json();

      if (!response.ok || !data.ok) {
        throw new Error(data.message || "Не удалось обновить статус.");
      }

      showToast(data.message || "Статус обновлён.");

      return true;
    } catch (error) {
      showToast(error.message || "Ошибка обновления статуса.", "danger");

      return false;
    } finally {
      setCardLoading(card, false);
    }
  }

  board.addEventListener("dragstart", (event) => {
    const card = event.target.closest(".kanban-card");

    if (!card || card.getAttribute("draggable") !== "true") {
      return;
    }

    draggedCard = card;
    sourceColumn = card.closest(".kanban-column");

    card.classList.add("kanban-card--dragging");

    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", card.dataset.leadId || "");
  });

  board.addEventListener("dragend", () => {
    if (draggedCard) {
      draggedCard.classList.remove("kanban-card--dragging");
    }

    board.querySelectorAll(".kanban-column--over").forEach((column) => {
      column.classList.remove("kanban-column--over");
    });

    draggedCard = null;
    sourceColumn = null;
    updateColumnCounts();
  });

  board.addEventListener("dragover", (event) => {
    const dropzone = event.target.closest("[data-kanban-dropzone]");

    if (!dropzone || !draggedCard) {
      return;
    }

    event.preventDefault();

    const column = dropzone.closest(".kanban-column");
    column.classList.add("kanban-column--over");

    if (column !== sourceColumn && draggedCard.parentElement !== dropzone) {
      dropzone.appendChild(draggedCard);
      updateColumnCounts();
    }
  });

  board.addEventListener("dragleave", (event) => {
    const column = event.target.closest(".kanban-column");

    if (!column) {
      return;
    }

    const relatedTarget = event.relatedTarget;

    if (!relatedTarget || !column.contains(relatedTarget)) {
      column.classList.remove("kanban-column--over");
    }
  });

  board.addEventListener("drop", async (event) => {
    const dropzone = event.target.closest("[data-kanban-dropzone]");

    if (!dropzone || !draggedCard || !sourceColumn) {
      return;
    }

    event.preventDefault();

    const targetColumn = dropzone.closest(".kanban-column");
    targetColumn.classList.remove("kanban-column--over");

    if (targetColumn === sourceColumn) {
      updateColumnCounts();
      return;
    }

    const ok = await persistMove(draggedCard, targetColumn);

    if (!ok) {
      const sourceDropzone = sourceColumn.querySelector("[data-kanban-dropzone]");
      sourceDropzone.appendChild(draggedCard);
      updateColumnCounts();
    }
  });

})();
