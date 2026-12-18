#!/usr/bin/env python3
"""Star Trek — a faithful command-line remake of the 2016 Turing original.

Original: https://github.com/DylPickle13/Star-Trek-Text-Game
          ("Star Trek.t", 6,832 lines of Turing, written 2016, uploaded 2020)

This rewrite reproduces the original's rules, numbers, messages and turn
structure exactly.  The only intentional differences are bug fixes, listed in
README.md and marked B1..B14 in the comments below.  No features were added.

Pure Python standard library — no dependencies.  Run it:

    python3 star_trek_text_game.py
"""

import os
import random
import shutil
import sys
from collections import deque

# --------------------------------------------------------------------------
# Constants — every value transcribed from the 2016 original
# --------------------------------------------------------------------------

GRID_MAX = 8                  # each sector is an 8x8 grid, coords 1..8
NUM_SECTORS = 9
START_SECTOR = 5              # you spawn in sector 5; the starbase lives there
TOTAL_KLINGONS = 20
TOTAL_STARS = 10              # 0-2 stars per sector, re-rolled until they sum to 10
KLINGON_HP = 1000             # every real Klingon has 1000 HP (the original's
                              # 1200-HP "phantom" slots were never drawn, never
                              # acted and never took damage — see README B6)

START_DAYS_TICKS = 420        # shown as days_left // 10  ->  42 days
TICKS_PER_TURN = 5            # "Every two actions is considered one day"

START_POWER = 10000
START_SHIELDS = 100
START_HULL = 100

IMPULSE_COST = 50             # flat per use.  (The original multiplied by a
                              # distance variable it had already reset to 1 —
                              # the manual confirms: "a power cost of 50 every
                              # time you use it".)
WARP_COST = 500
PHASER_SETTINGS = (100, 300, 500)
MAX_IMPULSE_SPACES = 7        # the impulse menu offered 1..7 spaces

TORPEDO_DAMAGE = 500          # photon torpedoes: free, unlimited, one target
KLINGON_TORP_DAMAGE = 25      # Klingon torpedoes: "They never miss"
RAM_DAMAGE = 25               # impulse-crashing into a Klingon

STARBASE_POWER = 3000         # finite stores — the starbase runs dry
STARBASE_SHIELDS = 100
STARBASE_REPAIR = 50

# Eight directions in grid coordinates (y grows upward: row 8 is the top of
# the display, exactly like the original's grid).  The original's button
# labels for these were swapped relative to the motion they caused (B14);
# here the names match what they do.
DIRS = {
    "up":         (0, 1),
    "down":       (0, -1),
    "left":       (-1, 0),
    "right":      (1, 0),
    "up-left":    (-1, 1),
    "up-right":   (1, 1),
    "down-left":  (-1, -1),
    "down-right": (1, -1),
}
DIR_MENU = ["up", "down", "left", "right",
            "up-left", "up-right", "down-left", "down-right"]
OPPOSITE = {"up": "down", "down": "up", "left": "right", "right": "left",
            "up-left": "down-right", "down-right": "up-left",
            "up-right": "down-left", "down-left": "up-right"}

