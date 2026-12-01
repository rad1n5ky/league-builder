"""Season state: phase, date and standings."""
from __future__ import annotations

from .le90 import LE90File

PHASES = {2: "Spring training", 4: "Regular season", 7: "Postseason"}


def info(db: LE90File) -> dict:
    g = db.table("D_GAME_OPTIONS").rows[0]
    return {"phase": PHASES.get(g.get("MODESTATE"), f"Phase {g.get('MODESTATE')}"),
            "day": g.get("SEASONDATE"), "user_team": g.get("CURRENTTEAM")}


def standings(db: LE90File, teams) -> list[dict]:
    """One row per MLB club: wins, losses, home/away, division, streak and last 10."""
    t = db.table("D_SEASON_INFO")
    out = []
    for i in range(min(30, len(t.rows))):
        rec = t.children[i].get("D_SEASON_RECORD")
        if not rec or not rec.rows:
            continue
        r = rec.rows[0]
        g, w = r["GAMES"], r["WINS"]
        last = [x for x in r["LAST_10"] if x != 255]
        streak = r["STREAK"]
        streak = streak - 256 if streak > 127 else streak
        tm = teams[i]
        out.append({
            "team": i, "name": tm.full, "short": tm.short, "league": i // 15, "division": i // 5,   # the game groups standings by slot, not by DIVISION_INX
            "w": w, "l": g - w, "pct": round(w / g, 3) if g else 0.0,
            "home": f"{r['WINSHOME']}-{r['GAMESHOME'] - r['WINSHOME']}",
            "away": f"{w - r['WINSHOME']}-{(g - w) - (r['GAMESHOME'] - r['WINSHOME'])}",
            "div": f"{r['WINSDIV']}-{r['GAMESDIV'] - r['WINSDIV']}",
            "last10": f"{sum(last)}-{len(last) - sum(last)}" if last else "",
            "streak": (f"W{streak}" if streak > 0 else f"L{-streak}" if streak < 0 else ""),
        })
    # games behind within each division
    for d in {s["division"] for s in out}:
        rows = sorted((s for s in out if s["division"] == d), key=lambda s: (-s["pct"], -s["w"]))
        lead = rows[0]
        for s in rows:
            gb = ((lead["w"] - s["w"]) + (s["l"] - lead["l"])) / 2
            s["gb"] = "-" if s is lead or gb == 0 else (str(int(gb)) if gb == int(gb) else f"{gb:.1f}")
    return out
