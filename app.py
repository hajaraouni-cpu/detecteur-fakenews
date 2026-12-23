import streamlit as st
from transformers import pipeline

MODELE = "hajardev26/detecteur-fakenews-fr"
SEUIL = 0.80

st.set_page_config(page_title="Vérif’Info", page_icon="🔎")

st.markdown("""
<style>
.stApp, [data-testid="stHeader"], [data-testid="stBottomBlockContainer"] {background:#FFFFFF;}
.stApp p, .stApp li {color:#000000;}
.stApp h1, .stApp h2 {color:#0B2A5B;}
[data-testid="stSidebar"] {background:#0B2A5B;}
[data-testid="stSidebar"] p, [data-testid="stSidebar"] h2 {color:#FFFFFF;}
[data-testid="stSidebar"] button {background:#87CEEB; border:0;}
[data-testid="stSidebar"] button p {color:#000000;}
[data-testid="stChatMessage"] {background:#E3F4FC;}
[data-testid="stChatInput"] > div {background:#FFFFFF; border:2px solid #87CEEB;}
[data-testid="stChatInput"] textarea {color:#000000; -webkit-text-fill-color:#000000;}
</style>
""", unsafe_allow_html=True)

col1, col2 = st.columns([1, 5])
col1.image("logo.png", width=90)
col2.title("Vérif’Info")
col2.caption("Est-ce fiable ? Collez une information en français.")

with st.sidebar:
    st.header("À propos")
    st.write("🟢 Probablement fiable\n\n🔴 Probablement fausse\n\n🟠 Non vérifiée")
    st.write("Le modèle analyse le style du texte. Vérifiez toujours les sources.")
    if st.button("Effacer la conversation"):
        st.session_state.messages = []


@st.cache_resource(show_spinner="Chargement du modèle…")
def charger():
    return pipeline("text-classification", model=MODELE, top_k=None)


modele = charger()
st.session_state.setdefault("messages", [])

for role, texte in st.session_state.messages:
    st.chat_message(role).markdown(texte)

question = st.chat_input("Collez une affirmation ou un article")
if question:
    st.chat_message("user").markdown(question)
    if len(question.split()) < 5:
        reponse = "Écrivez une phrase complète (au moins 5 mots)."
    else:
        sorties = modele([question], truncation=True, max_length=256)[0]
        faux = {s["label"]: s["score"] for s in sorties}["LABEL_1"]
        if faux >= SEUIL:
            verdict = "🔴 **Probablement fausse**"
        elif faux <= 1 - SEUIL:
            verdict = "🟢 **Probablement fiable**"
        else:
            verdict = "🟠 **Non vérifiée**"
        reponse = f"{verdict}\n\nScore « fausse » du modèle : {faux:.0%}"
    st.chat_message("assistant").markdown(reponse)
    st.session_state.messages += [("user", question), ("assistant", reponse)]
