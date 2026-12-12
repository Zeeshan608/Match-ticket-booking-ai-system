import base64
import logging
import os
import uuid
from datetime import date

import streamlit as st
from langchain_core.messages import HumanMessage

import db
from enclosure_catalog import ENCLOSURES
from graph import build_graph

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MATCH_DAY = date(2027, 3, 5)
LOGGER = logging.getLogger(__name__)

st.set_page_config(page_title="PSL 12 Ticket Booking", page_icon="🏏", layout="wide")

WELCOME = (
    "Assalam o Alaikum! 🏏 Welcome to **PSL Season 12** ticket booking.\n\n"
    "I can help you:\n"
    "- **Book tickets**, for example: \"I want to book 2 tickets\"\n"
    "- **Cancel tickets**, for example: \"I want to cancel ticket 5\"\n"
    "- **Answer questions** about prices and available seats"
)

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700;800&display=swap');

.hero, .stat, .ecard, .step, .section-title, .footer, .side-title, .side-box,
[data-testid="stMarkdownContainer"] { font-family: 'Poppins', sans-serif; }

#MainMenu, footer { visibility: hidden; }
[data-testid="stHeader"] { background: transparent; }
.stApp { background: linear-gradient(180deg, #e3efe9 0%, #f5f9f7 40%, #ffffff 100%); }
.block-container { padding-top: 1.2rem; max-width: 1250px; }

/* ---------- hero ---------- */
.hero {
  display: flex; align-items: center; gap: 28px; flex-wrap: wrap;
  background:
    radial-gradient(circle at 85% 20%, rgba(212,175,55,.28), transparent 40%),
    radial-gradient(circle at 10% 90%, rgba(255,255,255,.10), transparent 35%),
    linear-gradient(120deg, #012e20 0%, #01543a 55%, #027a52 100%);
  border-radius: 24px; padding: 28px 36px; margin-bottom: 18px;
  box-shadow: 0 14px 34px rgba(1,65,45,.30); border-bottom: 6px solid #d4af37;
}
.hero-logo { width: 110px; height: 110px; border-radius: 50%; background: #fff;
  box-shadow: 0 0 0 5px rgba(212,175,55,.85), 0 8px 20px rgba(0,0,0,.3); }
.hero-badge { display: inline-block; background: #d4af37; color: #1a1a1a;
  font-weight: 700; font-size: 11px; letter-spacing: 1.6px;
  padding: 6px 15px; border-radius: 999px; margin-bottom: 12px; }
.hero h1 { color: #fff; margin: 0; padding: 0; font-weight: 800;
  font-size: 2.2rem; line-height: 1.2; }
.hero h1 span { color: #d4af37; font-size: 1.2rem; font-weight: 600; margin: 0 8px; }
.hero p { color: #cfeadf; margin: 12px 0 0; font-size: 1.02rem; }

/* ---------- stats ---------- */
.stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: 14px; margin-bottom: 22px; }
.stat { background: #fff; border-radius: 18px; padding: 14px 20px;
  border: 1px solid #dbe8e2; box-shadow: 0 4px 14px rgba(1,65,45,.07);
  border-top: 5px solid #01412d; }
.stat b { display: block; font-size: 1.9rem; color: #01412d; line-height: 1.15; font-weight: 800; }
.stat span { color: #5d7068; font-size: .85rem; font-weight: 500; }
.stat.gold { border-top-color: #d4af37; }
.stat.red { border-top-color: #c0392b; }
.stat.blue { border-top-color: #1f6fb2; }

/* ---------- section titles ---------- */
.section-title { font-size: 1.2rem; font-weight: 700; color: #01412d;
  margin: 4px 0 12px; display: flex; align-items: center; gap: 10px; }
.section-title:after { content: ""; flex: 1; height: 2px;
  background: linear-gradient(90deg, #d4af37, transparent); }

/* ---------- enclosure cards (right column) ---------- */
.ecard { background: #fff; border-radius: 16px; padding: 14px 16px; margin-bottom: 14px;
  position: relative; border: 1px solid #dbe8e2; box-shadow: 0 4px 14px rgba(1,65,45,.07);
  transition: transform .15s, box-shadow .15s; }
.ecard:hover { transform: translateY(-3px); box-shadow: 0 12px 26px rgba(1,65,45,.16); }
.ecard.premium { background: linear-gradient(160deg, #fffbea, #fff4c7);
  border: 2px solid #d4af37; margin-top: 14px; }
.ecard .tag { position: absolute; top: -11px; right: 14px; background: #d4af37;
  color: #1a1a1a; font-size: 10px; font-weight: 800; letter-spacing: 1px;
  padding: 4px 11px; border-radius: 999px; }
.ecard .etop { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
.ecard h4 { margin: 0; font-size: 1rem; color: #16241e; font-weight: 700; }
.ecard .price { font-size: 1.2rem; font-weight: 800; color: #01412d; white-space: nowrap; }
.ecard .price small { font-size: .7rem; font-weight: 500; color: #6b7d75; }
.ecard .bar { height: 9px; background: #e5eee9; border-radius: 99px;
  overflow: hidden; margin: 10px 0 8px; }
.ecard .bar div { height: 100%; border-radius: 99px;
  background: linear-gradient(90deg, #1fa86a, #4fd18b); }
.ecard.premium .bar div { background: linear-gradient(90deg, #b8901f, #e6c24f); }
.ecard.fast .bar div { background: linear-gradient(90deg, #e67e22, #f5a65b); }
.ecard.sold .bar div { background: #c0392b; }
.ecard .meta { display: flex; justify-content: space-between; align-items: center;
  gap: 8px; flex-wrap: wrap; font-size: 12px; color: #5d7068; }
.ecard .badge { font-size: 10px; font-weight: 700; padding: 3px 9px; border-radius: 99px;
  background: #e3f6ec; color: #11774a; white-space: nowrap; }
.ecard.fast .badge { background: #fdeccf; color: #b4630a; }
.ecard.sold .badge { background: #fbe0dd; color: #a8281c; }
.ecard.unavailable .badge { background: #edf0ee; color: #53645d; }

/* ---------- how it works ---------- */
.steps { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
  gap: 14px; margin-bottom: 10px; }
.step { background: #fff; border-radius: 18px; padding: 18px 20px;
  border: 1px solid #dbe8e2; display: flex; gap: 14px; align-items: flex-start;
  box-shadow: 0 4px 14px rgba(1,65,45,.06); }
.step .num { flex: none; width: 38px; height: 38px; border-radius: 50%;
  background: linear-gradient(135deg, #01412d, #027a52); color: #fff;
  display: flex; align-items: center; justify-content: center; font-weight: 800; }
.step b { color: #16241e; font-size: .98rem; }
.step p { margin: 3px 0 0; color: #5d7068; font-size: .86rem; line-height: 1.45; }

/* ---------- chat ---------- */
[data-testid="stChatMessage"] { background: #fff; border: 1px solid #dbe8e2;
  border-radius: 18px; padding: 14px 18px; margin-bottom: 10px;
  box-shadow: 0 3px 10px rgba(1,65,45,.06); }
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
  background: #e7f6ee; border-color: #b9dfca; }
[data-testid="stChatInput"] { border-radius: 16px; border: 2px solid #01412d; }

[data-testid="stChatMessage"] h3 { color: #01412d; margin: 0 0 8px; font-size: 1.25rem; }
[data-testid="stChatMessage"] table { width: 100%; border-collapse: separate !important;
  border-spacing: 0; border-radius: 12px; overflow: hidden;
  border: 1px solid #cfe3d8 !important; margin: 8px 0; }
[data-testid="stChatMessage"] th { background: #01412d !important; color: #fff !important;
  padding: 9px 14px !important; text-align: left; font-size: 13px; letter-spacing: .5px; }
[data-testid="stChatMessage"] td { padding: 9px 14px !important;
  border-top: 1px solid #e3eee8 !important; font-size: 14px; }
[data-testid="stChatMessage"] tr:nth-child(even) td { background: #f2f9f5; }

/* ---------- sidebar ---------- */
[data-testid="stSidebar"] { background: linear-gradient(180deg, #01412d 0%, #01261a 100%); }
.side-title { color: #d4af37; font-weight: 700; letter-spacing: 1.2px; font-size: 12px;
  margin: 8px 0 10px; text-transform: uppercase; }
.side-box { background: rgba(255,255,255,.08); border: 1px solid rgba(255,255,255,.14);
  border-radius: 14px; padding: 12px 14px; color: #fff; font-size: 13.5px; line-height: 1.7; }
.side-box code { background: rgba(212,175,55,.25); color: #ffe7a0; padding: 1px 6px;
  border-radius: 6px; }
[data-testid="stSidebar"] .stButton > button {
  background: linear-gradient(90deg, #d4af37, #f0cf62); border: 0; border-radius: 12px;
  font-weight: 700; padding: .55rem 1rem; transition: transform .12s; }
[data-testid="stSidebar"] .stButton > button * { color: #1a1a1a !important; }
[data-testid="stSidebar"] .stButton > button:hover { transform: translateY(-2px); }

/* ---------- footer ---------- */
.footer { text-align: center; color: #7a8b84; font-size: 12.5px;
  margin: 30px 0 6px; padding-top: 16px; border-top: 1px solid #dbe8e2; }
</style>
"""


@st.cache_resource
def get_graph():
    return build_graph()


def text_of(content):
    if isinstance(content, list):
        return " ".join(
            c.get("text", "") if isinstance(c, dict) else str(c) for c in content
        )
    return content or ""


def logo_b64():
    path = os.path.join(BASE_DIR, "assets", "logo.png")
    if os.path.exists(path):
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode()
    return ""


def get_avail():
    try:
        return db.get_availability()
    except Exception:
        LOGGER.exception("Could not load live enclosure availability")
        return []


def enclosure_card(e):
    classes, badge = "ecard", "AVAILABLE"
    if e["is_premium"]:
        classes += " premium"
    if e.get("available") is None or e.get("total") is None:
        classes += " unavailable"
        badge = "LIVE DATA UNAVAILABLE"
        availability = (
            f'Seats {e["start_id"]}-{e["end_id"]} · live status unavailable'
        )
        bar = ""
    else:
        if e["available"] == 0:
            classes, badge = classes + " sold", "SOLD OUT"
        elif e["available"] <= e["total"] * 0.15:
            classes, badge = classes + " fast", "SELLING FAST"
        pct = round(e["available"] / e["total"] * 100)
        availability = (
            f'{e["available"]} / {e["total"]} left · '
            f'IDs {e["start_id"]}-{e["end_id"]}'
        )
        bar = f'<div class="bar"><div style="width:{pct}%"></div></div>'
    tag = '<div class="tag">⭐ PREMIUM</div>' if e["is_premium"] else ""
    return (
        f'<div class="{classes}">{tag}'
        f'<div class="etop"><h4>{e["name"]}</h4>'
        f'<div class="price">PKR {e["price"]} <small>/ seat</small></div></div>'
        f'{bar}'
        f'<div class="meta"><span>{availability}</span>'
        f'<span class="badge">{badge}</span></div></div>'
    )


def catalog_cards():
    return [
        {
            "name": name,
            "price": price,
            "start_id": start_id,
            "end_id": end_id,
            "is_premium": is_premium,
        }
        for name, price, start_id, end_id, is_premium in ENCLOSURES
    ]


def render_message(i, m):
    avatar = "🏏" if m["role"] == "assistant" else "🙂"
    with st.chat_message(m["role"], avatar=avatar):
        st.markdown(m["content"])
        tickets = m.get("tickets") or []
        if tickets:
            cols = st.columns(min(len(tickets), 2))
            for j, t in enumerate(tickets):
                with cols[j % len(cols)]:
                    st.image(t["png"], caption=f"Ticket / Seat {t['seat_id']}", width=210)
                    st.download_button(
                        "⬇️ Download ticket",
                        data=t["png"],
                        file_name=f"PSL12_ticket_{t['seat_id']}.png",
                        mime="image/png",
                        key=f"dl_{i}_{t['seat_id']}",
                    )


# ---------- session state ----------
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())
if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": WELCOME}]
if "toast" not in st.session_state:
    st.session_state.toast = ""
if "queued" not in st.session_state:
    st.session_state.queued = None

st.markdown(CSS, unsafe_allow_html=True)

if st.session_state.toast:
    st.toast(st.session_state.toast, icon="⚠️")
    st.session_state.toast = ""

# ---------- sidebar ----------
with st.sidebar:
    st.markdown('<div class="side-title">🏏 The match</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="side-box"><b>Multan Sultans vs Karachi Kings</b><br>'
        "📅 5 March 2027<br>📍 Multan Cricket Stadium</div>",
        unsafe_allow_html=True,
    )
    st.markdown('<div class="side-title" style="margin-top:20px">⚡ Quick actions</div>',
                unsafe_allow_html=True)
    if st.button("💰 Ticket prices", use_container_width=True):
        st.session_state.queued = "What are the ticket prices?"
    if st.button("🎟️ Book tickets", use_container_width=True):
        st.session_state.queued = "I want to book tickets"
    if st.button("❌ Cancel a ticket", use_container_width=True):
        st.session_state.queued = "I want to cancel a ticket"
    if st.button("🔄 New chat", use_container_width=True):
        st.session_state.thread_id = str(uuid.uuid4())
        st.session_state.messages = [{"role": "assistant", "content": WELCOME}]
        st.session_state.queued = None
        st.rerun()
    st.markdown('<div class="side-title" style="margin-top:20px">💡 Good to know</div>',
                unsafe_allow_html=True)
    st.markdown(
        '<div class="side-box">CNIC format: <code>xxxxx-xxxxxxx-x</code><br>'
        "Tickets arrive by email as PNG<br>"
        "Demo only: no real payment</div>",
        unsafe_allow_html=True,
    )

# ---------- hero ----------
b64 = logo_b64()
logo_html = f'<img class="hero-logo" src="data:image/png;base64,{b64}"/>' if b64 else ""
st.markdown(
    f'<div class="hero">{logo_html}<div>'
    '<div class="hero-badge">PSL SEASON 12 · OFFICIAL TICKETING</div>'
    "<h1>Multan Sultans <span>vs</span> Karachi Kings</h1>"
    "<p>📅 5 March 2027 &nbsp;·&nbsp; 📍 Multan Cricket Stadium</p></div></div>",
    unsafe_allow_html=True,
)

avail = get_avail()
if avail:
    total = sum(e["total"] for e in avail)
    reserved = sum(e["reserved"] for e in avail)
    days_left = max((MATCH_DAY - date.today()).days, 0)
    st.markdown(
        '<div class="stats">'
        f'<div class="stat blue"><b>{days_left}</b><span>Days to match day</span></div>'
        f'<div class="stat"><b>{total}</b><span>Total seats</span></div>'
        f'<div class="stat gold"><b>{total - reserved}</b><span>Seats available</span></div>'
        f'<div class="stat red"><b>{reserved}</b><span>Seats reserved</span></div>'
        "</div>",
        unsafe_allow_html=True,
    )

# ---------- chat (left) + enclosures (right) ----------
left, right = st.columns([1.75, 1], gap="large")

with right:
    st.markdown('<div class="section-title">🏟️ Enclosures</div>', unsafe_allow_html=True)
    if avail:
        st.markdown("".join(enclosure_card(e) for e in avail), unsafe_allow_html=True)
    else:
        st.warning(
            "Live seat availability couldn't be loaded. Showing enclosure "
            "prices and seat ranges only; live counts and booking require a "
            "working database."
        )
        st.markdown(
            "".join(enclosure_card(e) for e in catalog_cards()),
            unsafe_allow_html=True,
        )

with left:
    st.markdown('<div class="section-title">💬 Ticket assistant</div>',
                unsafe_allow_html=True)
    chat_box = st.container(height=620, border=True)
    with chat_box:
        for i, m in enumerate(st.session_state.messages):
            render_message(i, m)

    prompt = st.chat_input("Type your message, e.g. 'I want to book 2 tickets'")
    if not prompt and st.session_state.queued:
        prompt = st.session_state.queued
    st.session_state.queued = None

    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        config = {"configurable": {"thread_id": st.session_state.thread_id}}
        with chat_box:
            with st.chat_message("user", avatar="🙂"):
                st.markdown(prompt)
            with st.chat_message("assistant", avatar="🏏"):
                with st.spinner("Thinking..."):
                    try:
                        result = get_graph().invoke(
                            {"messages": [HumanMessage(content=prompt)]}, config
                        )
                        reply = text_of(result["messages"][-1].content)
                        tickets = result.get("tickets") or []
                        alert = result.get("alert") or ""
                    except Exception as err:
                        reply, tickets, alert = (
                            f"Sorry, something went wrong: {err}", [], "",
                        )

        st.session_state.messages.append(
            {"role": "assistant", "content": reply, "tickets": tickets}
        )
        st.session_state.toast = alert
        st.rerun()

# ---------- how it works ----------
st.markdown('<div class="section-title" style="margin-top:18px">✨ How it works</div>',
            unsafe_allow_html=True)
st.markdown(
    '<div class="steps">'
    '<div class="step"><div class="num">1</div><div><b>Chat with the assistant</b>'
    "<p>Tell it what you need in plain English, such as \"book 2 tickets\".</p></div></div>"
    '<div class="step"><div class="num">2</div><div><b>Review and confirm</b>'
    "<p>Check your tickets, enclosure and total amount, then say yes.</p></div></div>"
    '<div class="step"><div class="num">3</div><div><b>Get your tickets</b>'
    "<p>Download them here and receive them by email instantly.</p></div></div>"
    "</div>",
    unsafe_allow_html=True,
)

st.markdown(
    '<div class="footer">🏏 PSL Season 12 Match Ticket Booking · Built with '
    "LangGraph, LangChain, Groq, Neon PostgreSQL and Streamlit<br>"
    "Practice project: no real payments are processed.</div>",
    unsafe_allow_html=True,
)