INSTRUCTIONS = [
    # Page 1
    """HOW TO PLAY:

BASICS:
In Star Trek, you are the Starship Enterprise, the ship is symbolized as 'E'.
You spawn in a random spot in sector 5.
You have to destroy the 20 Klingon ships to win the game.
There are 9 sectors of space you can travel to.
Each sector can have 0-4 Klingon ships, symbolized as 'K'.
These Klingons can shoot at you, they can also move around the sector.
There will be stars in each sector too, symbolized as '*'.
Stars act as barricades, you can't occupy the same space, or shoot through them.
There are 0-2 stars in each sector.
You start in sector 5, there is a starbase in sector 5 as well.
The starbase contains resources that you can resupply on as you go.

TO WIN:
You have 42 days to destroy the Klingons.
You have 10000 units of power on the Enterprise.
You have 100 units of shields and 100 units of hullintegrity (health).
Run out of any of the above, and you fail the mission.""",
    # Page 2
    """THE FUNCTIONS OF THE ENTERPRISE:

The Enterprise has 4 main actions:

It can use its Warp Engine, which transports you to different sectors.
It has a power cost of 500 every time you use it.

It can shoot Photon Torpedoes, which travel in a straight line.
It travels in only one direction, which you determine.
It has no power cost, you have an unlimited supply of photon torpedoes.
It does 500 damage to a single klingon ship.

It can shoot Phasers, which does damage to all Klingons in the sector,
You can choose how much power your phaser blast does. 100, 300, or 500.
The amount of power you choose is the cost of using the phasers.
The damage it does is divided by the number of klingons in the sector.
Ex. You choose 500 power, there are 4 klingons, you do 125 damage to each one.

It can use its Impulse Engine, which moves the Enterprise around the sector.
You choose which direction you would like to move, and how many spaces.
You cannot travel outside of the sector. You cannot travel into stars.
It has a power cost of 50 every time you use it.""",
    # Page 3
    """THE SENSORS:

The Enterprise can use its sensors to detect things in the different sectors.
It can detect how many klingons, stars, and starbases there are in each sector.

KLINGONS:

The 20 Klingon ships are spread out throughout the 9 sectors.
Klingons have the ability to move around the sector and can shoot back at you.
They never miss.
They shoot torpedoes at you that do 25 damage.
If you use the impulse engine to move into the same spot as a klingon:
You effectively crash into them, destroying the klingon and you take 25 damage.
Klingons have 1000 health each, their health is shown in your status bar.""",
    # Page 4
    """THE STATUS BAR:

The status bar is located in the bottom left part of the screen.
It contains info about your ship and mission.
It shows how many days you have left. Every two actions is considered one day.
The Condition bar shows if there are any klingons in your sector.
If there are klingons, your condition is RED, otherwise it's GREEN.
If you are docked on the starbase, it's 'Docked'.""",
    # Page 5
    """THE STATUS BAR (continued):

The Hull Integrity bar is you ship's health. It starts at 100 units.
The Shields bar is your ship's shields. It starts as 100 untis as well.
If your shields get to 0, then your hull integrity starts to get damaged.
The Sector bar tells you which of the 9 sectors you are in.
The Klingons left bar tells you how many Klingons you have left to destroy.
The Power bar tells you how much power the Enterprise has left.

THE STARBASE:

The Starbase is located in sector 5, in a random spot.
Impulse Engine to the same position as the starbase to dock with it.
The Starbase turns green when you are docked.
You can only use your Impulse engines when you are docked.
The Starbase contains 50 hull integrity units, and 100 shield units.
It also contains 3000 power units.
The Starbase will give you as many units as it can until you can hold no more.

THE TEXT SCREEN:

The text screen is located in the top right part of your screen.
It exists only to tell you events and information.""",
]


class Klingon:
    """One Klingon ship.  Slots are kept in the original's order: sector by
    sector, so each sector's roster is a contiguous run."""

    __slots__ = ("sector", "x", "y", "hp", "alive")

    def __init__(self, sector, x, y):
        self.sector = sector
        self.x = x
        self.y = y
        self.hp = KLINGON_HP
        self.alive = True


