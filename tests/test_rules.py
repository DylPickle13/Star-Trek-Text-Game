#!/usr/bin/env python3
"""Rule tests for the Star Trek CLI remake.

These verify (a) the setup invariants of the 2016 original, (b) each combat /
movement / resupply rule, and (c) regression tests for the bug fixes B1..B14
(see README.md).  Run from the project root:

    python3 -m unittest discover -s tests -v
"""

import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from star_trek_text_game import (  # noqa: E402
    Game, Klingon, DIRS, DIR_MENU,
    GRID_MAX, NUM_SECTORS, START_SECTOR, TOTAL_KLINGONS, TOTAL_STARS,
    KLINGON_HP, START_DAYS_TICKS,
    START_POWER, START_SHIELDS, START_HULL,
    IMPULSE_COST, WARP_COST, TORPEDO_DAMAGE, KLINGON_TORP_DAMAGE, RAM_DAMAGE,
    STARBASE_POWER, STARBASE_SHIELDS, STARBASE_REPAIR,
)


def make_game(seed=1234):
    return Game(rng=random.Random(seed))


def clear_sector(game, sector):
    """Remove all of a sector's Klingons (scenario tests need clean boards)."""
    for k in game.klingons:
        if k.sector == sector:
            k.hp = 0
    game.process_deaths()


def place_klingon(game, sector, x, y, hp=KLINGON_HP):
    """Add a controllable Klingon to a game (for scenario tests)."""
    k = Klingon(sector, x, y)
    k.hp = hp
    game.klingons.append(k)
    game.sector_klingons[sector].append(k)
    return k


class TestSetup(unittest.TestCase):
    """The original's opening distributions and placement rules."""

    def test_totals_and_ranges(self):
        for seed in range(200):
            g = make_game(seed)
            self.assertEqual(sum(g.seck[1:]), TOTAL_KLINGONS)
            self.assertEqual(sum(g.sectorstars[1:]), TOTAL_STARS)
            for s in range(1, NUM_SECTORS + 1):
                self.assertTrue(0 <= g.seck[s] <= 4)
                self.assertTrue(0 <= g.sectorstars[s] <= 2)
            self.assertEqual(len(g.klingons), TOTAL_KLINGONS)
            self.assertEqual(g.klingons_left, TOTAL_KLINGONS)
            self.assertEqual(g.seckleft[1:], g.seck[1:])

    def test_positions_in_grid(self):
        for seed in range(200):
            g = make_game(seed)
            self.assertTrue(1 <= g.x <= GRID_MAX)
            self.assertTrue(1 <= g.y <= GRID_MAX)
            for k in g.klingons:
                self.assertTrue(1 <= k.x <= GRID_MAX)
                self.assertTrue(1 <= k.y <= GRID_MAX)
            for s in range(1, NUM_SECTORS + 1):
                for (sx, sy) in g.stars[s]:
                    self.assertTrue(1 <= sx <= GRID_MAX)
                    self.assertTrue(1 <= sy <= GRID_MAX)

    def test_no_overlaps(self):
        for seed in range(200):
            g = make_game(seed)
            for s in range(1, NUM_SECTORS + 1):
                squares = [(k.x, k.y) for k in g.sector_klingons[s]]
                self.assertEqual(len(squares), len(set(squares)),
                                 f"seed {seed} sector {s}: Klingons overlap")
                self.assertEqual(len(g.stars[s]), len(set(g.stars[s])))
                for (sx, sy) in g.stars[s]:
                    self.assertNotIn((sx, sy), squares,
                                     f"seed {seed} sector {s}: Klingon on star")
                if s == START_SECTOR:
                    self.assertNotIn((g.x, g.y), squares)
                    self.assertNotIn((g.x, g.y), g.stars[s])
                    self.assertNotIn((g.starbase["x"], g.starbase["y"]), squares)
                    self.assertNotIn((g.starbase["x"], g.starbase["y"]), g.stars[s])

    def test_starbase_not_on_enterprise(self):
        """B8 regression: the original banned sharing a row *or* column too."""
        for seed in range(300):
            g = make_game(seed)
            self.assertNotEqual((g.x, g.y), (g.starbase["x"], g.starbase["y"]))

    def test_all_real_klingons_have_1000_hp(self):
        for seed in range(50):
            g = make_game(seed)
            for k in g.klingons:
                self.assertEqual(k.hp, KLINGON_HP)


