// Controla abertura/fechamento do menu lateral, criação de pasta, menu "..." e seletores Paper & Ink.
document.addEventListener("DOMContentLoaded", () => {
  const sidebar = document.querySelector("aside[data-sidebar]");
  const triggers = document.querySelectorAll("[data-sidebar-toggle]");
  const backdrop = document.querySelector("[data-sidebar-backdrop]");
  if (!sidebar || !triggers.length) return;

  const STORAGE_KEY = "flash_recall_sidebar_open";
  const desktopMq = window.matchMedia("(min-width: 1024px)");

  const applyState = (isOpen, persistDesktop = false) => {
    sidebar.dataset.open = String(isOpen);
    sidebar.setAttribute("aria-hidden", String(!isOpen));
    // Impede foco via teclado (Tab) nos links do menu quando ele está recolhido.
    sidebar.inert = !isOpen;

    triggers.forEach((btn) => {
      btn.setAttribute("aria-expanded", String(isOpen));
    });

    if (backdrop) {
      backdrop.hidden = desktopMq.matches || !isOpen;
    }

    // Bloqueia a rolagem da página por trás do drawer quando o menu lateral abre em telas menores.
    document.body.classList.toggle("overflow-hidden", !desktopMq.matches && isOpen);

    if (desktopMq.matches) {
      document.documentElement.dataset.sidebarState = isOpen ? "open" : "closed";
    }

    if (persistDesktop && desktopMq.matches) {
      try {
        localStorage.setItem(STORAGE_KEY, String(isOpen));
      } catch {
        // Segue aplicando na sessão atual mesmo sem armazenamento local disponível.
      }
    }

    if (!isOpen) {
      closeContextMenu();
    }
  };

  // --- Dados das pastas do menu lateral ---
  const foldersDataEl = document.getElementById("sidebar-folders-data");
  let sidebarFolders = [];
  if (foldersDataEl) {
    try {
      sidebarFolders = JSON.parse(foldersDataEl.textContent || "[]");
    } catch {
      sidebarFolders = [];
    }
  }
  const folderById = new Map(sidebarFolders.map((f) => [String(f.id), f]));

  const getSubtreeIds = (rootId) => {
    const blocked = new Set([String(rootId)]);
    let added = true;
    while (added) {
      added = false;
      sidebarFolders.forEach((f) => {
        if (f.parent_id !== null && blocked.has(String(f.parent_id)) && !blocked.has(String(f.id))) {
          blocked.add(String(f.id));
          added = true;
        }
      });
    }
    return blocked;
  };

  // --- Componente de dropdown customizado no padrão Paper & Ink (sem azul nativo do <select>) ---
  const openPaperSelects = new Set();

  const closeAllPaperSelects = (except = null) => {
    openPaperSelects.forEach((instance) => {
      if (instance !== except) instance.close();
    });
  };

  const createPaperSelect = (selectId) => {
    const container = document.querySelector(`[data-paper-select="${selectId}"]`);
    if (!container) return null;

    const hiddenInput = container.querySelector("[data-paper-select-value]");
    const trigger = container.querySelector("[data-paper-select-trigger]");
    const labelEl = container.querySelector("[data-paper-select-label]");
    const chevron = container.querySelector("[data-paper-select-chevron]");
    const listEl = container.querySelector("[data-paper-select-list]");
    if (!hiddenInput || !trigger || !labelEl || !listEl) return null;

    let options = [];

    const close = () => {
      listEl.hidden = true;
      trigger.setAttribute("aria-expanded", "false");
      if (chevron) chevron.classList.remove("rotate-180");
      openPaperSelects.delete(api);
    };

    const open = () => {
      if (trigger.disabled) return;
      closeAllPaperSelects(api);
      listEl.hidden = false;
      trigger.setAttribute("aria-expanded", "true");
      if (chevron) chevron.classList.add("rotate-180");
      openPaperSelects.add(api);
    };

    const renderList = () => {
      listEl.textContent = "";
      options.forEach((opt) => {
        const isSelected = String(hiddenInput.value) === String(opt.value);
        const btn = document.createElement("button");
        btn.type = "button";
        btn.setAttribute("role", "option");
        btn.setAttribute("aria-selected", String(isSelected));
        btn.className =
          "flex w-full cursor-pointer items-center justify-between gap-2 px-3.5 py-2 text-left text-sm text-ink transition-colors duration-150 hover:bg-subtle" +
          (isSelected ? " bg-subtle font-medium" : "");

        const textSpan = document.createElement("span");
        textSpan.className = "truncate";
        textSpan.textContent = opt.label;
        btn.appendChild(textSpan);

        if (isSelected) {
          const dot = document.createElement("span");
          dot.className = "shrink-0 text-xs text-ink";
          dot.textContent = "•";
          btn.appendChild(dot);
        }

        btn.addEventListener("click", (event) => {
          event.stopPropagation();
          hiddenInput.value = String(opt.value);
          labelEl.textContent = opt.label;
          renderList();
          close();
        });

        listEl.appendChild(btn);
      });
    };

    const setOptions = (items, initialValue) => {
      options = items;
      const match =
        items.find((item) => String(item.value) === String(initialValue)) || items[0] || null;
      hiddenInput.value = match ? String(match.value) : "";
      labelEl.textContent = match ? match.label : "";
      renderList();
    };

    const setDisabled = (disabled) => {
      trigger.disabled = disabled;
      hiddenInput.disabled = disabled;
      if (disabled) close();
    };

    trigger.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      if (listEl.hidden) {
        open();
      } else {
        close();
      }
    });

    const api = { container, setOptions, setDisabled, close, isOpen: () => !listEl.hidden };
    return api;
  };

  const newFolderParentSelect = createPaperSelect("new-folder-parent");
  const moveFolderSelect = createPaperSelect("move-folder-select");
  const deleteTargetSelect = createPaperSelect("delete-target-folder");

  const folderToOption = (folder) => ({
    value: String(folder.id),
    label: `${folder.depth ? "— ".repeat(folder.depth) : ""}${folder.name}`,
  });

  // --- Menu flutuante "..." das pastas ---
  const contextMenu = document.querySelector("[data-folder-context-menu]");
  const menuNameEl = contextMenu ? contextMenu.querySelector("[data-folder-menu-name]") : null;
  const viewLink = contextMenu ? contextMenu.querySelector("[data-folder-action-view]") : null;
  const nonDefaultGroup = contextMenu ? contextMenu.querySelector("[data-folder-non-default-actions]") : null;
  const renameBtn = contextMenu ? contextMenu.querySelector("[data-folder-action-rename]") : null;
  const moveSubBtn = contextMenu ? contextMenu.querySelector("[data-folder-action-move-sub]") : null;
  const makeRootForm = contextMenu ? contextMenu.querySelector("[data-folder-action-make-root-form]") : null;
  const deleteBtn = contextMenu ? contextMenu.querySelector("[data-folder-action-delete]") : null;

  let activeMenuFolder = null;
  let activeMenuTrigger = null;

  function closeContextMenu() {
    if (!contextMenu) return;
    contextMenu.hidden = true;
    if (activeMenuTrigger) {
      activeMenuTrigger.setAttribute("aria-expanded", "false");
    }
    activeMenuTrigger = null;
  }

  const openContextMenu = (trigger, folder) => {
    if (!contextMenu) return;

    if (!contextMenu.hidden && activeMenuTrigger === trigger) {
      closeContextMenu();
      return;
    }

    if (activeMenuTrigger) {
      activeMenuTrigger.setAttribute("aria-expanded", "false");
    }

    activeMenuFolder = folder;
    activeMenuTrigger = trigger;
    trigger.setAttribute("aria-expanded", "true");

    if (menuNameEl) menuNameEl.textContent = folder.name;
    if (viewLink) viewLink.href = `/?folder=${encodeURIComponent(folder.id)}`;

    if (nonDefaultGroup) {
      nonDefaultGroup.hidden = Boolean(folder.is_default);
    }

    if (!folder.is_default) {
      const blockedIds = getSubtreeIds(folder.id);
      const validTargets = sidebarFolders.filter(
        (candidate) =>
          !blockedIds.has(String(candidate.id)) &&
          String(candidate.id) !== String(folder.parent_id)
      );

      if (moveSubBtn) {
        moveSubBtn.hidden = validTargets.length === 0;
      }

      if (makeRootForm) {
        const hasParent = folder.parent_id !== null && folder.parent_id !== undefined;
        makeRootForm.hidden = !hasParent;
        makeRootForm.action = `/folders/${encodeURIComponent(folder.id)}/move`;
      }
    }

    // Exibe fora da tela para medir largura/altura reais e posicionar sem corte na viewport.
    contextMenu.style.top = "0px";
    contextMenu.style.left = "0px";
    contextMenu.hidden = false;

    const rect = trigger.getBoundingClientRect();
    const menuRect = contextMenu.getBoundingClientRect();
    const padding = 12;

    let left = rect.right + 6;
    if (left + menuRect.width > window.innerWidth - padding) {
      left = Math.max(padding, rect.left - menuRect.width - 6);
    }

    let top = rect.top;
    if (top + menuRect.height > window.innerHeight - padding) {
      top = Math.max(padding, window.innerHeight - menuRect.height - padding);
    }

    contextMenu.style.left = `${left}px`;
    contextMenu.style.top = `${top}px`;
  };

  document.querySelectorAll("[data-folder-menu-trigger]").forEach((btn) => {
    btn.addEventListener("click", (event) => {
      event.stopPropagation();
      const folder = folderById.get(String(btn.dataset.folderId));
      if (!folder) return;
      openContextMenu(btn, folder);
    });
  });

  // --- Modais de Nova Pasta, Renomear, Mover e Excluir ---
  const newFolderModal = document.querySelector("[data-new-folder-modal]");
  const newFolderTriggers = document.querySelectorAll("[data-new-folder-trigger]");
  const newFolderInput = document.getElementById("new-folder-name");

  const renameModal = document.querySelector("[data-rename-folder-modal]");
  const renameForm = renameModal ? renameModal.querySelector("[data-rename-folder-form]") : null;
  const renameInput = document.getElementById("rename-folder-input");

  const moveModal = document.querySelector("[data-move-folder-modal]");
  const moveForm = moveModal ? moveModal.querySelector("[data-move-folder-form]") : null;
  const moveNameEl = moveModal ? moveModal.querySelector("[data-move-folder-name]") : null;

  const deleteModal = document.querySelector("[data-delete-folder-modal]");
  const deleteForm = deleteModal ? deleteModal.querySelector("[data-delete-folder-form]") : null;
  const deleteNameEl = deleteModal ? deleteModal.querySelector("[data-delete-folder-name]") : null;
  const deleteNameWithCardsEl = deleteModal
    ? deleteModal.querySelector("[data-delete-folder-name-with-cards]")
    : null;
  const deleteEmptyMsg = deleteModal ? deleteModal.querySelector("[data-delete-folder-empty-msg]") : null;
  const deleteCardsSection = deleteModal
    ? deleteModal.querySelector("[data-delete-folder-cards-section]")
    : null;
  const deleteCardCountEl = deleteModal
    ? deleteModal.querySelector("[data-delete-folder-card-count]")
    : null;
  const deleteTargetWrapper = deleteModal
    ? deleteModal.querySelector("[data-delete-target-wrapper]")
    : null;
  const deleteActionRadios = deleteModal
    ? Array.from(deleteModal.querySelectorAll("[data-delete-card-action]"))
    : [];

  const syncDeleteTargetState = () => {
    const selectedAction = deleteActionRadios.find((r) => r.checked)?.value || "move";
    const isMoving = selectedAction === "move";
    if (deleteTargetWrapper) deleteTargetWrapper.hidden = !isMoving;
    if (deleteTargetSelect) deleteTargetSelect.setDisabled(!isMoving);
  };

  deleteActionRadios.forEach((radio) => {
    radio.addEventListener("change", syncDeleteTargetState);
  });

  const allModals = [newFolderModal, renameModal, moveModal, deleteModal].filter(Boolean);

  const closeAllFolderModals = () => {
    closeAllPaperSelects();
    allModals.forEach((modal) => {
      modal.hidden = true;
    });
  };

  if (newFolderModal && newFolderTriggers.length) {
    newFolderTriggers.forEach((btn) => {
      btn.addEventListener("click", () => {
        closeContextMenu();
        if (newFolderParentSelect) {
          newFolderParentSelect.setOptions(
            [{ value: "", label: "Nenhuma (pasta raiz)" }, ...sidebarFolders.map(folderToOption)],
            ""
          );
        }
        newFolderModal.hidden = false;
        if (newFolderInput) {
          newFolderInput.value = "";
          newFolderInput.focus();
        }
      });
    });
    newFolderModal.querySelectorAll("[data-new-folder-close]").forEach((btn) => {
      btn.addEventListener("click", closeAllFolderModals);
    });
  }

  if (renameBtn && renameModal && renameForm && renameInput) {
    renameBtn.addEventListener("click", () => {
      if (!activeMenuFolder) return;
      renameForm.action = `/folders/${encodeURIComponent(activeMenuFolder.id)}/rename`;
      renameInput.value = activeMenuFolder.name;
      closeContextMenu();
      renameModal.hidden = false;
      renameInput.focus();
      renameInput.select();
    });
  }

  if (moveSubBtn && moveModal && moveForm && moveFolderSelect) {
    moveSubBtn.addEventListener("click", () => {
      if (!activeMenuFolder) return;
      const blockedIds = getSubtreeIds(activeMenuFolder.id);
      const validTargets = sidebarFolders.filter(
        (candidate) =>
          !blockedIds.has(String(candidate.id)) &&
          String(candidate.id) !== String(activeMenuFolder.parent_id)
      );

      moveFolderSelect.setOptions(validTargets.map(folderToOption), validTargets[0]?.id);
      moveForm.action = `/folders/${encodeURIComponent(activeMenuFolder.id)}/move`;
      if (moveNameEl) moveNameEl.textContent = activeMenuFolder.name;
      closeContextMenu();
      moveModal.hidden = false;
    });
  }

  if (deleteBtn && deleteModal && deleteForm) {
    deleteBtn.addEventListener("click", () => {
      if (!activeMenuFolder) return;
      deleteForm.action = `/folders/${encodeURIComponent(activeMenuFolder.id)}/delete`;

      const totalCards = Number(activeMenuFolder.subtree_card_count ?? activeMenuFolder.card_count) || 0;
      const hasCards = totalCards > 0;

      if (deleteNameEl) deleteNameEl.textContent = activeMenuFolder.name;
      if (deleteNameWithCardsEl) deleteNameWithCardsEl.textContent = activeMenuFolder.name;
      if (deleteEmptyMsg) deleteEmptyMsg.hidden = hasCards;
      if (deleteCardsSection) deleteCardsSection.hidden = !hasCards;

      if (hasCards) {
        if (deleteCardCountEl) {
          deleteCardCountEl.textContent =
            totalCards === 1 ? "1 flashcard" : `${totalCards} flashcards`;
        }

        // Preenche as pastas de destino válidas (exclui a própria pasta e suas subpastas).
        if (deleteTargetSelect) {
          const blockedIds = getSubtreeIds(activeMenuFolder.id);
          const validTargets = sidebarFolders.filter(
            (candidate) => !blockedIds.has(String(candidate.id))
          );
          deleteTargetSelect.setOptions(validTargets.map(folderToOption), validTargets[0]?.id);
        }

        // Inicia sempre na opção segura ("move" para Principal).
        deleteActionRadios.forEach((radio) => {
          radio.checked = radio.value === "move";
        });
        syncDeleteTargetState();
      } else if (deleteTargetSelect) {
        deleteTargetSelect.setDisabled(true);
      }

      closeContextMenu();
      deleteModal.hidden = false;
    });
  }

  allModals.forEach((modal) => {
    modal.addEventListener("click", (event) => {
      if (event.target === modal) closeAllFolderModals();
    });
    modal.querySelectorAll("[data-folder-modal-close]").forEach((btn) => {
      btn.addEventListener("click", closeAllFolderModals);
    });
  });

  // --- Inicialização e eventos globais ---
  const initForViewport = () => {
    if (desktopMq.matches) {
      let saved = null;
      try {
        saved = localStorage.getItem(STORAGE_KEY);
      } catch {
        saved = null;
      }
      applyState(saved !== "false", false);
    } else {
      applyState(false, false);
    }
  };

  initForViewport();
  // Força layout do estado inicial antes de habilitar as transições CSS (elimina animação ao recarregar).
  void sidebar.offsetWidth;
  document.documentElement.dataset.sidebarReady = "true";
  desktopMq.addEventListener("change", initForViewport);

  triggers.forEach((btn) => {
    btn.addEventListener("click", () => {
      const isOpen = sidebar.dataset.open === "true";
      applyState(!isOpen, true);
    });
  });

  if (backdrop) {
    backdrop.addEventListener("click", () => applyState(false, false));
  }

  document.addEventListener("click", (event) => {
    if (contextMenu && !contextMenu.hidden && !contextMenu.contains(event.target)) {
      closeContextMenu();
    }
    openPaperSelects.forEach((instance) => {
      if (!instance.container.contains(event.target)) {
        instance.close();
      }
    });
  });

  window.addEventListener("resize", () => {
    closeContextMenu();
    closeAllPaperSelects();
  });

  const sidebarScroller = sidebar.querySelector(".overflow-y-auto");
  if (sidebarScroller) {
    sidebarScroller.addEventListener("scroll", closeContextMenu, { passive: true });
  }

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      if (openPaperSelects.size > 0) {
        closeAllPaperSelects();
        return;
      }
      if (contextMenu && !contextMenu.hidden) {
        closeContextMenu();
        return;
      }
      if (allModals.some((modal) => !modal.hidden)) {
        closeAllFolderModals();
        return;
      }
      if (!desktopMq.matches && sidebar.dataset.open === "true") {
        applyState(false, false);
      }
    }
  });
});
