// Controla os fluxos interativos da página de conta: nome de usuário, e-mail, senha e exclusão.
document.addEventListener("DOMContentLoaded", () => {
  const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

  const setStatusTone = (el, message, tone, { loading = false } = {}) => {
    el.textContent = "";
    el.classList.remove("text-ink-muted", "text-success", "text-danger", "inline-flex", "items-center", "gap-2");
    if (tone === "success") {
      el.classList.add("text-success");
    } else if (tone === "danger") {
      el.classList.add("text-danger");
    } else {
      el.classList.add("text-ink-muted");
    }

    if (loading) {
      el.classList.add("inline-flex", "items-center", "gap-2");
      const spinner = document.createElement("span");
      spinner.className = "paper-spinner paper-spinner--sm";
      spinner.setAttribute("aria-hidden", "true");
      el.appendChild(spinner);
      const label = document.createElement("span");
      label.textContent = message;
      el.appendChild(label);
    } else {
      el.textContent = message;
    }
  };

  // Limpa um campo de senha e restaura o estado oculto do botão de olho correspondente.
  const resetPasswordField = (scope, field) => {
    field.value = "";
    field.type = "password";
    field.classList.remove("border-danger");
    const eyeBtn = scope.querySelector(`[data-password-toggle="${field.id}"]`);
    if (eyeBtn) {
      eyeBtn.dataset.visible = "false";
      eyeBtn.setAttribute("aria-pressed", "false");
      eyeBtn.setAttribute("aria-label", "Mostrar senha");
    }
  };

  // --- 1. Edição do nome de usuário (seção Perfil) ---
  const initUsernamePanel = () => {
    const panel = document.querySelector("[data-username-panel]");
    if (!panel) return;

    const toggleBtn = panel.querySelector("[data-username-edit-toggle]");
    const cancelBtn = panel.querySelector("[data-username-edit-cancel]");
    const form = panel.querySelector("[data-username-form]");
    const input = panel.querySelector("#account-username");
    const statusEl = panel.querySelector("[data-username-status]");
    const submitBtn = panel.querySelector("[data-username-submit]");

    if (!form || !input || !statusEl || !submitBtn) return;

    const currentUsername = (input.dataset.currentUsername || "").trim();
    const availabilityUrl = input.dataset.availabilityUrl || "";
    const minLength = Number(input.dataset.minLength || 2);
    const maxLength = Number(input.dataset.maxLength || 50);

    let debounceTimer = null;
    let activeController = null;
    let lastCheckedName = null;
    let lastAvailable = false;

    const resetToCurrent = () => {
      input.value = currentUsername;
      input.dispatchEvent(new Event("input", { bubbles: true }));
    };

    const setFormOpen = (open) => {
      form.hidden = !open;
      if (toggleBtn) {
        toggleBtn.setAttribute("aria-expanded", String(open));
        toggleBtn.textContent = open ? "Fechar edição" : "Alterar nome";
      }
      if (open) {
        input.focus();
        input.select();
        evaluateInput();
      }
    };

    const checkAvailability = async (candidate) => {
      if (!availabilityUrl) return;

      if (activeController) {
        activeController.abort();
      }
      activeController = new AbortController();

      setStatusTone(statusEl, "Verificando disponibilidade...", "muted", { loading: true });
      submitBtn.disabled = true;

      try {
        const url = new URL(availabilityUrl, window.location.origin);
        url.searchParams.set("name", candidate);
        const response = await fetch(url.toString(), {
          headers: { Accept: "application/json" },
          signal: activeController.signal,
        });
        if (!response.ok) {
          setStatusTone(statusEl, "Não foi possível verificar agora. Tente salvar para validar.", "muted");
          submitBtn.disabled = false;
          return;
        }

        const data = await response.json();
        if (input.value.trim() !== candidate) return;

        lastCheckedName = candidate;
        lastAvailable = Boolean(data.valid && data.available && !data.same);

        if (!data.valid) {
          setStatusTone(statusEl, data.message || "Nome de usuário inválido.", "danger");
          submitBtn.disabled = true;
        } else if (data.same) {
          setStatusTone(statusEl, data.message || "Este já é o seu nome de usuário atual.", "muted");
          submitBtn.disabled = true;
        } else if (data.available) {
          setStatusTone(statusEl, data.message || "Nome de usuário disponível.", "success");
          submitBtn.disabled = false;
        } else {
          setStatusTone(statusEl, data.message || "Este nome de usuário já está em uso.", "danger");
          submitBtn.disabled = true;
        }
      } catch (err) {
        if (err && err.name === "AbortError") return;
        setStatusTone(statusEl, "Não foi possível verificar agora. Tente salvar para validar.", "muted");
        submitBtn.disabled = false;
      }
    };

    const evaluateInput = () => {
      window.clearTimeout(debounceTimer);
      if (activeController) {
        activeController.abort();
        activeController = null;
      }

      const candidate = input.value.trim();

      if (candidate === currentUsername) {
        lastCheckedName = candidate;
        lastAvailable = false;
        setStatusTone(statusEl, "Este já é o seu nome de usuário atual.", "muted");
        submitBtn.disabled = true;
        return;
      }

      if (candidate.length < minLength) {
        lastCheckedName = candidate;
        lastAvailable = false;
        setStatusTone(statusEl, `Informe pelo menos ${minLength} caracteres.`, "muted");
        submitBtn.disabled = true;
        return;
      }

      if (candidate.length > maxLength) {
        lastCheckedName = candidate;
        lastAvailable = false;
        setStatusTone(statusEl, `O nome deve ter no máximo ${maxLength} caracteres.`, "danger");
        submitBtn.disabled = true;
        return;
      }

      submitBtn.disabled = true;
      setStatusTone(statusEl, "Verificando disponibilidade...", "muted", { loading: true });
      debounceTimer = window.setTimeout(() => {
        checkAvailability(candidate);
      }, 280);
    };

    if (toggleBtn) {
      toggleBtn.addEventListener("click", () => {
        const willOpen = form.hidden;
        setFormOpen(willOpen);
        if (!willOpen) {
          resetToCurrent();
        }
      });
    }

    if (cancelBtn) {
      cancelBtn.addEventListener("click", () => {
        resetToCurrent();
        setFormOpen(false);
      });
    }

    input.addEventListener("input", evaluateInput);

    form.addEventListener("submit", (event) => {
      const candidate = input.value.trim();
      if (
        candidate === currentUsername ||
        candidate.length < minLength ||
        candidate.length > maxLength ||
        (lastCheckedName === candidate && !lastAvailable)
      ) {
        event.preventDefault();
        input.focus();
      }
    });

    if (!form.hidden) {
      if (toggleBtn) toggleBtn.textContent = "Fechar edição";
      evaluateInput();
    }
  };

  // --- 2. Edição do e-mail (seção Informações da conta) ---
  const initEmailPanel = () => {
    const panel = document.querySelector("[data-email-panel]");
    if (!panel) return;

    const toggleBtn = panel.querySelector("[data-email-edit-toggle]");
    const cancelBtn = panel.querySelector("[data-email-edit-cancel]");
    const form = panel.querySelector("[data-email-form]");
    const input = panel.querySelector("#account-email");
    const statusEl = panel.querySelector("[data-email-status]");
    const submitBtn = panel.querySelector("[data-email-submit]");

    if (!form || !input || !statusEl || !submitBtn) return;

    const currentEmail = (input.dataset.currentEmail || "").trim().toLowerCase();
    const availabilityUrl = input.dataset.availabilityUrl || "";
    const maxLength = Number(input.dataset.maxEmailLength || 255);

    let debounceTimer = null;
    let activeController = null;
    let lastCheckedEmail = null;
    let lastAvailable = false;

    const resetToCurrent = () => {
      input.value = input.dataset.currentEmail || "";
      input.dispatchEvent(new Event("input", { bubbles: true }));
    };

    const setFormOpen = (open) => {
      form.hidden = !open;
      if (toggleBtn) {
        toggleBtn.setAttribute("aria-expanded", String(open));
        toggleBtn.textContent = open ? "Fechar edição" : "Alterar e-mail";
      }
      if (open) {
        input.focus();
        input.select();
        evaluateInput();
      }
    };

    const checkAvailability = async (candidate) => {
      if (!availabilityUrl) return;

      if (activeController) {
        activeController.abort();
      }
      activeController = new AbortController();

      setStatusTone(statusEl, "Verificando disponibilidade...", "muted", { loading: true });
      submitBtn.disabled = true;

      try {
        const url = new URL(availabilityUrl, window.location.origin);
        url.searchParams.set("email", candidate);
        const response = await fetch(url.toString(), {
          headers: { Accept: "application/json" },
          signal: activeController.signal,
        });
        if (!response.ok) {
          setStatusTone(statusEl, "Não foi possível verificar agora. Tente salvar para validar.", "muted");
          submitBtn.disabled = false;
          return;
        }

        const data = await response.json();
        if (input.value.trim().toLowerCase() !== candidate) return;

        lastCheckedEmail = candidate;
        lastAvailable = Boolean(data.valid && data.available && !data.same);

        if (!data.valid) {
          setStatusTone(statusEl, data.message || "Informe um e-mail válido.", "danger");
          submitBtn.disabled = true;
        } else if (data.same) {
          setStatusTone(statusEl, data.message || "Este já é o e-mail atual da sua conta.", "muted");
          submitBtn.disabled = true;
        } else if (data.available) {
          setStatusTone(statusEl, data.message || "E-mail disponível.", "success");
          submitBtn.disabled = false;
        } else {
          setStatusTone(statusEl, data.message || "Este e-mail já está vinculado a outra conta.", "danger");
          submitBtn.disabled = true;
        }
      } catch (err) {
        if (err && err.name === "AbortError") return;
        setStatusTone(statusEl, "Não foi possível verificar agora. Tente salvar para validar.", "muted");
        submitBtn.disabled = false;
      }
    };

    const evaluateInput = () => {
      window.clearTimeout(debounceTimer);
      if (activeController) {
        activeController.abort();
        activeController = null;
      }

      const candidate = input.value.trim().toLowerCase();

      if (candidate === currentEmail) {
        lastCheckedEmail = candidate;
        lastAvailable = false;
        setStatusTone(statusEl, "Este já é o e-mail atual da sua conta.", "muted");
        submitBtn.disabled = true;
        return;
      }

      if (!candidate) {
        lastCheckedEmail = candidate;
        lastAvailable = false;
        setStatusTone(statusEl, "Informe um endereço de e-mail.", "muted");
        submitBtn.disabled = true;
        return;
      }

      if (candidate.length > maxLength || !EMAIL_RE.test(candidate)) {
        lastCheckedEmail = candidate;
        lastAvailable = false;
        setStatusTone(statusEl, "Informe um e-mail válido.", "danger");
        submitBtn.disabled = true;
        return;
      }

      submitBtn.disabled = true;
      setStatusTone(statusEl, "Verificando disponibilidade...", "muted", { loading: true });
      debounceTimer = window.setTimeout(() => {
        checkAvailability(candidate);
      }, 280);
    };

    if (toggleBtn) {
      toggleBtn.addEventListener("click", () => {
        const willOpen = form.hidden;
        setFormOpen(willOpen);
        if (!willOpen) {
          resetToCurrent();
        }
      });
    }

    if (cancelBtn) {
      cancelBtn.addEventListener("click", () => {
        resetToCurrent();
        setFormOpen(false);
      });
    }

    input.addEventListener("input", evaluateInput);

    form.addEventListener("submit", (event) => {
      const candidate = input.value.trim().toLowerCase();
      if (
        candidate === currentEmail ||
        candidate.length > maxLength ||
        !EMAIL_RE.test(candidate) ||
        (lastCheckedEmail === candidate && !lastAvailable)
      ) {
        event.preventDefault();
        input.focus();
      }
    });

    if (!form.hidden) {
      if (toggleBtn) toggleBtn.textContent = "Fechar edição";
      evaluateInput();
      const section = document.getElementById("informacoes");
      if (section) section.scrollIntoView({ behavior: "auto" });
    }
  };

  // --- 3. Alteração de senha em duas etapas (seção Informações da conta) ---
  const initPasswordPanel = () => {
    const panel = document.querySelector("[data-password-panel]");
    if (!panel) return;

    const toggleBtn = panel.querySelector("[data-password-edit-toggle]");
    const cancelBtns = Array.from(panel.querySelectorAll("[data-password-edit-cancel]"));
    const container = panel.querySelector("[data-password-container]");
    const verifyForm = panel.querySelector("[data-password-verify-form]");
    const updateForm = panel.querySelector("[data-password-update-form]");
    const currentInput = panel.querySelector("#account-current-password");
    const verifyStatusEl = panel.querySelector("[data-password-verify-status]");
    const verifySubmitBtn = panel.querySelector("[data-password-verify-submit]");
    const newInput = panel.querySelector("#account-new-password");
    const confirmInput = panel.querySelector("#account-password-confirm");
    const updateStatusEl = panel.querySelector("[data-password-update-status]");
    const updateSubmitBtn = panel.querySelector("[data-password-update-submit]");
    const serverErrorEl = panel.querySelector("[data-password-server-error]");

    if (
      !container ||
      !verifyForm ||
      !updateForm ||
      !currentInput ||
      !verifyStatusEl ||
      !verifySubmitBtn ||
      !newInput ||
      !confirmInput ||
      !updateStatusEl ||
      !updateSubmitBtn
    ) {
      return;
    }

    const csrfMeta = document.querySelector('meta[name="csrf-token"]');
    const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") || "" : "";
    const minPasswordLength = Number(newInput.dataset.minPasswordLength || 8);
    const maxPasswordLength = Number(newInput.dataset.maxPasswordLength || 128);
    let verifying = false;

    const setStep = (step) => {
      const isUpdate = step === "update";
      container.dataset.passwordStep = isUpdate ? "update" : "verify";
      verifyForm.hidden = isUpdate;
      updateForm.hidden = !isUpdate;
      if (isUpdate) {
        newInput.focus();
        evaluateUpdateInputs();
      } else {
        currentInput.focus();
        evaluateVerifyInput();
      }
    };

    const resetAll = () => {
      resetPasswordField(panel, currentInput);
      resetPasswordField(panel, newInput);
      resetPasswordField(panel, confirmInput);
      if (serverErrorEl) serverErrorEl.hidden = true;
      setStatusTone(verifyStatusEl, "Confirme sua senha atual para liberar a alteração.", "muted");
      setStatusTone(
        updateStatusEl,
        `A nova senha deve ter entre ${minPasswordLength} e ${maxPasswordLength} caracteres.`,
        "muted"
      );
      verifySubmitBtn.disabled = true;
      updateSubmitBtn.disabled = true;
    };

    const setContainerOpen = (open) => {
      container.hidden = !open;
      if (toggleBtn) {
        toggleBtn.setAttribute("aria-expanded", String(open));
        toggleBtn.textContent = open ? "Fechar edição" : "Alterar senha";
      }
      if (open) {
        setStep(container.dataset.passwordStep === "update" ? "update" : "verify");
      }
    };

    const evaluateVerifyInput = () => {
      const hasValue = currentInput.value.length > 0;
      verifySubmitBtn.disabled = verifying || !hasValue;
      currentInput.classList.remove("border-danger");
      if (!verifying) {
        setStatusTone(
          verifyStatusEl,
          "Confirme sua senha atual para liberar a alteração.",
          "muted"
        );
      }
    };

    const evaluateUpdateInputs = () => {
      const nextVal = newInput.value;
      const confirmVal = confirmInput.value;

      newInput.classList.remove("border-danger");
      confirmInput.classList.remove("border-danger");

      if (!nextVal) {
        setStatusTone(
          updateStatusEl,
          `A nova senha deve ter entre ${minPasswordLength} e ${maxPasswordLength} caracteres.`,
          "muted"
        );
        updateSubmitBtn.disabled = true;
        return false;
      }

      if (nextVal.length < minPasswordLength) {
        setStatusTone(
          updateStatusEl,
          `A nova senha deve ter pelo menos ${minPasswordLength} caracteres.`,
          "muted"
        );
        updateSubmitBtn.disabled = true;
        return false;
      }

      if (nextVal.length > maxPasswordLength) {
        setStatusTone(
          updateStatusEl,
          `A nova senha deve ter no máximo ${maxPasswordLength} caracteres.`,
          "danger"
        );
        newInput.classList.add("border-danger");
        updateSubmitBtn.disabled = true;
        return false;
      }

      if (!confirmVal) {
        setStatusTone(updateStatusEl, "Digite a nova senha novamente para confirmar.", "muted");
        updateSubmitBtn.disabled = true;
        return false;
      }

      if (nextVal !== confirmVal) {
        setStatusTone(updateStatusEl, "As senhas não conferem.", "danger");
        confirmInput.classList.add("border-danger");
        updateSubmitBtn.disabled = true;
        return false;
      }

      setStatusTone(updateStatusEl, "As senhas conferem.", "success");
      updateSubmitBtn.disabled = false;
      return true;
    };

    if (toggleBtn) {
      toggleBtn.addEventListener("click", () => {
        const willOpen = container.hidden;
        if (!willOpen) {
          resetAll();
          container.dataset.passwordStep = "verify";
        }
        setContainerOpen(willOpen);
      });
    }

    cancelBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        resetAll();
        container.dataset.passwordStep = "verify";
        setContainerOpen(false);
      });
    });

    currentInput.addEventListener("input", evaluateVerifyInput);
    newInput.addEventListener("input", evaluateUpdateInputs);
    confirmInput.addEventListener("input", evaluateUpdateInputs);

    verifyForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (verifying || !currentInput.value) return;

      verifying = true;
      verifySubmitBtn.disabled = true;
      if (serverErrorEl) serverErrorEl.hidden = true;
      setStatusTone(verifyStatusEl, "Verificando senha atual...", "muted", { loading: true });

      try {
        const response = await fetch(verifyForm.action, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Accept: "application/json",
            "X-CSRFToken": csrfToken,
          },
          body: JSON.stringify({ current_password: currentInput.value }),
        });

        const data = await response.json().catch(() => ({}));
        if (response.ok && data.verified) {
          resetPasswordField(panel, currentInput);
          setStatusTone(verifyStatusEl, "Senha atual confirmada.", "success");
          setStep("update");
        } else {
          currentInput.classList.add("border-danger");
          setStatusTone(
            verifyStatusEl,
            data.error || "Senha atual incorreta.",
            "danger"
          );
          currentInput.focus();
          currentInput.select();
        }
      } catch {
        setStatusTone(
          verifyStatusEl,
          "Não foi possível verificar a senha agora. Tente novamente.",
          "danger"
        );
      } finally {
        verifying = false;
        verifySubmitBtn.disabled = !currentInput.value;
      }
    });

    updateForm.addEventListener("submit", (event) => {
      if (!evaluateUpdateInputs()) {
        event.preventDefault();
        if (newInput.value.length < minPasswordLength || newInput.value.length > maxPasswordLength) {
          newInput.focus();
        } else {
          confirmInput.focus();
        }
      }
    });

    if (!container.hidden) {
      if (toggleBtn) toggleBtn.textContent = "Fechar edição";
      if (container.dataset.passwordStep === "update") {
        evaluateUpdateInputs();
      } else {
        evaluateVerifyInput();
      }
      const section = document.getElementById("informacoes");
      if (section) section.scrollIntoView({ behavior: "auto" });
    }
  };

  // --- 4. Modal de exclusão permanente da conta (seção Gerenciar conta) ---
  const initDeleteAccountModal = () => {
    const trigger = document.querySelector("[data-delete-account-trigger]");
    const modal = document.querySelector("[data-delete-account-modal]");
    if (!trigger || !modal) return;

    const closeBtns = Array.from(modal.querySelectorAll("[data-delete-account-close]"));
    const form = modal.querySelector("[data-delete-account-form]");
    const passwordInput = modal.querySelector("#delete-account-password");
    const submitBtn = modal.querySelector("[data-delete-account-submit]");
    const errorEl = modal.querySelector("[data-delete-account-error]");

    if (!form || !passwordInput || !submitBtn) return;

    const syncSubmitState = () => {
      submitBtn.disabled = passwordInput.value.length === 0;
    };

    const resetField = () => {
      resetPasswordField(modal, passwordInput);
      if (errorEl) errorEl.hidden = true;
      syncSubmitState();
    };

    const openModal = () => {
      modal.hidden = false;
      syncSubmitState();
      passwordInput.focus();
    };

    const closeModal = () => {
      modal.hidden = true;
      resetField();
    };

    trigger.addEventListener("click", () => {
      resetField();
      openModal();
    });

    closeBtns.forEach((btn) => {
      btn.addEventListener("click", closeModal);
    });

    modal.addEventListener("click", (event) => {
      if (event.target === modal) closeModal();
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && !modal.hidden) {
        closeModal();
      }
    });

    passwordInput.addEventListener("input", () => {
      passwordInput.classList.remove("border-danger");
      syncSubmitState();
    });

    form.addEventListener("submit", (event) => {
      if (!passwordInput.value) {
        event.preventDefault();
        passwordInput.focus();
      }
    });

    if (!modal.hidden) {
      syncSubmitState();
      passwordInput.focus();
      const section = document.getElementById("gerenciar");
      if (section) section.scrollIntoView({ behavior: "auto" });
    }
  };

  initUsernamePanel();
  initEmailPanel();
  initPasswordPanel();
  initDeleteAccountModal();
});