class TestPhasers(unittest.TestCase):

    def test_split_evenly(self):
        g = make_game()
        g.sector = 5
        clear_sector(g, 5)
        for i in range(4):
            place_klingon(g, 5, 1 + i, 8)
        g.do_phasers(500)
        self.assertEqual(g.power, START_POWER - 500)
        for k in g.living(5):
            self.assertEqual(k.hp, KLINGON_HP - 125)
        self.assertIn("Hit all ships for 125 damage.", g.log)

    def test_split_by_survivors_not_initial(self):
        g = make_game()
        g.sector = 5
        clear_sector(g, 5)
        k1 = place_klingon(g, 5, 1, 8)
        k2 = place_klingon(g, 5, 2, 8)
        k3 = place_klingon(g, 5, 3, 8)
        k1.hp = 0
        g.process_deaths()
        g.do_phasers(300)
        self.assertEqual(k2.hp, KLINGON_HP - 150)
        self.assertEqual(k3.hp, KLINGON_HP - 150)

    def test_no_target_still_costs_power(self):
        """Original behaviour kept: firing at an empty sector wastes power."""
        g = make_game()
        g.sector = 5
        clear_sector(g, 5)
        g.do_phasers(300)
        self.assertEqual(g.power, START_POWER - 300)
        self.assertIn("No target for the Phasers...", g.log)

    def test_overkill_kills(self):
        g = make_game()
        g.sector = 5
        clear_sector(g, 5)
        k = place_klingon(g, 5, 4, 4)
        g.do_phasers(500)          # 1000 -> 500
        g.do_phasers(500)          # 500 -> 0
        g.process_deaths()
        self.assertFalse(k.alive)


class TestTorpedo(unittest.TestCase):

    def test_hit_and_message(self):
        g = make_game()
        g.sector = 5
        g.stars[5] = []
        clear_sector(g, 5)
        g.x, g.y = 4, 4
        k = place_klingon(g, 5, 4, 7)
        g.do_torpedo("up")
        self.assertEqual(k.hp, KLINGON_HP - TORPEDO_DAMAGE)
        self.assertEqual(g.power, START_POWER)   # torpedoes are free
        n = g.sector_klingons[5].index(k) + 1
        self.assertIn(f"Direct torpedo hit on Klingon: {n}", g.log)

    def test_star_blocks(self):
        g = make_game()
        g.sector = 5
        g.stars[5] = [(4, 6)]
        clear_sector(g, 5)
        g.x, g.y = 4, 4
        k = place_klingon(g, 5, 4, 7)
        g.do_torpedo("up")
        self.assertEqual(k.hp, KLINGON_HP)
        self.assertIn("Torpedo hit star... No effect. ", g.log)

    def test_sector9_star_blocking(self):
        """B1/B2/B3 regression: sector 9's star checks used sector 8's star
        count in the original, so stars there could fail to block shots."""
        g = make_game()
        g.sector = 9
        g.sectorstars[8] = 0                  # sector 8 empty...
        g.sectorstars[9] = 1                  # ...sector 9 has a star
        g.stars[8] = []
        g.stars[9] = [(4, 6)]
        clear_sector(g, 9)
        g.x, g.y = 4, 4
        k = place_klingon(g, 9, 4, 7)
        g.do_torpedo("up")
        self.assertEqual(k.hp, KLINGON_HP)    # the star must block it

    def test_miss_off_grid(self):
        g = make_game()
        g.sector = 5
        g.stars[5] = []
        clear_sector(g, 5)
        g.x, g.y = 4, 4
        g.do_torpedo("up")
        self.assertIn("Missed torpedo shot...", g.log)

    def test_first_klingon_on_path_is_hit(self):
        g = make_game()
        g.sector = 5
        g.stars[5] = []
        clear_sector(g, 5)
        g.x, g.y = 4, 1
        near = place_klingon(g, 5, 4, 3)
        far = place_klingon(g, 5, 4, 6)
        g.do_torpedo("up")
        self.assertEqual(near.hp, KLINGON_HP - TORPEDO_DAMAGE)
        self.assertEqual(far.hp, KLINGON_HP)

    def test_friendly_fire_possible(self):
        """The original let torpedoes hit any Klingon on the line."""
        g = make_game()
        g.sector = 5
        g.stars[5] = []
        clear_sector(g, 5)
        g.x, g.y = 4, 1
        blocker = place_klingon(g, 5, 4, 2)
        target = place_klingon(g, 5, 4, 5)
        g.do_torpedo("up")
        self.assertEqual(blocker.hp, KLINGON_HP - TORPEDO_DAMAGE)
        self.assertEqual(target.hp, KLINGON_HP)


