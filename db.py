import os
import re
import time
from zoneinfo import ZoneInfo

import psycopg2
import psycopg2.extras
from dotenv import load_dotenv

load_dotenv()

PKT = ZoneInfo("Asia/Karachi")
CNIC_PATTERN = re.compile(r"^\d{5}-\d{7}-\d$")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ---------- connection ----------
def _database_url():
    url = os.getenv("DATABASE_URL")
    if url:
        return url
    try:  # when deployed on Streamlit Cloud
        import streamlit as st
        return st.secrets["DATABASE_URL"]
    except Exception:
        return None


def get_conn(retries=3):
    url = _database_url()
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    last_error = None
    for _ in range(retries):  # retry because Neon may be waking up
        try:
            return psycopg2.connect(
                url, cursor_factory=psycopg2.extras.RealDictCursor
            )
        except psycopg2.OperationalError as e:
            last_error = e
            time.sleep(2)
    raise last_error


# ---------- validation ----------
def is_valid_cnic(cnic):
    return bool(CNIC_PATTERN.match(cnic.strip()))


def is_valid_email(email):
    return bool(EMAIL_PATTERN.match(email.strip()))


# ---------- read functions ----------
def get_availability():
    """Live total / reserved / available seats for every enclosure."""
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT e.enclosure_id, e.name, e.price, e.start_id, e.end_id,
                       e.is_premium,
                       COUNT(s.seat_id) AS total,
                       COUNT(*) FILTER (WHERE s.status = 'booked') AS reserved,
                       COUNT(*) FILTER (WHERE s.status = 'available') AS available
                FROM enclosures e JOIN seats s USING (enclosure_id)
                GROUP BY e.enclosure_id
                ORDER BY e.enclosure_id
                """
            )
            return cur.fetchall()
    finally:
        conn.close()


def find_enclosure(name):
    """Match 'imran', 'Imran Khan', 'wasim akram enclosure' etc."""
    name = (name or "").strip().lower()
    if not name:
        return None
    for enc in get_availability():
        enc_name = enc["name"].lower()
        if name in enc_name or enc_name in name:
            return enc
    return None


def get_seat_status(seat_id):
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT s.seat_id, s.status, e.name AS enclosure, e.price
                FROM seats s JOIN enclosures e USING (enclosure_id)
                WHERE s.seat_id = %s
                """,
                (seat_id,),
            )
            return cur.fetchone()
    finally:
        conn.close()