class Game:
    """The complete game state and rules — no I/O in here, so it can be
    driven by the terminal UI below or by automated tests."""

    def __init__(self, rng=None):
        self.rng = rng if rng is not None else random.Random()
        self.days_left = START_DAYS_TICKS
        self.hull = START_HULL
        self.shields = START_SHIELDS
        self.power = START_POWER
        self.sector = START_SECTOR
        self.klingons_left = TOTAL_KLINGONS
        self.ship_hit = False
        self.log = deque(maxlen=10)          # the original's "text screen"
        self.starbase = {"x": 0, "y": 0,
                         "power": STARBASE_POWER,
                         "shields": STARBASE_SHIELDS,
                         "repair": STARBASE_REPAIR}
        self._place_universe()

    # ------------------------------------------------------------------
    # Setup — same distributions and constraints as the original
    # ------------------------------------------------------------------

    def _place_universe(self):
        rng = self.rng

        # Klingons per sector: 0-4 each, re-rolled until they sum to 20
        while True:
            self.seck = [0] + [rng.randint(0, 4) for _ in range(NUM_SECTORS)]
            if sum(self.seck[1:]) == TOTAL_KLINGONS:
                break
        self.seckleft = self.seck[:]

        # Stars per sector: 0-2 each, re-rolled until they sum to 10
        while True:
            self.sectorstars = [0] + [rng.randint(0, 2) for _ in range(NUM_SECTORS)]
            if sum(self.sectorstars[1:]) == TOTAL_STARS:
                break

        # Enterprise position (sector 5) and starbase position.
        # B8: the original re-rolled until x AND y both differed, which also
        # banned sharing a row or column; the stated intent ("reroll until
        # they don't = each other") is simply "not the same square".
        self.x = rng.randint(1, GRID_MAX)
        self.y = rng.randint(1, GRID_MAX)
        while True:
            self.starbase["x"] = rng.randint(1, GRID_MAX)
            self.starbase["y"] = rng.randint(1, GRID_MAX)
            if (self.starbase["x"], self.starbase["y"]) != (self.x, self.y):
                break

        all_squares = [(x, y) for x in range(1, GRID_MAX + 1)
                              for y in range(1, GRID_MAX + 1)]

        # Stars: distinct squares per sector; in sector 5 they also avoid the
        # Enterprise and the starbase (as the original's checks intended).
        self.stars = {s: [] for s in range(1, NUM_SECTORS + 1)}
        for s in range(1, NUM_SECTORS + 1):
            banned = set()
            if s == START_SECTOR:
                banned.add((self.x, self.y))
                banned.add((self.starbase["x"], self.starbase["y"]))
            pool = [q for q in all_squares if q not in banned]
            self.stars[s] = rng.sample(pool, self.sectorstars[s])

        # Klingons: distinct squares per sector, never on a star; in sector 5
        # also never on the Enterprise or starbase.  (B10: the original's
        # sector-3 overlap check had a typo that let two Klingons share a
        # square; here every sector's ships are guaranteed distinct.)
        self.klingons = []
        self.sector_klingons = {s: [] for s in range(1, NUM_SECTORS + 1)}
        for s in range(1, NUM_SECTORS + 1):
            banned = set(self.stars[s])
            if s == START_SECTOR:
                banned.add((self.x, self.y))
                banned.add((self.starbase["x"], self.starbase["y"]))
            pool = [q for q in all_squares if q not in banned]
            for qx, qy in rng.sample(pool, self.seck[s]):
                k = Klingon(s, qx, qy)
                self.klingons.append(k)
                self.sector_klingons[s].append(k)

    # ------------------------------------------------------------------
    # Derived state
    # ------------------------------------------------------------------

    def docked(self):
        return (self.sector == START_SECTOR
                and (self.x, self.y) == (self.starbase["x"], self.starbase["y"]))

    def condition(self):
        """GREEN / RED / Docked — mirrors the original conditionp()."""
        cond = "RED" if self.seckleft[self.sector] > 0 else "GREEN"
        if self.docked():
            cond = "Docked"
        return cond

    @property
    def days(self):
        return self.days_left // 10

    def living(self, sector=None):
        return [k for k in self.klingons
                if k.alive and k.hp > 0
                and (sector is None or k.sector == sector)]

    def sector_roster(self):
        """The current sector's original complement in slot order with current
        HP (0 = destroyed) — the original status bar's Klingon HP list."""
        return [(i + 1, k.hp) for i, k in enumerate(self.sector_klingons[self.sector])]

    def won(self):
        return self.klingons_left <= 0

    def check_death(self):
        """Checked at the top of every turn, in the original's order."""
        if self.hull <= 0:
            return "YOU DIED"
        if self.power <= 0:
            return "YOU RAN OUT OF POWER"
        if self.days_left <= 0:
            return "YOU RAN OUT OF TIME"
        return None

    # ------------------------------------------------------------------
    # Klingon turn — only the player's sector acts; others stay frozen
    # (exactly as in the original)
    # ------------------------------------------------------------------

    def klingon_turn(self):
        self.ship_hit = False
        for k in self.living(self.sector):
            if self.rng.random() < 0.5:
                self._klingon_move(k)
            else:
                self._klingon_fire(k)
        if self.ship_hit:
            # The original reported the *current* values once per turn, after
            # all of the sector's Klingons had acted.
            if self.shields > 0:
                self.log.append(f"Ship hit, shields at: {self.shields}")
            else:
                self.log.append(f"Ship hit, hull at: {self.hull}")
            self.ship_hit = False

    def _blocks_fire(self, x, y):
        """A star or another (real) Klingon blocks a line of fire.  B6: the
        original's invisible 1200-HP phantom slots blocked fire here while
        being ignored everywhere else; phantoms no longer exist."""
        if (x, y) in self.stars[self.sector]:
            return True
        for k in self.living(self.sector):
            if (k.x, k.y) == (x, y):
                return True
        return False

    def _klingon_fire(self, k):
        """Scan the eight directions; the first with a clear line to the
        Enterprise fires (25 damage, shields first then hull).  They never
        miss.  B5: the original carried one blocked-flag across all eight
        scans, so a single blocked line could cancel every later firing
        opportunity that turn; each scan is now independent."""
        for name in DIR_MENU:
            dx, dy = DIRS[name]
            cx, cy = k.x, k.y
            while True:
                cx += dx
                cy += dy
                if not (1 <= cx <= GRID_MAX and 1 <= cy <= GRID_MAX):
                    break                       # ran off the grid: no target
                if self._blocks_fire(cx, cy):
                    break                       # obstruction: line is no use
                if (cx, cy) == (self.x, self.y):
                    if self.shields > 0:
                        self.shields -= KLINGON_TORP_DAMAGE
                    else:
                        self.hull -= KLINGON_TORP_DAMAGE
                    self.ship_hit = True
                    return

    def _square_free_for_klingon(self, x, y, mover):
        if (x, y) in self.stars[self.sector]:
            return False
        if (x, y) == (self.x, self.y):
            return False                        # the Enterprise blocks them
        if (self.sector == START_SECTOR
                and (x, y) == (self.starbase["x"], self.starbase["y"])):
            return False                        # the starbase blocks them
        for k in self.living(self.sector):
            if k is not mover and (k.x, k.y) == (x, y):
                return False
        return True

    def _klingon_move(self, k):
        """One space in a random direction.  B7: the original re-rolled
        forever when every direction was blocked (a real hang); here each
        direction is tried once and the Klingon stays put if all are blocked."""
        order = DIR_MENU[:]
        self.rng.shuffle(order)
        for name in order:
            dx, dy = DIRS[name]
            nx = min(GRID_MAX, max(1, k.x + dx))
            ny = min(GRID_MAX, max(1, k.y + dy))
            if (nx, ny) == (k.x, k.y):
                continue            # clamped back onto its own square: no move
            if self._square_free_for_klingon(nx, ny, k):
                k.x, k.y = nx, ny
                return

    # ------------------------------------------------------------------
    # Starbase resupply — runs every turn while docked; stores are finite
    # ------------------------------------------------------------------

    def starbase_resupply(self):
        if not self.docked():
            return
        sb = self.starbase
        pr = 0
        while self.power < START_POWER and sb["power"] > 0:
            self.power += 1
            sb["power"] -= 1
            pr += 1
        sr = 0
        while self.shields < START_SHIELDS and sb["shields"] > 0:
            self.shields += 1
            sb["shields"] -= 1
            sr += 1
        hr = 0
        while self.hull < START_HULL and sb["repair"] > 0:
            self.hull += 1
            sb["repair"] -= 1
            hr += 1
        self.log.append(f"Hull Integrity Recovered: {hr}")
        self.log.append(f"Shields Recovered: {sr}")
        self.log.append(f"Power Recovered: {pr}")
        self.log.append(f"Hull Integrity left on starbase: {sb['repair']}")
        self.log.append(f"Shield units left on starbase: {sb['shields']}")
        self.log.append(f"Power units left on starbase: {sb['power']}")

    # ------------------------------------------------------------------
    # Player actions — each performs exactly one real action and logs it
    # ------------------------------------------------------------------

    def _star_at(self, x, y):
        return (x, y) in self.stars[self.sector]

    def _bounce_off_star(self, preferred=None):
        """Step one space off any star we're standing on.  The original
        bounced exactly once (impulse: reversed direction; warp: one random
        direction), which could land on a *second* star and leave the
        Enterprise parked on one — where Klingon fire is blocked and the
        'can't occupy a star' rule is broken (B11).  We keep trying
        directions until clear, bounded by the eight directions."""
        order = DIR_MENU[:]
        if preferred is not None:
            order.remove(preferred)
            order.insert(0, preferred)
        else:
            self.rng.shuffle(order)
        for name in order:
            dx, dy = DIRS[name]
            nx = min(GRID_MAX, max(1, self.x + dx))
            ny = min(GRID_MAX, max(1, self.y + dy))
            if not self._star_at(nx, ny):
                self.x, self.y = nx, ny
                return
        # Every direction lands on a star (or clamps back onto one): stay put.

    def do_impulse(self, direction, spaces):
        dx, dy = DIRS[direction]
        spaces = max(1, min(MAX_IMPULSE_SPACES, spaces))
        self.x = min(GRID_MAX, max(1, self.x + dx * spaces))
        self.y = min(GRID_MAX, max(1, self.y + dy * spaces))
        if self._star_at(self.x, self.y):
            self._bounce_off_star(OPPOSITE[direction])
        self.power -= IMPULSE_COST
        self.log.append(f"Moved to: ({self.x}, {self.y})")

    def do_phasers(self, setting):
        # The cost is charged even when the sector is empty — the original
        # spent the power and logged "No target for the Phasers...".
        self.power -= setting
        targets = self.living(self.sector)
        if targets:
            damage = setting // len(targets)    # integer division, as `div`
            for k in targets:
                k.hp -= damage
            self.log.append(f"Hit all ships for {damage} damage.")
        else:
            self.log.append("No target for the Phasers...")

    def do_torpedo(self, direction):
        dx, dy = DIRS[direction]
        cx, cy = self.x, self.y
        while True:
            cx += dx
            cy += dy
            if not (1 <= cx <= GRID_MAX and 1 <= cy <= GRID_MAX):
                self.log.append("Missed torpedo shot...")
                return
            if self._star_at(cx, cy):
                self.log.append("Torpedo hit star... No effect. ")
                return
            target = None
            for k in self.living(self.sector):
                if (k.x, k.y) == (cx, cy):
                    target = k
                    break
            if target is not None:
                target.hp -= TORPEDO_DAMAGE
                n = self.sector_klingons[self.sector].index(target) + 1
                self.log.append(f"Direct torpedo hit on Klingon: {n}")
                return

    def do_warp(self, sector):
        self.sector = sector
        self.power -= WARP_COST
        if self._star_at(self.x, self.y):
            self._bounce_off_star()             # random order, B11
        self.log.append(f"Moved to Sector: {sector}")

    # ------------------------------------------------------------------
    # End-of-turn resolution
    # ------------------------------------------------------------------

    def collision(self):
        """Ram check: a Klingon on the Enterprise's square is destroyed and
        the Enterprise takes 25 hull damage.  B12: the original ran this
        check twice for impulse moves (once inside imp(), once in the main
        loop), so ramming cost 50 hull while warping into a Klingon cost 25,
        contradicting the manual's 'you take 25 damage'.  One check per turn."""
        for k in self.living(self.sector):
            if (k.x, k.y) == (self.x, self.y):
                k.hp = 0                        # process_deaths() scores it
                self.hull -= RAM_DAMAGE

    def process_deaths(self):
        for k in self.klingons:
            if k.alive and k.hp <= 0:
                k.alive = False
                k.hp = 0
                self.klingons_left -= 1
                self.seckleft[k.sector] -= 1
                self.log.append("Klingon(s) blew up!")

    # ------------------------------------------------------------------
    # The main game loop — phase for phase identical to the original
    # ------------------------------------------------------------------

    def run(self, player_action):
        """player_action(game) must perform exactly one real action
        (impulse / phasers / torpedo / warp) and return.  The CLI drives it
        with menus; the tests drive it with a random policy.  Returns the
        ending text.  Note there is no 'pass turn': as in the original, the
        player must act every turn (sensors are free and don't end it)."""
        player_action(self)                     # first action, before the loop
        # B15: the original ran its collision/death/win handling only inside
        # the loop, so the FIRST action's ram went unresolved until after the
        # second action — a warping Klingon could dodge, and a first-turn win
        # granted a bonus action.  Impulse rams were patched over by imp()'s
        # own (buggy, double-damaging) collision call.  Here every action is
        # resolved immediately, matching the manual: "If you warp into a
        # Klingon, it explodes."
        self.collision()
        self.process_deaths()
        if self.won():
            return "YOU WIN"
        while True:
            if not self.docked():               # B13: state is always fresh,
                self.klingon_turn()             # so docking/undocking takes
            death = self.check_death()          # effect on the very turn it
            if death:                           # happens (the original used a
                return death                    # stale flag there)
            self.starbase_resupply()
            player_action(self)
            self.collision()
            self.process_deaths()
            if self.won():
                return "YOU WIN"
            self.days_left -= TICKS_PER_TURN


