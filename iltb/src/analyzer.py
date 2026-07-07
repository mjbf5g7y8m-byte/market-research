"""Generate human-readable daily digest from new activities."""

from .database import get_db, init_db


def generate_daily_digest(limit: int = 50) -> str:
    init_db()
    lines = ["# ILTB Guest Tracker — Denní přehled novinek\n"]

    with get_db() as conn:
        stats = conn.execute("SELECT COUNT(*) FROM guests").fetchone()[0]
        sec_mapped = conn.execute(
            "SELECT COUNT(*) FROM guests WHERE sec_cik IS NOT NULL AND sec_cik != ''"
        ).fetchone()[0]
        new_activities = conn.execute(
            "SELECT COUNT(*) FROM activities WHERE is_new = 1"
        ).fetchone()[0]

        lines.append(f"**Sledováno:** {stats} hostů | **SEC mapováno:** {sec_mapped} | **Nových aktivit:** {new_activities}\n")

        activities = conn.execute("""
            SELECT a.*, g.name as guest_name, g.firm
            FROM activities a
            JOIN guests g ON g.id = a.guest_id
            WHERE a.is_new = 1
            ORDER BY a.detected_at DESC
            LIMIT ?
        """, (limit,)).fetchall()

        if not activities:
            lines.append("_Žádné nové aktivity za poslední scan._\n")
            return "\n".join(lines)

        by_type = {}
        for act in activities:
            by_type.setdefault(act["activity_type"], []).append(act)

        type_labels = {
            "sec_filing": "📋 SEC Filings (nákupy/prodeje, 13F, 8-K)",
            "news": "📰 Zprávy a rozhovory",
            "iltb_episode": "🎙️ ILTB epizody",
            "podcast": "🎧 Jiné podcasty",
        }

        for atype, acts in by_type.items():
            lines.append(f"\n## {type_labels.get(atype, atype)}\n")
            for act in acts:
                firm = f" ({act['firm']})" if act["firm"] else ""
                lines.append(f"### {act['guest_name']}{firm}")
                lines.append(f"**{act['title']}**")
                if act["summary"]:
                    lines.append(act["summary"])
                if act["url"]:
                    lines.append(f"🔗 [{act['url'][:60]}...]({act['url']})")
                lines.append(f"_Zdroj: {act['source']} | {act['published_at'] or 'neznámé datum'}_\n")

    return "\n".join(lines)


def munger_analysis_for_guest(guest_name: str) -> str:
    """Buffett/Munger style quick analysis framework for a guest."""
    init_db()
    with get_db() as conn:
        guest = conn.execute(
            "SELECT * FROM guests WHERE normalized_name = ?",
            (guest_name.lower().strip(),),
        ).fetchone()
        if not guest:
            guest = conn.execute(
                "SELECT * FROM guests WHERE name LIKE ?", (f"%{guest_name}%",)
            ).fetchone()
        if not guest:
            return f"Host '{guest_name}' nenalezen v databázi."
        guest = dict(guest)

        episodes = conn.execute("""
            SELECT e.title, e.published_at, e.link
            FROM episodes e
            JOIN guest_episodes ge ON ge.episode_id = e.id
            WHERE ge.guest_id = ?
            ORDER BY e.episode_number DESC
        """, (guest["id"],)).fetchall()

        activities = conn.execute("""
            SELECT * FROM activities WHERE guest_id = ?
            ORDER BY detected_at DESC LIMIT 10
        """, (guest["id"],)).fetchall()

    lines = [
        f"# Munger/Buffett rozbor: {guest['name']}\n",
        f"**Firma:** {guest['firm'] or 'neznámá'} | **Typ:** {guest['guest_type'] or 'investor'}",
        f"**ILTB výskyty:** {guest['episode_count']} | **SEC CIK:** {guest['sec_cik'] or 'nemá'}\n",
        "## Circle of Competence",
        _competence_note(guest),
        "\n## ILTB epizody (co říkal)",
    ]
    for ep in episodes[:5]:
        lines.append(f"- [{ep['title']}]({ep['link']})")

    if guest["sec_cik"]:
        lines.extend([
            "\n## Veřejná data (SEC)",
            f"Sledujeme SEC EDGAR pro **{guest['firm']}** — 13F-HR (čtvrtletní portfolia), Form 4 (insider obchody), 8-K (material events).",
            f"🔗 [EDGAR profil](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={guest['sec_cik']})",
        ])

    if activities:
        lines.append("\n## Poslední aktivity")
        for act in activities:
            lines.append(f"- **{act['activity_type']}**: {act['title']}")

    lines.extend([
        "\n## Mungerův checklist",
        _munger_checklist(guest),
        "\n---",
        "_Toto je framework pro analýzu, ne investiční doporučení. Vždy ověř v primárních zdrojích._",
    ])
    return "\n".join(lines)


def _competence_note(guest) -> str:
    gtype = guest.get("guest_type") or ""
    notes = {
        "hedge_fund": "Aktivní správce — sleduj 13F pro změny portfolia. Munger by řekl: 'Ukaž mi incentive strukturu.'",
        "asset_manager": "Institucionální investor s dlouhým horizontem — důležitá je konzistence filozofie.",
        "vc": "Venture kapitál — jiná hra než public markets. Buffett by to nejspíš přeskočil.",
        "founder": "Operátor, ne investor — sleduj rozhovory a annual reports jejich firmy.",
        "academic": "Teoretik valuace — užitečné frameworky, ne obchodní signály.",
        "journalist": "Filtr, ne zdroj — čti pro kontext, ne pro alfa.",
    }
    return notes.get(gtype, "Investor/founder — projdi ILTB epizody a veřejné výroky.")


def _munger_checklist(guest) -> str:
    items = [
        "□ **Invertuj** — co by muselo být pravda, aby tato strategie selhala?",
        "□ **Incentive** — jak vydělává? 2/20? Permanent capital? Poplatky za AUM?",
        "□ **Kruh kompetence** — v čem je opravdu lepší než trh?",
        "□ **Konsistence** — říká totéž po 5 letech, nebo chaseuje trendy?",
        "□ **Skin in the game** — vlastní peníze v fondu?",
    ]
    if guest.get("sec_cik"):
        items.append("□ **13F diff** — co koupil/prodal oproti minulému kvartálu?")
    return "\n".join(items)
