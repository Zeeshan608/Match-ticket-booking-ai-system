import json
import os
import re
from typing import Annotated, Optional

from typing_extensions import TypedDict

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

import db
from email_service import send_booking_confirmation, send_cancellation_email
from ticket_generator import MATCH_DATE, TEAM_1, TEAM_2, VENUE, generate_ticket

load_dotenv()


# ======================= settings & LLM =======================
def _setting(key):
    value = os.getenv(key)
    if value:
        return value
    try:  # Streamlit Cloud secrets
        import streamlit as st
        return st.secrets[key]
    except Exception:
        return None


MODEL = _setting("GROQ_MODEL") or "openai/gpt-oss-120b"
_llm = None


def get_llm():
    global _llm
    if _llm is None:
        key = _setting("GROQ_API_KEY")
        if not key:
            raise RuntimeError("GROQ_API_KEY is missing")
        _llm = ChatGroq(model=MODEL, temperature=0, api_key=key)
    return _llm


def _content_text(content):
    if isinstance(content, list):
        return " ".join(
            c.get("text", "") if isinstance(c, dict) else str(c) for c in content
        )
    return content or ""


def ask_json(system, user):
    """Ask the LLM for a JSON object and parse it. Returns {} if it fails."""
    resp = get_llm().invoke(
        [SystemMessage(content=system), HumanMessage(content=user)]
    )
    text = _content_text(resp.content)
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return {}
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}