# --------------------------------------------------------------------------
# Terminal user interface
# --------------------------------------------------------------------------

def _clamp(v):
    return min(GRID_MAX, max(1, v))


def _screen_size():
    try:
        size = shutil.get_terminal_size((80, 24))
        return size.columns, size.lines
    except Exception:
        return 80, 24


# Full-screen redraw on real terminals (like the original's cls-based panels);
# plain scrolling output when piped/redirected or on a dumb terminal.
USE_ANSI = sys.stdout.isatty() and os.environ.get("TERM", "") != "dumb"


def clear_screen():
    if USE_ANSI:
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()


def format_board(game):
    """One full frame: header, grid, status, roster, recent messages.

    On a real terminal the caller clears the screen first and the message
    section is trimmed so the whole frame fits — nothing ever scrolls away
    (the original kept every panel on screen at all times)."""
    cols, rows = _screen_size()
    lines = [f"=== Sector {game.sector} ==="]
    if game.docked():
        lines[-1] += "  (docked at the Starbase)"
    occ = {}
    for sq in game.stars[game.sector]:
        occ[sq] = "*"
    if game.sector == START_SECTOR:
        occ[(game.starbase["x"], game.starbase["y"])] = "S"
    for k in game.living(game.sector):
        occ[(k.x, k.y)] = "K"
    if not game.docked():
        occ[(game.x, game.y)] = "E"             # the original hides 'E' when docked
    lines.append("   " + " ".join(f"{x:>2}" for x in range(1, GRID_MAX + 1)))
    for y in range(GRID_MAX, 0, -1):
        row = f"{y:>2} "
        for x in range(1, GRID_MAX + 1):
            row += f" {occ.get((x, y), '.'):>2}"
        lines.append(row)
    lines.append("")
    # Status block — two columns when the terminal is wide enough
    left = [f"Days left: {game.days}",
            f"Condition: {game.condition()}",
            f"Sector: {game.sector}"]
    right = [f"Hull Integrity: {game.hull}",
             f"Shields: {game.shields}",
             f"Klingons left: {game.klingons_left}",
             f"Power Left: {game.power}"]
    if cols >= 56:
        for i in range(max(len(left), len(right))):
            l = left[i] if i < len(left) else ""
            r = right[i] if i < len(right) else ""
            lines.append(f"{l:<24}{r}")
    else:
        lines.extend(left)
        lines.extend(right)
    roster = game.sector_roster()
    if roster:
        lines.append("Klingon HP: " + "  ".join(f"{i}:{hp}" for i, hp in roster))
    # Messages, trimmed to fit the screen on a TTY
    msgs = list(game.log)
    if USE_ANSI and msgs:
        room = rows - len(lines) - 2        # menu prompt + margin
        msgs = msgs[-room:] if room > 0 else []
    if msgs:
        lines.append("---")
        lines.extend(msgs)
    return "\n".join(lines)


