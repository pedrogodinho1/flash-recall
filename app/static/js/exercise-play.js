// Controla a rodada do exercício de memorização: embaralhamento, resposta até 200 caracteres, giro 3D e reinício.
document.addEventListener("DOMContentLoaded", () => {
  const player = document.querySelector("[data-exercise-player]");
  const dataEl = document.getElementById("exercise-cards-data");
  if (!player || !dataEl) return;

  let sourceCards = [];
  try {
    const parsed = JSON.parse(dataEl.textContent || "[]");
    if (Array.isArray(parsed)) sourceCards = parsed;
  } catch {
    sourceCards = [];
  }
  if (!sourceCards.length) return;

  const maxAnswerLength = Math.max(1, Number(player.dataset.maxAnswerLength) || 200);

  const stageEl = player.querySelector("[data-exercise-stage]");
  const completeEl = player.querySelector("[data-exercise-complete]");
  const progressEl = player.querySelector("[data-exercise-progress]");
  const progressBarEl = player.querySelector("[data-exercise-progress-bar]");
  const totalCountEl = player.querySelector("[data-exercise-total-count]");

  const cardEl = player.querySelector("[data-exercise-card]");
  const frontFaceEl = player.querySelector('[data-exercise-face="front"]');
  const backFaceEl = player.querySelector('[data-exercise-face="back"]');
  const titleEls = Array.from(player.querySelectorAll("[data-exercise-card-title]"));
  const frontTextEl = player.querySelector("[data-exercise-card-front]");
  const backTextEl = player.querySelector("[data-exercise-card-back]");

  const answerInput = player.querySelector("[data-exercise-answer]");
  const answerCounter = player.querySelector("[data-answer-counter]");
  const answerHint = player.querySelector("[data-answer-hint]");
  const verifyBtn = player.querySelector("[data-exercise-verify]");
  const nextBtn = player.querySelector("[data-exercise-next]");
  const restartBtn = player.querySelector("[data-exercise-restart]");

  let roundCards = [];
  let currentIndex = 0;
  let isRevealed = false;

  // Embaralhamento Fisher-Yates para evitar que o usuário decore a ordem fixa dos cards.
  const shuffleCards = (items) => {
    const copy = items.slice();
    for (let i = copy.length - 1; i > 0; i -= 1) {
      const j = Math.floor(Math.random() * (i + 1));
      const tmp = copy[i];
      copy[i] = copy[j];
      copy[j] = tmp;
    }
    return copy;
  };

  const setCardFace = (face, { instant = false } = {}) => {
    if (!cardEl) return;
    const isBack = face === "back";

    if (instant) {
      cardEl.dataset.instant = "true";
    }

    cardEl.dataset.face = isBack ? "back" : "front";
    if (frontFaceEl) frontFaceEl.setAttribute("aria-hidden", String(isBack));
    if (backFaceEl) backFaceEl.setAttribute("aria-hidden", String(!isBack));

    if (instant) {
      void cardEl.offsetWidth;
      delete cardEl.dataset.instant;
    }
  };

  const syncAnswerState = () => {
    if (!answerInput) return;

    // Garante limite estrito de 200 caracteres mesmo em colagens de texto.
    if (answerInput.value.length > maxAnswerLength) {
      answerInput.value = answerInput.value.slice(0, maxAnswerLength);
    }

    const len = answerInput.value.length;
    if (answerCounter) {
      answerCounter.textContent = `${len}/${maxAnswerLength}`;
      answerCounter.classList.toggle("text-danger", len >= maxAnswerLength);
    }

    if (verifyBtn && !isRevealed) {
      // Não valida o conteúdo da resposta: libera o botão assim que o usuário digita algo.
      verifyBtn.disabled = answerInput.value.trim().length === 0;
    }
  };

  const renderCurrentCard = () => {
    const cardData = roundCards[currentIndex];
    if (!cardData || !cardEl) return;

    isRevealed = false;

    const total = roundCards.length;
    const position = currentIndex + 1;

    if (progressEl) {
      progressEl.textContent = `Card ${position} de ${total}`;
    }
    if (progressBarEl) {
      progressBarEl.style.width = `${(position / total) * 100}%`;
    }

    // Troca o card instantaneamente na frente para nunca exibir um relance do verso do próximo card.
    cardEl.dataset.instant = "true";

    const bordered = String(Boolean(cardData.bordered));
    const borderRadius = `${Number(cardData.radius) || 0}px`;

    if (frontFaceEl) {
      frontFaceEl.style.backgroundColor = cardData.frontColor;
      frontFaceEl.dataset.dark = String(Boolean(cardData.frontDark));
      frontFaceEl.dataset.bordered = bordered;
      frontFaceEl.style.borderRadius = borderRadius;
    }

    if (backFaceEl) {
      backFaceEl.style.backgroundColor = cardData.backColor;
      backFaceEl.dataset.dark = String(Boolean(cardData.backDark));
      backFaceEl.dataset.bordered = bordered;
      backFaceEl.style.borderRadius = borderRadius;
    }

    titleEls.forEach((el) => {
      el.textContent = cardData.title;
    });
    if (frontTextEl) frontTextEl.textContent = cardData.front;
    if (backTextEl) backTextEl.textContent = cardData.back;

    setCardFace("front", { instant: true });

    if (answerInput) {
      answerInput.readOnly = false;
      answerInput.value = "";
      answerInput.focus();
    }

    if (answerHint) {
      answerHint.textContent = "Digite sua resposta para liberar o verso do card.";
    }

    if (verifyBtn) {
      verifyBtn.hidden = false;
      verifyBtn.disabled = true;
    }

    if (nextBtn) {
      nextBtn.hidden = true;
      nextBtn.textContent = position === total ? "Finalizar rodada" : "Próximo card";
    }

    syncAnswerState();
  };

  const revealAnswer = () => {
    if (isRevealed || !answerInput) return;
    if (answerInput.value.trim().length === 0) return;

    isRevealed = true;
    answerInput.readOnly = true;

    // Aciona a animação 3D vertical padrão do card para mostrar o verso.
    setCardFace("back", { instant: false });

    if (answerHint) {
      answerHint.textContent = "Compare sua resposta com o verso do card.";
    }
    if (verifyBtn) {
      verifyBtn.hidden = true;
    }
    if (nextBtn) {
      nextBtn.hidden = false;
      nextBtn.focus();
    }
  };

  const finishRound = () => {
    if (stageEl) stageEl.hidden = true;
    if (completeEl) completeEl.hidden = false;
    if (totalCountEl) totalCountEl.textContent = String(roundCards.length);
    if (restartBtn) restartBtn.focus();
  };

  const startRound = () => {
    roundCards = shuffleCards(sourceCards);
    currentIndex = 0;
    if (completeEl) completeEl.hidden = true;
    if (stageEl) stageEl.hidden = false;
    renderCurrentCard();
  };

  if (answerInput) {
    answerInput.addEventListener("input", syncAnswerState);
    // Atalho Ctrl+Enter / Cmd+Enter para acionar "Verificar resposta" sem tirar as mãos do teclado.
    answerInput.addEventListener("keydown", (event) => {
      if ((event.ctrlKey || event.metaKey) && event.key === "Enter" && !isRevealed) {
        if (answerInput.value.trim().length > 0) {
          event.preventDefault();
          revealAnswer();
        }
      }
    });
  }

  if (verifyBtn) {
    verifyBtn.addEventListener("click", revealAnswer);
  }

  if (nextBtn) {
    nextBtn.addEventListener("click", () => {
      if (!isRevealed) return;
      if (currentIndex + 1 < roundCards.length) {
        currentIndex += 1;
        renderCurrentCard();
      } else {
        finishRound();
      }
    });
  }

  if (restartBtn) {
    restartBtn.addEventListener("click", startRound);
  }

  startRound();
});