def get_active_tickets_by_cnic(cnic):
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT s.seat_id, e.name AS enclosure, e.price, b.booked_at
                FROM seats s
                JOIN bookings b ON b.booking_id = s.booking_id
                JOIN enclosures e ON e.enclosure_id = s.enclosure_id
                WHERE b.cnic = %s AND s.status = 'booked'
                ORDER BY s.seat_id
                """,
                (cnic,),
            )
            rows = cur.fetchall()
            for r in rows:
                r["booked_at"] = r["booked_at"].astimezone(PKT)
            return rows
    finally:
        conn.close()


# ---------- booking ----------
def book_seats(name, cnic, email, enclosure_name, num_seats):
    if num_seats < 1:
        return {"ok": False, "error": "Number of seats must be at least 1."}

    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM enclosures WHERE name ILIKE %s", (enclosure_name,)
            )
            enc = cur.fetchone()
            if not enc:
                conn.rollback()
                return {"ok": False, "error": "Enclosure not found."}

            # lock the next free seats so nobody else can take them
            cur.execute(
                """
                SELECT seat_id FROM seats
                WHERE enclosure_id = %s AND status = 'available'
                ORDER BY seat_id
                LIMIT %s
                FOR UPDATE SKIP LOCKED
                """,
                (enc["enclosure_id"], num_seats),
            )
            seat_ids = [r["seat_id"] for r in cur.fetchall()]
            if len(seat_ids) < num_seats:
                conn.rollback()
                return {
                    "ok": False,
                    "error": f"Only {len(seat_ids)} seat(s) available in the "
                             f"{enc['name']} enclosure.",
                }

            total = enc["price"] * num_seats
            cur.execute(
                """
                INSERT INTO bookings
                    (name, cnic, email, total_seats, total_amount)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING booking_id, booked_at
                """,
                (name, cnic, email, num_seats, total),
            )
            b = cur.fetchone()

            cur.execute(
                "UPDATE seats SET status = 'booked', booking_id = %s "
                "WHERE seat_id = ANY(%s)",
                (b["booking_id"], seat_ids),
            )
            cur.executemany(
                "INSERT INTO booking_seats (booking_id, seat_id) VALUES (%s, %s)",
                [(b["booking_id"], s) for s in seat_ids],
            )
        conn.commit()
        return {
            "ok": True,
            "booking_id": b["booking_id"],
            "booked_at": b["booked_at"].astimezone(PKT),
            "name": name,
            "cnic": cnic,
            "email": email,
            "enclosure": enc["name"],
            "price": enc["price"],
            "seat_ids": seat_ids,
            "total_amount": total,
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ---------- cancellation ----------
def cancel_seats(seat_ids, cnic, cancel_whole_booking=False):
    """Cancel given seat IDs (verified by CNIC). If cancel_whole_booking is
    True, every active seat of the booking that owns the first ID is cancelled."""
    ids = list(seat_ids)
    not_found = {
        "ok": False,
        "error": "No active ticket found for that ID and CNIC.",
    }
    if not ids:
        return not_found

    conn = get_conn()
    try:
        with conn.cursor() as cur:
            if cancel_whole_booking:
                cur.execute(
                    """
                    SELECT bs.seat_id FROM booking_seats bs
                    WHERE bs.status = 'active'
                      AND bs.booking_id = (
                          SELECT booking_id FROM seats
                          WHERE seat_id = %s AND status = 'booked')
                    """,
                    (ids[0],),
                )
                ids = [r["seat_id"] for r in cur.fetchall()]
                if not ids:
                    conn.rollback()
                    return not_found

            cur.execute(
                """
                SELECT s.seat_id, b.booking_id, b.cnic, b.name, b.email,
                       e.name AS enclosure, e.price
                FROM seats s
                JOIN bookings b ON b.booking_id = s.booking_id
                JOIN enclosures e ON e.enclosure_id = s.enclosure_id
                WHERE s.seat_id = ANY(%s) AND s.status = 'booked'
                FOR UPDATE OF s
                """,
                (ids,),
            )
            rows = cur.fetchall()
            if len(rows) != len(set(ids)) or any(r["cnic"] != cnic for r in rows):
                conn.rollback()
                return not_found

            cur.execute(
                "UPDATE seats SET status = 'available', booking_id = NULL "
                "WHERE seat_id = ANY(%s)",
                (ids,),
            )
            cur.execute(
                "UPDATE booking_seats SET status = 'cancelled', "
                "cancelled_at = NOW() "
                "WHERE seat_id = ANY(%s) AND status = 'active'",
                (ids,),
            )
            for bid in {r["booking_id"] for r in rows}:
                cur.execute(
                    "SELECT COUNT(*) AS n FROM booking_seats "
                    "WHERE booking_id = %s AND status = 'active'",
                    (bid,),
                )
                left = cur.fetchone()["n"]
                cur.execute(
                    "UPDATE bookings SET status = %s WHERE booking_id = %s",
                    ("cancelled" if left == 0 else "partially_cancelled", bid),
                )
        conn.commit()
        return {
            "ok": True,
            "name": rows[0]["name"],
            "email": rows[0]["email"],
            "booking_id": rows[0]["booking_id"],
            "seat_ids": sorted(ids),
            "enclosure": ", ".join(sorted({r["enclosure"] for r in rows})),
            "amount": sum(r["price"] for r in rows),
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ---------- email log ----------
def log_email(booking_id, recipient, email_type, subject, status):
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO email_log "
                "(booking_id, recipient, email_type, subject, status) "
                "VALUES (%s, %s, %s, %s, %s)",
                (booking_id, recipient, email_type, subject, status),
            )
        conn.commit()
    finally:
        conn.close()