def format_sensors(game):
    def cell(s):
        starbases = 1 if s == START_SECTOR else 0
        return f"{game.seckleft[s]} {starbases} {game.sectorstars[s]}"
    lines = ["The 9 Sectors", "each sector:  Klingons / Starbases / Stars", ""]
    for row in [(7, 8, 9), (4, 5, 6), (1, 2, 3)]:
        lines.append("    ".join(f" {s}: {cell(s)}   " for s in row))
        lines.append("")
    return "\n".join(lines)


def _ask(prompt, valid, cancel=True):
    """Prompt until the input maps to a value in `valid`; 'c' cancels."""
    while True:
        try:
            raw = input(prompt).strip().lower()
        except EOFError:
            print()
            raise SystemExit(0)
        if cancel and raw in ("c", "cancel", "q"):
            return None
        if raw in valid:
            return valid[raw]
        print("Invalid choice.")


def _direction_menu():
    valid = {}
    for i, name in enumerate(DIR_MENU, 1):
        valid[str(i)] = name
        valid[name] = name
        valid[name.replace("-", "")] = name
    return valid


def _impulse_menu(game):
    print()
    print("IMPULSE ENGINES  (power cost 50)")
    d = _ask("Direction — up/down/left/right/up-left/up-right/down-left/"
             "down-right (or 1-8, c=cancel): ", _direction_menu())
    if d is None:
        return False
    spaces = {str(i): i for i in range(1, MAX_IMPULSE_SPACES + 1)}
    n = _ask(f"How many spaces (1-{MAX_IMPULSE_SPACES}, c=cancel): ", spaces)
    if n is None:
        return False
    game.do_impulse(d, n)
    return True


