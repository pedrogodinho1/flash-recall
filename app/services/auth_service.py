import hashlib
import hmac
import re
from urllib.parse import urljoin, urlparse

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.http_utils import as_str, has_control_chars
from app.models import Exercise, ExerciseCard, Flashcard, Folder, User

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PASSWORD_RESET_SALT = "flash-recall-password-reset"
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


def validate_username(name) -> str:
    clean_name = as_str(name).strip()
    if (
        len(clean_name) < MIN_NAME_LENGTH
        or len(clean_name) > MAX_NAME_LENGTH
        or has_control_chars(clean_name)
    ):
        raise AuthError(
            f"O nome de usuário deve ter entre {MIN_NAME_LENGTH} e {MAX_NAME_LENGTH} caracteres válidos.",
            status_code=400,
            field="name",
        )
    return clean_name


def is_username_available(name: str, exclude_user_id: int | None = None) -> bool:
    clean_name = as_str(name).strip()
    if not clean_name:
        return False

    stmt = select(User.id).where(func.lower(User.name) == clean_name.lower())
    if exclude_user_id is not None:
        stmt = stmt.where(User.id != exclude_user_id)
    return db.session.scalar(stmt) is None


def validate_email(email) -> str:
    normalized_email = normalize_email(email)
    if (
        len(normalized_email) > MAX_EMAIL_LENGTH
        or has_control_chars(normalized_email)
        or not _EMAIL_RE.match(normalized_email)
    ):
        raise AuthError("Informe um e-mail válido.", status_code=400, field="email")
    return normalized_email


def _validate_new_password(
    password,
    password_confirm=None,
    *,
    field: str = "password",
    require_confirm: bool = False,
) -> str:
    raw_password = as_str(password)
    if len(raw_password) < MIN_PASSWORD_LENGTH or len(raw_password) > MAX_PASSWORD_LENGTH:
        label = "A nova senha" if field == "new_password" else "A senha"
        raise AuthError(
            f"{label} deve ter entre {MIN_PASSWORD_LENGTH} e {MAX_PASSWORD_LENGTH} caracteres.",
            status_code=400,
            field=field,
        )

    if (require_confirm or password_confirm is not None) and raw_password != as_str(password_confirm):
        raise AuthError("As senhas não conferem.", status_code=400, field="password_confirm")

    return raw_password


def is_email_available(email: str, exclude_user_id: int | None = None) -> bool:
    normalized_email = normalize_email(email)
    if not normalized_email:
        return False

    # E-mails são sempre persistidos em minúsculas via @validates, aproveitando o índice único.
    stmt = select(User.id).where(User.email == normalized_email)
    if exclude_user_id is not None:
        stmt = stmt.where(User.id != exclude_user_id)
    return db.session.scalar(stmt) is None


def validate_registration_data(
    name,
    email,
    password,
    password_confirm=None,
) -> tuple[str, str]:
    clean_name = validate_username(name)
    normalized_email = validate_email(email)
    _validate_new_password(password, password_confirm, field="password")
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

    # Consulta apenas o ID usando os índices únicos em vez de carregar linhas inteiras.
    if not is_email_available(normalized_email):
        raise AuthError("Este e-mail já está cadastrado.", status_code=409, field="email")

    if not is_username_available(clean_name):
        raise AuthError("Este nome de usuário já está em uso.", status_code=409, field="name")

    user = User(name=clean_name, email=normalized_email)
    user.set_password(as_str(password))
    db.session.add(user)

    try:
        db.session.commit()
    except IntegrityError as exc:
        # Trata condição de corrida caso dois cadastros simultâneos disputem e-mail ou nome de usuário.
        db.session.rollback()
        if not is_email_available(normalized_email):
            raise AuthError("Este e-mail já está cadastrado.", status_code=409, field="email") from exc
        raise AuthError("Este nome de usuário já está em uso.", status_code=409, field="name") from exc

    # Cria a pasta padrão 'Principal' assim que o usuário se cadastra.
    from app.services.folder_service import ensure_default_folder

    ensure_default_folder(user.id)
    return user


def update_username(user: User, new_name) -> tuple[User, bool]:
    """Atualiza o nome de usuário garantindo unicidade (case-insensitive).

    Retorna `(user, changed)` para distinguir alteração efetiva de envio sem mudança.
    """
    clean_name = validate_username(new_name)
    if clean_name == user.name:
        return user, False

    if not is_username_available(clean_name, exclude_user_id=user.id):
        raise AuthError(
            "Este nome de usuário já está em uso. Escolha outro.",
            status_code=409,
            field="name",
        )

    user.name = clean_name
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise AuthError(
            "Este nome de usuário já está em uso. Escolha outro.",
            status_code=409,
            field="name",
        ) from exc

    return user, True