class TestRam(unittest.TestCase):

    def test_impulse_ram_costs_25_once(self):
        """B12 regression: impulse ramming cost 50 hull in the original
        (the collision check ran twice); the manual says 25."""
        g = make_game()
        g.sector = 5
        g.stars[5] = []
        clear_sector(g, 5)
        g.x, g.y = 4, 4
        k = place_klingon(g, 5, 4, 5)
        g.do_impulse("up", 1)
        g.collision()                            # run() resolves rams here
        self.assertEqual(k.hp, 0)
        self.assertEqual(g.hull, START_HULL - RAM_DAMAGE)   # 75, not 50
        g.process_deaths()
        self.assertFalse(k.alive)

    def test_warp_into_klingon(self):
        g = make_game()
        g.stars = {s: [] for s in range(1, 10)}
        g.sector = 7
        g.x, g.y = 4, 4
        clear_sector(g, 5)               # clean the destination sector
        k = place_klingon(g, 5, 4, 4)    # a Klingon waits where we'll arrive
        g.do_warp(5)
        g.collision()
        self.assertEqual(g.hull, START_HULL - RAM_DAMAGE)
        self.assertEqual(k.hp, 0)


class TestResupply(unittest.TestCase):

    def dock(self, g):
        g.sector = START_SECTOR
        g.x, g.y = g.starbase["x"], g.starbase["y"]

    def test_caps_and_starbase_limits(self):
        g = make_game()
        self.dock(g)
        g.hull, g.shields, g.power = 10, 20, 1000
        g.starbase["power"], g.starbase["shields"], g.starbase["repair"] = 5000, 200, 100
        g.starbase_resupply()
        self.assertEqual(g.hull, START_HULL)               # +90 (repair 100->10)
        self.assertEqual(g.shields, START_SHIELDS)         # +80 (stores 200->120)
        self.assertEqual(g.starbase["repair"], 10)
        self.assertEqual(g.starbase["shields"], 120)
        # power: the starbase's 5000 runs out before the Enterprise hits 10000
        self.assertEqual(g.power, 1000 + 5000)
        self.assertEqual(g.starbase["power"], 0)

    def test_starbase_runs_dry(self):
        g = make_game()
        self.dock(g)
        g.hull, g.shields, g.power = 0, 0, 0
        g.starbase_resupply()
        self.assertEqual(g.hull, STARBASE_REPAIR)
        self.assertEqual(g.shields, STARBASE_SHIELDS)
        self.assertEqual(g.power, STARBASE_POWER)
        self.assertEqual(g.starbase["repair"], 0)
        self.assertEqual(g.starbase["shields"], 0)
        self.assertEqual(g.starbase["power"], 0)
        # a second visit finds nothing left
        g.hull, g.shields, g.power = 0, 0, 0
        g.starbase_resupply()
        self.assertEqual((g.hull, g.shields, g.power), (0, 0, 0))

    def test_not_docked_no_resupply(self):
        g = make_game()
        g.hull = 10
        g.starbase_resupply()
        self.assertEqual(g.hull, 10)

    def test_messages(self):
        g = make_game()
        self.dock(g)
        g.hull = 50
        g.starbase_resupply()
        joined = "\n".join(g.log)
        self.assertIn("Hull Integrity Recovered: 50", joined)
        self.assertIn("Power units left on starbase:", joined)


