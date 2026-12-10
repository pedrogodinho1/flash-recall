// Aplica o tema salvo antes da primeira pintura (script externo compatível com CSP script-src 'self').
(() => {
  try {
    if (localStorage.getItem("flash_recall_theme") === "dark") {
      document.documentElement.dataset.theme = "dark";
    }
  } catch {
    // Ignora falhas de acesso ao localStorage em modos restritos do navegador.
  }
})();
