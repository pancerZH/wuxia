"""States (层数状态): stacking, per-round bleeding, cures, cleansing, revive, traits, checks."""

import shutil
import tempfile
import unittest
from pathlib import Path

from wuxia.engine import WorldError, combat, load_world
from wuxia.engine.loader import WORLDS_DIR
from wuxia.engine.model import Apply
from wuxia.engine.skills import trait

from .helpers import WORLD, make_game, mob, texts


def fight(g, npc_id):
    m = mob(g, npc_id)
    g.fighting = [m.iid]
    return m


class StackTest(unittest.TestCase):
    def test_stacks_add_up_to_the_cap_and_refresh_their_rounds(self):
        g = make_game(room="pine_valley")
        p, m = g.player, mob(g, "leopard")
        for _ in range(7):
            note = combat.add_effect(g, p, m, Apply("flaw", stacks=1))
        self.assertEqual(note, "（花斑豹：破绽×5）")
        self.assertEqual(m.effects["flaw"], [5, 3])
        self.assertAlmostEqual(trait(WORLD, m, "guard"), -0.25)
        combat.add_effect(g, p, m, Apply("nimble", stacks=2, on_self=True))
        self.assertAlmostEqual(trait(WORLD, p, "evade"), 0.08)

    def test_bleeding_hurts_each_round_then_wears_off(self):
        g = make_game(room="pine_valley", skills={"basic_dodge": 200}, attrs={"str": 1, "con": 17, "dex": 99, "int": 17})
        p = g.player
        m = fight(g, "leopard")
        m.attrs = dict(m.attrs, str=0, dex=0)                  # neither side lands a blow
        p.effects["bleed"] = [2, 3]
        hp = p.hp
        out = texts(g.tick())
        self.assertIn("你身上的伤口血流不止。（气血 -12）", out)
        g.tick(), g.tick()
        self.assertNotIn("bleed", p.effects)
        self.assertLessEqual(p.hp, hp - 36)

    def test_states_end_with_the_fight(self):
        g = make_game(room="pine_valley")
        p = g.player
        p.effects, p.revived = {"bleed": [3, 3]}, True
        g.tick()                                               # not fighting
        self.assertEqual((p.effects, p.revived), ({}, False))


class CureTest(unittest.TestCase):
    def test_jinchuang_stops_bleeding(self):
        g = make_game(inventory={"jinchuang": 1}, hp=10)
        g.player.effects["bleed"] = [3, 2]
        out = texts(g.do("eat jinchuang"))
        self.assertIn("流血已除", out)
        self.assertNotIn("bleed", g.player.effects)
        self.assertIn("可除流血", g.describe_item(WORLD.items["jinchuang"]))

    def test_juanniao_cleanses_harm_but_keeps_buffs(self):
        g = make_game(skills={"zhihuan": 30}, enabled={"force": "zhihuan"}, neili=0, max_neili=200)
        p = g.player
        p.effects = {"bleed": [2, 2], "frost": [1, 3], "nimble": [2, 2]}
        out = texts(g.do("绝招 倦飞知还诀"))
        self.assertIn("伤势尽去", out)
        self.assertEqual(list(p.effects), ["nimble"])


class ReviveTest(unittest.TestCase):
    def test_guiqulai_saves_you_once_per_fight(self):
        g = make_game(room="pine_valley", skills={"zhihuan": 60}, enabled={"force": "zhihuan"})
        p = g.player
        m = fight(g, "leopard")
        p.hp = 1
        for _ in range(60):
            g.tick()
            if p.revived or not g.fighting:
                break
        self.assertTrue(p.revived)
        self.assertGreater(p.hp, 0)
        self.assertEqual(p.room, "pine_valley")
        p.hp = -5
        combat._revive(g, p)                                   # not a second time
        self.assertEqual(p.hp, -5)
        self.assertTrue(m.alive or not g.fighting)


class HookTest(unittest.TestCase):
    def test_enemy_arts_and_beasts_lay_on_states(self):
        self.assertEqual(WORLD.npcs["leopard"].on_hit[0].effect, "bleed")
        self.assertEqual(WORLD.skills["wuti_hand"].on_hit[0].effect, "frost")
        self.assertEqual(WORLD.skills["gucheng_blade"].on_hit[0].effect, "bleed")

    def test_leopard_draws_blood(self):
        g = make_game(seed=1, room="pine_valley")
        combat.on_enter(g, g.mobs_here())
        log = []
        for _ in range(40):
            log += g.tick()
        self.assertIn("（你：流血×", texts(log))

    def test_wuxin_perform_makes_you_nimble(self):
        g = make_game(room="pine_valley", weapon="qingfeng_sword", inventory={"qingfeng_sword": 1},
                      skills={"basic_sword": 60, "wuxin_sword": 60}, enabled={"sword": "wuxin_sword"},
                      neili=200, max_neili=200)
        fight(g, "leopard")
        self.assertIn("（你：灵动×2）", texts(g.do("绝招 无心出岫剑")))


class EffectCheckTest(unittest.TestCase):
    def test_unknown_effects_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "w"
            shutil.copytree(WORLDS_DIR / "yunxiu", folder)
            npcs = folder / "npcs.toml"
            npcs.write_text(npcs.read_text(encoding="utf-8").replace(
                'on_hit = [{ effect = "bleed", chance = 0.3 }]', 'on_hit = [{ effect = "blead", chance = 0.3 }]'),
                encoding="utf-8")
            with self.assertRaises(WorldError) as ctx:
                load_world(str(folder))
        self.assertIn("npc leopard: unknown effect 'blead'", "\n".join(ctx.exception.problems))


if __name__ == "__main__":
    unittest.main()
