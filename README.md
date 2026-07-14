# PUBG op.gg Stats — Claude Code plugin

A Claude Code / Claude Cowork plugin that scrapes a PUBG player's match history
from op.gg (via its internal JSON API) and ranks their teammates by win rate,
average placement, kills, and damage.

- **Browser-less**: uses plain HTTP, no browser and no cookies.
- **Zero dependencies**: Python 3.8+ standard library only.

## Install

From within Claude Code:

```bash
/plugin marketplace add <owner>/<repo>
/plugin install pubg-opgg-stats@pubg-opgg-marketplace
```

Replace `<owner>/<repo>` with the GitHub repo you push this to.

Update later with:

```bash
/plugin marketplace update pubg-opgg-marketplace
```

## Use

Once installed, just ask Claude things like:

- "Analyze `jeonghong1991`'s op.gg stats and tell me their best teammate"
- "Who did `<nickname>` win most with this season?"

Or run the bundled script directly:

```bash
python3 skills/pubg-opgg-stats/scripts/opgg_pubg.py <nickname> --min-games 30 --out-dir ./out
python3 skills/pubg-opgg-stats/scripts/opgg_pubg.py <nickname> --since 2026-06-17 --until 2026-09-09
```

Outputs `<nickname>_matches.json` and `<nickname>_teammates.csv`, plus a ranked
teammate table printed to the console.

## Repository layout

```
.
├── .claude-plugin/
│   └── marketplace.json          # marketplace catalog
├── plugins/
│   └── pubg-opgg-stats/
│       ├── .claude-plugin/
│       │   └── plugin.json        # plugin manifest
│       └── skills/
│           └── pubg-opgg-stats/
│               ├── SKILL.md
│               └── scripts/opgg_pubg.py
└── README.md
```

## Notes

- op.gg retains only the last few months of matches; older seasons may be unavailable.
- Match dates are UTC. Use `--since` / `--until` (YYYY-MM-DD) to filter a single season.
- Apply a minimum-games threshold so tiny samples don't create misleading "best teammate" outliers.

## License

MIT