def _phasers_menu(game):
    print()
    print("PHASERS  (damage is split across all Klingons in the sector)")
    valid = {"1": 100, "2": 300, "3": 500}
    p = _ask("Power — 1) 100   2) 300   3) 500   (c=cancel): ", valid)
    if p is None:
        return False
    game.do_phasers(p)
    return True


def _torpedo_menu(game):
    print()
    print("PHOTON TORPEDOES  (free, 500 damage, straight line)")
    d = _ask("Direction — up/down/left/right/up-left/up-right/down-left/"
             "down-right (or 1-8, c=cancel): ", _direction_menu())
    if d is None:
        return False
    game.do_torpedo(d)
    return True


def _warp_menu(game):
    print()
    print(f"WARP DRIVE  (power cost 500; you are in sector {game.sector})")
    valid = {str(s): s for s in range(1, NUM_SECTORS + 1) if s != game.sector}
    s = _ask("To which sector? "
             + " ".join(valid.keys()) + " (c=cancel): ", valid)
    if s is None:
        return False
    game.do_warp(s)
    return True


def _sensors(game):
    clear_screen()
    print(format_sensors(game))
    try:
        input("Press Enter to return... ")
    except EOFError:
        print()
        raise SystemExit(0)


def interactive_action(game):
    """Drives the actions/dockactions menus.  Returns only after the player
    has performed one real action, exactly like the original (there is no
    pass-turn option; sensors are a free look that returns you to the menu)."""
    while True:
        clear_screen()
        print(format_board(game))
        if game.docked():
            print()
            print("You are docked: only the Impulse Engines and Sensors are available.")
            menu = {"1": "impulse", "2": "sensors"}
            prompt = "Actions: 1) Impulse Engines  2) Sensors > "
        else:
            menu = {"1": "impulse", "2": "phasers", "3": "torpedoes",
                    "4": "warp", "5": "sensors"}
            prompt = ("Actions: 1) Impulse Engines  2) Phasers  "
                      "3) Photon Torpedoes  4) Warp Drive  5) Sensors > ")
        choice = _ask(prompt, menu, cancel=False)
        if choice == "sensors":
            _sensors(game)
            continue
        if choice == "impulse" and _impulse_menu(game):
            return
        if choice == "phasers" and _phasers_menu(game):
            return
        if choice == "torpedoes" and _torpedo_menu(game):
            return
        if choice == "warp" and _warp_menu(game):
            return


