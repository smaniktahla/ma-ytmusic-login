"""Draw the Chrome Web Store promo tiles (24-bit PNG, no alpha) into store/."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "store"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def play_icon(size: int) -> Image.Image:
    s = size * 4
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * 0.2), fill="#c4302b")
    cx, cy, r = s / 2, s / 2, s * 0.22
    d.polygon([(cx - r * 0.7, cy - r * 1.1), (cx - r * 0.7, cy + r * 1.1), (cx + r * 1.15, cy)], fill="white")
    return img.resize((size, size), Image.LANCZOS)


def tile(w: int, h: int, title: str, sub: str, tagline: str, name: str, scale: float = 1.0) -> None:
    img = Image.new("RGB", (w, h), "#1f2937")
    d = ImageDraw.Draw(img)
    d.rectangle([0, h - max(6, h // 40), w, h], fill="#c4302b")            # accent bar
    icon = int(h * 0.42)
    img.paste(play_icon(icon), (int(w * 0.07), (h - icon) // 2 - int(h * 0.02)), play_icon(icon))
    x = int(w * 0.07) + icon + int(w * 0.045)
    f_title = ImageFont.truetype(BOLD, int(h * 0.115 * scale))
    f_sub = ImageFont.truetype(REG, int(h * 0.085 * scale))
    f_tag = ImageFont.truetype(REG, int(h * 0.062 * scale))
    y = int(h * 0.28)
    d.text((x, y), title, font=f_title, fill="white"); y += int(h * 0.14)
    d.text((x, y), sub, font=f_sub, fill="#d1d5db"); y += int(h * 0.17)
    if tagline:
        d.text((x, y), tagline, font=f_tag, fill="#9ca3af")
    img.save(OUT / name)


if __name__ == "__main__":
    tile(440, 280, "YouTube Music", "login for Music Assistant", "", "promo-small-440x280.png", scale=0.85)
    tile(1400, 560, "YouTube Music login", "for Music Assistant",
         "Use the YouTube sign-in Chrome already has.", "promo-marquee-1400x560.png")
    print("written")
