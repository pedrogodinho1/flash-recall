// Controla o modal de confirmação de exclusão na listagem de exercícios de memorização.
document.addEventListener("DOMContentLoaded", () => {
  const modal = document.querySelector("[data-delete-exercise-modal]");
  if (!modal) return;

  const form = modal.querySelector("[data-delete-exercise-form]");
  const nameEl = modal.querySelector("[data-delete-exercise-name]");
  const closeBtns = Array.from(modal.querySelectorAll("[data-modal-close]"));
  let lastTrigger = null;

  const closeModal = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (lastTrigger) {
      lastTrigger.focus();
      lastTrigger = null;
    }
  };

  document.querySelectorAll("[data-delete-exercise-trigger]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (!form) return;
      form.action = btn.dataset.deleteUrl || "";
      if (nameEl) nameEl.textContent = btn.dataset.deleteName || "";
      lastTrigger = btn;
      modal.hidden = false;
      const cancelBtn = closeBtns[0];
      if (cancelBtn) cancelBtn.focus();
    });
  });

  closeBtns.forEach((btn) => btn.addEventListener("click", closeModal));

  modal.addEventListener("click", (event) => {
    if (event.target === modal) closeModal();
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeModal();
  });
});
