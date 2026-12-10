import re
from urllib.parse import urljoin, urlparse

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.http_utils import as_str
from app.models import User

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_NAME_LENGTH = 2
MAX_NAME_LENGTH = 50
MAX_EMAIL_LENGTH = 255
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128

# Hash fictício gerado uma vez na inicialização para equalizar o tempo de resposta
# quando o e-mail não existe no banco (mitiga enumeração de contas por timing).
_DUMMY_PASSWORD_HASH = generate_password_hash("flash-recall-timing-guard")


class AuthError(Exception):
    """Erro de domínio para falhas de validação ou autenticação."""

    def __init__(self, message: str, status_code: int = 400, field: str | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.field = field


def normalize_email(email) -> str:
    return as_str(email).strip().lower()


def validate_registration_data(
    name,
    email,
    password,
    password_confirm=None,
) -> tuple[str, str]:
    clean_name = as_str(name).strip()
    normalized_email = normalize_email(email)
    raw_password = as_str(password)

    if len(clean_name) < MIN_NAME_LENGTH or len(clean_name) > MAX_NAME_LENGTH:
        raise AuthError(
            f"O nome de usuário deve ter entre {MIN_NAME_LENGTH} e {MAX_NAME_LENGTH} caracteres.",
            status_code=400,
            field="name",
        )

    if len(normalized_email) > MAX_EMAIL_LENGTH or not _EMAIL_RE.match(normalized_email):
        raise AuthError("Informe um e-mail válido.", status_code=400, field="email")

    if len(raw_password) < MIN_PASSWORD_LENGTH or len(raw_password) > MAX_PASSWORD_LENGTH:
        raise AuthError(
            f"A senha deve ter entre {MIN_PASSWORD_LENGTH} e {MAX_PASSWORD_LENGTH} caracteres.",
            status_code=400,
            field="password",
        )

    if password_confirm is not None and raw_password != as_str(password_confirm):
        raise AuthError("As senhas não conferem.", status_code=400, field="password_confirm")

    return clean_name, normalized_email


def register_user(
    name,
    email,
    password,
    password_confirm=None,
) -> User:
    clean_name, normalized_email = validate_registration_data(
        name=name,
        email=email,
        password=password,
        password_confirm=password_confirm,
    )

    # Consulta apenas o ID usando o índice único de e-mail em vez de carregar a linha inteira.
    existing_id = db.session.scalar(select(User.id).where(User.email == normalized_email))
    if existing_id is not None:
        raise AuthError("Este e-mail já está cadastrado.", status_code=409, field="email")

    user = User(name=clean_name, email=normalized_email)
    user.set_password(as_str(password))
    db.session.add(user)

    try:
        db.session.commit()
    except IntegrityError as exc:
        # Trata condição de corrida caso dois cadastros com o mesmo e-mail cheguem juntos.
        db.session.rollback()
        raise AuthError("Este e-mail já está cadastrado.", status_code=409, field="email") from exc

    # Cria a pasta padrão 'Principal' assim que o usuário se cadastra.
    from app.services.folder_service import ensure_default_folder

    ensure_default_folder(user.id)
    return user


def authenticate_user(email, password) -> User:
    normalized_email = normalize_email(email)
    raw_password = as_str(password)

    if not normalized_email or not raw_password:
        raise AuthError("Informe e-mail e senha.", status_code=400)

    user = db.session.scalar(select(User).where(User.email == normalized_email))
    if user is None:
        check_password_hash(_DUMMY_PASSWORD_HASH, raw_password)
        raise AuthError("E-mail ou senha inválidos.", status_code=401)

    if not user.check_password(raw_password):
        raise AuthError("E-mail ou senha inválidos.", status_code=401)

    return user


def is_safe_redirect_url(target: str | None, host_url: str) -> bool:
    """Impede Open Redirect validando que o destino pertence ao mesmo host da aplicação."""
    if not isinstance(target, str) or not target or "\\" in target:
        return False

    ref_url = urlparse(host_url)
    test_url = urlparse(urljoin(host_url, target))
    return (
        test_url.scheme in ("http", "https")
        and ref_url.netloc == test_url.netloc
    )


def serialize_user(user: User) -> dict:
    """Expõe apenas os campos públicos do usuário, nunca o hash de senha."""
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }
