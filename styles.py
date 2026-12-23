"""CSS et affichage des messages (tout le texte externe est échappé)."""
from html import escape

from verifier import LABELS

CSS = """
<style>
.stApp, [data-testid="stHeader"], [data-testid="stBottom"], [data-testid="stBottom"] > div,
[data-testid="stBottomBlockContainer"] {background:#FFFFFF;}
.stApp, .stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3 {color:#000000;}
[data-testid="stSidebar"] {background:#CDEBF9;}
.stButton button, [data-testid="stFormSubmitButton"] button {background:#FFFFFF; color:#000000;
  border:1px solid #9FD3EE; border-radius:10px;}
[data-testid="stFormSubmitButton"] button, button[kind="primary"] {background:#87CEEB; border-color:#87CEEB;}
.stTextInput input {background:#FFFFFF; color:#000000;}
[data-testid="stChatInput"] > div {background:#FFFFFF; border:1px solid #B9DFF2; border-radius:24px;}
[data-testid="stChatInput"] textarea {color:#000000; -webkit-text-fill-color:#000000;}
.msg-user {background:#F2F2F2; border-radius:18px; padding:10px 16px; margin:12px 0 12px auto;
  width:fit-content; max-width:85%; white-space:pre-wrap; color:#000000;}
.msg-bot {padding:4px 0; margin:12px 0; color:#000000; line-height:1.6;}
.badge {display:inline-block; border-radius:20px; padding:2px 12px; font-weight:600; font-size:0.85rem;}
.score {font-weight:700; margin-left:12px;}
.opening {font-size:1.35rem; font-weight:700; margin:10px 0 4px;}
.title {font-weight:700; margin-top:14px;}
.vert .opening, .vert .score {color:#14803C;}  .vert .badge {background:#DCFCE7; color:#14803C;}
.rouge .opening, .rouge .score {color:#C62828;} .rouge .badge {background:#FDE2E2; color:#C62828;}
.orange .opening, .orange .score {color:#C2650A;} .orange .badge {background:#FFEDD5; color:#C2650A;}
</style>
"""


def _direction(language):
    return "rtl" if language in ("ar", "he", "fa", "ur") else "ltr"


def user_message(text):
    safe = escape(text).replace("\n", "<br>").replace("$", "&#36;")
    return f'<div class="msg-user" dir="auto">{safe}</div>'


def bot_message(data):
    def clean(text):
        return escape(str(text)).replace("\n", " ").replace("$", "&#36;")

    language = data.get("language", "fr")
    direction = _direction(language)
    if data.get("type") != "verdict":
        return f'<div class="msg-bot" dir="{direction}">{clean(data.get("reply", ""))}</div>'

    labels = LABELS.get(language, LABELS["en"])
    html = [f'<div class="msg-bot {data["color"]}" dir="{direction}">',
            f'<span class="badge">{labels[data["status"]]}</span>',
            f'<span class="score">{labels["confidence"]} : {int(data["score"])} %</span>',
            f'<div class="opening">{clean(data["opening"])}</div>',
            f'<div>{clean(data["explanation"])}</div>']
    if data["demonstration"]:
        items = "".join(f"<li>{clean(p)}</li>" for p in data["demonstration"])
        html.append(f'<div class="title">{labels["demonstration"]}</div><ul>{items}</ul>')
    if data["correction"]:
        html.append(f'<div class="title">{labels["correction"]}</div><div>{clean(data["correction"])}</div>')
    html.append(f'<div class="title">{labels["sources"]}</div>')
    if data["sources"]:
        links = "".join(
            f'<li><a href="{escape(s["url"], quote=True)}" target="_blank" rel="noopener noreferrer">'
            f'{clean(s["title"])}</a></li>' for s in data["sources"])
        html.append(f"<ul>{links}</ul>")
    else:
        html.append(f'<div>{labels["no_sources"]}</div>')
    if data["conclusion"]:
        html.append(f'<div class="title">{labels["conclusion"]}</div><div>{clean(data["conclusion"])}</div>')
    html.append("</div>")
    return "".join(html)
