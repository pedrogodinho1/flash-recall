// Controla contadores e avisos de limite excedido nos campos marcados com data-max-length.
document.addEventListener("DOMContentLoaded", () => {
  const fields = Array.from(document.querySelectorAll("[data-max-length]"));
  if (!fields.length) return;

  const updateField = (field) => {
    const max = Number(field.getAttribute("data-max-length"));
    const id = field.id;
    const len = field.value.length;
    const overLimit = len > max;

    const counter = document.querySelector(`[data-limit-counter="${id}"]`);
    const warning = document.querySelector(`[data-limit-warning="${id}"]`);
    const warningText = document.querySelector(`[data-limit-warning-text="${id}"]`);

    field.classList.toggle("is-over-limit", overLimit);
    field.setAttribute("aria-invalid", String(overLimit));

    if (counter) {
      counter.textContent = `${len}/${max}`;
      counter.classList.toggle("is-over-limit", overLimit);
    }

    if (warning) {
      warning.hidden = !overLimit;
    }

    if (warningText && overLimit) {
      warningText.textContent = `Limite de ${max} caracteres excedido (${len}/${max}).`;
    }

    return !overLimit;
  };

  fields.forEach((field) => {
    updateField(field);
    field.addEventListener("input", () => updateField(field));
  });

  // Bloqueia o envio enquanto algum campo estiver acima do limite e foca o primeiro inválido.
  const forms = new Set(fields.map((field) => field.form).filter(Boolean));
  forms.forEach((form) => {
    form.addEventListener("submit", (event) => {
      const formFields = fields.filter((field) => field.form === form);
      const firstInvalid = formFields.find((field) => !updateField(field));
      if (firstInvalid) {
        event.preventDefault();
        firstInvalid.focus();
      }
    });
  });
});