# ======================= state =======================
class State(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    intent: str
    flow: Optional[str]      # "book", "cancel" or None
    pending: bool            # waiting for the user's yes/no
    booking: dict
    cancel: dict
    tickets: list            # [{"seat_id": int, "png": bytes}] for download
    alert: str               # shown as a pop-up toast in the app


def last_user_text(state):
    for m in reversed(state["messages"]):
        if isinstance(m, HumanMessage):
            return _content_text(m.content)
    return ""


def last_ai_text(state):
    for m in reversed(state["messages"]):
        if isinstance(m, AIMessage):
            return _content_text(m.content)
    return ""


def _out(message, **updates):
    return {"messages": [AIMessage(content=message)], **updates}


# ======================= small helpers =======================
YES_WORDS = {"yes", "y", "yeah", "yep", "yup", "confirm", "confirmed", "ok",
             "okay", "sure", "proceed", "correct", "haan", "ji"}
NO_WORDS = {"no", "n", "nope", "nahi", "stop", "cancel", "abort", "discard"}
FILLER = {"please", "it", "go", "ahead", "book", "thanks", "thank", "you",
          "i", "do", "that", "is", "right"}


def quick_confirmation(text):
    """Return 'yes' / 'no' only for short, clear replies like 'yes please'."""
    words = re.findall(r"[a-z']+", text.lower())
    if not words or len(words) > 4:
        return None
    if not all(w in YES_WORDS | NO_WORDS | FILLER for w in words):
        return None
    has_yes = any(w in YES_WORDS for w in words)
    has_no = any(w in NO_WORDS for w in words)
    if has_yes and not has_no:
        return "yes"
    if has_no and not has_yes:
        return "no"
    return None


CNIC_OK = re.compile(r"\b\d{5}-\d{7}-\d\b")
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
CNIC_ALERT = "CNIC must be written with dashes in this format: xxxxx-xxxxxxx-x"


def parse_cnic(text):
    """Returns (valid_cnic or None, looks_like_a_bad_cnic)."""
    m = CNIC_OK.search(text)
    if m:
        return m.group(0), False
    bad = bool(re.search(r"[\d-]{10,}", text))
    return None, bad


def ids_text(ids):
    return ", ".join(str(i) for i in ids)


def md_table(headers, rows):
    """Small markdown table (styled green in the app)."""
    def cell(c):
        return str(c).replace("|", "/")
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    lines += ["| " + " | ".join(cell(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)


# ======================= classifier node =======================
CLASSIFIER_PROMPT = """You route messages for a cricket match ticket booking system.
Reply with JSON only, like {"intent": "book"}.
Possible intents:
- "book": the user wants to buy/book/reserve tickets, or is giving details for a booking (name, CNIC, email, enclosure, number of seats).
- "cancel": the user wants to cancel tickets they already bought.
- "query": questions about prices, availability, reserved seats, ticket status, match details, how things work, greetings, or anything else.
If an active flow exists and the user is answering the assistant's last question, keep that flow.
If the active flow is "book" and the user wants to stop the booking in progress, the intent is still "book"."""


def classifier_node(state: State):
    text = last_user_text(state)
    low = text.lower()
    flow = state.get("flow")
    pending = bool(state.get("pending"))
    base = {"tickets": [], "alert": ""}

    # 1) a plain yes/no while a confirmation is pending
    if pending and flow in ("book", "cancel") and quick_confirmation(text):
        return {**base, "intent": flow}

    # 2) an explicit cancel request that mentions a ticket or a number
    if (re.search(r"\bcancel", low) and re.search(r"ticket|seat|\d", low)
            and flow != "book"):
        return {**base, "intent": "cancel"}

    # 3) the user is in the middle of a flow and is answering, not asking
    switch_words = {
        "book": r"\bcancel",
        "cancel": r"\b(book|buy|reserve|purchase)\b",
    }
    if (flow in switch_words and "?" not in text
            and not re.search(switch_words[flow], low)):
        return {**base, "intent": flow}

    # 4) otherwise let the AI decide
    context = (
        f"Active flow: {flow or 'none'}\n"
        f"Waiting for yes/no confirmation: {pending}\n"
        f"Assistant's last message: {last_ai_text(state)[:400]}\n"
        f"User message: {text}"
    )
    intent = str(ask_json(CLASSIFIER_PROMPT, context).get("intent", "")).lower()
    if intent not in ("book", "cancel", "query"):
        if re.search(r"\b(book|buy|reserve|purchase)\b", low):
            intent = "book"
        else:
            intent = flow or "query"
    return {**base, "intent": intent}


def route_intent(state: State):
    return state["intent"]


# ======================= book ticket node =======================
BOOK_FIELDS = ["name", "cnic", "email", "enclosure", "num_seats"]
FIELD_NAMES = {"name": "name", "cnic": "CNIC", "email": "email",
               "enclosure": "enclosure", "num_seats": "seats"}

BOOK_EXTRACT_PROMPT = """Extract ticket booking details from the user's latest message.
Return JSON only with these keys (use null when not mentioned):
{"name": string or null,
 "enclosure": one of "Imran Khan", "Wasim Akram", "Shahid Afridi", "Javed Miandad", "Waqar Younis", or null,
 "num_seats": integer or null}
Rules:
- Use only what the user said in this message. Do not guess.
- Use the assistant's last message to understand short answers (for example "2" after "number of seats" means num_seats 2, and a plain name after "full name" is the name).
- "premium" means the Imran Khan enclosure.
- Never put "yes", "no" or an email address in the name field."""


def ask_missing(missing, b, notes):
    labels = {
        "name": "👤 Your **full name**",
        "cnic": "🪪 Your **CNIC** with dashes: `xxxxx-xxxxxxx-x`",
        "email": "📧 Your **email address**",
        "enclosure": "🏟️ Your **enclosure** (see the panel on the right 👉)",
        "num_seats": "💺 The **number of seats**",
    }
    got = [FIELD_NAMES[k] for k in BOOK_FIELDS if b.get(k)]
    if got:
        head = f"✅ Saved: {', '.join(got)}.\n\n**Still needed:**"
    else:
        head = "🎟️ **Let's book your tickets!** Please send:"

    parts = []
    if notes:
        parts.append(" ".join(notes))
    parts.append(head + "\n\n" + "\n\n".join(labels[k] for k in missing))
    if not got:
        parts.append("💡 You can send everything in one message.")
    return "\n\n".join(parts)


def book_node(state: State):
    text = last_user_text(state)
    b = dict(state.get("booking") or {})
    before = dict(b)
    pending = bool(state.get("pending")) and state.get("flow") == "book"
    quick = quick_confirmation(text)
    alert, notes = "", []

    if quick == "no":
        return _out(
            "❌ Okay, I've discarded this booking. Tell me whenever you'd like to book tickets.",
            flow=None, pending=False, booking={},
        )

    if not quick:
        data = ask_json(
            BOOK_EXTRACT_PROMPT,
            f"Assistant's last message: {last_ai_text(state)[:500]}\n"
            f"User message: {text}",
        )
        if data.get("name"):
            b["name"] = " ".join(str(data["name"]).split())

        if data.get("enclosure"):
            enc = db.find_enclosure(str(data["enclosure"]))
            if enc:
                b["enclosure"] = enc["name"]
            else:
                notes.append("⚠️ I couldn't find that enclosure.")

        if data.get("num_seats") not in (None, ""):
            try:
                n = int(data["num_seats"])
                if n >= 1:
                    b["num_seats"] = n
            except (TypeError, ValueError):
                pass

        m = EMAIL_RE.search(text)
        if m:
            email = m.group(0).strip(".,;:!?)(")
            if db.is_valid_email(email):
                b["email"] = email
            else:
                b.pop("email", None)
                notes.append("⚠️ That email address doesn't look valid.")

        cnic, bad = parse_cnic(text)
        if cnic:
            b["cnic"] = cnic
        elif bad:
            b.pop("cnic", None)
            alert = CNIC_ALERT
            notes.append(f"⚠️ {CNIC_ALERT}.")

    missing = [k for k in BOOK_FIELDS if not b.get(k)]
    if missing:
        return _out(
            ask_missing(missing, b, notes),
            flow="book", pending=False, booking=b, alert=alert,
        )

    enc = db.find_enclosure(b["enclosure"])
    if enc["available"] < b["num_seats"]:
        if enc["available"] == 0:
            msg = f"😕 Sorry, the **{enc['name']}** enclosure is **sold out**."
        else:
            msg = (f"😕 Only **{enc['available']}** seat(s) are left in "
                   f"**{enc['name']}**.")
        msg += "\n\nPlease choose fewer seats or another enclosure (see the panel on the right 👉)."
        return _out(msg, flow="book", pending=False, booking=b, alert=alert)

    total = enc["price"] * b["num_seats"]
    enc_label = enc["name"] + (" ⭐ Premium" if enc["is_premium"] else "")

    # ---- user confirmed: save the booking ----
    if pending and quick == "yes":
        try:
            res = db.book_seats(
                b["name"], b["cnic"], b["email"], b["enclosure"], b["num_seats"]
            )
        except Exception as e:
            return _out(
                f"⚠️ Something went wrong while booking ({e}). Nothing was saved. "
                "Say **yes** to try again.",
                flow="book", pending=True, booking=b,
            )
        if not res["ok"]:
            return _out(
                f"😕 I couldn't complete the booking: {res['error']}",
                flow="book", pending=False, booking=b,
            )

        tickets = [
            {
                "seat_id": sid,
                "png": generate_ticket(
                    res["name"], res["cnic"], sid, res["enclosure"],
                    res["price"], res["booked_at"],
                ),
            }
            for sid in res["seat_ids"]
        ]
        ok, err = send_booking_confirmation(
            res, [(t["seat_id"], t["png"]) for t in tickets]
        )
        email_line = (
            f"📧 Your tickets were also sent to **{res['email']}**."
            if ok else
            f"⚠️ Your tickets are booked, but the email could not be sent ({err}). "
            "Please download your tickets below."
        )
        first = res["name"].split()[0]
        table = md_table(
            ["Booking", "Details"],
            [
                ("🆔 Booking ID", res["booking_id"]),
                ("🏟️ Enclosure", enc_label),
                ("🎟️ Ticket IDs / seats", ids_text(res["seat_ids"])),
                ("💰 Total", f"PKR {res['total_amount']}"),
                ("🕒 Booked on", res["booked_at"].strftime("%d %b %Y, %I:%M %p")),
            ],
        )
        msg = (
            f"### ✅ Booking confirmed!\n\n🎉 Welcome to the match, **{first}**!\n\n"
            f"{table}\n\n{email_line}\n\n"
            f"📍 See you at {VENUE} on {MATCH_DATE}. Download your tickets below 👇"
        )
        return _out(msg, flow=None, pending=False, booking={}, tickets=tickets)

    # ---- show the summary and ask for confirmation ----
    table = md_table(
        ["Detail", "Your booking"],
        [
            ("👤 Name", b["name"]),
            ("🪪 CNIC", b["cnic"]),
            ("📧 Email", b["email"]),
            ("🏟️ Enclosure", enc_label),
            ("💺 Tickets", b["num_seats"]),
            ("💵 Price per ticket", f"PKR {enc['price']}"),
            ("💰 **Total amount**", f"**PKR {total}**"),
        ],
    )
    prefix = (" ".join(notes) + "\n\n") if notes else ""
    msg = (
        f"{prefix}### 🎟️ Review your booking\n\n{table}\n\n"
        "✅ Reply **yes** to confirm  ·  ❌ **no** to cancel  ·  or tell me what to change.\n\n"
        "_Demo only: no payment is taken._"
    )
    return _out(msg, flow="book", pending=True, booking=b, alert=alert)


# ======================= cancel ticket node =======================
CANCEL_EXTRACT_PROMPT = """Extract cancellation details from the user's latest message.
Return JSON only: {"ticket_ids": [integers], "cancel_all": true or false}
Rules:
- Ticket IDs are numbers from 1 to 2500.
- Ignore CNIC numbers (13 digits written with dashes) and any other long numbers.
- Set cancel_all to true only if the user wants to cancel all of their tickets.
- Use [] and false when not mentioned."""


def cancel_node(state: State):
    text = last_user_text(state)
    c = dict(state.get("cancel") or {})
    keys = ("cnic", "ticket_ids", "cancel_all")
    before = {k: c.get(k) for k in keys}
    pending = bool(state.get("pending")) and state.get("flow") == "cancel"
    quick = quick_confirmation(text)
    alert, notes = "", []

    if pending and quick == "no":
        return _out(
            "👍 Okay, I have not cancelled anything. Your tickets are still valid.",
            flow=None, pending=False, cancel={},
        )

    if not quick:
        data = ask_json(CANCEL_EXTRACT_PROMPT, f"User message: {text}")
        ids = []
        for i in data.get("ticket_ids") or []:
            if str(i).isdigit() and 1 <= int(i) <= 2500:
                ids.append(int(i))
        if ids:
            c["ticket_ids"] = sorted(set(ids))
            c["cancel_all"] = False
        if data.get("cancel_all") is True:
            c["cancel_all"] = True
            c["ticket_ids"] = []

        cnic, bad = parse_cnic(text)
        if cnic:
            c["cnic"] = cnic
        elif bad:
            c.pop("cnic", None)
            alert = CNIC_ALERT
            notes.append(f"⚠️ {CNIC_ALERT}.")

    changed = {k: c.get(k) for k in keys} != before
    ids = c.get("ticket_ids") or []
    cancel_all = bool(c.get("cancel_all"))
    prefix = (" ".join(notes) + "\n\n") if notes else ""

    if not c.get("cnic"):
        return _out(
            prefix + "❌ **Let's cancel your ticket.** Please send:\n\n"
            "🪪 Your **CNIC** with dashes: `xxxxx-xxxxxxx-x`\n\n"
            "🎟️ The **ticket ID(s)** to cancel, or say \"cancel all my tickets\".",
            flow="cancel", pending=False, cancel=c, alert=alert,
        )

    owned = {t["seat_id"]: t for t in db.get_active_tickets_by_cnic(c["cnic"])}

    if not cancel_all and not ids:
        if not owned:
            return _out(
                "😕 I couldn't find any active tickets for that CNIC.",
                flow=None, pending=False, cancel={},
            )
        table = md_table(
            ["Ticket ID", "Enclosure"],
            [(sid, t["enclosure"]) for sid, t in owned.items()],
        )
        return _out(
            f"🎟️ **Your active tickets:**\n\n{table}\n\n"
            "Tell me which ticket ID(s) to cancel, or say \"cancel all my tickets\".",
            flow="cancel", pending=False, cancel=c,
        )

    if cancel_all:
        target = sorted(owned)
        if not target:
            return _out(
                "😕 I couldn't find any active tickets for that CNIC.",
                flow=None, pending=False, cancel={},
            )
    else:
        target = [i for i in ids if i in owned]
        if len(target) != len(ids):
            c["ticket_ids"] = []
            return _out(
                "😕 I couldn't find an active ticket for that ID and CNIC. Please "
                "check both and send the ticket ID(s) again.",
                flow="cancel", pending=False, cancel=c,
            )

    # ---- user confirmed: cancel ----
    if pending and quick == "yes" and not changed:
        try:
            res = db.cancel_seats(target, c["cnic"])
        except Exception as e:
            return _out(
                f"⚠️ Something went wrong ({e}). Nothing was cancelled. "
                "Say **yes** to try again.",
                flow="cancel", pending=True, cancel=c,
            )
        if not res["ok"]:
            return _out(res["error"], flow=None, pending=False, cancel={})

        ok, err = send_cancellation_email(res)
        email_line = (
            f"📧 A cancellation email was sent to **{res['email']}**."
            if ok else f"⚠️ The cancellation email could not be sent ({err})."
        )
        table = md_table(
            ["Cancellation", "Details"],
            [
                ("🎟️ Cancelled ticket(s)", ids_text(res["seat_ids"])),
                ("🏟️ Enclosure", res["enclosure"]),
            ],
        )
        return _out(
            f"### ✅ Cancellation complete\n\n{table}\n\n"
            f"💺 The seat(s) are available for others again.\n\n{email_line}",
            flow=None, pending=False, cancel={},
        )

    # ---- show the summary and ask for confirmation ----
    table = md_table(
        ["Ticket ID / Seat", "Enclosure"],
        [(sid, owned[sid]["enclosure"]) for sid in target],
    )
    return _out(
        prefix + f"### ⚠️ Cancel {len(target)} ticket(s)?\n\n{table}\n\n"
        "✅ Reply **yes** to confirm  ·  ❌ **no** to keep them.",
        flow="cancel", pending=True, cancel=c, alert=alert,
    )


# ======================= query node =======================
def query_node(state: State):
    text = last_user_text(state)
    avail = db.get_availability()

    total = sum(e["total"] for e in avail)
    reserved = sum(e["reserved"] for e in avail)
    data_lines = "\n".join(
        f"- {e['name']}{' (Premium)' if e['is_premium'] else ''}: price PKR "
        f"{e['price']} per seat, ticket/seat IDs {e['start_id']}-{e['end_id']}, "
        f"{e['total']} total, {e['reserved']} reserved, {e['available']} available"
        for e in avail
    )

    seat_lines = ""
    if re.search(r"ticket|seat|\bid\b|booked|available|status", text, re.I):
        found = []
        for n in re.findall(r"\b\d{1,4}\b", text)[:10]:
            if 1 <= int(n) <= 2500:
                s = db.get_seat_status(int(n))
                if s:
                    found.append(
                        f"- Seat/ticket {s['seat_id']}: {s['status']} "
                        f"({s['enclosure']} enclosure, PKR {s['price']})"
                    )
        if found:
            seat_lines = "\nSpecific seat lookups:\n" + "\n".join(found)

    flow_note = ""
    if state.get("flow") == "book":
        flow_note = "\nThe user has an unfinished booking. Remind them in one short line that they can continue it."
    elif state.get("flow") == "cancel":
        flow_note = "\nThe user has an unfinished cancellation. Remind them in one short line that they can continue it."

    system = f"""You are the friendly assistant of the PSL Season 12 match ticket system.
Match: {TEAM_1.title()} vs {TEAM_2.title()}, {MATCH_DATE}, {VENUE}.
There are 5 enclosures with 500 seats each ({total} seats in total, {reserved} reserved, {total - reserved} available). Seat number equals ticket ID.

LIVE DATA (from the database right now):
{data_lines}{seat_lines}

Rules:
- Answer only from the data above. Never invent numbers.
- The page already shows a live panel with every enclosure on the right side. So answer ONLY what was asked, in 1 to 3 short lines or one small table. Do NOT list all enclosures unless the user asks about all of them.
- Use a few fitting emojis. Prices are in PKR.
- You cannot book or cancel here. If the user wants to, tell them to say for example "I want to book 2 tickets" or "I want to cancel my ticket".
- Never share personal details of any customer.{flow_note}"""

    history = [
        m for m in state["messages"][-8:]
        if isinstance(m, (HumanMessage, AIMessage))
    ]
    resp = get_llm().invoke([SystemMessage(content=system)] + history)
    return _out(
        _content_text(resp.content).strip()
        or "Sorry, I couldn't answer that. Please try again."
    )


# ======================= build the graph =======================
def build_graph():
    g = StateGraph(State)
    g.add_node("classifier", classifier_node)
    g.add_node("book_ticket", book_node)
    g.add_node("cancel_ticket", cancel_node)
    g.add_node("query", query_node)

    g.add_edge(START, "classifier")
    g.add_conditional_edges(
        "classifier",
        route_intent,
        {"book": "book_ticket", "cancel": "cancel_ticket", "query": "query"},
    )
    for node in ("book_ticket", "cancel_ticket", "query"):
        g.add_edge(node, END)

    return g.compile(checkpointer=MemorySaver())


# ======================= terminal test chat =======================
if __name__ == "__main__":
    import uuid

    graph = build_graph()
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    os.makedirs("assets", exist_ok=True)
    print("PSL 12 ticket bot. Type 'exit' to quit.")
    while True:
        user = input("\nYou: ").strip()
        if user.lower() in ("exit", "quit"):
            break
        if not user:
            continue
        out = graph.invoke({"messages": [HumanMessage(content=user)]}, config)
        if out.get("alert"):
            print("\n[POP-UP]", out["alert"])
        print("\nBot:", _content_text(out["messages"][-1].content))
        for t in out.get("tickets") or []:
            path = os.path.join("assets", f"test_ticket_{t['seat_id']}.png")
            with open(path, "wb") as f:
                f.write(t["png"])
            print("[ticket saved]", path)