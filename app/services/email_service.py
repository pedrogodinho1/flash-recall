from email.message import EmailMessage
from email.utils import formataddr
from html import escape
import smtplib
import ssl

from flask import current_app

from app.http_utils import has_control_chars


class EmailDeliveryError(Exception):
    """Erro ao configurar ou entregar uma mensagem via SMTP."""


def is_email_configured() -> bool:
    """Verifica se host SMTP e endereço remetente estão definidos na configuração atual."""
    host = (current_app.config.get("MAIL_SMTP_HOST") or "").strip()
    from_email = (
        current_app.config.get("MAIL_FROM_EMAIL")
        or current_app.config.get("MAIL_SMTP_USERNAME")
        or ""
    ).strip()
    return bool(host and from_email)


def _build_password_reset_message(
    *,
    from_name: str,
    from_email: str,
    to_email: str,
    user_name: str,
    reset_url: str,
    expiration_minutes: int,
) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = "Redefinição de senha - Flash Recall"
    msg["From"] = formataddr((from_name, from_email))
    msg["To"] = to_email

    plain_body = (
        f"Olá, {user_name}.\n\n"
        "Recebemos uma solicitação para redefinir a senha da sua conta no Flash Recall.\n\n"
        f"Acesse o link abaixo para escolher uma nova senha (válido por {expiration_minutes} minutos):\n"
        f"{reset_url}\n\n"
        "Se você não fez essa solicitação, pode ignorar este e-mail com segurança — "
        "sua senha atual permanecerá inalterada.\n\n"
        "Flash Recall"
    )
    msg.set_content(plain_body, subtype="plain", charset="utf-8")

    safe_name = escape(user_name)
    safe_url = escape(reset_url, quote=True)
    html_body = f"""\
<!DOCTYPE html>
<html lang="pt-BR">
  <body style="margin:0;padding:32px 16px;background-color:#F6F2E9;color:#232220;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:540px;margin:0 auto;background-color:#FAF7F0;border:1px solid #C9C2B6;border-radius:2px;">
      <tr>
        <td style="padding:32px 32px 24px 32px;border-bottom:1px solid #C9C2B6;">
          <p style="margin:0;font-size:11px;letter-spacing:0.18em;text-transform:uppercase;color:#5C5852;">
            Flash Recall
          </p>
          <h1 style="margin:10px 0 0 0;font-family:Georgia,serif;font-size:26px;font-weight:600;color:#232220;">
            Redefinição de senha
          </h1>
        </td>
      </tr>
      <tr>
        <td style="padding:28px 32px;">
          <p style="margin:0 0 16px 0;font-size:15px;line-height:1.6;color:#232220;">
            Olá, <strong>{safe_name}</strong>.
          </p>
          <p style="margin:0 0 24px 0;font-size:15px;line-height:1.6;color:#5C5852;">
            Recebemos uma solicitação para redefinir a senha da sua conta. Clique no botão abaixo para definir uma nova senha. Este link expira em <strong>{expiration_minutes} minutos</strong>.
          </p>
          <p style="margin:0 0 24px 0;">
            <a href="{safe_url}" style="display:inline-block;background-color:#232220;color:#F6F2E9;text-decoration:none;font-size:12px;font-weight:600;letter-spacing:0.16em;text-transform:uppercase;padding:12px 22px;border-radius:2px;">
              Redefinir senha
            </a>
          </p>
          <p style="margin:0 0 8px 0;font-size:12px;line-height:1.5;color:#5C5852;">
            Se o botão não funcionar, copie e cole este link no navegador:
          </p>
          <p style="margin:0 0 24px 0;font-size:12px;line-height:1.5;word-break:break-all;color:#232220;">
            <a href="{safe_url}" style="color:#232220;">{safe_url}</a>
          </p>
          <p style="margin:0;padding-top:16px;border-top:1px solid #C9C2B6;font-size:12px;line-height:1.6;color:#5C5852;">
            Se você não solicitou a troca de senha, ignore este e-mail. Sua senha atual continuará a mesma.
          </p>
        </td>
      </tr>
    </table>
  </body>
</html>
"""
    msg.add_alternative(html_body, subtype="html", charset="utf-8")
    return msg


def send_email_message(msg: EmailMessage) -> None:
    """Envia um EmailMessage usando smtplib nativo com suporte a STARTTLS ou SSL."""
    host = (current_app.config.get("MAIL_SMTP_HOST") or "").strip()
    port = int(current_app.config.get("MAIL_SMTP_PORT") or 587)
    username = (current_app.config.get("MAIL_SMTP_USERNAME") or "").strip()
    password = current_app.config.get("MAIL_SMTP_PASSWORD") or ""
    use_tls = bool(current_app.config.get("MAIL_USE_TLS", True))
    use_ssl = bool(current_app.config.get("MAIL_USE_SSL", False))
    timeout = int(current_app.config.get("MAIL_TIMEOUT") or 10)

    if not host:
        raise EmailDeliveryError(
            "Serviço de e-mail (MAIL_SMTP_HOST) não configurado no ambiente."
        )

    tls_context = ssl.create_default_context()
    try:
        if use_ssl:
            with smtplib.SMTP_SSL(host, port, timeout=timeout, context=tls_context) as server:
                if username:
                    server.login(username, password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=timeout) as server:
                server.ehlo()
                if use_tls:
                    server.starttls(context=tls_context)
                    server.ehlo()
                if username:
                    server.login(username, password)
                server.send_message(msg)
    except (smtplib.SMTPException, OSError) as exc:
        raise EmailDeliveryError(f"Falha ao enviar e-mail via SMTP: {exc}") from exc


def send_password_reset_email(
    *,
    to_email: str,
    user_name: str,
    reset_url: str,
    expiration_minutes: int,
) -> None:
    """Monta e envia o e-mail de redefinição de senha para o endereço cadastrado."""
    from_email = (
        current_app.config.get("MAIL_FROM_EMAIL")
        or current_app.config.get("MAIL_SMTP_USERNAME")
        or ""
    ).strip()
    from_name = (current_app.config.get("MAIL_FROM_NAME") or "Flash Recall").strip()

    if not from_email:
        raise EmailDeliveryError(
            "Remetente de e-mail (MAIL_FROM_EMAIL ou MAIL_SMTP_USERNAME) não configurado."
        )

    # Impede header injection caso variáveis de ambiente contenham quebras de linha.
    if has_control_chars(from_email) or has_control_chars(from_name) or has_control_chars(to_email):
        raise EmailDeliveryError("Cabeçalhos de e-mail inválidos (caracteres de controle não permitidos).")

    try:
        msg = _build_password_reset_message(
            from_name=from_name,
            from_email=from_email,
            to_email=to_email,
            user_name=user_name,
            reset_url=reset_url,
            expiration_minutes=expiration_minutes,
        )
    except ValueError as exc:
        raise EmailDeliveryError(f"Cabeçalho de e-mail inválido: {exc}") from exc
    send_email_message(msg)
