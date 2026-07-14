#!/usr/bin/env python3
"""
PUBG op.gg stats scraper (browser-less, standard library only).

Pulls a PUBG player's match history from op.gg via its internal JSON API and
aggregates per-teammate performance ("who did they play best with").

Designed to run anywhere Python 3.8+ is available (Claude Code, Claude Cowork,
a plain terminal). No third-party packages, no browser, no cookies required.

Usage:
    python3 opgg_pubg.py <nickname>
    python3 opgg_pubg.py <nickname> --min-games 30 --out-dir ./out
    python3 opgg_pubg.py <nickname> --since 2026-06-17 --until 2026-09-09

Notes:
    * op.gg only retains the last few months of matches.
    * Match dates are UTC. --since / --until accept YYYY-MM-DD (UTC).
    * Solo / event games with no teammates are ignored in the teammate table.
"""

import argparse
import csv
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = "https://op.gg"
HEADERS = {
    "user-agent": "Mozilla/5.0 (compatible; opgg-pubg-stats/1.0)",
    "x-requested-with": "XMLHttpRequest",
    "accept": "application/json, text/html",
}


def _get(url, tries=4, timeout=20):
    """GET a URL with retry/backoff. Returns raw bytes."""
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as e:
            last = e
            time.sleep(0.6 * (i + 1))
    raise RuntimeError(f"GET failed after {tries} tries: {url} ({last})")


def _get_json(url):
    return json.loads(_get(url).decode("utf-8", "replace"))


def resolve_user_id(nickname):
    """Parse the op.gg internal 24-hex userId from the profile HTML."""
    html = _get(f"{BASE}/pubg/user/{urllib.parse.quote(nickname)}").decode(
        "utf-8", "replace"
    )
    m = re.search(r'data-p-user_id="([0-9a-f]{24})"', html)
    if not m:
        raise RuntimeError(
            f"Could not resolve userId for '{nickname}'. "
            "Profile may have no data (try opening it on op.gg and hitting Renew)."
        )
    return m.group(1)


def fetch_all_matches(user_id, max_pages=200):
    """Paginate the full recent-match list. Returns normalized dicts."""
    after, all_items, pages = None, [], 0
    while pages < max_pages:
        url = f"{BASE}/pubg/api/users/{user_id}/matches/recent"
        if after:
            url += f"?after={urllib.parse.quote(str(after))}"
        data = _get_json(url)
        items = (data.get("matches") or {}).get("items") or []
        if not items:
            break
        all_items.extend(items)
        after = items[-1].get("offset")
        pages += 1
        if len(items) < 20:
            break
        time.sleep(0.15)

    out = []
    for it in all_items:
        combat = (((it.get("participant") or {}).get("stats") or {}).get("combat")) or {}
        dist = combat.get("distance_traveled") or {}
        walk = dist.get("walk_distance") or 0
        ride = dist.get("ride_distance") or 0
        place = combat.get("win_place")
        out.append(
            {
                "match_id": it.get("match_id"),
                "date": it.get("started_at"),  # UTC ISO string
                "mode": it.get("mode"),
                "type": it.get("type"),
                "queue_size": it.get("queue_size"),
                "map": it.get("map_name"),
                "lobby": it.get("total_rank"),
                "place": place,
                "kills": (combat.get("kda") or {}).get("kills"),
                "damage": round((combat.get("damage") or {}).get("damage_dealt") or 0)
                if combat
                else None,
                "survivedSec": combat.get("time_survived"),
                "distanceKm": round((walk + ride) / 1000, 2),
                "win": place == 1,
                "top10": place is not None and place <= 10,
            }
        )
    return out


def _teammates_for(match_id, owner):
    """Return list of teammate nicknames for the owner in one match."""
    try:
        data = _get_json(f"{BASE}/pubg/api/matches/{urllib.parse.quote(str(match_id))}")
    except Exception:
        return match_id, []
    for team in data.get("teams") or []:
        parts = team.get("participants") or []
        names = [((p.get("user") or {}).get("nickname")) for p in parts]
        if owner in names:
            return match_id, [n for n in names if n and n != owner]
    return match_id, []


def fetch_teammates(matches, owner, workers=8):
    """Concurrently fetch teammates for every match; mutate matches in place."""
    ids = [m["match_id"] for m in matches if m.get("match_id")]
    result = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_teammates_for, mid, owner) for mid in ids]
        done = 0
        for f in as_completed(futs):
            mid, mates = f.result()
            result[mid] = mates
            done += 1
            if done % 50 == 0 or done == len(futs):
                print(f"  teammates: {done}/{len(futs)}", file=sys.stderr)
    for m in matches:
        m["teammates"] = result.get(m["match_id"], [])
    return matches


