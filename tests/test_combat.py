import unittest

from wuxia.engine import combat

from .helpers import WORLD, make_game, mob, texts

STRONG = {"basic_sword": 40, "basic_dodge": 40, "basic_parry": 40, "basic_force": 40}


def fight_out(g, limit=300):
    out = g.do("动手") if g.held else []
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
        self.assertFalse(g.held)                                   # no story: they just bite
        self.assertIn("脱不开身", texts(g.do("东")))

    def test_a_story_fight_waits_for_the_first_blow(self):
        g = make_game(room="ruined_temple", flags=["ch2_letter"], skills=dict(STRONG))
        p, spy = g.player, mob(g, "yexiao_spy")
        combat.on_enter(g, g.mobs_here())
        self.assertTrue(g.held)
        self.assertIn("等着你出手", texts(g.out))
        for _ in range(10):
            g.tick()
        self.assertEqual((p.hp, spy.hp), (p.max_hp, spy.max_hp))     # nobody has moved
        self.assertIn("看招", texts(g.do("动手")))
        self.assertFalse(g.held)
        for _ in range(5):
            g.tick()
        self.assertTrue(p.hp < p.max_hp or spy.hp < spy.max_hp)

    def test_walking_away_before_a_story_fight_always_works(self):
        g = make_game(room="ruined_temple", flags=["ch2_letter"])
        combat.on_enter(g, g.mobs_here())
        g.rng.random = lambda: 0.999                                # would be caught in a real fight
        self.assertIn("逃到了", texts(g.do("逃跑")))
        self.assertEqual((g.fighting, g.held), ([], False))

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


class UniqueItemTest(unittest.TestCase):
    def strong(self, seed=0, **kw):
        return make_game(seed=seed, room="bandit_camp", weapon="iron_sword",
                         skills={k: 90 for k in STRONG}, **kw)   # wins every time, so kills can repeat

    def kill_chief(self, g):
        """Fight the chief once; wait for him to come back first if he is dead."""
        chief = next(m for m in g.mobs.values() if m.npc.id == "bandit_chief")
        for _ in range(chief.npc.respawn + 1):
            if g.mobs[chief.iid].alive:
                break
            g.tick()
        combat.on_enter(g, g.mobs_here())
        fight_out(g)
        self.assertFalse(g.mobs[chief.iid].alive)
        g.player.hp = g.player.max_hp

    def test_drops_only_once(self):
        g = self.strong(inventory={"iron_sword": 1})
        while "tuxue_scroll" not in g.ground_here():       # the scroll drops half the time
            self.kill_chief(g)
        g.do("捡 all")
        self.assertEqual(sorted(g.player.obtained), ["biaoqi", "token", "tuxue_scroll"])   # the banner lies there too
        for _ in range(5):
            self.kill_chief(g)
            self.assertNotIn("token", g.ground_here())
            self.assertNotIn("tuxue_scroll", g.ground_here())

    def test_no_second_copy_while_one_lies_on_the_ground(self):
        g = self.strong(inventory={"iron_sword": 1})
        for _ in range(5):
            self.kill_chief(g)
        self.assertEqual(g.ground_here()["token"], 1)

    def test_handing_the_token_in_does_not_bring_it_back(self):
        g = self.strong(inventory={"iron_sword": 1, "token": 1})
        g.player.room = "main_hall"
        g.do("拜师 顾远山")
        self.assertNotIn("token", g.player.inventory)
        g.player.room = "bandit_camp"
        for _ in range(3):
            self.kill_chief(g)
        self.assertNotIn("token", g.ground_here())

    def test_cannot_drop_or_sell(self):
        g = make_game(room="smithy", inventory={"token": 1, "tuxue_scroll": 1})
        self.assertIn("可不能随手丢掉", texts(g.do("丢 云岫令")))
        self.assertIn("不敢收", texts(g.do("卖 踏雪步残卷")))
        self.assertEqual(g.player.inventory, {"token": 1, "tuxue_scroll": 1})
        self.assertIn("不能丢弃或出售", texts(g.do("看 云岫令")))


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
        out = texts(g.do("绝招 栖岚心法"))
        self.assertIn("吐岚纳翠", out)
        self.assertEqual(g.player.hp, 20 + 40 + 2 * 45)

    def test_palm_perform_needs_empty_hands(self):
        g = self.sect_player()
        g.player.skills["liuyun_palm"] = 30
        g.player.enabled["unarmed"] = "liuyun_palm"
        g.do(f"kill {mob(g, 'rabbit').iid}")
        self.assertIn("用不出", texts(g.do("绝招 流云掌")))
        g.do("卸下 青锋剑")
        self.assertIn("回风掌", texts(g.do("绝招 流云掌")))

    def test_no_arg_perform_picks_ready_skill_when_first_is_on_cooldown(self):
        g = self.sect_player(hp=50)
        g.do(f"kill {mob(g, 'rabbit').iid}")
        g.player.cooldowns["yunxiu_sword"] = 3
        out = texts(g.do("绝招"))
        self.assertIn("吐岚纳翠", out)

    def test_multi_dot_effects_report_every_tick_text(self):
        from .test_fuxue_p0_ch1 import fuxue_game
        g = fuxue_game(room="qs_mountain_path", hp=500, max_hp=500)
        wolf = next(m for m in g.mobs_here() if m.npc.can_fight)
        g.do(f"kill {wolf.iid}")
        g.player.effects = {"bleed": [1, 2], "venom": [1, 2]}
        out = texts(g.tick())
        self.assertIn("血流不止", out)
        self.assertIn("蛇毒又深了一分", out)
        self.assertIn("气血 -15", out)

    def test_perform_and_stun_raise_hit_rate(self):
        from wuxia.engine.combat import PERFORM_HIT_BONUS, strike

        def measure(hit_bonus: float, stunned: bool) -> int:
            g = self.sect_player(seed=42)
            m = mob(g, "rabbit")
            m.skills["basic_dodge"] = 60
            m.attrs["dex"] = 20
            hits = 0
            for _ in range(300):
                m.hp = m.max_hp = 5000
                m.stun = 1 if stunned else 0
                strike(g, g.player, m, hit_bonus=hit_bonus)
                if m.hp < m.max_hp:
                    hits += 1
            return hits

        plain = measure(0.0, False)
        pfm = measure(PERFORM_HIT_BONUS, False)
        stunned = measure(0.0, True)
        self.assertGreater(pfm, plain + 40)
        self.assertGreater(stunned, plain + 40)


