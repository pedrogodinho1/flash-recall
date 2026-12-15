// Aplica tema e estado da barra lateral salvos antes da primeira pintura (compatível com CSP script-src 'self').
(() => {
  try {
    if (localStorage.getItem("flash_recall_theme") === "dark") {
      document.documentElement.dataset.theme = "dark";
    }
    if (localStorage.getItem("flash_recall_sidebar_open") === "false") {
      document.documentElement.dataset.sidebarState = "closed";
    }
  } catch {
    // Ignora falhas de acesso ao localStorage em modos restritos do navegador.
  }
})();