def aggregate_teammates(matches, min_games=30):
    agg = {}
    for g in matches:
        if g.get("place") is None or not g.get("teammates"):
            continue
        for t in g["teammates"]:
            a = agg.setdefault(
                t,
                {"games": 0, "placeSum": 0, "kills": 0, "dmg": 0, "wins": 0, "top10": 0},
            )
            a["games"] += 1
            a["placeSum"] += g["place"]
            a["kills"] += g.get("kills") or 0
            a["dmg"] += g.get("damage") or 0
            if g.get("win"):
                a["wins"] += 1
            if g.get("top10"):
                a["top10"] += 1
    rows = []
    for name, a in agg.items():
        n = a["games"]
        rows.append(
            {
                "name": name,
                "games": n,
                "wins": a["wins"],
                "winRate": round(a["wins"] / n * 100, 1),
                "top10Rate": round(a["top10"] / n * 100, 1),
                "avgPlace": round(a["placeSum"] / n, 2),
                "avgKills": round(a["kills"] / n, 2),
                "avgDmg": round(a["dmg"] / n, 1),
            }
        )
    rows = [r for r in rows if r["games"] >= min_games]
    rows.sort(key=lambda r: (-r["winRate"], r["avgPlace"]))
    return rows


def _in_range(date_str, since, until):
    if not date_str:
        return False
    d = date_str[:10]
    if since and d < since:
        return False
    if until and d > until:
        return False
    return True


def _write_csv(path, rows, cols):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c) for c in cols})


def main():
    ap = argparse.ArgumentParser(description="PUBG op.gg teammate stats (browser-less).")
    ap.add_argument("nickname")
    ap.add_argument("--min-games", type=int, default=30,
                    help="min shared games to appear in the ranked table (default 30)")
    ap.add_argument("--since", help="UTC date YYYY-MM-DD (inclusive)")
    ap.add_argument("--until", help="UTC date YYYY-MM-DD (inclusive)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out-dir", default=".")
    args = ap.parse_args()

    print(f"Resolving userId for {args.nickname} ...", file=sys.stderr)
    uid = resolve_user_id(args.nickname)
    print(f"  userId={uid}", file=sys.stderr)

    print("Fetching match list ...", file=sys.stderr)
    matches = fetch_all_matches(uid)
    print(f"  {len(matches)} matches", file=sys.stderr)

    print("Fetching teammates ...", file=sys.stderr)
    fetch_teammates(matches, args.nickname, workers=args.workers)

    if args.since or args.until:
        matches = [m for m in matches if _in_range(m["date"], args.since, args.until)]
        print(f"  {len(matches)} matches after date filter", file=sys.stderr)

    table = aggregate_teammates(matches, args.min_games)

    os.makedirs(args.out_dir, exist_ok=True)
    base = os.path.join(args.out_dir, f"{args.nickname}")
    with open(base + "_matches.json", "w", encoding="utf-8") as f:
        json.dump(matches, f, ensure_ascii=False, indent=2)
    _write_csv(
        base + "_teammates.csv",
        aggregate_teammates(matches, 1),
        ["name", "games", "wins", "winRate", "top10Rate", "avgPlace", "avgKills", "avgDmg"],
    )

    print(f"\nTop teammates for {args.nickname} (>= {args.min_games} shared games):\n")
    hdr = f'{"name":20} {"games":>5} {"win%":>6} {"top10%":>7} {"avgPlace":>8} {"avgKills":>8} {"avgDmg":>7}'
    print(hdr)
    print("-" * len(hdr))
    for r in table[:15]:
        print(
            f'{r["name"][:20]:20} {r["games"]:>5} {r["winRate"]:>6} '
            f'{r["top10Rate"]:>7} {r["avgPlace"]:>8} {r["avgKills"]:>8} {r["avgDmg"]:>7}'
        )
    if table:
        best = table[0]
        print(
            f'\nBest teammate by win rate: {best["name"]} '
            f'({best["winRate"]}% wins over {best["games"]} games, avg place {best["avgPlace"]}).'
        )
    else:
        print("\nNo teammate met the min-games threshold. Try --min-games 5.")
    print(f'\nSaved: {base}_matches.json, {base}_teammates.csv', file=sys.stderr)


if __name__ == "__main__":
    main()
