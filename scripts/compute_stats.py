#!/usr/bin/env python3
"""Compute every League Wrapped stat from a league.json in the shared format
(see references/data-format.md). Works for any platform. Standard library only.

Usage:
    python compute_stats.py wrapped-data/league.json [--out wrapped-data/stats.json]
"""
import argparse, json, sys
from collections import Counter, defaultdict

SLOT_ELIG = {  # lineup slot -> eligible positions; any other slot name means that position only
    "FLEX": {"RB", "WR", "TE"}, "WRRB_FLEX": {"RB", "WR"}, "REC_FLEX": {"WR", "TE"},
    "SUPER_FLEX": {"QB", "RB", "WR", "TE"}, "IDP_FLEX": {"DL", "LB", "DB"},
}
BOX_KEYS = ("td", "pass_td", "pass_yd", "rush_yd", "rec_yd", "rec", "fum", "fum_lost", "pass_int")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("league_json")
    ap.add_argument("--out")
    a = ap.parse_args()
    D = json.load(open(a.league_json, encoding="utf-8"))
    out_path = a.out or a.league_json.replace("league.json", "stats.json")
    if out_path == a.league_json:
        out_path += ".stats.json"

    for k in ("league", "teams", "players", "matchups"):
        if k not in D:
            sys.exit(f"league.json is missing '{k}' (see references/data-format.md)")
    lg, P = D["league"], D["players"]
    T = {tid: t["name"] for tid, t in D["teams"].items()}
    slots, weeks = lg["roster_slots"], lg["weeks"]
    PS = D.get("player_stats") or {}
    has_box = bool(PS)
    warn = list(D.get("warnings") or [])

    nm = lambda p: (P.get(p) or {}).get("name", p)
    pos = lambda p: (P.get(p) or {}).get("pos")
    ok = lambda p, s: pos(p) in SLOT_ELIG.get(s, {s})
    box_of = lambda w, p: PS.get(str(w), {}).get(p, {})

    # ---------- weekly results ----------
    team_week, starts, benches = [], defaultdict(list), defaultdict(list)
    by_game = defaultdict(list)
    for m in D["matchups"]:
        o, w = T[m["team"]], m["week"]
        st, bn = m["starters"], m.get("bench", [])
        act = round(sum(x["points"] for x in st), 2)
        if abs(act - m["score"]) > 0.05:
            warn.append(f"week {w} {o}: starters add up to {act} but the score is {m['score']}")
        # best lineup with hindsight: fill fixed slots first, then flex slots narrowest first
        pool = sorted(st + bn, key=lambda x: -x["points"]); best = 0
        for s in sorted(slots, key=lambda s: len(SLOT_ELIG.get(s, {s}))):
            for x in pool:
                if ok(x["player"], s):
                    best += x["points"]; pool.remove(x); break
        sit = None
        for x in st:
            for b in bn:
                d = b["points"] - x["points"]
                if ok(b["player"], x["slot"]) and d > (sit["gap"] if sit else 0):
                    sit = {"gap": round(d, 2), "week": w, "benched": nm(b["player"]), "benched_pts": b["points"],
                           "started": nm(x["player"]), "started_pts": x["points"], "slot": x["slot"]}
        box = Counter()
        for x in st:
            for k in BOX_KEYS:
                box[k] += box_of(w, x["player"]).get(k, 0)
            starts[(o, x["player"])].append((w, x["points"]))
        for b in bn:
            benches[(o, b["player"])].append((w, b["points"]))
        row = {"week": w, "team": o, "score": act, "best": round(best, 2), "sit": sit, "box": dict(box),
               "starters": [(nm(x["player"]), pos(x["player"]), x["points"]) for x in st]}
        team_week.append(row)
        if m.get("matchup_id") is not None:
            by_game[(w, m["matchup_id"])].append(row)
    games = []
    for (w, _), rs in by_game.items():
        if len(rs) != 2:
            continue
        x, y = rs
        x["opp"], y["opp"], x["opp_score"], y["opp_score"] = y["team"], x["team"], y["score"], x["score"]
        games.append({"week": w, "a": x["team"], "as": x["score"], "b": y["team"], "bs": y["score"],
                      "margin": round(abs(x["score"] - y["score"]), 2)})

    # ---------- per-team season ----------
    teams = {}
    for o in T.values():
        rows = [r for r in team_week if r["team"] == o]
        if not rows:
            continue
        W = sum(1 for r in rows if "opp" in r and r["score"] > r["opp_score"])
        Lo = sum(1 for r in rows if "opp" in r and r["score"] < r["opp_score"])
        ap_w = ap_l = 0
        for r in rows:
            others = [x["score"] for x in team_week if x["week"] == r["week"] and x["team"] != o]
            ap_w += sum(r["score"] > s for s in others); ap_l += sum(r["score"] < s for s in others)
        exp = round(ap_w / (len(T) - 1), 1) if len(T) > 1 else 0
        ll = [r["week"] for r in rows if "opp" in r and r["score"] < r["opp_score"] < r["best"]]
        uniq = defaultdict(set)
        for (oo, p) in starts:
            if oo == o:
                uniq[pos(p)].add(nm(p))
        box = Counter()
        for r in rows:
            box.update(r["box"])
        actual, best = sum(r["score"] for r in rows), sum(r["best"] for r in rows)
        teams[o] = {
            "record": f"{W}-{Lo}", "wins": W, "losses": Lo, "pf": round(actual, 2),
            "pa": round(sum(r.get("opp_score", 0) for r in rows), 2),
            "all_play": f"{ap_w}-{ap_l}", "expected_wins": exp, "luck": round(W - exp, 1),
            "best_week": max(r["score"] for r in rows), "worst_week": min(r["score"] for r in rows),
            "best_lineup_pts": round(best, 1), "left_on_bench": round(best - actual, 1),
            "efficiency_pct": round(100 * actual / best, 1) if best else None,
            "lineup_losses": ll, "best_lineup_record": f"{W + len(ll)}-{Lo - len(ll)}",
            "perfect_lineups": sum(1 for r in rows if abs(r["best"] - r["score"]) < 0.01),
            "worst_sits": sorted([r["sit"] for r in rows if r["sit"]], key=lambda s: -s["gap"])[:3],
            "box": dict(box) if has_box else None,
            "unique_starters": {k: sorted(v) for k, v in uniq.items() if k},
            "unique_starter_count": sum(len(v) for v in uniq.values()),
            "zero_point_starts": [(r["week"], n, ps) for r in rows for n, ps, pt in r["starters"] if pt <= 0],
        }
    for i, o in enumerate(sorted(teams, key=lambda o: -teams[o]["pf"])):
        teams[o]["pf_rank"] = i + 1

    # ---------- player-level ----------
    top_games = sorted(((pt, r["week"], r["team"], n) for r in team_week for n, _, pt in r["starters"]), reverse=True)[:10]
    one_man = [{"week": r["week"], "player": n, "pts": pt, "player_team": r["team"], "beaten_team": x["team"],
                "team_score": x["score"], "outscored": pt > x["score"]}
               for r in team_week for n, _, pt in r["starters"]
               for x in team_week if x["week"] == r["week"] and x["team"] != r["team"] and x["score"] < pt + 5]
    bench_vs_start = []
    for k in set(starts) | set(benches):
        if pos(k[1]) == "QB":
            continue  # backup QBs pile up meaningless bench points
        sb, ss = sum(v for _, v in benches.get(k, [])), sum(v for _, v in starts.get(k, []))
        if sb > ss and len(starts.get(k, [])) >= 3:  # started regularly, still scored more on the bench
            bench_vs_start.append({"team": k[0], "player": nm(k[1]), "bench_pts": round(sb, 1),
                                   "bench_weeks": len(benches[k]), "start_pts": round(ss, 1), "starts": len(starts[k])})
    bench_vs_start.sort(key=lambda x: -(x["bench_pts"] - x["start_pts"]))

    player_rec, team_rec = {}, {}
    if has_box:
        for k in ("rush_yd", "rec_yd", "rec", "pass_yd", "td"):
            player_rec[k] = sorted(((box_of(m["week"], x["player"]).get(k, 0), m["week"], T[m["team"]], nm(x["player"]))
                                    for m in D["matchups"] for x in m["starters"]), reverse=True)[:5]
        for k in ("td", "rush_yd", "rec_yd", "rec", "fum", "fum_lost", "pass_int"):
            vals = [(r["box"].get(k, 0), r["week"], r["team"]) for r in team_week]
            team_rec[k] = {"top": sorted(vals, reverse=True)[:5], "low": sorted(vals)[:3]}

    # ---------- transactions ----------
    draft_by_pick = {(str(lg["season"]), d["round"], d["original_team"]): d for d in D.get("draft") or []}
    trades, adds, faab, bids = [], Counter(), Counter(), []
    for t in sorted(D.get("transactions") or [], key=lambda t: t.get("time") or 0):
        if t["type"] in ("waiver", "free_agent"):
            for p, tid in t["adds"].items():
                adds[T[tid]] += 1; faab[T[tid]] += t.get("bid") or 0
                if t.get("bid"):
                    bids.append({"amount": t["bid"], "team": T[tid], "player": nm(p), "week": t.get("week")})
            continue
        if t["type"] != "trade":
            continue
        leg = max(1, t.get("week") or 1)
        sides = {T[tid]: {"got": [], "pts": 0.0, "starts": 0, "future": []} for tid in t["teams"]}
        for p, tid in t["adds"].items():
            o = T[tid]; s = [x for x in starts.get((o, p), []) if x[0] >= leg]
            v = round(sum(x[1] for x in s), 1)
            sides[o]["got"].append(f"{nm(p)} ({v} pts in {len(s)} starts)"); sides[o]["pts"] += v; sides[o]["starts"] += len(s)
        for pk in t.get("picks") or []:
            o = T[pk["to"]]; d = draft_by_pick.get((pk["season"], pk["round"], pk["original_team"]))
            if d:
                s = starts.get((T[d["team"]], d["player"]), []) if T[d["team"]] == o else []
                v = round(sum(x[1] for x in s), 1)
                sides[o]["got"].append(f"{pk['season']} R{pk['round']} -> {nm(d['player'])} ({v} pts in {len(s)} starts)")
                sides[o]["pts"] += v
            else:
                sides[o]["future"].append(f"{pk['season']} round {pk['round']} pick ({T[pk['original_team']]}'s original)")
        for f in t.get("faab") or []:
            sides[T[f["to"]]]["future"].append(f"${f['amount']} FAAB")
        trades.append({"week": t.get("week"), "sides": sides})

    # ---------- rosters now ----------
    stacks, injured = {}, {}
    for tid, ps in (D.get("rosters") or {}).items():
        c = defaultdict(list)
        for p in ps:
            if (P.get(p) or {}).get("nfl_team"):
                c[P[p]["nfl_team"]].append(f"{nm(p)} ({pos(p)})")
        stacks[T[tid]] = sorted(((len(v), k, v) for k, v in c.items()), reverse=True)[:2]
        injured[T[tid]] = sorted(f"{nm(p)} ({P[p]['injury']})" for p in ps
                                 if (P.get(p) or {}).get("injury") in ("IR", "Out", "Sus", "PUP", "NA"))
    draft = [{"pick": d["pick"], "round": d["round"], "team": T[d["team"]], "original_owner": T.get(d["original_team"]),
              "player": nm(d["player"]), "pos": pos(d["player"]),
              "starts": len(starts.get((T[d["team"]], d["player"]), [])),
              "start_pts": round(sum(x[1] for x in starts.get((T[d["team"]], d["player"]), [])), 1)}
             for d in sorted(D.get("draft") or [], key=lambda d: d["pick"])]

    wk = lambda w: [r for r in team_week if r["week"] == w]
    out = {
        "league": {**lg, "platform": D.get("platform"), "teams": len(T),
                   "total_points": round(sum(r["score"] for r in team_week), 1), "has_box_scores": has_box},
        "warnings": warn, "teams": teams, "games": sorted(games, key=lambda x: x["margin"]),
        "weekly": [{"week": w, "high": max(wk(w), key=lambda r: r["score"])["team"], "high_score": max(r["score"] for r in wk(w)),
                    "low": min(wk(w), key=lambda r: r["score"])["team"], "low_score": min(r["score"] for r in wk(w))}
                   for w in range(1, weeks + 1) if wk(w)],
        "top_player_games": top_games, "one_man_army": sorted(one_man, key=lambda x: x["team_score"] - x["pts"])[:10],
        "bench_vs_start": bench_vs_start[:15], "player_week_records": player_rec, "team_week_records": team_rec,
        "trades": trades, "waiver_adds": adds.most_common(), "faab_spent": faab.most_common(),
        "biggest_bids": sorted(bids, key=lambda b: -b["amount"])[:5], "nfl_team_stacks": stacks,
        "injured_now": injured, "draft": draft,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(f"Wrote {out_path}: {len(teams)} teams, {len(games)} games, {len(trades)} trades")
    for w_ in warn:
        print("WARNING:", w_)


if __name__ == "__main__":
    sys.exit(main())
