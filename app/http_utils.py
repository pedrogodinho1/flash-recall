from flask import request


def wants_json() -> bool:
    """Detecta se o cliente espera resposta JSON (API/fetch) em vez de HTML."""
    return (
        request.is_json
        or request.accept_mimetypes.best == "application/json"
    )


def get_payload() -> dict:
    """Lê corpo JSON ou formulário HTML de forma segura, sempre retornando dict."""
    if request.is_json:
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}
    return request.form.to_dict()


def parse_bool(value, default: bool = False) -> bool:
    """Converte valores vindos de JSON ou formulário HTML para booleano de forma explícita."""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"1", "true", "on", "yes"}:
            return True
        if lowered in {"0", "false", "off", "no", ""}:
            return False
    return bool(value)


def as_str(value) -> str:
    """Garante string para entradas de usuário, evitando AttributeError em payloads JSON malformados."""
    return value if isinstance(value, str) else ""


def escape_like(value: str) -> str:
    """Escapa curingas SQL LIKE (%, _ e \\) para buscas literais seguras."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
