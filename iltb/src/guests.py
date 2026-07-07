import re
import xml.etree.ElementTree as ET
from pathlib import Path

import requests
import yaml

from .database import get_db, init_db, now_iso

CONFIG_DIR = Path(__file__).parent.parent / "config"


def load_settings() -> dict:
    with open(CONFIG_DIR / "settings.yaml") as f:
        return yaml.safe_load(f)


def load_sec_mappings() -> dict:
    with open(CONFIG_DIR / "sec_mappings.yaml") as f:
        data = yaml.safe_load(f)
    return {m["guest"]: m for m in data.get("mappings", [])}


def normalize_name(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())


def parse_guests(title: str) -> list[str]:
    """Extract guest name(s) from ILTB episode title."""
    title = (title or "").replace("–", "-").replace("—", "-")
    title = re.sub(r"\s*-\s*\[(Invest Like the Best|EP\.).*", "", title, flags=re.I)
    title = re.sub(r"\s*\(REPLAY\)\s*", "", title, flags=re.I).strip()

    if re.match(r"^A Conversation with ", title, re.I):
        rest = re.sub(r"^A Conversation with ", "", title, flags=re.I)
        parts = re.split(r"\s*&\s*|\s+and\s+", rest)
        return [_clean_guest(p) for p in parts if _clean_guest(p)]

    if " - " in title:
        guest_part = title.split(" - ", 1)[0].strip()
    elif m := re.match(r"^(.+?)\s+on\s+[A-Z]", title):
        guest_part = m.group(1).strip()
    else:
        guest_part = title.strip()

    if re.search(r"\s+and\s+", guest_part, re.I):
        parts = re.split(r"\s+and\s+", guest_part, flags=re.I)
        return [_clean_guest(p) for p in parts if _clean_guest(p)]

    cleaned = _clean_guest(guest_part)
    return [cleaned] if cleaned else []


def _clean_guest(name: str) -> str:
    name = name.strip()
    # Skip company-only episodes without person names
    skip = {"etched", "hash power", "modest proposal", "business breakdowns"}
    if normalize_name(name) in skip:
        return ""
    return name


def fetch_rss(url: str) -> str:
    settings = load_settings()
    headers = {"User-Agent": settings.get("user_agent", "ILTB-Tracker/1.0")}
    resp = requests.get(url, headers=headers, timeout=30)
    resp.raise_for_status()
    return resp.text


def import_episodes_from_rss(rss_xml: str | None = None) -> dict:
    init_db()
    settings = load_settings()
    sec_map = load_sec_mappings()

    if rss_xml is None:
        rss_xml = fetch_rss(settings["podcast"]["rss_url"])

    root = ET.fromstring(rss_xml)
    channel = root.find("channel")
    items = channel.findall("item") if channel is not None else []

    stats = {"episodes": 0, "guests": 0, "new_episodes": 0}

    with get_db() as conn:
        for item in items:
            title = item.findtext("title", "")
            link = item.findtext("link", "")
            pub = item.findtext("pubDate", "")
            desc = item.findtext("description", "") or item.findtext(
                "{http://www.itunes.com/dtds/podcast-1.0.dtd}summary", ""
            )

            ep_num = None
            m = re.search(r"EP\.(\d+)", title, re.I)
            if m:
                ep_num = int(m.group(1))

            existing = conn.execute(
                "SELECT id FROM episodes WHERE link = ?", (link,)
            ).fetchone()

            if existing:
                episode_id = existing["id"]
            else:
                cur = conn.execute(
                    """INSERT INTO episodes (episode_number, title, guest_names, published_at, link, description, imported_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        ep_num,
                        title,
                        ", ".join(parse_guests(title)),
                        pub,
                        link,
                        desc[:5000] if desc else None,
                        now_iso(),
                    ),
                )
                episode_id = cur.lastrowid
                stats["new_episodes"] += 1

            stats["episodes"] += 1

            for guest_name in parse_guests(title):
                norm = normalize_name(guest_name)
                mapping = sec_map.get(guest_name, {})

                guest_row = conn.execute(
                    "SELECT id FROM guests WHERE normalized_name = ?", (norm,)
                ).fetchone()

                if guest_row:
                    guest_id = guest_row["id"]
                    conn.execute(
                        """UPDATE guests SET episode_count = episode_count + 0,
                           last_appearance = CASE WHEN ? > COALESCE(last_appearance,'') THEN ? ELSE last_appearance END,
                           updated_at = ? WHERE id = ?""",
                        (pub, pub, now_iso(), guest_id),
                    )
                else:
                    cur = conn.execute(
                        """INSERT INTO guests (name, normalized_name, firm, guest_type, sec_cik,
                           episode_count, first_appearance, last_appearance, created_at, updated_at)
                           VALUES (?, ?, ?, ?, ?, 0, ?, ?, ?, ?)""",
                        (
                            guest_name,
                            norm,
                            mapping.get("firm"),
                            mapping.get("type"),
                            mapping.get("cik"),
                            pub,
                            pub,
                            now_iso(),
                            now_iso(),
                        ),
                    )
                    guest_id = cur.lastrowid
                    stats["guests"] += 1

                conn.execute(
                    "INSERT OR IGNORE INTO guest_episodes (guest_id, episode_id) VALUES (?, ?)",
                    (guest_id, episode_id),
                )

        # Recount episode counts
        conn.execute("""
            UPDATE guests SET episode_count = (
                SELECT COUNT(*) FROM guest_episodes WHERE guest_id = guests.id
            )
        """)

        # Apply SEC mappings to existing guests
        for name, mapping in sec_map.items():
            conn.execute(
                """UPDATE guests SET firm = COALESCE(firm, ?), guest_type = COALESCE(guest_type, ?),
                   sec_cik = COALESCE(sec_cik, ?) WHERE normalized_name = ?""",
                (
                    mapping.get("firm"),
                    mapping.get("type"),
                    mapping.get("cik"),
                    normalize_name(name),
                ),
            )

    return stats
