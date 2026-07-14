---
name: pubg-opgg-stats
description: Scrape and analyze a PUBG player's match history from op.gg via its internal JSON API. Use when the user wants to pull a PUBG op.gg player's matches, find their best/worst teammate (win rate, average placement, kills, damage), break down maps/modes, or export match data to CSV/JSON. Browser-less; runs anywhere Python 3.8+ is available (Claude Code, Claude Cowork, terminal).
---

# PUBG op.gg Stats (browser-less)

Scrape a PUBG player's matches from op.gg using its internal JSON API and rank
their teammates by performance. This version needs **no browser and no cookies**:
op.gg's profile page and API return everything over plain HTTP. It uses only the
Python standard library, so there is nothing to install.

## When to use

- "Analyze `<nickname>`'s op.gg stats", "who did they play best with?", "best/worst teammate"
- Teammate win-rate / average-placement / damage rankings
- Export a player's recent matches to CSV or JSON for further analysis

## Quick start

Run the bundled script (it does resolve -> paginate -> teammates -> aggregate -> save):

```bash
python3 scripts/opgg_pubg.py <nickname>

# reliable ranking needs a decent sample; adjust the threshold if the player has few games
python3 scripts/opgg_pubg.py <nickname> --min-games 30 --out-dir ./out

# single season: filter by UTC date (look up PUBG PC season boundaries)
python3 scripts/opgg_pubg.py <nickname> --since 2026-06-17 --until 2026-09-09
```

The script prints a ranked teammate table and the standout teammate, and writes:

- `<nickname>_matches.json` — every match with the owner's stats + teammate list
- `<nickname>_teammates.csv` — full per-teammate aggregation (all sample sizes)

## How it works (endpoints)

All requests send header `x-requested-with: XMLHttpRequest`. Only the internal
24-hex `userId` varies per player; everything else is identical.

1. **Resolve nickname -> userId**: `GET https://op.gg/pubg/user/{nickname}` and parse
   `data-p-user_id="<24-hex>"` from the returned HTML.
2. **Match list** (paginated, 20/page): `GET /pubg/api/users/{userId}/matches/recent?after={offset}`.
   Omit `after` on the first call; pass the last item's `offset` as `after` next.
   Stop when a page returns < 20 items. Each item's `participant.stats.combat`
   holds the owner's own stats (`win_place`, `kda.kills`, `damage.damage_dealt`,
   `time_survived`, `distance_traveled`). `started_at` is UTC.
3. **Teammates per match**: `GET /pubg/api/matches/{match_id}`. In `teams[]`, find the
   team whose `participants[].user.nickname` includes the owner; the other nicknames
   are teammates.

## Analysis rules

- Credit each game to every teammate present in that game.
- Metrics per teammate: games, win rate (`place == 1`), top-10 rate, average placement,
  average kills, average damage.
- **Apply a minimum-games threshold** (default 30; use 10 or lower for players with few
  games) so tiny samples do not produce misleading "best teammate" outliers.
- Report which metric drives the answer: win rate vs average placement can disagree.
- Exclude solo / event games (`queue_size` 1 or empty) from teammate analysis; the
  script already skips games with no teammates.

## Caveats

- op.gg retains only the last few months of matches; older seasons may be unavailable.
- If the profile has no data, open it on op.gg and click **Renew**, then rerun.
- Bigger samples are more reliable: a teammate that looks best over one season can be
  worst over full history (regression to noise on small samples).

## Adapting to other runtimes

If Python is unavailable but Node is, the same three endpoints work with `fetch`
(add the `x-requested-with` header). The logic in `scripts/opgg_pubg.py` maps 1:1:
`resolve_user_id` -> regex on profile HTML, `fetch_all_matches` -> paginate, and
`fetch_teammates` -> per-match lookup with a small concurrency pool.