def update_email(user: User, new_email) -> tuple[User, bool]:
    """Atualiza o e-mail da conta garantindo unicidade entre usuários.

    Retorna `(user, changed)` para distinguir alteração efetiva de envio sem mudança.
    """
    normalized_email = validate_email(new_email)
    if normalized_email == normalize_email(user.email):
        return user, False

    if not is_email_available(normalized_email, exclude_user_id=user.id):
        raise AuthError(
            "Este e-mail já está vinculado a outra conta.",
            status_code=409,
            field="email",
        )

    user.email = normalized_email
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise AuthError(
            "Este e-mail já está vinculado a outra conta.",
            status_code=409,
            field="email",
        ) from exc

    return user, True


def verify_user_password(user: User, current_password) -> None:
    """Valida a senha atual do usuário autenticado antes de permitir troca."""
    raw_password = as_str(current_password)
    if not raw_password:
        raise AuthError("Informe sua senha atual.", status_code=400, field="current_password")

    if not user.check_password(raw_password):
        raise AuthError("Senha atual incorreta.", status_code=401, field="current_password")


def update_password(user: User, new_password, password_confirm) -> User:
    """Valida e atualiza a senha do usuário, exigindo confirmação e senha diferente da atual."""
    raw_new = _validate_new_password(
        new_password,
        password_confirm,
        field="new_password",
        require_confirm=True,
    )

    if user.check_password(raw_new):
        raise AuthError(
            "A nova senha deve ser diferente da senha atual.",
            status_code=400,
            field="new_password",
        )

    user.set_password(raw_new)
    db.session.commit()
    return user


def _password_fingerprint(password_hash: str) -> str:
    """Impressão digital curta do hash atual para invalidar o token assim que a senha mudar."""
    return hashlib.sha256(password_hash.encode("utf-8")).hexdigest()[:24]


def find_user_by_email(email) -> User | None:
    normalized_email = normalize_email(email)
    if not normalized_email:
        return None
    return db.session.scalar(select(User).where(User.email == normalized_email))


def generate_password_reset_token(user: User, secret_key: str) -> str:
    serializer = URLSafeTimedSerializer(secret_key)
    payload = {
        "uid": user.id,
        "fp": _password_fingerprint(user.password_hash),
    }
    return serializer.dumps(payload, salt=_PASSWORD_RESET_SALT)


def verify_password_reset_token(
    token: str,
    secret_key: str,
    max_age_seconds: int,
) -> User | None:
    if not isinstance(token, str) or not token.strip():
        return None

    serializer = URLSafeTimedSerializer(secret_key)
    try:
        data = serializer.loads(
            token,
            salt=_PASSWORD_RESET_SALT,
            max_age=max_age_seconds,
        )
    except (BadSignature, SignatureExpired, TypeError, ValueError):
        return None

    if not isinstance(data, dict):
        return None

    uid = data.get("uid")
    fp = data.get("fp")
    if isinstance(uid, bool) or not isinstance(uid, int) or not isinstance(fp, str):
        return None

    user = db.session.get(User, uid)
    if user is None:
        return None

    if not hmac.compare_digest(_password_fingerprint(user.password_hash), fp):
        return None

    return user


def reset_user_password(user: User, new_password, password_confirm) -> User:
    """Redefine a senha via link de recuperação com validação de tamanho e confirmação."""
    raw_new = _validate_new_password(
        new_password,
        password_confirm,
        field="password",
        require_confirm=True,
    )
    user.set_password(raw_new)
    db.session.commit()
    return user


def delete_user_account(user: User, password) -> None:
    """Exclui permanentemente a conta e todos os dados vinculados após confirmar a senha."""
    verify_user_password(user, password)

    user_id = user.id
    # Remove os vínculos em ordem explícita para evitar conflitos de FK entre exercícios, cards e subpastas.
    user_exercise_ids = select(Exercise.id).where(Exercise.user_id == user_id)
    db.session.execute(delete(ExerciseCard).where(ExerciseCard.exercise_id.in_(user_exercise_ids)))
    db.session.execute(delete(Exercise).where(Exercise.user_id == user_id))
    db.session.execute(delete(Flashcard).where(Flashcard.user_id == user_id))
    db.session.execute(update(Folder).where(Folder.user_id == user_id).values(parent_id=None))
    db.session.execute(delete(Folder).where(Folder.user_id == user_id))
    db.session.execute(delete(User).where(User.id == user_id))
    db.session.commit()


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
    """Impede Open Redirect validando que o destino pertence ao mesmo host e sem caracteres perigosos."""
    if (
        not isinstance(target, str)
        or not target
        or target != target.strip()
        or "\\" in target
        or has_control_chars(target)
        or target.startswith("//")
    ):
        return False

    ref_url = urlparse(host_url)
    test_url = urlparse(urljoin(host_url, target))
    return (
        test_url.scheme in ("http", "https")
        and ref_url.netloc == test_url.netloc
        and not test_url.path.startswith("//")
    )


def serialize_user(user: User) -> dict:
    """Expõe apenas os campos públicos do usuário, nunca o hash de senha."""
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }
