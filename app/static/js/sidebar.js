// Controla abertura e fechamento do menu lateral (recolhível no desktop e drawer no mobile).
document.addEventListener("DOMContentLoaded", () => {
  const sidebar = document.querySelector("[data-sidebar]");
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

    if (persistDesktop && desktopMq.matches) {
      localStorage.setItem(STORAGE_KEY, String(isOpen));
    }
  };

  // No desktop, respeita a última preferência salva (padrão: aberto); no mobile, inicia fechado.
  const initForViewport = () => {
    if (desktopMq.matches) {
      const saved = localStorage.getItem(STORAGE_KEY);
      applyState(saved !== "false", false);
    } else {
      applyState(false, false);
    }
  };

  initForViewport();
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

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !desktopMq.matches && sidebar.dataset.open === "true") {
      applyState(false, false);
    }
  });
});
