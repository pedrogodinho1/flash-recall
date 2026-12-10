// Controla o switch de modo claro/escuro na base do menu lateral e persiste no localStorage.
document.addEventListener("DOMContentLoaded", () => {
  const switches = document.querySelectorAll("[data-theme-toggle]");
  if (!switches.length) return;

  const STORAGE_KEY = "flash_recall_theme";

  const syncUI = (theme) => {
    const isDark = theme === "dark";
    document.documentElement.dataset.theme = theme;
    switches.forEach((btn) => {
      btn.setAttribute("aria-checked", String(isDark));
      btn.setAttribute(
        "title",
        isDark ? "Modo escuro ativo (clique para modo claro)" : "Modo claro ativo (clique para modo escuro)"
      );
    });
  };

  const initialTheme = document.documentElement.dataset.theme === "dark" ? "dark" : "light";
  syncUI(initialTheme);

  switches.forEach((btn) => {
    btn.addEventListener("click", () => {
      const nextTheme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      try {
        localStorage.setItem(STORAGE_KEY, nextTheme);
      } catch {
        // Segue aplicando na sessão atual mesmo sem armazenamento local disponível.
      }
      syncUI(nextTheme);
    });
  });
});
