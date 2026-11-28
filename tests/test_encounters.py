"""Surprises: chance encounters (奇遇), hidden exits, rare loot and drugs that raise attributes."""

import random
import shutil
import tempfile
import unittest
from pathlib import Path

from wuxia.engine import WorldError, combat, load_world
from wuxia.engine.loader import WORLDS_DIR
from wuxia.ui.widgets import room_markup

from .helpers import WORLD, make_game, mob, texts


class Lucky(random.Random):
    """Every roll succeeds."""
    def random(self):
        return 0.0


class HiddenPathTest(unittest.TestCase):
    def test_the_song_reveals_a_hidden_path_once(self):
        g = make_game(room="back_path", sect="yunxiu")
        g.rng = Lucky()
        out = texts(g.do("西"))
        self.assertIn("【奇遇】", out)
        self.assertIn("event:pine_song", g.player.flags)
        self.assertIn("west", g.exits())
        g.fighting = []
        g.do("东")
        self.assertNotIn("【奇遇】", texts(g.do("西")))            # only once

    def test_hidden_exit_is_neither_shown_nor_passable(self):
        g = make_game(room="pine_valley")
        self.assertEqual(set(g.exits()), {"east", "north"})
        self.assertNotIn("云深处", texts(g.do("look")))
        self.assertNotIn("云深处", room_markup(g))
        self.assertIn("没有路", texts(g.do("西")))
        g.player.flags.append("event:pine_song")
        g.do("西")
        self.assertEqual(g.player.room, "yunshen")
        g.do("捡 千年茯苓")
        self.assertIn("fuling", g.player.inventory)


class MeditationInsightTest(unittest.TestCase):
    def test_sitting_at_the_neili_cap_can_still_bring_the_insight(self):
        g = make_game(room="xixin_cliff", skills={"basic_force": 10, "wuxin_sword": 1}, neili=50, max_neili=50)
        g.do("打坐")
        g.rng = Lucky()
        self.assertIn("云无心以出岫", texts(g.tick()))

    def test_meditating_on_the_cliff_after_learning_the_sword(self):
        g = make_game(room="xixin_cliff", skills={"basic_force": 30, "wuxin_sword": 1}, flags=["kill:guimian"],
                      neili=0, max_neili=10)
        g.rng = Lucky()
        pot = g.player.pot
        g.do("打坐")
        out = texts(g.tick())
        self.assertIn("云无心以出岫", out)
        self.assertEqual(g.player.pot, pot + 300)


class DrugTest(unittest.TestCase):
    def test_fuling_raises_constitution_for_good(self):
        g = make_game(inventory={"fuling": 1})
        p = g.player
        con, hp = p.attrs["con"], p.max_hp
        self.assertIn("根骨永久 +2", g.describe_item(WORLD.items["fuling"]))
        out = texts(g.do("eat fuling"))
        self.assertIn("根骨 +2", out)
        self.assertEqual(p.attrs["con"], con + 2)
        self.assertGreater(p.max_hp, hp)


class RareLootTest(unittest.TestCase):
    def test_rare_drops_are_announced_and_unique_ones_drop_once(self):
        g = make_game(room="pine_valley")
        g.rng = Lucky()
        m = mob(g, "shanxiao")
        g.fighting, m.hp = [m.iid], 0
        combat._check_dead(g)
        log = g._flush()
        self.assertIn("朱果。这可是难得一见的东西！", texts(log))
        self.assertIn("山参。", texts(log))
        self.assertNotIn("山参。这可是", texts(log))
        g.do("捡 朱果")
        self.assertTrue(g.unique_taken("zhuguo"))


class FleeTest(unittest.TestCase):
    def test_fleeing_never_goes_through_a_locked_door(self):
        for seed in range(30):
            g = make_game(seed=seed, room="bandit_camp", skills={"basic_dodge": 200})
            g.fighting, g.last_room = [mob(g, "bandit_chief").iid], ""
            g.do("逃跑")
            self.assertNotEqual(g.player.room, "bandit_back")


class EventCheckTest(unittest.TestCase):
    def test_typos_in_events_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "w"
            shutil.copytree(WORLDS_DIR / "yunxiu", folder)
            world = folder / "world.toml"
            world.write_text(world.read_text(encoding="utf-8").replace(
                'room = "pine_valley"\nchance = 0.2', 'room = "pine_vally"\nchance = 0.2'), encoding="utf-8")
            with self.assertRaises(WorldError) as ctx:
                load_world(str(folder))
        self.assertIn("event pine_song: unknown room 'pine_vally'", "\n".join(ctx.exception.problems))


if __name__ == "__main__":
    unittest.main()