class FightGainTest(unittest.TestCase):
    """Fighting trains the arts in use and their basic skills; performs by hand train more."""

    def swordsman(self, **kw):
        kw.setdefault("exp", 100000)
        return make_game(room="wild_road", sect="yunxiu", weapon="qingfeng_sword", inventory={"qingfeng_sword": 1},
                         skills={"basic_sword": 20, "yunxiu_sword": 20, "basic_unarmed": 20},
                         enabled={"sword": "yunxiu_sword"}, neili=500, max_neili=500, **kw)

    def round_of(self, g):
        rabbit = mob(g, "rabbit")
        g.do(f"kill {rabbit.iid}")
        rabbit.hp = rabbit.max_hp = 10 ** 6             # a fight that lasts
        before = dict(g.player.points)
        g.tick()
        return {k: v - before.get(k, 0) for k, v in g.player.points.items()}

    def test_a_round_trains_the_sword_and_its_basic_not_the_fist(self):
        gained = self.round_of(self.swordsman())
        self.assertEqual(gained["basic_sword"], 2 + 20 // 4)
        self.assertEqual(gained["yunxiu_sword"], 2 + 20 // 4)
        self.assertGreater(gained["basic_dodge"], 0)       # dodging and parrying, even unlearned
        self.assertNotIn("basic_unarmed", gained)

    def test_a_perform_by_hand_trains_more(self):
        g = self.swordsman()
        self.round_of(g)
        before = g.player.points["yunxiu_sword"]
        g.do("绝招 云岫剑法")
        self.assertEqual(g.player.points["yunxiu_sword"] - before, (2 + 20 // 4) * 5)

    def test_limits_experience_and_basic_skill(self):
        g = self.swordsman(exp=0)                          # experience allows level 10 only
        for _ in range(30):
            self.round_of(g)
        self.assertEqual(g.player.skills["basic_sword"], 20)
        self.assertEqual(g.player.points["basic_sword"], 104)   # full but for one point: waits
        g = self.swordsman()
        for _ in range(20):                                # yunxiu_sword waits for basic_sword
            self.round_of(g)
        p = g.player
        self.assertEqual(p.skills["yunxiu_sword"], p.skills["basic_sword"])
        self.assertEqual(p.skills["basic_sword"], 21)

    def test_level_up_in_a_fight_is_told(self):
        g = self.swordsman()
        g.player.points["basic_sword"] = 104               # 105 needed at level 20
        rabbit = mob(g, "rabbit")
        g.do(f"kill {rabbit.iid}")
        rabbit.hp = 10 ** 6
        self.assertIn("「基本剑法」有了新的领悟，升到了 21 级", texts(g.tick()))

    def test_heal_perform_out_of_a_fight_teaches_nothing(self):
        g = make_game(skills={"basic_force": 30, "guiyuan": 30}, enabled={"force": "guiyuan"},
                      sect="yunxiu", neili=200, max_neili=200, hp=20)
        g.do("绝招 栖岚心法")
        self.assertEqual(g.player.points.get("guiyuan", 0), 0)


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
