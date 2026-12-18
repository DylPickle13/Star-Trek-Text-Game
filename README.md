# Star Trek — CLI Remake

A faithful command-line remake of **"Star Trek Text Game"**, written in Turing in
**2016** and uploaded to GitHub on July 20, 2020:
<https://github.com/DylPickle13/Star-Trek-Text-Game>

The original (preserved in [`legacy/Star Trek.t`](legacy/Star%20Trek.t)) is 6,832
lines of Turing — a full *graphical* application despite the name: mouse-driven
buttons, fonts, explosion animations. Fun fact: the archived repo is missing
`Coverpage.jpg` and `Enterprisedead.jpg`, which the program loads at startup via
`Pic.FileNew` — so the original **cannot even boot as archived**. This remake is
the playable artifact now.

- **Pure Python standard library.** No dependencies. Python 3.9+ (developed on 3.14).
- **No features added.** The rules, numbers, messages and turn structure match the
  original exactly. The only differences are bug fixes (below).

## Run it

```bash
python3 star_trek_text_game.py
```

```bash
# rule tests, incl. 300 full-game simulations with invariant checks
python3 -m unittest discover -s tests -v
```

## The mission (verbatim from the original manual)

The year is 2450. You are the Enterprise in sector 5. Destroy **20 Klingon ships**
in **42 days** before you run out of **10,000 power**, **100 shields** or
**100 hull integrity**. Nine sectors of 8×8 grid space. Stars (0–2 per sector)
block movement and fire. A starbase in sector 5 resupplies you — with finite stores
(3000 power / 100 shields / 50 hull) that drain every turn you stay docked.

## Display

On a real terminal the game **redraws the full screen after every command** —
clear + repaint the grid, status and message log in place, exactly like the
original's fixed panels (grid top-left, status, text screen). Nothing scrolls
away; the message log is trimmed to fit your terminal height. The status block
uses two columns when the terminal is ≥56 columns wide. When output is piped
or redirected (or `TERM=dumb`), it falls back to plain scrolling text.

```
=== Sector 5 ===
    1  2  3  4  5  6  7  8
 8   .  .  .  .  .  .  .  .
 7   *  E  .  .  .  K  .  .
 ...
Days left: 42           Hull Integrity: 100
Condition: RED          Shields: 100
Sector: 5               Klingons left: 20
                        Power Left: 10000
Klingon HP: 1:1000  2:750
---
Moved to: (2, 7)
Actions: 1) Impulse Engines  2) Phasers  3) Photon Torpedoes  4) Warp Drive  5) Sensors >
```

## Controls

| Menu | Choices |
|---|---|
| Actions | `1` Impulse (50 power) · `2` Phasers (100/300/500) · `3` Photon Torpedoes (free) · `4` Warp (500 power) · `5` Sensors (free look) |
| Docked | `1` Impulse · `2` Sensors only |
| Directions | names (`up`, `down-left`, …) or `1`–`8` |
| Cancel | `c` in any submenu — free, returns to the action menu |

