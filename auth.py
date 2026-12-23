"""Comptes, mots de passe (scrypt) et codes de vérification."""
import base64
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone

import database as db
import email_service

OTP_MINUTES = 10
MAX_ATTEMPTS = 5
RESEND_SECONDS = 60
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def hash_secret(text):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(text.encode(), salt=salt, n=2**14, r=8, p=1)
    return base64.b64encode(salt).decode() + "$" + base64.b64encode(digest).decode()


def check_secret(text, stored):
    try:
        salt, digest = (base64.b64decode(part) for part in stored.split("$"))
    except (ValueError, AttributeError):
        return False
    return hmac.compare_digest(hashlib.scrypt(text.encode(), salt=salt, n=2**14, r=8, p=1), digest)


def send_otp(email):
    user = db.get_user(email)
    if not user:
        return False, "Compte introuvable."
    if user["otp_envoi"]:
        elapsed = datetime.now(timezone.utc) - datetime.fromisoformat(user["otp_envoi"])
        if elapsed.total_seconds() < RESEND_SECONDS:
            return False, "Un code vient d'être envoyé. Patientez une minute avant d'en demander un autre."
    code = f"{secrets.randbelow(1_000_000):06d}"
    try:
        email_service.send_code(email, code)
    except Exception as error:
        return False, f"L'email n'a pas pu être envoyé ({type(error).__name__}). Vérifiez la configuration SMTP."
    expiration = datetime.now(timezone.utc) + timedelta(minutes=OTP_MINUTES)
    db.set_otp(email, hash_secret(code), expiration.isoformat())
    return True, "Un code de vérification à 6 chiffres vous a été envoyé."


def register(nom, email, password, confirmation):
    nom, email = nom.strip(), email.strip().lower()
    if not nom:
        return False, "Indiquez votre nom complet."
    if not EMAIL_RE.match(email):
        return False, "Adresse email invalide."
    if len(password) < 8:
        return False, "Le mot de passe doit contenir au moins 8 caractères."
    if password != confirmation:
        return False, "Les deux mots de passe sont différents."
    user = db.get_user(email)
    if user and user["email_verifie"]:
        return False, "Un compte existe déjà avec cette adresse. Connectez-vous."
    if user:
        db.update_pending_user(email, nom, hash_secret(password))
    else:
        db.create_user(nom, email, hash_secret(password))
    return send_otp(email)


def verify_otp(email, code):
    user = db.get_user(email)
    if not user or not user["code_otp"]:
        return False, "Aucun code en attente. Demandez un nouveau code."
    if user["otp_tentatives"] >= MAX_ATTEMPTS:
        return False, "Trop de tentatives. Demandez un nouveau code."
    if datetime.now(timezone.utc) > datetime.fromisoformat(user["expiration_otp"]):
        return False, "Ce code a expiré. Demandez un nouveau code."
    db.add_otp_attempt(email)
    if not check_secret(code.strip(), user["code_otp"]):
        return False, "Code incorrect."
    db.mark_verified(email)
    return True, "Email vérifié. Vous pouvez vous connecter."


def login(email, password):
    """Retourne (utilisateur, message)."""
    user = db.get_user(email.strip().lower())
    if not user or not check_secret(password, user["mot_de_passe_hash"]):
        return None, "Email ou mot de passe incorrect."
    return user, ""