class TestKlingonAI(unittest.TestCase):

    def test_fire_damage_shields_then_hull(self):
        g = make_game()
        g.sector = 5
        g.stars[5] = []
        clear_sector(g, 5)
        g.x, g.y = 4, 8
        k = place_klingon(g, 5, 4, 4)             # clear line straight up
        g._klingon_fire(k)
        self.assertEqual(g.shields, START_SHIELDS - KLINGON_TORP_DAMAGE)
        g.shields = 0
        g._klingon_fire(k)
        self.assertEqual(g.hull, START_HULL - KLINGON_TORP_DAMAGE)

    def test_never_miss_even_after_blocked_scan(self):
        """B5 regression: in the original, one blocked direction scan left a
        stale flag that cancelled every later firing opportunity that turn."""
        g = make_game()
        g.sector = 5
        g.stars[5] = [(4, 5)]                     # blocks the first scan ("up")
        clear_sector(g, 5)
        g.x, g.y = 6, 2                           # reached by the last scan
        k = place_klingon(g, 5, 4, 4)             # via "down-right", clear
        g._klingon_fire(k)
        self.assertEqual(g.shields, START_SHIELDS - KLINGON_TORP_DAMAGE)

    def test_line_of_sight_blocked_by_star(self):
        g = make_game()
        g.sector = 5
        g.stars[5] = [(4, 6)]
        clear_sector(g, 5)
        g.x, g.y = 4, 8
        k = place_klingon(g, 5, 4, 4)
        g._klingon_fire(k)
        self.assertEqual(g.shields, START_SHIELDS)   # no shot

    def test_line_of_sight_blocked_by_klingon(self):
        g = make_game()
        g.sector = 5
        g.stars[5] = []
        clear_sector(g, 5)
        g.x, g.y = 4, 8
        place_klingon(g, 5, 4, 6)                  # friendly in the way
        shooter = place_klingon(g, 5, 4, 4)
        g._klingon_fire(shooter)
        self.assertEqual(g.shields, START_SHIELDS)

    def test_move_is_bounded_when_surrounded(self):
        """B7 regression: the original hung forever when all 8 directions
        were blocked."""
        g = make_game()
        g.sector = 5
        g.stars[5] = []
        g.x, g.y = 4, 4                        # the Enterprise blocks one side
        target = place_klingon(g, 5, 4, 5)
        for dx, dy in DIRS.values():
            nx, ny = 4 + dx, 5 + dy
            if 1 <= nx <= GRID_MAX and 1 <= ny <= GRID_MAX and (nx, ny) != (g.x, g.y):
                place_klingon(g, 5, nx, ny)
        g._klingon_move(target)                 # must return, not hang
        self.assertEqual((target.x, target.y), (4, 5))   # stayed put

    def test_klingons_cannot_enter_enterprise_square(self):
        g = make_game()
        g.sector = 5
        g.stars[5] = []
        clear_sector(g, 5)
        g.x, g.y = 4, 4
        k = place_klingon(g, 5, 4, 5)
        for _ in range(50):
            g._klingon_move(k)
            self.assertNotEqual((k.x, k.y), (g.x, g.y))

    def test_klingons_cannot_enter_starbase_square(self):
        g = make_game()
        g.sector = START_SECTOR
        g.stars[START_SECTOR] = []
        clear_sector(g, START_SECTOR)
        g.starbase["x"], g.starbase["y"] = 8, 8
        g.x, g.y = 1, 1
        k = place_klingon(g, START_SECTOR, 8, 7)
        for _ in range(50):
            g._klingon_move(k)
            self.assertNotEqual((k.x, k.y), (8, 8))

    def test_other_sectors_are_frozen(self):
        """Original behaviour kept: only the player's sector acts."""
        g = make_game()
        g.sector = 5
        elsewhere = [k for k in g.klingons if k.sector != 5]
        before = [(k.x, k.y) for k in elsewhere]
        g.klingon_turn()
        after = [(k.x, k.y) for k in elsewhere]
        self.assertEqual(before, after)


class TestWarp(unittest.TestCase):

    def test_cost_and_position(self):
        g = make_game()
        g.sector = 5
        g.stars = {s: [] for s in range(1, 10)}
        x0, y0 = g.x, g.y
        g.do_warp(3)
        self.assertEqual(g.sector, 3)
        self.assertEqual(g.power, START_POWER - WARP_COST)
        self.assertEqual((g.x, g.y), (x0, y0))   # position carries across sectors

    def test_warp_off_star(self):
        """B11 regression: warping onto a star used to leave you parked on
        it (immune to fire); now you bounce clear."""
        g = make_game()
        g.sector = 5
        g.x, g.y = 4, 4
        g.stars = {s: [] for s in range(1, 10)}
        g.stars[7] = [(4, 4), (5, 4)]           # arrival square + one neighbour
        g.do_warp(7)
        self.assertEqual(g.sector, 7)
        self.assertNotIn((g.x, g.y), g.stars[7])
        self.assertTrue(1 <= g.x <= GRID_MAX and 1 <= g.y <= GRID_MAX)

    def test_impulse_never_ends_on_star(self):
        for seed in range(100):
            g = make_game(seed)
            g.sector = 5
            g.stars[5] = [(3, 3), (4, 3)]
            g.x, g.y = 4, 4
            g.do_impulse("down", 1)             # (4,3) is a star -> must bounce
            self.assertNotIn((g.x, g.y), g.stars[5])


