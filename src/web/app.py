from pathlib import Path

from flask import Flask, jsonify, render_template

from src.database import get_all_companies, get_stats, init_db, toggle_watch
from src.fetcher import load_config

app = Flask(
    __name__,
    template_folder=str(Path(__file__).parent.parent.parent / "templates"),
)


def format_cap(val):
    if not val:
        return "—"
    if val >= 1e12:
        return f"{val/1e12:.1f}T"
    if val >= 1e9:
        return f"{val/1e9:.1f}B"
    if val >= 1e6:
        return f"{val/1e6:.0f}M"
    return f"{val:.0f}"


app.jinja_env.globals["format_cap"] = format_cap


@app.route("/")
def index():
    init_db()
    companies = get_all_companies()
    stats = get_stats()
    config = load_config()
    return render_template(
        "index.html",
        companies=companies,
        stats=stats,
        exchanges=config["exchanges"],
        last_updated=stats.get("last_updated"),
    )


@app.route("/api/watch/<ticker>", methods=["POST"])
def api_watch(ticker):
    init_db()
    watched = toggle_watch(ticker)
    return jsonify({"ticker": ticker, "watched": watched})


@app.route("/api/companies")
def api_companies():
    init_db()
    return jsonify(get_all_companies())


def run(host="0.0.0.0", port=5000, debug=False):
    init_db()
    app.run(host=host, port=port, debug=debug)


if __name__ == "__main__":
    run(debug=True)
