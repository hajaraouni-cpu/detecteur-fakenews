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

    with smtplib.SMTP(host, port, timeout=20) as server:
        server.starttls(context=ssl.create_default_context())
        server.login(user, password)
        server.send_message(message)