class TestTurnFlow(unittest.TestCase):

    def test_day_arithmetic(self):
        g = make_game()
        self.assertEqual(g.days, 42)
        g.days_left = 0
        self.assertEqual(g.check_death(), "YOU RAN OUT OF TIME")
        g.days_left = START_DAYS_TICKS
        g.hull = 0
        self.assertEqual(g.check_death(), "YOU DIED")
        g.hull = START_HULL
        g.power = -1
        self.assertEqual(g.check_death(), "YOU RAN OUT OF POWER")

    def test_docking_takes_effect_immediately(self):
        """B13 regression: the original acted on a stale condition, so on the
        turn you docked, Klingons still fired and you got the full menu."""
        g = make_game()
        g.sector = START_SECTOR
        g.stars[START_SECTOR] = []
        clear_sector(g, START_SECTOR)
        g.starbase["x"], g.starbase["y"] = 4, 4
        g.x, g.y = 4, 3
        self.assertFalse(g.docked())
        g.do_impulse("up", 1)
        self.assertTrue(g.docked())             # fresh, no stale flag
        self.assertEqual(g.condition(), "Docked")

    def test_win(self):
        g = make_game()
        for k in g.klingons:
            k.hp = 0
        g.process_deaths()
        self.assertEqual(g.klingons_left, 0)
        self.assertTrue(g.won())

    # -- full-game simulation ------------------------------------------

    def _check_invariants(self, g):
        self.assertTrue(0 <= g.shields <= START_SHIELDS)
        self.assertLessEqual(g.hull, START_HULL)
        for key in ("power", "shields", "repair"):
            self.assertGreaterEqual(g.starbase[key], 0)
        self.assertEqual(sum(g.seckleft[1:]), g.klingons_left)
        # the Enterprise is never parked on a star or a live Klingon
        self.assertNotIn((g.x, g.y), g.stars[g.sector])
        for k in g.living(g.sector):
            self.assertNotEqual((k.x, k.y), (g.x, g.y))
            self.assertNotIn((k.x, k.y), g.stars[g.sector])
        # no two live Klingons share a square within a sector
        for s in range(1, 10):
            squares = [(k.x, k.y) for k in g.living(s)]
            self.assertEqual(len(squares), len(set(squares)))

    def _random_policy(self, rng, counter):
        def action(game):
            counter[0] += 1
            self.assertLessEqual(counter[0], 90)   # the loop must not run away
            self._check_invariants(game)
            if game.docked():
                game.do_impulse(rng.choice(DIR_MENU), rng.randint(1, 3))
                return
            choice = rng.randint(1, 4)
            if choice == 1:
                game.do_impulse(rng.choice(DIR_MENU), rng.randint(1, 7))
            elif choice == 2:
                game.do_phasers(rng.choice((100, 300, 500)))
            elif choice == 3:
                game.do_torpedo(rng.choice(DIR_MENU))
            else:
                others = [s for s in range(1, NUM_SECTORS + 1) if s != game.sector]
                game.do_warp(rng.choice(others))
        return action

    def test_full_game_simulations_terminate(self):
        endings = {"YOU WIN", "YOU DIED", "YOU RAN OUT OF POWER",
                   "YOU RAN OUT OF TIME"}
        for seed in range(300):
            g = make_game(seed)
            rng = random.Random(seed * 7919)
            counter = [0]
            ending = g.run(self._random_policy(rng, counter))
            self.assertIn(ending, endings, f"seed {seed}")
            self.assertLessEqual(counter[0], 86)


if __name__ == "__main__":
    unittest.main(verbosity=2)