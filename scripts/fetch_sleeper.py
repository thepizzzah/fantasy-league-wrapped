#!/usr/bin/env python3
"""Pull a Sleeper league's regular season into the shared league.json format
(see references/data-format.md). Standard library only, no login needed.

Usage:
    python fetch_sleeper.py <league_id> [--weeks N] [--out DIR]

Writes DIR/league.json (default DIR: ./wrapped-data). Raw API responses are cached
in DIR/raw so re-runs don't hit the API again; delete that folder to refresh.
"""
import argparse, json, os, sys, time, urllib.request

API = "https://api.sleeper.app/v1"
TD_KEYS = ("pass_td", "rush_td", "rec_td", "def_td", "st_td", "pr_td", "kr_td", "fum_rec_td")
STAT_KEYS = ("pass_td", "pass_yd", "rush_yd", "rec_yd", "rec", "fum", "fum_lost", "pass_int")
NON_LINEUP = {"BN", "IR", "TAXI"}


def fetch(url, path):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    req = urllib.request.Request(url, headers={"User-Agent": "league-wrapped"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read().decode("utf-8"))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)
    time.sleep(0.2)  # be polite to Sleeper
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("league_id")
    ap.add_argument("--weeks", type=int, help="last regular-season week (default: playoff_week_start - 1)")
    ap.add_argument("--out", default="wrapped-data")
    a = ap.parse_args()
    raw = os.path.join(a.out, "raw"); os.makedirs(raw, exist_ok=True)
    L = a.league_id
    g = lambda path, name: fetch(f"{API}/{path}", os.path.join(raw, name))

    league = g(f"league/{L}", "league.json")
    season = league["season"]
    weeks = a.weeks or (league["settings"].get("playoff_week_start", 15) - 1)
    users = g(f"league/{L}/users", "users.json")
    uname = {u["user_id"]: u["display_name"] for u in users}
    tname = {u["user_id"]: (u.get("metadata") or {}).get("team_name") for u in users}
    rosters = g(f"league/{L}/rosters", "rosters.json")
    scoring = league["scoring_settings"]
    slots = [s for s in league["roster_positions"] if s not in NON_LINEUP]

    teams = {str(r["roster_id"]): {"name": uname.get(r["owner_id"], f"Team {r['roster_id']}"),
                                   "team_name": tname.get(r["owner_id"])} for r in rosters}
    M = {w: g(f"league/{L}/matchups/{w}", f"m{w}.json") for w in range(1, weeks + 1)}
    S = {w: g(f"stats/nfl/regular/{season}/{w}", f"s{w}.json") for w in range(1, weeks + 1)}
    T = {w: g(f"league/{L}/transactions/{w}", f"t{w}.json") for w in range(0, weeks + 1)}
    drafts = g(f"league/{L}/drafts", "drafts.json")

    warn = []
    matchups, pstats, need = [], {}, set()
    for w in range(1, weeks + 1):
        pstats[str(w)] = {}
        for m in M[w]:
            pts = m.get("players_points") or {}
            st = [(p, slots[i]) for i, p in enumerate(m["starters"]) if p and p != "0" and i < len(slots)]
            ids = {p for p, _ in st}
            bn = [p for p in (m.get("players") or []) if p not in ids]
            need.update(m.get("players") or [])
            matchups.append({"week": w, "team": str(m["roster_id"]), "matchup_id": m.get("matchup_id"),
                             "score": m.get("points") or 0,
                             "starters": [{"player": p, "slot": s, "points": pts.get(p, 0)} for p, s in st],
                             "bench": [{"player": p, "points": pts.get(p, 0)} for p in bn]})
            bad = 0
            for p, _ in st:
                s = S[w].get(p, {})
                calc = sum(scoring.get(k, 0) * v for k, v in s.items() if k in scoring)
                bad += abs(calc - pts.get(p, 0)) > 0.05
                row = {k: s.get(k, 0) for k in STAT_KEYS}
                row["td"] = sum(s.get(k, 0) for k in TD_KEYS)
                pstats[str(w)][p] = row
            if bad:
                warn.append(f"week {w} team {teams[str(m['roster_id'])]['name']}: {bad} starter scores don't match "
                            "box-score stats x league scoring (box-score records may be off; fantasy points are fine)")

    # the season's latest completed draft (the rookie draft in keeper/dynasty leagues)
    draft = []
    done = [d for d in drafts if str(d.get("season")) == str(season) and d.get("status") == "complete"]
    for d in sorted(done, key=lambda d: d.get("start_time") or 0)[-1:]:
        det = g(f"draft/{d['draft_id']}", f"draft_{d['draft_id']}.json")
        s2r = {int(k): v for k, v in (det.get("slot_to_roster_id") or {}).items()}
        for p in g(f"draft/{d['draft_id']}/picks", f"dp_{d['draft_id']}.json"):
            need.add(p["player_id"])
            draft.append({"pick": p["pick_no"], "round": p["round"], "team": str(p["roster_id"]),
                          "original_team": str(s2r.get(p.get("draft_slot"), p["roster_id"])), "player": p["player_id"]})

    transactions = []
    for w in range(0, weeks + 1):
        for t in T[w]:
            if t.get("status") != "complete" or t["type"] not in ("trade", "waiver", "free_agent"):
                continue
            adds = {p: str(r) for p, r in (t.get("adds") or {}).items()}
            need.update(adds)
            transactions.append({
                "type": t["type"], "week": t.get("leg"), "time": t.get("status_updated"),
                "teams": [str(r) for r in t.get("roster_ids") or []], "adds": adds,
                "drops": {p: str(r) for p, r in (t.get("drops") or {}).items()},
                "bid": (t.get("settings") or {}).get("waiver_bid", 0) or 0,
                "picks": [{"season": str(pk["season"]), "round": pk["round"], "original_team": str(pk["roster_id"]),
                           "to": str(pk["owner_id"])} for pk in t.get("draft_picks") or []],
                "faab": [{"to": str(x["receiver"]), "amount": x["amount"]} for x in t.get("waiver_budget") or []],
            })

    cur = {}
    for r in rosters:
        ps = (r.get("players") or []) + (r.get("reserve") or []) + (r.get("taxi") or [])
        cur[str(r["roster_id"])] = sorted(set(ps)); need.update(ps)

    pfile = os.path.join(raw, "players_min.json")
    if os.path.exists(pfile):
        P = json.load(open(pfile, encoding="utf-8"))
    else:  # the full players file is large: keep only league players
        req = urllib.request.Request(f"{API}/players/nfl", headers={"User-Agent": "league-wrapped"})
        full = json.loads(urllib.request.urlopen(req, timeout=180).read().decode("utf-8"))
        P = {}
        for pid in need:
            x = full.get(pid, {})
            name = x.get("full_name") or f"{x.get('first_name', '')} {x.get('last_name', '')}".strip() or pid
            P[pid] = {"name": name, "pos": x.get("position"), "nfl_team": x.get("team"), "injury": x.get("injury_status")}
        json.dump(P, open(pfile, "w", encoding="utf-8"))

    out = {
        "platform": "sleeper",
        "league": {"name": league["name"], "season": str(season), "weeks": weeks, "roster_slots": slots,
                   "playoff_teams": league["settings"].get("playoff_teams"),
                   "type": {0: "redraft", 1: "keeper", 2: "dynasty"}.get(league["settings"].get("type"), "unknown")},
        "teams": teams, "players": P, "matchups": matchups, "player_stats": pstats,
        "rosters": cur, "transactions": transactions, "draft": draft, "warnings": warn,
    }
    path = os.path.join(a.out, "league.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f)
    print(f"Wrote {path}: {len(teams)} teams, weeks 1-{weeks}")
    for w_ in warn:
        print("WARNING:", w_)


if __name__ == "__main__":
    sys.exit(main())
