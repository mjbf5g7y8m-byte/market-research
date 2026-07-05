import argparse
import logging
import sys

from .database import get_all_companies, get_stats, init_db, toggle_watch
from .fetcher import load_config, refresh_all


def cmd_refresh(args):
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    print("🔄 Aktualizuji data z malých evropských burz...")
    results = refresh_all()
    print(f"\n✅ Hotovo: {results['ok']} firem načteno, {results['fail']} selhalo")
    stats = get_stats()
    print(f"📊 Celkem: {stats['total']} firem, {stats['bargains']} se skóre ≥ 60")


def cmd_list(args):
    init_db()
    companies = get_all_companies()
    if args.min_score:
        companies = [c for c in companies if (c.get("score") or 0) >= args.min_score]
    if args.exchange:
        companies = [c for c in companies if c.get("exchange_code") == args.exchange]

    print(f"{'Ticker':<12} {'Skóre':>5} {'P/E':>6} {'Div%':>6} {'Název'}")
    print("-" * 70)
    for c in companies[: args.limit]:
        pe = f"{c['pe']:.1f}" if c.get("pe") else "—"
        div = f"{c['dividend_yield']:.1f}" if c.get("dividend_yield") else "—"
        print(f"{c['ticker']:<12} {c.get('score', 0):>5} {pe:>6} {div:>6} {c.get('name', '')[:40]}")


def cmd_top(args):
    args.min_score = 60
    args.limit = args.n
    args.exchange = None
    print("🏆 Top dlouhodobé kandidáty (skóre ≥ 60):\n")
    cmd_list(args)


def cmd_watch(args):
    init_db()
    watched = toggle_watch(args.ticker)
    status = "přidáno do" if watched else "odebráno ze"
    print(f"★ {args.ticker} {status} sledovaných")


def cmd_stats(args):
    init_db()
    stats = get_stats()
    print(f"Firem celkem:    {stats['total']}")
    print(f"Skóre ≥ 60:      {stats['bargains']}")
    print(f"Sledovaných:     {stats['watched']}")
    print(f"Burz:            {stats['exchanges']}")
    print(f"Poslední update: {stats['last_updated'] or 'nikdy'}")


def main():
    parser = argparse.ArgumentParser(description="EU Small Exchanges Tracker")
    sub = parser.add_subparsers(dest="command")

    p_refresh = sub.add_parser("refresh", help="Aktualizovat data ze všech burz")
    p_refresh.set_defaults(func=cmd_refresh)

    p_list = sub.add_parser("list", help="Vypsat firmy")
    p_list.add_argument("--min-score", type=int, default=0)
    p_list.add_argument("--exchange", type=str, default=None)
    p_list.add_argument("--limit", type=int, default=50)
    p_list.set_defaults(func=cmd_list)

    p_top = sub.add_parser("top", help="Top kandidáti pro dlouhodobé držení")
    p_top.add_argument("-n", type=int, default=20)
    p_top.set_defaults(func=cmd_top)

    p_watch = sub.add_parser("watch", help="Přidat/odebrat ze sledovaných")
    p_watch.add_argument("ticker")
    p_watch.set_defaults(func=cmd_watch)

    p_stats = sub.add_parser("stats", help="Statistiky trackeru")
    p_stats.set_defaults(func=cmd_stats)

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
