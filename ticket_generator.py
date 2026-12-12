import io
import os

import qrcode
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOGO_PATH = os.path.join(BASE_DIR, "assets", "logo.png")

TEAM_1 = "MULTAN SULTANS"
TEAM_2 = "KARACHI KINGS"
VENUE = "Multan Cricket Stadium"
MATCH_DATE = "5 March 2027"

W, H = 640, 1100

FONTS_REGULAR = [
    "arial.ttf",
    "DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/Library/Fonts/Arial.ttf",
]
FONTS_BOLD = [
    "arialbd.ttf",
    "DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
]


def _font(size, bold=False):
    for path in (FONTS_BOLD if bold else FONTS_REGULAR):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def _fit(draw, text, max_width, size, bold=True, min_size=18):
    """Shrink the font until the text fits the card width."""
    while size > min_size:
        f = _font(size, bold)
        if draw.textlength(text, font=f) <= max_width:
            return f
        size -= 2
    return _font(min_size, bold)


def make_logo(size=400):
    """Simple PSL Season 12 style logo drawn in code."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([0, 0, size - 1, size - 1], fill=(255, 255, 255, 255))
    p = size * 0.05
    d.ellipse([p, p, size - p, size - p], fill=(1, 65, 45, 255))
    p2 = size * 0.11
    d.ellipse(
        [p2, p2, size - p2, size - p2],
        outline=(212, 175, 55, 255),
        width=max(3, size // 45),
    )
    d.text((size / 2, size * 0.40), "PSL", font=_font(int(size * 0.30), True),
           fill=(255, 255, 255, 255), anchor="mm")
    d.text((size / 2, size * 0.64), "12", font=_font(int(size * 0.26), True),
           fill=(212, 175, 55, 255), anchor="mm")
    d.text((size / 2, size * 0.82), "SEASON", font=_font(int(size * 0.09), True),
           fill=(255, 255, 255, 255), anchor="mm")
    return img


def _load_logo():
    if os.path.exists(LOGO_PATH):
        return Image.open(LOGO_PATH).convert("RGBA")
    return make_logo()


def generate_ticket(name, cnic, ticket_id, enclosure, price, booked_at=None):
    """Return the ticket as PNG bytes. Seat number = ticket ID."""
    premium = price >= 1000
    header_color = (112, 82, 0) if premium else (1, 65, 45)
    accent = (212, 175, 55)
    dark = (30, 30, 30)
    gray = (120, 120, 120)

    card = Image.new("RGB", (W, H), (225, 229, 232))
    d = ImageDraw.Draw(card)
    cx = W // 2

    # card body + header band
    d.rounded_rectangle([20, 20, W - 20, H - 20], radius=36, fill="white")
    d.rounded_rectangle(
        [20, 20, W - 20, 340], radius=36, fill=header_color,
        corners=(True, True, False, False),
    )
    d.rectangle([20, 335, W - 20, 342], fill=accent)

    # lanyard slot, like an employee card
    d.rounded_rectangle([cx - 50, 42, cx + 50, 60], radius=9, fill=(225, 229, 232))

    # logo
    logo = _load_logo().resize((200, 200))
    card.paste(logo, (cx - 100, 80), logo)
    d.text((cx, 312), "MATCH TICKET", font=_font(26, True), fill="white", anchor="mm")

    # teams
    d.text((cx, 385), TEAM_1, font=_fit(d, TEAM_1, W - 100, 32), fill=dark, anchor="mm")
    d.text((cx, 425), "vs", font=_font(22), fill=gray, anchor="mm")
    d.text((cx, 465), TEAM_2, font=_fit(d, TEAM_2, W - 100, 32), fill=dark, anchor="mm")
    d.line([60, 505, W - 60, 505], fill=(210, 210, 210), width=2)

    # name
    d.text((cx, 535), "NAME", font=_font(18), fill=gray, anchor="mm")
    d.text((cx, 573), name.upper(), font=_fit(d, name.upper(), W - 100, 36),
           fill=dark, anchor="mm")

    # cnic
    d.text((cx, 625), "CNIC", font=_font(18), fill=gray, anchor="mm")
    d.text((cx, 660), cnic, font=_font(30, True), fill=dark, anchor="mm")

    # ticket id + seat number
    d.text((W * 0.30, 720), "TICKET ID", font=_font(18), fill=gray, anchor="mm")
    d.text((W * 0.30, 765), str(ticket_id), font=_font(46, True),
           fill=header_color, anchor="mm")
    d.text((W * 0.70, 720), "SEAT NO", font=_font(18), fill=gray, anchor="mm")
    d.text((W * 0.70, 765), str(ticket_id), font=_font(46, True),
           fill=header_color, anchor="mm")

    # enclosure
    label = f"{enclosure} Enclosure" + (" - PREMIUM" if premium else "")
    d.text((cx, 825), "ENCLOSURE", font=_font(18), fill=gray, anchor="mm")
    d.text((cx, 862), label, font=_fit(d, label, W - 100, 30),
           fill=dark, anchor="mm")

    # date + venue
    d.text((cx, 915), MATCH_DATE, font=_font(24, True), fill=dark, anchor="mm")
    d.text((cx, 947), VENUE, font=_font(22), fill=gray, anchor="mm")

    # QR code
    qr = qrcode.QRCode(box_size=6, border=1)
    qr.add_data(f"PSL12-TICKET-{ticket_id}")
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").get_image()
    qr_img = qr_img.convert("RGB").resize((110, 110))
    card.paste(qr_img, (cx - 55, 970))

    footer = (
        f"Booked: {booked_at.strftime('%d %b %Y, %I:%M %p')}"
        if booked_at else "Valid for one entry"
    )
    d.text((cx, 1095 - 28), footer, font=_font(16), fill=gray, anchor="mm")

    buf = io.BytesIO()
    card.save(buf, format="PNG")
    return buf.getvalue()


if __name__ == "__main__":
    os.makedirs(os.path.join(BASE_DIR, "assets"), exist_ok=True)
    make_logo().save(LOGO_PATH)
    sample = generate_ticket(
        "Ali Ahmed", "XXXXX-XXXXXXX-X", 601, "Wasim Akram", 500
    )
    out = os.path.join(BASE_DIR, "assets", "sample_ticket.png")
    with open(out, "wb") as f:
        f.write(sample)
    print("Saved:", out)