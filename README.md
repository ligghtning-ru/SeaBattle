# SeaBattle

Pen-and-paper 10x10 Russian SeaBattle built with Python and `pygame-ce`.

I originally wrote this when I was 17 as a final OOP assignment in Tkinter. The task only needed basic ship placement and a simple opponent, so I got carried away and built a probability-map bot for fun. Two years later I came back to it to clean up the architecture, actually benchmark the bot, find the bugs I missed back then, and give it a UI that feels like playing on a squared notebook page.

The original Tkinter version is still preserved at the [`v1.0`](../../tree/v1.0) git tag, and its bot still lives inside this version as `Classic v1`.

![Main menu](assets/menu.png)

## What is in it

- Squared notebook UI drawn procedurally with `pygame-ce` (ballpoint ink strokes, hatched ships, wire spiral spine, procedural pen and splash sounds, resizable window, `F11` fullscreen).
- Manual fleet setup with 4-way rotation (`R` or right-click), click-to-remove, plus random and edge-biased (`Smart`) auto-placement.
- Classic 10x10 Russian rules with no hand-holding: sunk enemy ships do not paint free dots around their perimeter during a live game, difficulty locks as soon as the match starts, and every bot only sees a fog-of-war `BoardView`.
- Four bots, each with its own natural thinking delay so it feels like playing against an actual opponent instead of instant spam.
- Post-match `Review` mode: after a game ends, step through the whole match turn by turn with `Left` and `Right` and toggle a highlighter heatmap showing what the bot saw on every move.
- `Bot vs Bot` arena with live dual heatmaps, pause and single-step controls, speed presets (`1x`, `3x`, `10x`, `Max`), and a running session score.

![Bot vs Bot arena with heatmaps](assets/arena_heatmap.png)

## The bots

Every bot plays strictly through `BoardView` and never touches hidden ship coordinates. None of them rely on the board auto-revealing sunk-ship perimeters; each bot tracks that rule itself.

- **Easy**: random open shots and basic orthogonal follow-up after a hit.
- **Classic v1**: a faithful port of the bot I wrote at 17, quirks included. Running real benchmarks finally exposed two bugs in it: a `>=` boundary check that left a blind spot along the right and bottom edges (you can actually see `J10` sitting completely white on the right board in the screenshot above), and a state reset bug in its hunt loop that forgot previous hits.
- **Medium**: the same probability-grid idea from v1 with the edge bounds fixed, orientation-aware line hunting, and ray-length tie breaking.
- **Hard**: weighted placement density (`count * length`) for multi-deck ships, strict non-touching geometry in target mode so it locks axes and fills gaps between hits, open-neighbor tie breaking in the 1-deck endgame, and edge-biased fleet placement.

## Benchmarks

500 games per bot against random fleets (`seed=42`):

| Bot | Games | Mean | Median | P95 | Min | Max | Time |
|---|---:|---:|---:|---:|---:|---:|---:|
| Easy | 500 | 62.63 | 63.0 | 74 | 41 | 83 | 4.00s |
| Classic (v1) | 500 | 63.74 | 64.0 | 75 | 41 | 82 | 11.20s |
| Medium | 500 | 55.50 | 56.0 | 66 | 34 | 75 | 9.40s |
| Hard | 500 | 54.75 | 55.0 | 67 | 31 | 77 | 7.99s |

Funny result from measuring instead of guessing: `Classic (v1)` actually averages slightly more shots than `Easy` because of that right/bottom edge bug. Fixing it in `Medium` immediately cuts about 8 shots. Also worth keeping in mind for Russian 10x10 rules (`4, 3, 3, 2, 2, 2, 1, 1, 1, 1`): even an imaginary oracle that sinks all six multi-deck ships in 16 shots with zero misses still needs around 41 shots total just hunting the remaining four 1-deckers.

500 games per bot against edge-biased tactical fleets (`seed=42`):

| Bot | Games | Mean | Median | P95 | Min | Max | Time |
|---|---:|---:|---:|---:|---:|---:|---:|
| Easy | 500 | 62.51 | 63.0 | 74 | 36 | 83 | 13.90s |
| Classic (v1) | 500 | 64.45 | 65.0 | 76 | 46 | 85 | 24.29s |
| Medium | 500 | 58.13 | 59.0 | 68 | 32 | 76 | 21.56s |
| Hard | 500 | 56.71 | 57.0 | 68 | 34 | 77 | 20.00s |

Head-to-head duels (200 games each, alternating first turn, `seed=42`):

- `Classic (v1)` vs `Hard`: 37 to 163 (`Hard` win rate: 81.5%)
- `Medium` vs `Hard`: 93 to 107 (`Hard` win rate: 53.5%)

## Running locally

Requires Python 3.11+.

```bash
git clone https://github.com/ligghtning-ru/SeaBattle.git
cd SeaBattle
python -m venv .venv
```

Activate the virtual environment:

- Windows (PowerShell): `.\.venv\Scripts\Activate.ps1`
- Linux / macOS: `source .venv/bin/activate`

Install and run:

```bash
pip install -e ".[dev]"
python -m seabattle
```

Or run the console benchmark and test suite:

```bash
python -m seabattle.benchmark --games 500 --duel
python -m seabattle.benchmark --games 500 --tactical
pytest
```

## Controls

- `LMB`: place ship, pick up placed ship, or fire
- `R` / `RMB`: rotate ship across all 4 directions during setup
- `F11`: toggle fullscreen
- `M`: mute or unmute audio
- `H`: toggle heatmap (in Arena or post-match Review)
- `Left` / `Right` (`A` / `D`), `Home` / `End`: step through turns in Review
- `Space`: pause or resume Arena duel

## Project layout

```text
seabattle/
  core/        board rules, turn engine, random placement, dict serialization
  ai/          bot interface, 4 strategies, tactical fleet placement
  ui/          notebook renderer, sketch primitives, sounds, effects, app loop
  benchmark.py CLI runner for single-board stats and bot duels
tests/         unit tests for core, AI, placement, and headless UI
assets/        screenshots used in this README
```

`seabattle/core` and `seabattle/ai` do not import `pygame` and both expose `to_dict()` helpers, so hooking them up to a web backend later does not require rewriting the rules or bots.

## License

MIT