def show_instructions():
    for page in INSTRUCTIONS:
        clear_screen()
        print(page)
        try:
            input("-- Press Enter to continue --")
        except EOFError:
            print()
            raise SystemExit(0)


def main():
    clear_screen()
    print()
    print("======================================")
    print("              STAR TREK")
    print("        (a 2016 classic, remade)")
    print("======================================")
    print()
    print("Welcome, Captain of the Starship Enterprise.")
    print("Your orders are:")
    print("The year is 2450. Destroy the 20 Klingon ships in 42 days.")
    print("There are 9 sectors of Federation Space.")
    print("Good luck, Captain!")
    print()
    try:
        ready = input("[Enter] to start — or [i] for How To Play > ").strip().lower()
    except EOFError:
        print()
        return
    if ready == "i":
        show_instructions()

    while True:
        game = Game()
        ending = game.run(interactive_action)
        clear_screen()
        print("======================================")
        print(f"                {ending}")
        print("======================================")
        print(f"Days used: {42 - game.days}   "
              f"Klingons destroyed: {TOTAL_KLINGONS - game.klingons_left}")
        try:
            again = input("Play again? [y/N] > ").strip().lower()
        except EOFError:
            print()
            return
        if again not in ("y", "yes"):
            return


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nMission aborted.  Live long and prosper.")
        sys.exit(0)