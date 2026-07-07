#!/usr/bin/env python3
"""Daily cron script — import + scan + digest."""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.analyzer import generate_daily_digest
from src.guests import import_episodes_from_rss
from src.monitors import run_daily_scan


def main():
    print(f"=== ILTB Daily Scan {date.today()} ===")

    print("\n1/3 Import RSS...")
    import_episodes_from_rss()

    print("\n2/3 Monitor nových dat...")
    results = run_daily_scan(hours=24)
    print(f"    SEC: {results['sec']} | News: {results['news']} | Episodes: {results['episodes']}")

    print("\n3/3 Generuji digest...")
    digest = generate_daily_digest()
    out_dir = Path(__file__).parent.parent / "data" / "digests"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"digest-{date.today().isoformat()}.md"
    out_file.write_text(digest, encoding="utf-8")
    print(f"    Uloženo: {out_file}")
    print("\n=== Hotovo ===")


if __name__ == "__main__":
    main()
