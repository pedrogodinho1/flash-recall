// Controla os botões de mostrar/ocultar senha ligados via data-password-toggle="<input-id>".
document.addEventListener("DOMContentLoaded", () => {
  const toggles = document.querySelectorAll("[data-password-toggle]");

  toggles.forEach((button) => {
    const inputId = button.getAttribute("data-password-toggle");
    const input = document.getElementById(inputId);
    if (!input) return;

    button.addEventListener("click", () => {
      const willShow = input.type === "password";
      input.type = willShow ? "text" : "password";
      button.dataset.visible = String(willShow);
      button.setAttribute("aria-pressed", String(willShow));
      button.setAttribute("aria-label", willShow ? "Ocultar senha" : "Mostrar senha");
    });
  });
});
