<div align="center">

<img src="assets/logo.png" alt="PSL Season 12 logo" width="130"/>

# 🏏 PSL 12 Match Ticket Booking AI System

### An agentic AI chatbot that books and cancels cricket match tickets, built with LangGraph, LangChain, Groq and PostgreSQL

**Multan Sultans vs Karachi Kings · 5 March 2027 · Multan Cricket Stadium**

<br/>

[![Live Demo](https://img.shields.io/badge/🚀_LIVE_DEMO-Open_the_App-01412d?style=for-the-badge&logo=streamlit&logoColor=white)](https://match-ticket-booking-ai-system-804.streamlit.app/)

<br/>

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Agent_Workflow-1C3C3C?style=flat-square)
![LangChain](https://img.shields.io/badge/LangChain-Framework-1C3C3C?style=flat-square)
![Groq](https://img.shields.io/badge/Groq-LLM_Inference-F55036?style=flat-square)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Frontend-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)
![Status](https://img.shields.io/badge/Status-Completed-brightgreen?style=flat-square)

</div>

---

## 📌 Overview

**PSL 12 Match Ticket Booking AI System** is a conversational ticketing platform. Instead of filling in forms, users simply **chat in plain English**. An AI **classifier node** reads each message and routes it to the right part of the system: booking a ticket, cancelling a ticket, or answering a general question.

The project is built like a real product: it uses a live cloud database, prevents double booking with database transactions, verifies identity with the CNIC, sends confirmation emails with attached tickets, and generates a downloadable ID-card style ticket for every seat.

> 🎓 This is a practice project made to learn **Agentic AI** and **LangGraph**. No real payments are processed.

---

## 🚀 Live Demo

👉 **[https://match-ticket-booking-ai-system-804.streamlit.app/](https://match-ticket-booking-ai-system-804.streamlit.app/)**

> The app runs on Streamlit Community Cloud. If it has been idle, it may take a few seconds to wake up.

**Try these messages:**

| You say | What happens |
|---|---|
| `What is the price of Imran Khan enclosure?` | The query node answers from live database data |
| `I want to book 2 tickets` | The booking node asks for your details step by step |
| `I want to cancel ticket 5` | The cancel node verifies your CNIC and cancels the seat |

---

## ✨ Features

### 🎟️ Smart Booking
- Natural language chat with **conversation memory**, so the bot remembers what you already told it
- Collects **name, CNIC, email, enclosure and number of seats**
- Shows a **review summary** (tickets, enclosure, total amount) and books only after you confirm
- A unique **ticket ID for every seat**, where the **seat number equals the ticket ID**
- Date and time of every booking stored in the database

### ❌ Safe Cancellation
- Cancel a **single ticket** or **all your tickets**
- Verified using **ticket ID + CNIC**
- Cancelled seats are **returned to the correct enclosure** automatically
- Cancellation confirmation email sent instantly

### 💬 Live Query Assistant
- Ticket prices, available seats, reserved seats and the status of any ticket ID
- Every answer is read **live from the database**, so the numbers are always current

### 🪪 Downloadable ID-Card Tickets
- Portrait **employee-card style PNG ticket** with the PSL 12 logo
- Shows **name, CNIC, ticket ID, seat number, enclosure, match, date, venue** and a **QR code**
- Premium enclosure tickets get a distinct gold design
- Download from the app and receive them as **email attachments**

### 📧 Email Automation
- Welcome and confirmation email with all tickets attached
- Cancellation confirmation email
- Every email is recorded in an `email_log` table

### 🛡️ Reliability and Validation
- CNIC must follow the `xxxxx-xxxxxxx-x` format, and a **pop-up warning** appears if dashes are missing
- Email format validation
- Row locking (`FOR UPDATE SKIP LOCKED`) so **two people can never get the same seat**
- Booking and cancellation are **atomic**: they are saved completely or not at all
- Neon wake-up retries so the app stays smooth after idle periods

---

## 🏟️ Enclosures and Pricing

Each enclosure has **500 seats**, named after Pakistani cricket legends.

| # | Enclosure | Seat / Ticket IDs | Price per seat |
|:-:|---|:-:|:-:|
| 1 | ⭐ **Imran Khan** (Premium) | 1 – 500 | **PKR 1000** |
| 2 | Wasim Akram | 501 – 1000 | PKR 500 |
| 3 | Shahid Afridi | 1001 – 1500 | PKR 500 |
| 4 | Javed Miandad | 1501 – 2000 | PKR 500 |
| 5 | Waqar Younis | 2001 – 2500 | PKR 500 |

**Total capacity: 2,500 seats.**

---

## 🧠 How It Works

The heart of the project is a **LangGraph** workflow. Every user message passes through a classifier, which decides which node should handle it.

```mermaid
flowchart TD
    U([👤 User message]) --> C{🧭 Classifier Node}
    C -->|book| B[🎟️ Book Ticket Node]
    C -->|cancel| X[❌ Cancel Ticket Node]
    C -->|query| Q[💬 Query Node]

    B --> D[(🐘 Neon PostgreSQL)]
    X --> D
    Q --> D

    B --> T[🪪 Ticket Generator<br/>PNG + QR code]
    B --> E[📧 Email Service<br/>Gmail SMTP]
    X --> E

    B --> R([💬 Reply to user])
    X --> R
    Q --> R

    M[(🧠 MemorySaver<br/>Conversation memory)] -.-> C
```

**The three nodes**

| Node | Job |
|---|---|
| 🧭 **Classifier** | Understands the message and routes it. A plain "yes" or "no" during a pending confirmation goes straight back to the active flow. |
| 🎟️ **Book Ticket** | Extracts details, validates them, shows a summary, waits for confirmation, then books, generates tickets and sends the email. |
| ❌ **Cancel Ticket** | Verifies the CNIC, shows what will be cancelled, asks for confirmation, releases the seats and sends the email. |
| 💬 **Query** | Answers questions about prices, availability and ticket status using live database data. |

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| **Agent workflow** | LangGraph (state graph, conditional routing, `MemorySaver` checkpointer) |
| **LLM framework** | LangChain |
| **LLM** | Groq API with `openai/gpt-oss-120b` |
| **Database** | PostgreSQL on Neon (serverless), managed with pgAdmin |
| **DB driver** | psycopg2 |
| **Frontend** | Streamlit with custom CSS |
| **Ticket image** | Pillow and qrcode |
| **Email** | Gmail SMTP (App Password) |
| **Deployment** | Streamlit Community Cloud and GitHub |

---

## 🗄️ Database Design

```
enclosures ──< seats >── bookings ──< booking_seats
                                  
email_log   (every email sent)
```

| Table | Purpose |
|---|---|
| `enclosures` | The 5 enclosures with price, ID range and premium flag |
| `seats` | All **2,500 seats** (IDs 1 to 2500) with status `available` or `booked` |
| `bookings` | One row per booking: auto-increment ID, name, CNIC, email, seats, amount and **timestamp** |
| `booking_seats` | Every ticket in a booking with its status and cancellation time, giving a full history |
| `email_log` | A record of every confirmation and cancellation email |

---

## 📂 Project Structure

```
match-ticket-booking-ai-system/
│
├── app.py                 # Streamlit frontend (chat UI, live panel, downloads)
├── graph.py               # LangGraph: classifier, book, cancel and query nodes
├── db.py                  # Database layer: availability, booking, cancellation
├── email_service.py       # Gmail SMTP emails with ticket attachments
├── ticket_generator.py    # ID-card style PNG ticket with logo and QR code
├── setup_db.py            # Creates the tables and seeds the 2,500 seats
├── requirements.txt       # Python dependencies
├── assets/
│   └── logo.png           # PSL 12 style logo
├── .streamlit/
│   └── config.toml        # App theme
├── .gitignore
└── README.md
```

---

## ⚙️ Run It Locally

### 1️⃣ Prerequisites
- Python 3.10 or newer
- A free [Neon](https://neon.tech) PostgreSQL database
- A free [Groq](https://console.groq.com) API key
- A Gmail account with **2-Step Verification** and an **App Password**

### 2️⃣ Clone and install

```bash
git clone https://github.com/YOUR-USERNAME/match-ticket-booking-ai-system.git
cd match-ticket-booking-ai-system

python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 3️⃣ Add your secrets

Create a file named `.env` in the project root:

```env
DATABASE_URL=postgresql://user:password@your-host.neon.tech/neondb?sslmode=require
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b
EMAIL_ADDRESS=yourname@gmail.com
EMAIL_APP_PASSWORD=your_16_character_app_password
```

> 🔒 `.env` is listed in `.gitignore`. **Never push your secrets to GitHub.**

### 4️⃣ Create the database tables

```bash
python setup_db.py
```

This creates all tables and seeds the 2,500 seats. You should see 5 enclosures with 500 seats each.

### 5️⃣ Start the app

```bash
streamlit run app.py
```

Open **http://localhost:8501** in your browser.

---

## ☁️ Deploy on Streamlit Community Cloud

1. Push the project to GitHub (without `.env`).
2. Go to [share.streamlit.io](https://share.streamlit.io) and click **Create app**.
3. Select your repository, branch `main` and the main file `app.py`.
4. Open **Advanced settings → Secrets** and paste:

```toml
DATABASE_URL = "postgresql://user:password@your-host.neon.tech/neondb?sslmode=require"
GROQ_API_KEY = "your_groq_api_key"
GROQ_MODEL = "openai/gpt-oss-120b"
EMAIL_ADDRESS = "yourname@gmail.com"
EMAIL_APP_PASSWORD = "your_16_character_app_password"
```

5. Click **Deploy**.

---

## 💬 Example Conversation

```text
👤 You:  I want to book tickets
🤖 Bot:  🎟️ Let's book your tickets! Please send your full name, CNIC
         (xxxxx-xxxxxxx-x), email, enclosure and number of seats.

👤 You:  I'm Ali Ahmed, 2 seats in Imran Khan
🤖 Bot:  ✅ Saved: name, enclosure, seats. Still needed: CNIC and email.

👤 You:  xxxxx-xxxxxxx-x, ali@example.com
🤖 Bot:  🎟️ Review your booking
         Tickets: 2 · Enclosure: Imran Khan ⭐ · Total: PKR 2000
         Reply yes to confirm, no to cancel.

👤 You:  yes
🤖 Bot:  ✅ Booking confirmed! Ticket IDs: 1, 2
         📧 Your tickets were also sent to your email.
```

---

## 🔐 Security and Design Decisions

- **Why PostgreSQL and not Google Sheets?** Seat allocation needs transactions and row locking. A spreadsheet cannot guarantee that two users will not receive the same seat.
- **Seat-per-row design:** every seat is a row in the database. That matches the ID scheme exactly and makes cancellation a simple update.
- **CNIC verification:** a ticket can be cancelled only by the CNIC that booked it. The error message is the same for a wrong ID and a wrong CNIC, so nobody can use it to guess valid ticket IDs.
- **Confirmation before every change:** the bot shows what will happen and waits for a clear "yes" before booking or cancelling.
- **Secrets are never committed:** they live in `.env` locally and in Streamlit Secrets when deployed.

---

## 🗺️ Future Improvements

- [ ] Real payment gateway integration (JazzCash, Easypaisa or Stripe)
- [ ] Specific seat selection from a visual seat map
- [ ] Admin dashboard with sales analytics
- [ ] Urdu language support
- [ ] Persistent conversation memory with a PostgreSQL checkpointer
- [ ] SMS or WhatsApp ticket delivery
- [ ] QR code scanner for gate entry

---

## ⚠️ Disclaimer

This is an **educational practice project**. It is **not affiliated with** the Pakistan Super League, the PCB or any team. The logo is a simple placeholder drawn in code, and no real payments or real tickets are involved. Please do not use real personal data when testing the live demo.

---

## 👨‍💻 Author

<div align="center">

### **Zeeshan Ahmad**

AI student passionate about Agentic AI, LangGraph and building real-world AI systems.

[![GitHub](https://img.shields.io/badge/GitHub-Follow-181717?style=for-the-badge&logo=github)](https://github.com/YOUR-USERNAME)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-Connect-0A66C2?style=for-the-badge&logo=linkedin)](https://www.linkedin.com/in/YOUR-PROFILE)

</div>

---

## 📄 License

This project is licensed under the **MIT License**. You are free to use, learn from and build on it.

---

<div align="center">

### ⭐ If you found this project useful, please give it a star!

**Made with ❤️ by Zeeshan Ahmad**

</div>
