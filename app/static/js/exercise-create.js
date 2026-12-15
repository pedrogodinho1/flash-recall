// Controla seleção mínima de 5 cards, filtros e feedback na criação do exercício de memorização.
document.addEventListener("DOMContentLoaded", () => {
  const form = document.querySelector("[data-exercise-create-form]");
  if (!form) return;

  const minCards = Math.max(1, Number(form.dataset.minCards) || 5);
  const isEditMode = form.dataset.mode === "edit";
  const nameInput = form.querySelector("[data-exercise-name]");
  const searchInput = form.querySelector("[data-exercise-search]");
  const searchClearBtn = form.querySelector("[data-exercise-search-clear]");
  const folderFilter = form.querySelector("[data-exercise-folder-filter]");
  const selectVisibleBtn = form.querySelector("[data-select-visible]");
  const clearSelectionBtn = form.querySelector("[data-clear-selection]");
  const counterEl = form.querySelector("[data-selected-counter]");
  const statusEl = form.querySelector("[data-selection-status]");
  const submitBtn = form.querySelector("[data-exercise-submit]");
  const emptyFilterEl = form.querySelector("[data-filter-empty]");
  const gridEl = form.querySelector("[data-selectable-grid]");

  const cardLabels = Array.from(form.querySelectorAll("[data-selectable-card]"));
  const checkboxes = cardLabels
    .map((label) => ({
      label,
      input: label.querySelector("[data-card-checkbox]"),
    }))
    .filter((entry) => Boolean(entry.input));

  const normalizeText = (text) =>
    (text || "")
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .trim();

  const updateSelectionState = () => {
    let selectedCount = 0;

    checkboxes.forEach(({ label, input }) => {
      const checked = Boolean(input.checked);
      label.classList.toggle("is-selected", checked);
      if (checked) selectedCount += 1;
    });

    const hasName = !nameInput || nameInput.value.trim().length > 0;
    const hasEnoughCards = selectedCount >= minCards;
    const isReady = hasEnoughCards && hasName;

    if (submitBtn) {
      submitBtn.disabled = !isReady;
    }

    if (counterEl) {
      if (hasEnoughCards) {
        counterEl.textContent = `${selectedCount} cards selecionados`;
        counterEl.classList.add("text-success");
      } else {
        counterEl.textContent = `${selectedCount} de ${minCards} cards mínimos selecionados`;
        counterEl.classList.remove("text-success");
      }
    }

    if (statusEl) {
      if (isReady) {
        statusEl.textContent = isEditMode
          ? `Pronto para salvar com ${selectedCount} cards.`
          : `Pronto para começar com ${selectedCount} cards.`;
        statusEl.classList.add("text-success");
        statusEl.classList.remove("text-ink-muted");
      } else if (!hasEnoughCards) {
        const missing = minCards - selectedCount;
        statusEl.textContent =
          missing === 1
            ? "Selecione mais 1 card para continuar."
            : `Selecione mais ${missing} cards para continuar.`;
        statusEl.classList.remove("text-success");
        statusEl.classList.add("text-ink-muted");
      } else {
        statusEl.textContent = "Informe um nome para o exercício para continuar.";
        statusEl.classList.remove("text-success");
        statusEl.classList.add("text-ink-muted");
      }
    }
  };

  const applyFilters = () => {
    if (searchClearBtn && searchInput) {
      searchClearBtn.hidden = searchInput.value.length === 0;
    }
    const query = normalizeText(searchInput ? searchInput.value : "");
    const folderId = folderFilter ? folderFilter.value : "";
    let visibleCount = 0;

    checkboxes.forEach(({ label }) => {
      const titleMatch = !query || normalizeText(label.dataset.cardTitle).includes(query);
      const folderMatch = !folderId || label.dataset.cardFolder === folderId;
      const visible = titleMatch && folderMatch;
      label.hidden = !visible;
      if (visible) visibleCount += 1;
    });

    if (emptyFilterEl) emptyFilterEl.hidden = visibleCount > 0;
    if (gridEl) gridEl.hidden = visibleCount === 0;
  };

  checkboxes.forEach(({ input }) => {
    input.addEventListener("change", updateSelectionState);
  });

  if (nameInput) {
    nameInput.addEventListener("input", updateSelectionState);
  }

  if (searchInput) {
    searchInput.addEventListener("input", applyFilters);
  }

  if (searchClearBtn && searchInput) {
    searchClearBtn.addEventListener("click", () => {
      searchInput.value = "";
      applyFilters();
      searchInput.focus();
    });
  }

  if (folderFilter) {
    folderFilter.addEventListener("change", applyFilters);
  }

  if (selectVisibleBtn) {
    selectVisibleBtn.addEventListener("click", () => {
      checkboxes.forEach(({ label, input }) => {
        if (!label.hidden) {
          input.checked = true;
        }
      });
      updateSelectionState();
    });
  }

  if (clearSelectionBtn) {
    clearSelectionBtn.addEventListener("click", () => {
      checkboxes.forEach(({ input }) => {
        input.checked = false;
      });
      updateSelectionState();
    });
  }

  // Impede envio via teclado caso o nome esteja vazio ou menos de 5 cards estejam selecionados.
  form.addEventListener("submit", (event) => {
    const selectedCount = checkboxes.filter(({ input }) => input.checked).length;
    const hasName = !nameInput || nameInput.value.trim().length > 0;
    if (!hasName || selectedCount < minCards) {
      event.preventDefault();
      updateSelectionState();
      if (!hasName && nameInput) {
        nameInput.focus();
      }
    }
  });

  applyFilters();
  updateSelectionState();
});
