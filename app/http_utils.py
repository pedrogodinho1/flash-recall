from flask import current_app, request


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


def parse_optional_int(value) -> int | None:
    """Converte um ID opcional para int rejeitando booleanos, floats e formatos inválidos."""
    if value is None or value == "":
        return None
    if isinstance(value, (bool, float)):
        raise ValueError("Valor não é um inteiro válido.")
    return int(value)


def has_control_chars(value: str) -> bool:
    """Detecta caracteres de controle ASCII (ex.: NUL, CR, LF) em campos de linha única."""
    return any(ord(ch) < 32 or ord(ch) == 127 for ch in value)


def as_str(value) -> str:
    """Garante string para entradas de usuário, evitando AttributeError em payloads JSON malformados."""
    return value if isinstance(value, str) else ""


def escape_like(value: str) -> str:
    """Escapa curingas SQL LIKE (%, _ e \\) para buscas literais seguras."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def get_client_ip() -> str:
    """Retorna o endereço IP remoto da requisição atual para chaves de rate limiting."""
    return request.remote_addr or "unknown"


def is_rate_limit_enabled() -> bool:
    """Indica se o limitador de tentativas está ativo na configuração atual do app."""
    return bool(current_app.config.get("RATE_LIMIT_ENABLED", True))
