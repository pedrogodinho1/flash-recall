// Controla o submenu "Conta" na navbar (clique, clique fora e tecla Escape).
document.addEventListener("DOMContentLoaded", () => {
  const container = document.querySelector("[data-account-menu]");
  if (!container) return;

  const trigger = container.querySelector("[data-account-menu-trigger]");
  const panel = container.querySelector("[data-account-menu-panel]");
  const chevron = container.querySelector("[data-account-menu-chevron]");
  if (!trigger || !panel) return;

  const setOpen = (isOpen) => {
    panel.hidden = !isOpen;
    trigger.setAttribute("aria-expanded", String(isOpen));
    if (chevron) {
      chevron.classList.toggle("rotate-180", isOpen);
    }
  };

  trigger.addEventListener("click", (event) => {
    event.stopPropagation();
    setOpen(panel.hidden);
  });

  document.addEventListener("click", (event) => {
    if (!panel.hidden && !container.contains(event.target)) {
      setOpen(false);
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !panel.hidden) {
      setOpen(false);
      trigger.focus();
    }
  });

  panel.querySelectorAll('[role="menuitem"]').forEach((item) => {
    item.addEventListener("click", () => setOpen(false));
  });
});
