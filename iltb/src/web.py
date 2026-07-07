from pathlib import Path

from flask import Flask, jsonify, render_template, request

from .analyzer import generate_daily_digest, munger_analysis_for_guest
from .database import get_db, init_db

app = Flask(
    __name__,
    template_folder=str(Path(__file__).parent.parent / "templates"),
)


@app.route("/")
def index():
    init_db()
    with get_db() as conn:
        stats = {
            "guests": conn.execute("SELECT COUNT(*) FROM guests").fetchone()[0],
            "episodes": conn.execute("SELECT COUNT(*) FROM episodes").fetchone()[0],
            "sec_mapped": conn.execute(
                "SELECT COUNT(*) FROM guests WHERE sec_cik IS NOT NULL"
            ).fetchone()[0],
            "new_activities": conn.execute(
                "SELECT COUNT(*) FROM activities WHERE is_new = 1"
            ).fetchone()[0],
        }
        activities = conn.execute("""
            SELECT a.*, g.name as guest_name, g.firm
            FROM activities a JOIN guests g ON g.id = a.guest_id
            ORDER BY a.detected_at DESC LIMIT 50
        """).fetchall()
        top_guests = conn.execute("""
            SELECT name, firm, episode_count, guest_type, sec_cik, watched
            FROM guests ORDER BY episode_count DESC LIMIT 30
        """).fetchall()

    return render_template(
        "dashboard.html",
        stats=stats,
        activities=[dict(a) for a in activities],
        top_guests=[dict(g) for g in top_guests],
    )


@app.route("/api/digest")
def api_digest():
    return jsonify({"digest": generate_daily_digest()})


@app.route("/api/analyze/<guest>")
def api_analyze(guest):
    return jsonify({"report": munger_analysis_for_guest(guest)})


@app.route("/api/watch/<int:guest_id>", methods=["POST"])
def api_watch(guest_id):
    init_db()
    with get_db() as conn:
        row = conn.execute("SELECT watched FROM guests WHERE id = ?", (guest_id,)).fetchone()
        if not row:
            return jsonify({"error": "not found"}), 404
        new_val = 0 if row["watched"] else 1
        conn.execute("UPDATE guests SET watched = ? WHERE id = ?", (new_val, guest_id))
    return jsonify({"watched": bool(new_val)})


@app.route("/api/mark-read", methods=["POST"])
def mark_read():
    init_db()
    with get_db() as conn:
        conn.execute("UPDATE activities SET is_new = 0 WHERE is_new = 1")
    return jsonify({"ok": True})


def run(host="0.0.0.0", port=5001, debug=False):
    init_db()
    app.run(host=host, port=port, debug=debug)


if __name__ == "__main__":
    run(debug=True)
