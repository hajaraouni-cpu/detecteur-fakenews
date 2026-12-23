"""Vérif'Info : interface Streamlit."""
import json
from pathlib import Path

import streamlit as st

import auth
import database as db
import styles
import verifier

st.set_page_config(page_title="Vérif'Info", layout="centered")
st.markdown(styles.CSS, unsafe_allow_html=True)


@st.cache_resource
def setup():
    db.init_db()


setup()
state = st.session_state
state.setdefault("user", None)
state.setdefault("page", "login")
state.setdefault("conversation", None)
state.setdefault("pending_email", "")
state.setdefault("notice", None)


def go(page, notice=None):
    state.page = page
    state.notice = notice
    st.rerun()


LOGO = Path(__file__).parent / "logo.png"


def show_logo(width=140):
    if LOGO.exists():
        st.image(str(LOGO), width=width)


def show_notice():
    if state.notice:
        kind, text = state.notice
        (st.success if kind == "ok" else st.error)(text)
        state.notice = None


def login_page():
    show_logo()
    st.title("Vérif'Info")
    st.subheader("Connexion")
    show_notice()
    with st.form("login"):
        email = st.text_input("Adresse email")
        password = st.text_input("Mot de passe", type="password")
        submitted = st.form_submit_button("Se connecter", use_container_width=True)
    if submitted:
        user, error = auth.login(email, password)
        if not user:
            st.error(error)
        elif not user["email_verifie"]:
            state.pending_email = user["email"]
            ok, text = auth.send_otp(user["email"])
            go("verify", ("ok" if ok else "error", text))
        else:
            state.user = {"id": user["id"], "nom": user["nom_complet"], "email": user["email"]}
            state.conversation = None
            st.rerun()
    if st.button("Créer un compte", use_container_width=True):
        go("register")


def register_page():
    show_logo()
    st.title("Vérif'Info")
    st.subheader("Créer votre compte")
    show_notice()
    with st.form("register"):
        nom = st.text_input("Nom complet")
        email = st.text_input("Adresse email")
        password = st.text_input("Mot de passe", type="password")
        confirmation = st.text_input("Confirmer le mot de passe", type="password")
        submitted = st.form_submit_button("Créer mon compte", use_container_width=True)
    if submitted:
        ok, text = auth.register(nom, email, password, confirmation)
        if ok:
            state.pending_email = email.strip().lower()
            go("verify", ("ok", text))
        else:
            st.error(text)
            user = db.get_user(email.strip().lower())
            if user and not user["email_verifie"]:
                state.pending_email = user["email"]
    if st.button("Vous avez déjà un compte ? Se connecter", use_container_width=True):
        go("login")


def verify_page():
    show_logo()
    st.title("Vérif'Info")
    st.subheader("Vérifiez votre adresse email")
    show_notice()
    st.write(f"Adresse : {state.pending_email}")
    with st.form("otp"):
        code = st.text_input("Code à 6 chiffres", max_chars=6)
        submitted = st.form_submit_button("Vérifier mon email", use_container_width=True)
    if submitted:
        ok, text = auth.verify_otp(state.pending_email, code)
        if ok:
            go("login", ("ok", text))
        st.error(text)
    if st.button("Renvoyer le code", use_container_width=True):
        ok, text = auth.send_otp(state.pending_email)
        go("verify", ("ok" if ok else "error", text))
    if st.button("Retour à la connexion", use_container_width=True):
        go("login")


def sidebar():
    user_id = state.user["id"]
    with st.sidebar:
        show_logo(100)
        st.title("Vérif'Info")
        if st.button("Nouvelle conversation", use_container_width=True, type="primary"):
            state.conversation = None
            st.rerun()
        st.subheader("Historique")
        conversations = db.list_conversations(user_id)
        for conv in conversations:
            active = conv["id"] == state.conversation
            if st.button(conv["titre"], key=f"conv_{conv['id']}", use_container_width=True,
                         type="primary" if active else "secondary"):
                state.conversation = conv["id"]
                st.rerun()
        current = next((c for c in conversations if c["id"] == state.conversation), None)
        if current:
            st.divider()
            title = st.text_input("Titre de la conversation", current["titre"], key=f"title_{current['id']}")
            if st.button("Renommer", use_container_width=True) and title.strip():
                db.rename_conversation(current["id"], user_id, title.strip()[:60])
                st.rerun()
            if st.button("Supprimer", use_container_width=True):
                db.delete_conversation(current["id"], user_id)
                state.conversation = None
                st.rerun()
        st.divider()
        st.write(state.user["nom"])
        st.caption(state.user["email"])
        if st.button("Déconnexion", use_container_width=True):
            state.clear()
            st.rerun()


def chat_page():
    user_id = state.user["id"]
    sidebar()
    messages = db.list_messages(state.conversation, user_id) if state.conversation else []
    if not messages:
        st.title("Vérif'Info")
        st.write("Écrivez une information à vérifier, dans la langue de votre choix.")
    history = []
    for message in messages:
        if message["role"] == "user":
            st.markdown(styles.user_message(message["contenu"]), unsafe_allow_html=True)
            history.append(("user", message["contenu"]))
        else:
            data = json.loads(message["contenu"])
            st.markdown(styles.bot_message(data), unsafe_allow_html=True)
            history.append(("assistant", data.get("reply") or data.get("opening", "")))

    question = st.chat_input("Demander à Vérif'Info", max_chars=6000)
    if not question or not question.strip():
        return
    st.markdown(styles.user_message(question), unsafe_allow_html=True)
    try:
        with st.spinner("Vérification en cours"):
            result = verifier.verify(question, history)
    except verifier.VerificationError as error:
        st.error(str(error))
        return
    if not state.conversation:
        title = " ".join(question.split())
        title = title[:40] + ("..." if len(title) > 40 else "")
        state.conversation = db.create_conversation(user_id, title)
    db.add_message(state.conversation, user_id, "user", question)
    db.add_message(state.conversation, user_id, "assistant", json.dumps(result, ensure_ascii=False),
                   result.get("color"), result.get("score"))
    st.rerun()


if state.user:
    chat_page()
else:
    {"login": login_page, "register": register_page, "verify": verify_page}[state.page]()
