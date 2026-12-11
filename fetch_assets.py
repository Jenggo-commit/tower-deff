import os
import urllib.request
from PIL import Image

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE_DIR, "assets", "kenney_td")
os.makedirs(OUT_DIR, exist_ok=True)

RAW_BASE = "https://raw.githubusercontent.com/ETdoFresh/kenney.nl/master/tower-defense-top-down/PNG/Default%20size/"

TILES = [
    180, 181, 182, 183,
    203, 204, 205, 206,
    226, 227, 228, 229,
    245, 246, 247, 248,
    249, 250, 251, 252,
    272, 273, 274, 275,
]

for num in TILES:
    fname = f"towerDefense_tile{num:03d}.png"
    dest = os.path.join(OUT_DIR, fname)
    if not os.path.exists(dest):
        url = RAW_BASE + fname
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r, open(dest, "wb") as f:
            f.write(r.read())
    im = Image.open(dest).convert("RGBA")
    bbox = im.getbbox()
    print(f"{fname}: size={im.size}, bbox={bbox}")
