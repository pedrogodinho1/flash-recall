// Controla o spinner editorial Paper & Ink em envios de formulário e navegações entre páginas.
document.addEventListener("DOMContentLoaded", () => {
  const loaderEl = document.querySelector("[data-page-loader]");
  const PAGE_LOADER_DELAY_MS = 180;

  let showTimerId = null;
  const activeButtons = new Set();

  const createSpinner = (size = "md") => {
    const el = document.createElement("span");
    el.setAttribute("aria-hidden", "true");
    if (size === "sm") {
      el.className = "paper-spinner paper-spinner--sm";
    } else if (size === "lg") {
      el.className = "paper-spinner paper-spinner--lg";
    } else {
      el.className = "paper-spinner";
    }
    return el;
  };

  const schedulePageLoader = () => {
    if (!loaderEl) return;
    window.clearTimeout(showTimerId);
    showTimerId = window.setTimeout(() => {
      loaderEl.hidden = false;
      // Força reflow para ativar a transição suave de opacidade.
      void loaderEl.offsetWidth;
      loaderEl.classList.add("is-visible");
    }, PAGE_LOADER_DELAY_MS);
  };

  const resetAllLoaders = () => {
    window.clearTimeout(showTimerId);
    showTimerId = null;

    if (loaderEl) {
      loaderEl.classList.remove("is-visible");
      loaderEl.hidden = true;
    }

    activeButtons.forEach((btn) => {
      const injected = btn.querySelector("[data-inline-spinner]");
      if (injected) injected.remove();
      btn.disabled = false;
      btn.removeAttribute("aria-busy");
      delete btn.dataset.submitting;
    });
    activeButtons.clear();
  };

  const markButtonLoading = (btn) => {
    if (!btn || btn.dataset.submitting === "true") return;
    btn.dataset.submitting = "true";
    btn.setAttribute("aria-busy", "true");

    const spinner = createSpinner("sm");
    spinner.dataset.inlineSpinner = "true";
    btn.prepend(spinner);
    activeButtons.add(btn);

    // Adia o disabled para o próximo tick para não omitir name/value do botão no FormData.
    window.setTimeout(() => {
      if (btn.dataset.submitting === "true") {
        btn.disabled = true;
      }
    }, 0);
  };

  // --- 1. Envios reais de formulários (ignora formulários interceptados por validação ou fetch) ---
  document.addEventListener("submit", (event) => {
    if (event.defaultPrevented) return;
    const form = event.target;
    if (!(form instanceof HTMLFormElement)) return;
    if (form.dataset.noLoader === "true") return;

    // Evita envio duplicado enquanto o anterior ainda está em andamento.
    if (form.dataset.submitting === "true") {
      event.preventDefault();
      return;
    }
    form.dataset.submitting = "true";

    const submitter =
      event.submitter instanceof HTMLButtonElement
        ? event.submitter
        : form.querySelector('button[type="submit"]:not(:disabled)');

    if (submitter) {
      markButtonLoading(submitter);
    }

    schedulePageLoader();
  });

  // --- 2. Navegação interna entre páginas via links <a> ---
  document.addEventListener("click", (event) => {
    if (
      event.defaultPrevented ||
      event.button !== 0 ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey
    ) {
      return;
    }

    const link = event.target instanceof Element ? event.target.closest("a[href]") : null;
    if (!link) return;
    if (link.hasAttribute("download") || link.dataset.noLoader === "true") return;

    const target = (link.getAttribute("target") || "").trim().toLowerCase();
    if (target && target !== "_self") return;

    const rawHref = (link.getAttribute("href") || "").trim();
    if (!rawHref || rawHref.startsWith("#")) return;

    let destination;
    try {
      destination = new URL(link.href, window.location.href);
    } catch {
      return;
    }

    if (destination.origin !== window.location.origin) return;

    // Ignora âncoras na mesma página (ex.: /account/#informacoes já estando em /account/).
    const sameDocument =
      destination.pathname === window.location.pathname &&
      destination.search === window.location.search;
    if (sameDocument && destination.hash) return;

    schedulePageLoader();
  });

  // Restaura o estado limpo ao voltar pelo histórico (bfcache) ou cancelar navegação.
  window.addEventListener("pageshow", () => {
    document.querySelectorAll('form[data-submitting="true"]').forEach((form) => {
      delete form.dataset.submitting;
    });
    resetAllLoaders();
  });

  window.addEventListener("pagehide", resetAllLoaders);
});
