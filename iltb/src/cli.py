import argparse
import sys
from pathlib import Path

from .analyzer import generate_daily_digest, munger_analysis_for_guest
from .database import get_db, init_db
from .guests import import_episodes_from_rss, load_settings
from .monitors import run_daily_scan


def cmd_import(args):
    print("📥 Importuji epizody z ILTB RSS...")
    stats = import_episodes_from_rss()
    with get_db() as conn:
        guests = conn.execute("SELECT COUNT(*) FROM guests").fetchone()[0]
        eps = conn.execute("SELECT COUNT(*) FROM episodes").fetchone()[0]
    print(f"✅ Epizody: {eps} (+{stats['new_episodes']} nových) | Hosté: {guests}")


def cmd_scan(args):
    hours = args.hours or 24
    print(f"🔍 Denní scan (posledních {hours}h)...")
    results = run_daily_scan(hours=hours)
    print(f"  SEC filings: {results['sec']}")
    print(f"  Zprávy:      {results['news']}")
    print(f"  Epizody:     {results['episodes']}")
    print(f"  Nových celkem: {results['new_total']}")


def cmd_digest(args):
    digest = generate_daily_digest(limit=args.limit)
    if args.output:
        Path(args.output).write_text(digest, encoding="utf-8")
        print(f"📝 Digest uložen: {args.output}")
    else:
        print(digest)


def cmd_analyze(args):
    report = munger_analysis_for_guest(args.guest)
    print(report)


def cmd_list(args):
    init_db()
    with get_db() as conn:
        if args.sec_only:
            rows = conn.execute(
                "SELECT name, firm, episode_count, sec_cik FROM guests WHERE sec_cik IS NOT NULL ORDER BY episode_count DESC"
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT name, firm, episode_count, guest_type FROM guests ORDER BY episode_count DESC LIMIT ?",
                (args.limit,),
            ).fetchall()

    print(f"{'Host':<30} {'Firma':<35} {'Ep.':>4} {'Typ/CIK'}")
    print("-" * 90)
    for r in rows:
        extra = (r["sec_cik"] if "sec_cik" in r.keys() else None) or (r["guest_type"] if "guest_type" in r.keys() else None) or ""
        print(f"{r['name']:<30} {(r['firm'] or ''):<35} {r['episode_count']:>4} {extra}")


def cmd_watch(args):
    init_db()
    with get_db() as conn:
        row = conn.execute(
            "SELECT id, watched FROM guests WHERE name LIKE ?", (f"%{args.guest}%",)
        ).fetchone()
        if not row:
            print(f"Host '{args.guest}' nenalezen")
            return
        new_val = 0 if row["watched"] else 1
        conn.execute("UPDATE guests SET watched = ? WHERE id = ?", (new_val, row["id"]))
        status = "přidán do" if new_val else "odebrán ze"
        print(f"★ {args.guest} {status} sledovaných")


def cmd_stats(args):
    init_db()
    with get_db() as conn:
        guests = conn.execute("SELECT COUNT(*) FROM guests").fetchone()[0]
        eps = conn.execute("SELECT COUNT(*) FROM episodes").fetchone()[0]
        sec = conn.execute("SELECT COUNT(*) FROM guests WHERE sec_cik IS NOT NULL").fetchone()[0]
        watched = conn.execute("SELECT COUNT(*) FROM guests WHERE watched = 1").fetchone()[0]
        activities = conn.execute("SELECT COUNT(*) FROM activities").fetchone()[0]
        new = conn.execute("SELECT COUNT(*) FROM activities WHERE is_new = 1").fetchone()[0]
        last_scan = conn.execute(
            "SELECT finished_at, items_found FROM scan_log ORDER BY id DESC LIMIT 1"
        ).fetchone()

    settings = load_settings()
    print(f"Podcast:     {settings['podcast']['name']}")
    print(f"Epizody:     {eps}")
    print(f"Hosté:       {guests}")
    print(f"SEC map.:    {sec}")
    print(f"Sledovaní:   {watched}")
    print(f"Aktivity:    {activities} ({new} nových)")
    if last_scan:
        print(f"Poslední scan: {last_scan['finished_at']} ({last_scan['items_found']} položek)")


def main():
    parser = argparse.ArgumentParser(description="ILTB Guest Tracker")
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("import", help="Importovat všechny epizody a hosty z RSS")
    p.set_defaults(func=cmd_import)

    p = sub.add_parser("scan", help="Denní scan nových dat (SEC, zprávy)")
    p.add_argument("--hours", type=int, default=24)
    p.set_defaults(func=cmd_scan)

    p = sub.add_parser("digest", help="Vygenerovat denní přehled novinek")
    p.add_argument("--limit", type=int, default=50)
    p.add_argument("-o", "--output", type=str)
    p.set_defaults(func=cmd_digest)

    p = sub.add_parser("analyze", help="Munger/Buffett rozbor hosta")
    p.add_argument("guest", type=str)
    p.set_defaults(func=cmd_analyze)

    p = sub.add_parser("list", help="Seznam hostů")
    p.add_argument("--limit", type=int, default=30)
    p.add_argument("--sec-only", action="store_true")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("watch", help="Sledovat hosta")
    p.add_argument("guest", type=str)
    p.set_defaults(func=cmd_watch)

    p = sub.add_parser("stats", help="Statistiky")
    p.set_defaults(func=cmd_stats)

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
