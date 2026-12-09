// Permite virar os flashcards exibidos na home (frente <-> verso) com clique ou teclado.
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-study-card]").forEach((card) => {
    const flip = () => {
      const showingBack = card.dataset.face === "back";
      const nextFace = showingBack ? "front" : "back";
      card.dataset.face = nextFace;
      card.setAttribute("aria-pressed", String(nextFace === "back"));

      const bg = card.dataset[nextFace === "back" ? "backColor" : "frontColor"];
      const dark = card.dataset[nextFace === "back" ? "backDark" : "frontDark"];
      card.style.backgroundColor = bg;
      card.dataset.dark = dark;

      const frontEl = card.querySelector("[data-face-front]");
      const backEl = card.querySelector("[data-face-back]");
      const labelEl = card.querySelector("[data-face-label]");
      if (frontEl) frontEl.hidden = nextFace === "back";
      if (backEl) backEl.hidden = nextFace === "front";
      if (labelEl) labelEl.textContent = nextFace === "back" ? "Verso" : "Frente";
    };

    card.addEventListener("click", flip);
    card.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        flip();
      }
    });
  });
});
