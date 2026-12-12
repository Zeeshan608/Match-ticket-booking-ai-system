import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()
url = os.getenv("DATABASE_URL")

if not url:
    print("DATABASE_URL not found in .env")
else:
    conn = psycopg2.connect(url)
    cur = conn.cursor()
    cur.execute("SELECT version();")
    print("Connected!", cur.fetchone()[0])
    conn.close()