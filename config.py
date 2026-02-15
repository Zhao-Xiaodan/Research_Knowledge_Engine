import json
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
NOTION_API_KEY = os.getenv("NOTION_API_KEY")
NOTION_PARENT_PAGE_ID = os.getenv("NOTION_PARENT_PAGE_ID")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

DB_IDS_FILE = Path(__file__).parent / ".notion_db_ids.json"

# Gemini models — each has separate daily quota on free tier
LLM_MODEL = "gemini-2.5-flash"
LLM_FALLBACK_MODELS = ["gemini-2.5-flash-lite", "gemini-2.0-flash-lite", "gemini-2.0-flash"]


def load_db_ids() -> dict:
    """Load saved Notion database IDs."""
    if DB_IDS_FILE.exists():
        return json.loads(DB_IDS_FILE.read_text())
    return {}


def save_db_ids(db_ids: dict):
    """Save Notion database IDs to local file."""
    DB_IDS_FILE.write_text(json.dumps(db_ids, indent=2))
