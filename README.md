# PUBG op.gg Stats — Claude plugin / skill

A Claude Code / Claude Cowork plugin (also installable as a custom Agent
Skill in Claude Desktop / claude.ai) that scrapes a PUBG player's match
history from op.gg (via its internal JSON API) and ranks their teammates by
win rate, average placement, kills, and damage.

- **Browser-less**: uses plain HTTP, no browser and no cookies.
- **Zero dependencies**: Python 3.8+ standard library only.

## Install

From within Claude Code:

```bash
/plugin marketplace add jongmyung/pubg-opgg-plugin
/plugin install pubg-opgg-stats@pubg-opgg-marketplace
```

Update later with:

```bash
/plugin marketplace update pubg-opgg-marketplace
```

### Claude Desktop / claude.ai

`/plugin marketplace` is Claude Code-only. Claude Desktop and claude.ai support
the same skill as a **custom Agent Skill** upload instead:

1. Go to **Settings → Capabilities** and enable **"Code execution and file
   creation"** (required for any custom skill).
2. Download this repo, then zip just the skill folder — it must contain
   `SKILL.md` at the root of the zip:
   ```bash
   cd plugins/pubg-opgg-stats/skills
   zip -r pubg-opgg-stats.zip pubg-opgg-stats
   ```
3. Go to **Customize → Skills → "+" → Create skill → Upload a skill**, and
   upload `pubg-opgg-stats.zip`.
4. Ask Claude things like "analyze `<nickname>`'s op.gg stats" as usual.

**Caveat:** Claude Desktop/claude.ai's code execution sandbox has no outbound
internet access, so the bundled script's live HTTP calls to op.gg can't run
there directly. Claude will instead need to use its own web-fetch capability
against the endpoints documented in `SKILL.md` ("How it works") to pull the
JSON, then run the aggregation logic in code execution on that data — slower
and less automatic than running the script with `python3` somewhere that has
real network access (Claude Code, Claude Cowork, or a plain terminal).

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

### Example output

![Example terminal output of opgg_pubg.py ranking a player's teammates by win rate](assets/example-output.svg)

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
