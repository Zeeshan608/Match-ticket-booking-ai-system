import os
import smtplib
from email.message import EmailMessage

from dotenv import load_dotenv

import db
from ticket_generator import MATCH_DATE, TEAM_1, TEAM_2, VENUE

load_dotenv()


def _setting(key):
    value = os.getenv(key)
    if value:
        return value
    try:  # when deployed on Streamlit Cloud
        import streamlit as st
        return st.secrets[key]
    except Exception:
        return None


def _send(msg):
    address = _setting("EMAIL_ADDRESS")
    password = _setting("EMAIL_APP_PASSWORD")
    if not address or not password:
        raise RuntimeError("EMAIL_ADDRESS or EMAIL_APP_PASSWORD is missing")
    password = password.replace(" ", "")  # Google shows it with spaces
    msg["From"] = f"PSL 12 Ticketing <{address}>"
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as server:
        server.login(address, password)
        server.send_message(msg)


def _safe_log(booking_id, recipient, email_type, subject, status):
    try:
        db.log_email(booking_id, recipient, email_type, subject, status)
    except Exception:
        pass  # a logging problem should never break the booking


def send_booking_confirmation(booking, tickets):
    """tickets = list of (seat_id, png_bytes). Returns (ok, error)."""
    ids = ", ".join(str(s) for s in booking["seat_ids"])
    subject = f"Your PSL 12 tickets are confirmed (Booking #{booking['booking_id']})"
    when = booking["booked_at"].strftime("%d %b %Y, %I:%M %p")

    text = f"""Dear {booking['name']},

Welcome to the match! Your booking is confirmed.

Match: {TEAM_1.title()} vs {TEAM_2.title()}
Date: {MATCH_DATE}
Venue: {VENUE}

Booking ID: {booking['booking_id']}
Enclosure: {booking['enclosure']}
Ticket / seat numbers: {ids}
Total amount: PKR {booking['total_amount']}
Booked on: {when}

Your tickets are attached to this email. Please carry a printout or show
them on your phone, together with your CNIC, at the gate.

We hope you enjoy an amazing day of cricket at PSL Season 12!

PSL 12 Ticketing Team
"""
    html = f"""
<div style="font-family:Arial,sans-serif;max-width:560px;margin:auto">
  <div style="background:#01412d;color:#fff;padding:18px;border-radius:10px 10px 0 0">
    <h2 style="margin:0">Welcome to the match!</h2>
    <p style="margin:4px 0 0;color:#d4af37">PSL Season 12</p>
  </div>
  <div style="border:1px solid #ddd;border-top:0;padding:18px;border-radius:0 0 10px 10px">
    <p>Dear <b>{booking['name']}</b>, your booking is confirmed.</p>
    <p><b>{TEAM_1.title()} vs {TEAM_2.title()}</b><br>
       {MATCH_DATE} &middot; {VENUE}</p>
    <table cellpadding="6" style="border-collapse:collapse">
      <tr><td>Booking ID</td><td><b>{booking['booking_id']}</b></td></tr>
      <tr><td>Enclosure</td><td><b>{booking['enclosure']}</b></td></tr>
      <tr><td>Ticket / seat numbers</td><td><b>{ids}</b></td></tr>
      <tr><td>Total amount</td><td><b>PKR {booking['total_amount']}</b></td></tr>
      <tr><td>Booked on</td><td>{when}</td></tr>
    </table>
    <p>Your tickets are attached. Please show them, together with your CNIC,
       at the gate.</p>
    <p>We hope you enjoy an amazing day of cricket!<br>
       <b>PSL 12 Ticketing Team</b></p>
  </div>
</div>"""

    msg = EmailMessage()
    msg["To"] = booking["email"]
    msg["Subject"] = subject
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    for seat_id, png in tickets:
        msg.add_attachment(
            png, maintype="image", subtype="png",
            filename=f"PSL12_ticket_{seat_id}.png",
        )

    try:
        _send(msg)
        _safe_log(booking["booking_id"], booking["email"], "confirmation", subject, "sent")
        return True, None
    except Exception as e:
        _safe_log(booking["booking_id"], booking["email"], "confirmation", subject, f"failed: {e}")
        return False, str(e)


def send_cancellation_email(result):
    """result = dict returned by db.cancel_seats(). Returns (ok, error)."""
    ids = ", ".join(str(s) for s in result["seat_ids"])
    subject = f"PSL 12 ticket cancellation (Booking #{result['booking_id']})"

    text = f"""Dear {result['name']},

Your cancellation has been processed.

Cancelled ticket(s): {ids}
Enclosure: {result['enclosure']}
Amount: PKR {result['amount']}

The seat(s) have been released. No payment was taken through this system,
so there is nothing to refund.

If you did not request this, please contact us immediately.

PSL 12 Ticketing Team
"""
    msg = EmailMessage()
    msg["To"] = result["email"]
    msg["Subject"] = subject
    msg.set_content(text)

    try:
        _send(msg)
        _safe_log(result["booking_id"], result["email"], "cancellation", subject, "sent")
        return True, None
    except Exception as e:
        _safe_log(result["booking_id"], result["email"], "cancellation", subject, f"failed: {e}")
        return False, str(e)


if __name__ == "__main__":
    # Test: sends a plain email to yourself. Nothing is saved in the database.
    me = _setting("EMAIL_ADDRESS")
    test = EmailMessage()
    test["To"] = me
    test["Subject"] = "PSL 12 email test"
    test.set_content("If you can read this, email sending works.")
    try:
        _send(test)
        print("Test email sent to", me)
    except Exception as e:
        print("Failed:", e)