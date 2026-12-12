import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

SCHEMA = """
CREATE TABLE IF NOT EXISTS enclosures (
    enclosure_id SERIAL PRIMARY KEY,
    name         TEXT UNIQUE NOT NULL,
    price        INTEGER NOT NULL,
    start_id     INTEGER NOT NULL,
    end_id       INTEGER NOT NULL,
    is_premium   BOOLEAN DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS bookings (
    booking_id   SERIAL PRIMARY KEY,
    name         TEXT NOT NULL,
    cnic         TEXT NOT NULL,
    email        TEXT NOT NULL,
    total_seats  INTEGER NOT NULL,
    total_amount INTEGER NOT NULL,
    booked_at    TIMESTAMPTZ DEFAULT NOW(),
    status       TEXT DEFAULT 'confirmed'
);

CREATE TABLE IF NOT EXISTS seats (
    seat_id      INTEGER PRIMARY KEY,
    enclosure_id INTEGER NOT NULL REFERENCES enclosures(enclosure_id),
    status       TEXT NOT NULL DEFAULT 'available'
                 CHECK (status IN ('available', 'booked')),
    booking_id   INTEGER REFERENCES bookings(booking_id)
);

CREATE TABLE IF NOT EXISTS booking_seats (
    id           SERIAL PRIMARY KEY,
    booking_id   INTEGER NOT NULL REFERENCES bookings(booking_id),
    seat_id      INTEGER NOT NULL REFERENCES seats(seat_id),
    status       TEXT NOT NULL DEFAULT 'active',
    cancelled_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS email_log (
    id         SERIAL PRIMARY KEY,
    booking_id INTEGER,
    recipient  TEXT,
    email_type TEXT,
    subject    TEXT,
    status     TEXT,
    sent_at    TIMESTAMPTZ DEFAULT NOW()
);
"""

ENCLOSURES = [
    ("Imran Khan",    1000,    1,  500, True),
    ("Wasim Akram",    500,  501, 1000, False),
    ("Shahid Afridi",  500, 1001, 1500, False),
    ("Javed Miandad",  500, 1501, 2000, False),
    ("Waqar Younis",   500, 2001, 2500, False),
]

def main():
    conn = psycopg2.connect(os.getenv("DATABASE_URL"))
    cur = conn.cursor()

    cur.execute(SCHEMA)

    for name, price, start, end, premium in ENCLOSURES:
        cur.execute(
            """INSERT INTO enclosures (name, price, start_id, end_id, is_premium)
               VALUES (%s, %s, %s, %s, %s)
               ON CONFLICT (name) DO NOTHING""",
            (name, price, start, end, premium),
        )

    cur.execute(
        """INSERT INTO seats (seat_id, enclosure_id)
           SELECT g, e.enclosure_id
           FROM enclosures e, generate_series(e.start_id, e.end_id) AS g
           ON CONFLICT (seat_id) DO NOTHING"""
    )

    conn.commit()

    cur.execute(
        """SELECT e.name, e.price, COUNT(s.seat_id)
           FROM enclosures e JOIN seats s USING (enclosure_id)
           GROUP BY e.enclosure_id, e.name, e.price
           ORDER BY e.enclosure_id"""
    )
    for name, price, count in cur.fetchall():
        print(f"{name}: {count} seats, PKR {price}")

    conn.close()
    print("Database setup complete.")

if __name__ == "__main__":
    main()