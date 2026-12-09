// Controla a seleção de cores (paleta fixa + bolinha de hex personalizado) na criação de flashcards.
document.addEventListener("DOMContentLoaded", () => {
  const HEX_RE = /^#[0-9A-Fa-f]{6}$/;

  const isDarkHex = (hex) => {
    if (!HEX_RE.test(hex)) return false;
    const r = parseInt(hex.slice(1, 3), 16);
    const g = parseInt(hex.slice(3, 5), 16);
    const b = parseInt(hex.slice(5, 7), 16);
    return 0.299 * r + 0.587 * g + 0.114 * b < 140;
  };

  const normalizeHex = (value) => {
    let raw = (value || "").trim().toUpperCase();
    if (raw.length === 6 && !raw.startsWith("#")) {
      raw = `#${raw}`;
    }
    return HEX_RE.test(raw) ? raw : null;
  };

  document.querySelectorAll("[data-color-picker]").forEach((picker) => {
    const targetId = picker.getAttribute("data-color-picker");
    const cardEl = document.getElementById(targetId);
    const hiddenInput = picker.querySelector("[data-color-value]");
    const readout = picker.querySelector("[data-color-readout]");
    const presetButtons = Array.from(picker.querySelectorAll("[data-swatch-hex]"));
    const customBtn = picker.querySelector("[data-hex-trigger]");
    const customPanel = picker.querySelector("[data-hex-panel]");
    const hexInput = picker.querySelector("[data-hex-input]");
    const nativeInput = picker.querySelector("[data-hex-native]");
    const hexFeedback = picker.querySelector("[data-hex-feedback]");

    if (!cardEl || !hiddenInput) return;

    const presetSet = new Set(
      presetButtons.map((btn) => btn.getAttribute("data-swatch-hex").toUpperCase())
    );

    const applyColor = (hex) => {
      const upper = hex.toUpperCase();
      hiddenInput.value = upper;
      cardEl.style.backgroundColor = upper;
      cardEl.dataset.dark = String(isDarkHex(upper));

      if (readout) {
        readout.textContent = upper;
      }

      const isPreset = presetSet.has(upper);
      presetButtons.forEach((btn) => {
        const active = btn.getAttribute("data-swatch-hex").toUpperCase() === upper;
        btn.setAttribute("aria-pressed", String(active));
        const check = btn.querySelector("[data-swatch-check]");
        if (check) check.classList.toggle("hidden", !active);
      });

      if (customBtn) {
        customBtn.setAttribute("aria-pressed", String(!isPreset));
        if (!isPreset) {
          customBtn.style.backgroundColor = upper;
          customBtn.style.color = isDarkHex(upper) ? "#F6F2E9" : "#232220";
        } else {
          customBtn.style.backgroundColor = "";
          customBtn.style.color = "";
        }
      }

      if (hexInput && document.activeElement !== hexInput) {
        hexInput.value = upper;
      }
      if (nativeInput) {
        nativeInput.value = upper;
      }
      if (hexFeedback) {
        hexFeedback.textContent = "Digite um hex (#RRGGBB) ou escolha na paleta.";
        hexFeedback.classList.remove("text-danger");
      }
    };

    // Estado inicial sincronizado com o valor vindo do servidor (ou padrão #FAF7F0).
    applyColor(normalizeHex(hiddenInput.value) || "#FAF7F0");

    presetButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        applyColor(btn.getAttribute("data-swatch-hex"));
        if (customPanel) customPanel.hidden = true;
      });
    });

    if (customBtn && customPanel) {
      customBtn.addEventListener("click", () => {
        const willOpen = customPanel.hidden;
        customPanel.hidden = !willOpen;
        if (willOpen && hexInput) {
          hexInput.focus();
          hexInput.select();
        }
      });
    }

    if (nativeInput) {
      nativeInput.addEventListener("input", () => {
        applyColor(nativeInput.value);
      });
    }

      if (hexInput) {
      hexInput.addEventListener("input", () => {
        const valid = normalizeHex(hexInput.value);
        if (valid) {
          applyColor(valid);
        } else if (hexFeedback) {
          hexFeedback.textContent = "Formato esperado: #RRGGBB (ex.: #E8DFD1).";
          hexFeedback.classList.add("text-danger");
        }
      });
    }
  });

  // Alterna a borda em tempo real nos cards de pré-visualização conforme a checkbox.
  const borderCheckbox = document.querySelector("[data-border-toggle]");
  const previewCards = document.querySelectorAll("[data-card-preview]");
  if (borderCheckbox && previewCards.length) {
    const syncBorder = () => {
      const value = String(borderCheckbox.checked);
      previewCards.forEach((card) => {
        card.dataset.bordered = value;
      });
    };
    syncBorder();
    borderCheckbox.addEventListener("change", syncBorder);
  }

  // Atualiza o arredondamento dos cantos em tempo real dentro do limite permitido.
  const radiusInput = document.querySelector("[data-radius-input]");
  const radiusReadout = document.querySelector("[data-radius-readout]");
  if (radiusInput && previewCards.length) {
    const min = Number(radiusInput.min || 0);
    const max = Number(radiusInput.max || 16);
    const syncRadius = () => {
      const clamped = Math.min(max, Math.max(min, Number(radiusInput.value) || 0));
      previewCards.forEach((card) => {
        card.style.borderRadius = `${clamped}px`;
      });
      if (radiusReadout) {
        radiusReadout.textContent = `${clamped}px`;
      }
    };
    syncRadius();
    radiusInput.addEventListener("input", syncRadius);
  }
});
