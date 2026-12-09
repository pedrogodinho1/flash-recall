// Controla o fechamento automático (10s) e manual (botão X) dos avisos flash com saída para cima.
document.addEventListener("DOMContentLoaded", () => {
  const stack = document.querySelector("[data-flash-stack]");
  if (!stack) return;

  const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  stack.querySelectorAll("[data-flash-alert]").forEach((alertEl) => {
    let dismissed = false;
    const duration = Number(alertEl.getAttribute("data-auto-dismiss")) || 10000;
    const closeBtn = alertEl.querySelector("[data-flash-close]");

    const removeIfEmpty = () => {
      alertEl.remove();
      if (!stack.querySelector("[data-flash-alert]")) {
        stack.remove();
      }
    };

    const dismiss = () => {
      if (dismissed) return;
      dismissed = true;
      window.clearTimeout(timerId);

      if (prefersReducedMotion) {
        removeIfEmpty();
        return;
      }

      // Fixa a altura atual antes de animar para 0, evitando salto brusco no conteúdo abaixo.
      alertEl.style.maxHeight = `${alertEl.scrollHeight}px`;
      void alertEl.offsetHeight;
      alertEl.classList.add("is-leaving");

      window.setTimeout(removeIfEmpty, 280);
    };

    const timerId = window.setTimeout(dismiss, duration);

    if (closeBtn) {
      closeBtn.addEventListener("click", dismiss);
    }
  });
});
