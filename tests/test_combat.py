import unittest

from wuxia.engine import combat

from .helpers import WORLD, make_game, mob, texts

STRONG = {"basic_sword": 40, "basic_dodge": 40, "basic_parry": 40, "basic_force": 40}


def fight_out(g, limit=300):
    out = []
    for _ in range(limit):
        out += g.tick()
        if not g.fighting:
            break
    return texts(out)


class AggroTest(unittest.TestCase):
    def test_wolves_attack_on_entry(self):
        g = make_game(room="wild_road")
        out = texts(g.do("西"))
        self.assertEqual(len(g.fighting), 2)
        self.assertIn("野狼低吼一声", out)
        self.assertIn("脱不开身", texts(g.do("东")))

    def test_peaceful_npcs_cannot_be_attacked(self):
        g = make_game()
        self.assertIn("不能对店小二动手", texts(g.do("杀 店小二")))
        self.assertEqual(g.fighting, [])


class FightTest(unittest.TestCase):
    def test_kill_gives_rewards_and_respawns(self):
        g = make_game(room="wild_road", skills=dict(STRONG), weapon="iron_sword", inventory={"iron_sword": 1})
        p = g.player
        rabbit = mob(g, "rabbit")
        g.do(f"kill {rabbit.iid}")
        out = fight_out(g)
        self.assertFalse(g.mobs[rabbit.iid].alive)
        self.assertIn("倒在地上", out)
        self.assertEqual((p.exp, p.pot), (6, 150 + 4))
        self.assertNotIn(rabbit.iid, [m.iid for m in g.mobs_here()])
        for _ in range(WORLD.npcs["rabbit"].respawn):
            g.tick()
        self.assertTrue(g.mobs[rabbit.iid].alive)

    def test_loot_drops_on_the_ground(self):
        g = make_game(seed=1, room="bandit_camp", skills=dict(STRONG) | {"basic_force": 60},
                      weapon="iron_sword", inventory={"iron_sword": 1})
        g.do("look")
        combat.on_enter(g, g.mobs_here())
        fight_out(g)
        self.assertEqual(g.ground_here().get("token"), 1)
        g.do("捡 all")
        self.assertIn("token", g.player.inventory)

    def test_player_knocked_out_wakes_at_inn(self):
        g = make_game(room="rock_slope", hp=5, exp=1000)
        combat.on_enter(g, g.mobs_here())
        out = fight_out(g)
        p = g.player
        self.assertEqual(p.room, "inn")
        self.assertEqual(p.exp, 950)
        self.assertGreater(p.hp, 0)
        self.assertIn("悠悠醒转", out)
        self.assertEqual(g.fighting, [])


class PerformTest(unittest.TestCase):
    def sect_player(self, **kw):
        return make_game(room="wild_road", sect="yunxiu", weapon="qingfeng_sword",
                         inventory={"qingfeng_sword": 1},
                         skills={"basic_sword": 30, "yunxiu_sword": 30, "basic_force": 30, "guiyuan": 30},
                         enabled={"sword": "yunxiu_sword", "force": "guiyuan"},
                         neili=200, max_neili=200, **kw)

    def test_attack_perform_costs_neili_and_cools_down(self):
        g = self.sect_player()
        self.assertIn("没有可以施展", texts(g.do("绝招 云岫剑法")))
        g.do(f"kill {mob(g, 'rabbit').iid}")
        out = texts(g.do("绝招 云岫剑法"))
        self.assertIn("云岫三叠", out)
        self.assertEqual(g.player.neili, 160)
        if g.fighting:
            self.assertIn("再等", texts(g.do("绝招 云岫剑法")))

    def test_heal_perform_works_out_of_combat(self):
        g = self.sect_player(hp=20)
        out = texts(g.do("绝招 归元心法"))
        self.assertIn("归元疗伤", out)
        self.assertEqual(g.player.hp, 20 + 40 + 2 * 45)

    def test_palm_perform_needs_empty_hands(self):
        g = self.sect_player()
        g.player.skills["liuyun_palm"] = 30
        g.player.enabled["unarmed"] = "liuyun_palm"
        g.do(f"kill {mob(g, 'rabbit').iid}")
        self.assertIn("用不出", texts(g.do("绝招 流云掌")))
        g.do("卸下 青锋剑")
        self.assertIn("回风掌", texts(g.do("绝招 流云掌")))


class FleeTest(unittest.TestCase):
    def test_flee_returns_to_previous_room(self):
        g = make_game(seed=3, room="wild_road", attrs={"str": 17, "con": 17, "dex": 40, "int": 17})
        g.do("西")
        self.assertTrue(g.fighting)
        for _ in range(20):
            out = texts(g.do("逃跑"))
            if not g.fighting:
                break
        self.assertEqual(g.player.room, "wild_road")
        self.assertIn("逃到了「官道」", out)
        self.assertIn("又没在打架", texts(g.do("逃跑")))


if __name__ == "__main__":
    unittest.main()
