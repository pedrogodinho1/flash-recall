// Combobox pesquisável de pastas no formulário de card, com criação rápida ("Criar pasta [nome]").
document.addEventListener("DOMContentLoaded", () => {
  const root = document.querySelector("[data-folder-combobox]");
  const dataEl = document.getElementById("folders-combobox-data");
  if (!root || !dataEl) return;

  let folders = [];
  try {
    folders = JSON.parse(dataEl.textContent || "[]");
  } catch {
    folders = [];
  }

  const hiddenId = root.querySelector("[data-folder-id]");
  const searchInput = root.querySelector("[data-folder-search]");
  const dropdown = root.querySelector("[data-folder-dropdown]");
  const optionsBox = root.querySelector("[data-folder-options]");
  const createBtn = root.querySelector("[data-folder-create-option]");
  const createLabel = root.querySelector("[data-folder-create-label]");
  const feedbackEl = root.querySelector("[data-folder-feedback]");
  const createUrl = root.getAttribute("data-create-url");
  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";

  if (!hiddenId || !searchInput || !dropdown || !optionsBox) return;

  const normalize = (value) =>
    (value || "")
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .trim();

  const findSelected = () =>
    folders.find((f) => String(f.id) === String(hiddenId.value)) || folders[0] || null;

  let selectedFolder = findSelected();
  if (selectedFolder) {
    hiddenId.value = String(selectedFolder.id);
    searchInput.value = selectedFolder.name;
  }

  const makeFolderIcon = () => {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "2");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("class", "lucide lucide-folder h-4 w-4 shrink-0 text-ink-muted");
    const path = document.createElementNS(ns, "path");
    path.setAttribute(
      "d",
      "M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"
    );
    svg.appendChild(path);
    return svg;
  };

  const setOpen = (open) => {
    dropdown.hidden = !open;
    searchInput.setAttribute("aria-expanded", String(open));
  };

  const showFeedback = (msg) => {
    if (!feedbackEl) return;
    feedbackEl.textContent = msg || "";
    feedbackEl.hidden = !msg;
  };

  const selectFolder = (folder) => {
    selectedFolder = folder;
    hiddenId.value = String(folder.id);
    searchInput.value = folder.name;
    showFeedback("");
    setOpen(false);
  };

  const renderOptions = (query) => {
    const rawQuery = (query || "").trim();
    const normQuery = normalize(rawQuery);
    optionsBox.textContent = "";

    const matches = folders.filter((f) => !normQuery || normalize(f.name).includes(normQuery));
    const exactMatch = folders.some((f) => normalize(f.name) === normQuery);

    matches.forEach((folder) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.setAttribute("role", "option");
      const isSelected = selectedFolder && String(folder.id) === String(selectedFolder.id);
      btn.setAttribute("aria-selected", String(Boolean(isSelected)));
      btn.className =
        "flex w-full cursor-pointer items-center justify-between gap-2 px-3.5 py-2 text-left text-sm text-ink transition-colors duration-150 hover:bg-subtle";

      const left = document.createElement("span");
      left.className = "flex min-w-0 items-center gap-2.5";
      left.appendChild(makeFolderIcon());

      const label = document.createElement("span");
      label.className = "truncate";
      const prefix = folder.depth ? `${"— ".repeat(folder.depth)}` : "";
      label.textContent = `${prefix}${folder.name}`;
      left.appendChild(label);
      btn.appendChild(left);

      if (isSelected) {
        const dot = document.createElement("span");
        dot.className = "text-xs font-medium text-ink";
        dot.textContent = "•";
        btn.appendChild(dot);
      }

      btn.addEventListener("mousedown", (event) => {
        // Evita blur do input antes de registrar o clique na opção.
        event.preventDefault();
        selectFolder(folder);
      });

      optionsBox.appendChild(btn);
    });

    if (createBtn && createLabel) {
      if (rawQuery && !exactMatch) {
        createLabel.textContent = `Criar pasta "${rawQuery}"`;
        createBtn.dataset.pendingName = rawQuery;
        createBtn.hidden = false;
      } else {
        createBtn.hidden = true;
        delete createBtn.dataset.pendingName;
      }
    }
  };

  // Adiciona o atalho visual na barra lateral; as ações completas "..." carregam na próxima navegação.
  const appendToSidebar = (folder) => {
    const sidebarList = document.querySelector("[data-sidebar-folder-list]");
    if (!sidebarList) return;
    const li = document.createElement("li");
    const link = document.createElement("a");
    link.href = `/?folder=${encodeURIComponent(folder.id)}`;
    link.style.paddingLeft = "0.75rem";
    link.className =
      "flex items-center justify-between gap-2 rounded-sm py-2 pr-3 text-sm font-medium text-ink transition-colors duration-150 hover:bg-sidebar-hover";

    const left = document.createElement("span");
    left.className = "flex min-w-0 items-center gap-2.5";
    left.appendChild(makeFolderIcon());

    const nameSpan = document.createElement("span");
    nameSpan.className = "truncate";
    nameSpan.textContent = folder.name;
    left.appendChild(nameSpan);

    const countSpan = document.createElement("span");
    countSpan.className = "shrink-0 font-mono text-[11px] opacity-65";
    countSpan.textContent = "0";

    link.appendChild(left);
    link.appendChild(countSpan);
    li.appendChild(link);
    sidebarList.appendChild(li);
  };

  const createFolderNow = async (name) => {
    if (!createUrl || !name) return;
    showFeedback("");
    createBtn.disabled = true;

    try {
      const response = await fetch(createUrl, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
          "X-CSRFToken": csrfToken,
        },
        body: JSON.stringify({ name }),
      });

      const data = await response.json();
      if (!response.ok) {
        showFeedback(data.error || "Não foi possível criar a pasta.");
        return;
      }

      const created = {
        id: data.folder.id,
        name: data.folder.name,
        parent_id: data.folder.parent_id,
        depth: 0,
        card_count: 0,
        is_default: false,
      };
      folders.push(created);
      appendToSidebar(created);
      selectFolder(created);
    } catch {
      showFeedback("Erro de conexão ao criar a pasta.");
    } finally {
      createBtn.disabled = false;
    }
  };

  searchInput.addEventListener("focus", () => {
    renderOptions("");
    setOpen(true);
    searchInput.select();
  });

  searchInput.addEventListener("input", () => {
    renderOptions(searchInput.value);
    setOpen(true);
  });

  searchInput.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      if (selectedFolder) searchInput.value = selectedFolder.name;
      setOpen(false);
    } else if (event.key === "Enter" && !dropdown.hidden && createBtn && !createBtn.hidden) {
      event.preventDefault();
      createFolderNow(createBtn.dataset.pendingName);
    }
  });

  if (createBtn) {
    createBtn.addEventListener("mousedown", (event) => {
      event.preventDefault();
      createFolderNow(createBtn.dataset.pendingName);
    });
  }

  document.addEventListener("click", (event) => {
    if (!dropdown.hidden && !root.contains(event.target)) {
      if (selectedFolder) searchInput.value = selectedFolder.name;
      setOpen(false);
    }
  });
});