As in the original **there is no pass-turn**: you must perform a real action every
turn (sensors don't end the turn). Every two actions is one day.

## Combat rules (as original)

- **Klingons**: 1000 HP each, 0–4 per sector (20 total). Each turn, every Klingon
  *in your sector* rolls 50/50: move one space, or fire. They never miss if they
  have line of sight; stars and other Klingons block fire (the starbase doesn't).
  25 damage, shields first, then hull. Klingons in other sectors are frozen.
- **Photon torpedoes**: travel in a straight line, 500 damage to the first Klingon
  on the path (friendly fire applies), blocked by stars, free and unlimited.
- **Phasers**: power choice is the cost; damage is split (`div`) across the
  surviving Klingons in your sector. Power is spent even at no targets.
- **Impulse**: move 1–7 spaces, flat 50 power. Crashing into a Klingon destroys it
  and costs you 25 hull. You cannot end on a star (you bounce off).
- **Warp**: any other sector, 500 power. Your grid position carries over — you can
  warp *into* a Klingon (it explodes; you take 25) or onto a star (you bounce off).
- **Ramming/warp-ins/deaths** resolve immediately after your action, before the
  Klingons react.

## Bug fixes (the only intentional differences)

Found by reading all 6,832 lines of the original. Each is marked `B#` in
[`star_trek_text_game.py`](star_trek_text_game.py) and covered by a regression test.

| # | Original behaviour | Fix |
|---|---|---|
| B1 | `collisiontorp`: sector 9's star checks gated on `sectorstars(8)` — sector 9's stars could fail to block torpedoes | each sector uses its own stars |
| B2 | `klingontorpcheck` (Klingon line-of-fire): same sector-9 bug | fixed |
| B3 | `klingoncheck` (Klingon movement): same sector-9 bug | fixed |
| B4 | `collisiontorp`: a torpedo hitting Klingon 4 (sector 1) checked `klingonhealth(5)` — a *sector 2* ship — so torpedoes flew through Klingon 4 unharmed whenever sector 2 was empty | checks the correct ship |
| B5 | `klingonfire`: one blocked-flag shared across all eight direction scans — a single blocked line cancelled every later firing opportunity that turn (violating "they never miss") | each scan independent |
| B6 | invisible 1200-HP "phantom" slots (decoys for unused placement slots) blocked Klingon line-of-fire, though ignored everywhere else | phantoms removed entirely — they were never drawn, moved, or damageable; all real Klingons have 1000 HP as the manual states |
| B7 | `klingonmove`: re-rolled *forever* when all eight directions were blocked — a real game hang | each direction tried once; Klingon stays put if all blocked |
| B8 | Enterprise/starbase placement re-rolled until x **and** y differed — also banned sharing a row or column | re-roll only when on the same square |
| B9 | sensors legend promised "# of Starbases" (and the manual says sensors detect starbases) but the value was never drawn | starbase count shown per sector |
| B10 | Klingon placement, sector 3: the (10,12) overlap pair was missing and a stray cross-sector (9,13) check was present — two sector-3 Klingons could share a square | all ships in a sector guaranteed distinct |
| B11 | star bounce-off (impulse and warp arrival) happened exactly once — could land on a *second* star, parking the Enterprise on one, where Klingon fire is blocked (immunity exploit; breaks "you can't occupy the same space") | keeps trying directions until clear (bounded by 8) |
| B12 | impulse ramming ran the collision check twice (inside `imp()` *and* the main loop) → **50** hull damage, while warping into a Klingon cost 25 and the manual says 25 | one check per turn → 25 |
| B13 | docking used a stale condition: on the turn you *docked*, Klingons still fired at you and you got the full weapons menu; on the turn you *undocked*, Klingons froze and you got the docked menu | condition recomputed at every phase boundary |
| B14 | direction button labels (Up/Down/up-left/…) were swapped relative to the motion they caused | labels match motion (grid drawn with row 8 at top, as original) |
| B15 | collision/death/win handling ran only inside the main loop, so the **first** action's ram went unresolved until after the second action — a warping-into Klingon could dodge, and a first-turn win granted a bonus action | every action resolves immediately |

## Kept faithful (deliberately *not* "fixed")

Original quirks that are behaviour, not bugs — preserved:

- No pass-turn option; sensors are free and repeatable.
- Klingons outside your sector are frozen (the galaxy waits for you).
- Starbase stores are finite and drain per docked turn — even at 0 recovered.
- Phaser power is spent even when the sector is empty ("No target for the Phasers...").
- You may overdraw power below zero and die at the start of the next turn.
- The status bar lists the sector's *original* complement, with destroyed ships
  shown at `HP: 0` (the grid shows only living ships — verified consistent across
  500 CLI runs and 20,000 simulated games).
- Torpedoes hit the *first* Klingon on the line — including non-targets.
- The Enterprise's grid position carries across sectors.
- Klingon fire scans directions in a fixed order; the first clear line wins
  (order is cosmetic — damage is identical).

## Layout

```
star-trek-text-game/
├── star_trek_text_game.py # the game: engine (Game class) + terminal UI
├── tests/test_rules.py   # 36 tests: setup invariants, combat rules, B1–B15 regressions,
│                         #   300-seed full-game simulations with invariant checks
├── tests/test_tty.py     # pty smoke test: full-screen redraw on a real terminal
├── legacy/Star Trek.t    # the 2016 Turing original (reference only)
└── README.md
```

The engine (`Game`) is I/O-free and RNG-injectable, which is what made the
300-seed simulation harness possible — it caught B15 during development.

*Live long and prosper.*