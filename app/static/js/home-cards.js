// Controla pesquisa por nome, seletor de visualização (padrão/tabela) e modais na home.
document.addEventListener("DOMContentLoaded", () => {
  const workspace = document.querySelector("[data-cards-workspace]");
  if (!workspace) return;

  const VIEW_STORAGE_KEY = "flash_recall_home_view";

  const normalizeText = (text) =>
    (text || "")
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .trim();

  // --- 1. Alternância de visualização (padrão vs tabela) ---
  const viewMenu = workspace.querySelector("[data-view-menu]");
  const viewTrigger = workspace.querySelector("[data-view-menu-trigger]");
  const viewPanelMenu = workspace.querySelector("[data-view-menu-panel]");
  const viewOptions = Array.from(workspace.querySelectorAll("[data-view-option]"));
  const gridPanel = workspace.querySelector('[data-view-panel="grid"]');
  const tablePanel = workspace.querySelector('[data-view-panel="table"]');

  let currentView = localStorage.getItem(VIEW_STORAGE_KEY) === "table" ? "table" : "grid";

  const setMenuOpen = (open) => {
    if (!viewPanelMenu || !viewTrigger) return;
    viewPanelMenu.hidden = !open;
    viewTrigger.setAttribute("aria-expanded", String(open));
  };

  const applyView = (mode) => {
    currentView = mode === "table" ? "table" : "grid";
    localStorage.setItem(VIEW_STORAGE_KEY, currentView);

    if (gridPanel) gridPanel.hidden = currentView !== "grid";
    if (tablePanel) tablePanel.hidden = currentView !== "table";

    viewOptions.forEach((opt) => {
      const selected = opt.getAttribute("data-view-option") === currentView;
      opt.setAttribute("aria-checked", String(selected));
      const check = opt.querySelector("[data-view-check]");
      if (check) check.classList.toggle("hidden", !selected);
    });

    applySearch();
  };

  if (viewTrigger && viewPanelMenu) {
    viewTrigger.addEventListener("click", (event) => {
      event.stopPropagation();
      setMenuOpen(viewPanelMenu.hidden);
    });

    document.addEventListener("click", (event) => {
      if (!viewPanelMenu.hidden && viewMenu && !viewMenu.contains(event.target)) {
        setMenuOpen(false);
      }
    });
  }

  viewOptions.forEach((opt) => {
    opt.addEventListener("click", () => {
      applyView(opt.getAttribute("data-view-option"));
      setMenuOpen(false);
    });
  });

  // --- 2. Pesquisa pelo nome do card (local quando cabe em 1 página; servidor quando paginado) ---
  const serverSearch = workspace.dataset.serverSearch === "true";
  const searchForm = workspace.querySelector("[data-search-form]");
  const searchInput = workspace.querySelector("[data-card-search]");
  const searchClearBtn = workspace.querySelector("[data-search-clear]");
  const countEl = workspace.querySelector("[data-cards-count]");
  const emptySearchEl = workspace.querySelector("[data-search-empty]");
  const gridItems = gridPanel ? Array.from(gridPanel.querySelectorAll("[data-card-item]")) : [];
  const tableItems = tablePanel ? Array.from(tablePanel.querySelectorAll("[data-card-item]")) : [];

  const syncClearButton = () => {
    if (searchClearBtn && searchInput) {
      searchClearBtn.hidden = searchInput.value.length === 0;
    }
  };

  function applySearch() {
    syncClearButton();
    if (serverSearch) {
      const hasItems = gridItems.length > 0;
      if (emptySearchEl) emptySearchEl.hidden = hasItems;
      if (gridPanel) gridPanel.hidden = !hasItems || currentView !== "grid";
      if (tablePanel) tablePanel.hidden = !hasItems || currentView !== "table";
      return;
    }

    const query = normalizeText(searchInput ? searchInput.value : "");
    let visibleCount = 0;

    gridItems.forEach((item) => {
      const matches = !query || normalizeText(item.dataset.cardTitle).includes(query);
      item.hidden = !matches;
      if (matches) visibleCount += 1;
    });

    tableItems.forEach((item) => {
      const matches = !query || normalizeText(item.dataset.cardTitle).includes(query);
      item.hidden = !matches;
    });

    const hasMatches = visibleCount > 0;
    if (emptySearchEl) emptySearchEl.hidden = hasMatches;
    if (gridPanel) gridPanel.hidden = !hasMatches || currentView !== "grid";
    if (tablePanel) tablePanel.hidden = !hasMatches || currentView !== "table";

    if (countEl) {
      if (query) {
        countEl.textContent =
          visibleCount === 1 ? "1 card encontrado" : `${visibleCount} cards encontrados`;
      } else {
        const total = gridItems.length;
        countEl.textContent = total === 1 ? "1 card" : `${total} cards`;
      }
    }
  }

  let debounceTimer = null;

  if (searchInput) {
    syncClearButton();
    if (serverSearch && searchForm) {
      searchInput.addEventListener("input", () => {
        syncClearButton();
        window.clearTimeout(debounceTimer);
        debounceTimer = window.setTimeout(() => {
          searchForm.requestSubmit();
        }, 350);
      });
    } else {
      searchInput.addEventListener("input", applySearch);
      if (searchForm) {
        searchForm.addEventListener("submit", (event) => {
          event.preventDefault();
          applySearch();
        });
      }
    }
  }

  if (searchClearBtn && searchInput) {
    searchClearBtn.addEventListener("click", () => {
      window.clearTimeout(debounceTimer);
      searchInput.value = "";
      syncClearButton();
      if (serverSearch && searchForm) {
        searchForm.requestSubmit();
      } else {
        applySearch();
        searchInput.focus();
      }
    });
  }

  // Preserva um texto digitado na busca local caso o usuário clique no botão A-Z / Z-A.
  const sortToggle = workspace.querySelector("[data-sort-toggle]");
  if (sortToggle && searchInput) {
    sortToggle.addEventListener("click", (event) => {
      const currentQuery = searchInput.value.trim();
      const targetUrl = new URL(sortToggle.href, window.location.origin);
      if (currentQuery) {
        targetUrl.searchParams.set("q", currentQuery);
      } else {
        targetUrl.searchParams.delete("q");
      }
      if (targetUrl.toString() !== sortToggle.href) {
        event.preventDefault();
        window.location.href = targetUrl.toString();
      }
    });
  }

  applyView(currentView);

  // --- 3. Modal de visualização (ícone de olho e clique no card) ---
  const previewDataEl = document.getElementById("cards-preview-data");
  let cardsPreviewMap = {};
  if (previewDataEl) {
    try {
      cardsPreviewMap = JSON.parse(previewDataEl.textContent || "{}");
    } catch {
      cardsPreviewMap = {};
    }
  }

  const previewModal = document.querySelector("[data-preview-modal]");
  const previewCard = previewModal ? previewModal.querySelector("[data-preview-card]") : null;
  const previewFrontFace = previewModal ? previewModal.querySelector('[data-preview-face="front"]') : null;
  const previewBackFace = previewModal ? previewModal.querySelector('[data-preview-face="back"]') : null;
  const previewTitles = previewModal ? Array.from(previewModal.querySelectorAll("[data-preview-card-title]")) : [];
  const previewFront = previewModal ? previewModal.querySelector("[data-preview-card-front]") : null;
  const previewBack = previewModal ? previewModal.querySelector("[data-preview-card-back]") : null;
  let lastPreviewTrigger = null;

  const setPreviewFace = (face, { instant = false } = {}) => {
    if (!previewCard) return;
    const isBack = face === "back";

    if (instant) {
      previewCard.dataset.instant = "true";
    }

    previewCard.dataset.face = isBack ? "back" : "front";
    previewCard.setAttribute("aria-pressed", String(isBack));

    if (previewFrontFace) previewFrontFace.setAttribute("aria-hidden", String(isBack));
    if (previewBackFace) previewBackFace.setAttribute("aria-hidden", String(!isBack));

    if (instant) {
      void previewCard.offsetWidth;
      delete previewCard.dataset.instant;
    }
  };

  if (previewCard) {
    const togglePreviewFace = () => {
      setPreviewFace(previewCard.dataset.face === "back" ? "front" : "back");
    };
    previewCard.addEventListener("click", togglePreviewFace);
    previewCard.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        togglePreviewFace();
      }
    });
  }

  const openPreviewFromElement = (trigger) => {
    const cardId = trigger.dataset.previewCardId;
    const cardData = cardId ? cardsPreviewMap[cardId] : null;
    if (!previewModal || !previewCard || !cardData) return;

    const bordered = String(Boolean(cardData.bordered));
    const borderRadius = `${Number(cardData.radius) || 0}px`;

    previewCard.dataset.instant = "true";

    if (previewFrontFace) {
      previewFrontFace.style.backgroundColor = cardData.frontColor;
      previewFrontFace.dataset.dark = String(Boolean(cardData.frontDark));
      previewFrontFace.dataset.bordered = bordered;
      previewFrontFace.style.borderRadius = borderRadius;
    }

    if (previewBackFace) {
      previewBackFace.style.backgroundColor = cardData.backColor;
      previewBackFace.dataset.dark = String(Boolean(cardData.backDark));
      previewBackFace.dataset.bordered = bordered;
      previewBackFace.style.borderRadius = borderRadius;
    }

    previewTitles.forEach((el) => {
      el.textContent = cardData.title;
    });
    if (previewFront) previewFront.textContent = cardData.front;
    if (previewBack) previewBack.textContent = cardData.back;

    lastPreviewTrigger = trigger;
    previewModal.hidden = false;
    setPreviewFace("front", { instant: true });
    previewCard.focus();
  };

  document.querySelectorAll("[data-preview-trigger]").forEach((trigger) => {
    trigger.addEventListener("click", () => openPreviewFromElement(trigger));
    if (trigger.tagName !== "BUTTON" && trigger.tagName !== "A") {
      trigger.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          openPreviewFromElement(trigger);
        }
      });
    }
  });

  // --- 4. Modal de confirmação de exclusão (ícone de lixeira) ---
  const deleteModal = document.querySelector("[data-delete-modal]");
  const deleteForm = deleteModal ? deleteModal.querySelector("[data-delete-form]") : null;
  const deleteName = deleteModal ? deleteModal.querySelector("[data-delete-modal-name]") : null;

  document.querySelectorAll("[data-delete-trigger]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (!deleteModal || !deleteForm) return;
      deleteForm.action = btn.dataset.deleteUrl;
      if (deleteName) deleteName.textContent = btn.dataset.deleteTitle;
      deleteModal.hidden = false;
    });
  });

  // Fechamento unificado de modais (botão X/Cancelar, clique no fundo ou tecla Escape).
  const closeModals = () => {
    const wasPreviewOpen = Boolean(previewModal && !previewModal.hidden);
    if (previewModal) previewModal.hidden = true;
    if (deleteModal) deleteModal.hidden = true;
    if (wasPreviewOpen && lastPreviewTrigger) {
      lastPreviewTrigger.focus();
      lastPreviewTrigger = null;
    }
  };

  [previewModal, deleteModal].filter(Boolean).forEach((modal) => {
    modal.addEventListener("click", (event) => {
      if (event.target === modal) closeModals();
    });
    modal.querySelectorAll("[data-modal-close]").forEach((btn) => {
      btn.addEventListener("click", closeModals);
    });
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      setMenuOpen(false);
      closeModals();
    }
  });
});
