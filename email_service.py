"""Envoi du code de vérification par SMTP."""
import smtplib
import ssl
from email.message import EmailMessage

import config


def send_code(destinataire, code):
    host = config.get("SMTP_HOST", "smtp.gmail.com")
    port = int(config.get("SMTP_PORT", "587"))
    user = config.get("SMTP_USER")
    password = config.get("SMTP_PASSWORD").replace(" ", "")
    if not user or not password:
        raise RuntimeError("SMTP_USER et SMTP_PASSWORD ne sont pas configurés.")

    message = EmailMessage()
    message["Subject"] = "Votre code de vérification Vérif'Info"
    message["From"] = user
    message["To"] = destinataire
    message.set_content(f"Votre code de vérification est : {code}\n\nIl expire dans 10 minutes.")

    context = ssl.create_default_context()
    ports = [port, 465 if port != 465 else 587]
    for index, current in enumerate(ports):
        try:
            _send(host, current, user, password, message, context)
            return
        except smtplib.SMTPAuthenticationError:
            raise
        except (smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError, ConnectionError, TimeoutError):
            if index == len(ports) - 1:
                raise


def _send(host, port, user, password, message, context):
    step = "connexion"
    try:
        if port == 465:
            server = smtplib.SMTP_SSL(host, port, timeout=20, context=context)
        else:
            server = smtplib.SMTP(host, port, timeout=20)
        with server:
            if port != 465:
                step = "chiffrement"
                server.starttls(context=context)
            step = "identification"
            server.login(user, password)
            step = "envoi"
            server.send_message(message)
    except Exception as error:
        error.detail = f"port {port}, étape {step} : {str(error)[:150]}"
        raise
