import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).parent

ANTHROPIC_API_KEY = os.environ["ANTHROPIC_API_KEY"]
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6")

IG_USERNAME = os.getenv("IG_USERNAME", "")
IG_PASSWORD = os.getenv("IG_PASSWORD", "")
IG_SESSION_FILE = os.getenv("IG_SESSION_FILE", str(BASE_DIR / "data" / "session.json"))

DB_PATH = os.getenv("DB_PATH", str(BASE_DIR / "data" / "instagram.db"))
IMAGES_DIR = Path(os.getenv("IMAGES_DIR", str(BASE_DIR / "data" / "images")))
FONTS_DIR = BASE_DIR / "assets" / "fonts"

DRY_RUN = os.getenv("DRY_RUN", "true").lower() == "true"
POSTS_PER_DAY = int(os.getenv("POSTS_PER_DAY", "1"))
POSTING_TIMEZONE = os.getenv("POSTING_TIMEZONE", "America/New_York")
MIN_QUEUE_SIZE = int(os.getenv("MIN_QUEUE_SIZE", "10"))

STYLE_STATE_FILE = BASE_DIR / "data" / "style_state.txt"
STYLES = ["stoic", "affirmation", "challenge", "micro_lesson", "question_hook", "contrast"]

PALETTES = [
    {"name": "warm_orange", "stops": [(255, 140, 0), (200, 40, 40)]},
    {"name": "deep_blue",   "stops": [(30, 30, 80), (10, 100, 160)]},
    {"name": "forest",      "stops": [(20, 80, 40), (80, 160, 60)]},
    {"name": "charcoal",    "stops": [(30, 30, 30), (70, 70, 70)]},
]
