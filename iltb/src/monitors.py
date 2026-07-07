import json
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus

import requests

from .database import get_db, init_db, now_iso
from .guests import load_settings, normalize_name


def _headers():
    return {"User-Agent": load_settings().get("user_agent", "ILTB-Tracker/1.0")}


def _parse_date(date_str: str) -> datetime | None:
    if not date_str:
        return None
    try:
        if "T" in date_str:
            return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return parsedate_to_datetime(date_str).astimezone(timezone.utc)
    except Exception:
        return None


def check_sec_filings(hours: int = 24) -> list[dict]:
    """Check SEC EDGAR for new filings from mapped guests."""
    init_db()
    settings = load_settings()
    filing_types = set(settings["monitoring"]["sec_filing_types"])
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    found = []

    with get_db() as conn:
        guests = conn.execute(
            "SELECT id, name, sec_cik, firm FROM guests WHERE sec_cik IS NOT NULL AND sec_cik != ''"
        ).fetchall()

        for guest in guests:
            cik = guest["sec_cik"].lstrip("0") or "0"
            cik_padded = cik.zfill(10)
            url = f"https://data.sec.gov/submissions/CIK{cik_padded}.json"

            try:
                resp = requests.get(url, headers=_headers(), timeout=15)
                if resp.status_code != 200:
                    continue
                data = resp.json()
            except Exception:
                continue

            recent = data.get("filings", {}).get("recent", {})
            forms = recent.get("form", [])
            dates = recent.get("filingDate", [])
            accessions = recent.get("accessionNumber", [])
            primary_docs = recent.get("primaryDocument", [])

            for i, form in enumerate(forms):
                if form not in filing_types:
                    continue
                filing_date = _parse_date(dates[i] if i < len(dates) else "")
                if not filing_date or filing_date < cutoff:
                    continue

                accession = accessions[i].replace("-", "") if i < len(accessions) else ""
                doc = primary_docs[i] if i < len(primary_docs) else ""
                filing_url = (
                    f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession}/{doc}"
                    if accession and doc
                    else f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type={form}"
                )

                activity = {
                    "guest_id": guest["id"],
                    "activity_type": "sec_filing",
                    "title": f"{form} filing — {guest['firm'] or guest['name']}",
                    "url": filing_url,
                    "summary": f"New SEC {form} filed on {dates[i]} by {guest['name']} ({guest['firm']})",
                    "source": "SEC EDGAR",
                    "published_at": dates[i],
                    "metadata": json.dumps({"form": form, "cik": cik_padded}),
                }
                found.append(activity)
                _upsert_activity(conn, activity)

            time.sleep(settings["monitoring"]["sec_rate_limit_seconds"])

    return found


def check_news(guest_ids: list[int] | None = None, hours: int = 24) -> list[dict]:
    """Check Google News RSS for recent mentions of guests."""
    init_db()
    settings = load_settings()
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    found = []

    with get_db() as conn:
        if guest_ids:
            placeholders = ",".join("?" * len(guest_ids))
            guests = conn.execute(
                f"SELECT id, name, firm FROM guests WHERE id IN ({placeholders})",
                guest_ids,
            ).fetchall()
        else:
            # Priority: watched + repeat guests + SEC-mapped
            guests = conn.execute("""
                SELECT id, name, firm FROM guests
                WHERE watched = 1 OR episode_count >= 2 OR sec_cik IS NOT NULL
                ORDER BY watched DESC, episode_count DESC
                LIMIT 80
            """).fetchall()

        for guest in guests:
            query = guest["name"]
            if guest["firm"]:
                query += f" {guest['firm']}"
            query += " investor OR fund OR portfolio"

            rss_url = (
                f"https://news.google.com/rss/search?q={quote_plus(query)}"
                f"&hl=en-US&gl=US&ceid=US:en"
            )

            try:
                resp = requests.get(rss_url, headers=_headers(), timeout=15)
                if resp.status_code != 200:
                    continue
                root = ET.fromstring(resp.content)
            except Exception:
                continue

            count = 0
            for item in root.findall(".//item"):
                if count >= settings["monitoring"]["max_news_per_guest"]:
                    break

                title = item.findtext("title", "")
                link = item.findtext("link", "")
                pub = item.findtext("pubDate", "")
                pub_dt = _parse_date(pub)

                if pub_dt and pub_dt < cutoff:
                    continue

                # Filter out ILTB's own episodes in news
                if "invest like the best" in title.lower():
                    continue

                activity = {
                    "guest_id": guest["id"],
                    "activity_type": "news",
                    "title": title,
                    "url": link,
                    "summary": f"News mention: {title[:200]}",
                    "source": "Google News",
                    "published_at": pub_dt.isoformat() if pub_dt else pub,
                }
                found.append(activity)
                _upsert_activity(conn, activity)
                count += 1

            time.sleep(0.5)

    return found


def check_new_iltb_episodes(hours: int = 168) -> list[dict]:
    """Flag new ILTB episodes as activities for their guests."""
    init_db()
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    found = []

    with get_db() as conn:
        episodes = conn.execute(
            "SELECT id, title, link, published_at, guest_names FROM episodes ORDER BY episode_number DESC LIMIT 20"
        ).fetchall()

        for ep in episodes:
            pub_dt = _parse_date(ep["published_at"])
            if pub_dt and pub_dt < cutoff:
                continue

            guest_names = [g.strip() for g in (ep["guest_names"] or "").split(",") if g.strip()]
            for gname in guest_names:
                guest = conn.execute(
                    "SELECT id FROM guests WHERE normalized_name = ?",
                    (normalize_name(gname),),
                ).fetchone()
                if not guest:
                    continue

                activity = {
                    "guest_id": guest["id"],
                    "activity_type": "iltb_episode",
                    "title": ep["title"],
                    "url": ep["link"],
                    "summary": f"New/recent ILTB appearance: {ep['title']}",
                    "source": "Invest Like the Best",
                    "published_at": ep["published_at"],
                }
                found.append(activity)
                _upsert_activity(conn, activity)

    return found


def _upsert_activity(conn, activity: dict) -> bool:
    try:
        conn.execute(
            """INSERT INTO activities (guest_id, activity_type, title, url, summary, source,
               published_at, detected_at, is_new, metadata)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
               ON CONFLICT(guest_id, activity_type, url) DO NOTHING""",
            (
                activity["guest_id"],
                activity["activity_type"],
                activity["title"],
                activity.get("url"),
                activity.get("summary"),
                activity.get("source"),
                activity.get("published_at"),
                now_iso(),
                activity.get("metadata"),
            ),
        )
        return conn.total_changes > 0
    except Exception:
        return False


def run_daily_scan(hours: int = 24) -> dict:
    """Run all monitors and return summary."""
    init_db()
    started = now_iso()
    results = {"sec": 0, "news": 0, "episodes": 0, "new_total": 0}

    sec_items = check_sec_filings(hours=hours)
    results["sec"] = len(sec_items)

    news_items = check_news(hours=hours)
    results["news"] = len(news_items)

    ep_items = check_new_iltb_episodes(hours=hours)
    results["episodes"] = len(ep_items)

    with get_db() as conn:
        new_count = conn.execute(
            "SELECT COUNT(*) FROM activities WHERE is_new = 1"
        ).fetchone()[0]
        results["new_total"] = new_count

        conn.execute(
            """INSERT INTO scan_log (scan_type, started_at, finished_at, items_found, status, details)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                "daily",
                started,
                now_iso(),
                results["sec"] + results["news"] + results["episodes"],
                "ok",
                json.dumps(results),
            ),
        )

    return results
