import unittest

from wuxia.engine.skills import (attr, attr_bonus, eff, exp_cap, force_growth, improve, meditate_rate,
                                 need_points, neili_cap)

from .helpers import WORLD, make_game, mob, texts


class FormulaTest(unittest.TestCase):
    def test_exp_cap(self):
        self.assertEqual(exp_cap(0), 10)
        self.assertEqual(exp_cap(100), 10)
        self.assertEqual(exp_cap(1000), 21)
        self.assertEqual(exp_cap(2700), 30)

    def test_effective_level(self):
        g = make_game(skills={"basic_sword": 20, "yunxiu_sword": 15})
        p = g.player
        self.assertEqual(eff(WORLD, p, "sword"), 10)
        p.enabled["sword"] = "yunxiu_sword"
        self.assertEqual(eff(WORLD, p, "sword"), 25)
        self.assertEqual(eff(WORLD, p, "dodge"), 0)


class LearnTest(unittest.TestCase):
    def test_learn_from_coach_costs_and_caps(self):
        g = make_game(room="wuguan")
        p = g.player
        out = texts(g.do("学 基本剑法 50"))
        self.assertEqual(p.skills["basic_sword"], 10)          # capped by experience
        self.assertIn("实战经验不足", out)
        lessons = 150 - p.pot
        self.assertEqual(80 - p.money, lessons)                # one silver per lesson
        self.assertEqual(p.max_jing - p.jing, 5 * lessons)

    def test_teacher_level_caps_learning(self):
        g = make_game(room="wuguan", exp=100000, pot=10000, money=10000,
                      skills={"basic_dodge": 24}, points={"basic_dodge": 0})
        g.player.jing = g.player.max_jing = 10000
        out = texts(g.do("学 基本轻功 50"))
        self.assertEqual(g.player.skills["basic_dodge"], 25)
        self.assertIn("学得差不多了", out)

    def test_stops_without_potential(self):
        g = make_game(room="wuguan", pot=2)
        out = texts(g.do("学 基本剑法 10"))
        self.assertEqual(g.player.pot, 0)
        self.assertIn("潜能已经用完", out)

    def test_sect_skills_need_membership(self):
        g = make_game(room="main_hall")
        self.assertIn("并非本门弟子", texts(g.do("学 云岫剑法")))
        self.assertNotIn("yunxiu_sword", g.player.skills)


class ApprenticeTest(unittest.TestCase):
    def test_needs_token(self):
        g = make_game(room="main_hall")
        self.assertIn("缘法", texts(g.do("拜师 顾远山")))
        self.assertEqual(g.player.sect, "")

    def test_join_sect_and_learn(self):
        g = make_game(room="main_hall", inventory={"token": 1})
        out = texts(g.do("拜师 顾远山"))
        p = g.player
        self.assertIn("云岫剑派弟子", out)
        self.assertEqual((p.sect, p.master), ("yunxiu", "master"))
        self.assertNotIn("token", p.inventory)
        self.assertEqual(p.inventory["qingfeng_sword"], 1)
        self.assertIn("qingfeng_sword", p.obtained)
        self.assertIn("可不能随手丢掉", texts(g.do("丢 青锋剑")))
        self.assertEqual(p.inventory["qingfeng_sword"], 1)
        self.assertIn("已经是", texts(g.do("拜师 顾远山")))
        g.do("学 云岫剑法 5")
        self.assertGreater(p.skills["yunxiu_sword"], 0)


class EnablePracticeTest(unittest.TestCase):
    def test_enable_on_all_types_and_disable(self):
        g = make_game(skills={"yunxiu_sword": 5, "basic_sword": 5})
        p = g.player
        g.do("激发 云岫剑法")
        self.assertEqual(p.enabled, {"sword": "yunxiu_sword", "parry": "yunxiu_sword"})
        g.do("激发 招架 无")
        self.assertEqual(p.enabled, {"sword": "yunxiu_sword"})
        self.assertIn("不能当作", texts(g.do("激发 轻功 云岫剑法")))
        self.assertIn("不需要激发", texts(g.do("激发 剑法 基本剑法")))

    def test_practice_is_capped_by_basic_skill(self):
        g = make_game(skills={"basic_sword": 6, "yunxiu_sword": 1}, enabled={"sword": "yunxiu_sword"},
                      exp=10000, neili=500, max_neili=500)
        out = texts(g.do("练 剑法 50"))
        self.assertEqual(g.player.skills["yunxiu_sword"], 6)
        self.assertIn("火候不够", out)
        g.player.skills["liuyun_palm"] = 3
        self.assertIn("先把「流云掌」激发了", texts(g.do("练 流云掌")))

    def test_basic_skills_cannot_be_practised(self):
        g = make_game(skills={"basic_sword": 6})
        self.assertIn("只能向人请教", texts(g.do("练 基本剑法")))


class MeditateTest(unittest.TestCase):
    def test_needs_force(self):
        g = make_game()
        self.assertIn("还不会内功", texts(g.do("打坐")))
        self.assertFalse(g.player.meditating)

    def test_raises_max_neili_up_to_cap(self):
        g = make_game(skills={"basic_force": 10})
        p = g.player
        cap = neili_cap(WORLD, p)
        self.assertEqual(cap, 50)
        g.do("打坐")
        for _ in range(100):
            out = texts(g.tick())
            if not p.meditating:
                break
        self.assertEqual((p.max_neili, p.neili), (cap, cap))
        self.assertIn("瓶颈", out)
        self.assertIn("静坐", texts(g.do("打坐")))              # at the cap: sit still, gain nothing
        for _ in range(20):
            g.tick()
        self.assertTrue(p.meditating)
        self.assertEqual(p.max_neili, cap)
        g.do("look")                                          # looking around keeps you sitting
        self.assertTrue(p.meditating)
        g.do("go north")
        self.assertFalse(p.meditating)

    def test_filling_up_to_the_cap_ends_the_sitting(self):
        g = make_game(skills={"basic_force": 10}, neili=46, max_neili=50)   # +4 a tick: exactly full
        g.do("打坐")
        g.tick()
        self.assertFalse(g.player.meditating)

    def test_regeneration_topping_up_the_neili_still_ends_the_sitting(self):
        g = make_game(skills={"basic_force": 40, "zhihuan": 40}, enabled={"force": "zhihuan"})
        p = g.player
        p.max_neili = neili_cap(WORLD, p)
        p.neili = p.max_neili - meditate_rate(WORLD, p) - 2   # sitting leaves it 2 short, 知还 adds 4
        g.do("打坐")
        for _ in range(5):
            g.tick()
        self.assertFalse(p.meditating)

    def test_a_better_inner_art_refills_faster(self):
        g = make_game(skills={"basic_force": 40, "guiyuan": 40, "zhihuan": 40})
        p = g.player
        rates = []
        for force in (None, "guiyuan", "zhihuan"):          # 入门, 三流, 二流
            p.enabled["force"] = force
            rates.append(meditate_rate(WORLD, p))
        self.assertEqual(rates, [3 + 20 // 3, 3 + 60 * 2 // 3, 3 + 60 * 3 // 3])
        p.max_neili, p.neili = 500, 0
        g.do("打坐")
        g.tick()
        self.assertEqual(p.neili, rates[2] + 4)                # plus 知还 coming back on its own

    def test_idle_inner_arts_keep_half_their_growth(self):
        g = make_game(skills={"guiyuan": 30, "zhihuan": 10}, enabled={"force": "guiyuan"})
        self.assertEqual(force_growth(WORLD, g.player), (30 * 6 + 10 * 9 // 2, 30 * 10 + 10 * 14 // 2))
        g.player.enabled["force"] = "zhihuan"
        self.assertEqual(force_growth(WORLD, g.player), (30 * 6 // 2 + 10 * 9, 30 * 10 // 2 + 10 * 14))

    def test_any_action_interrupts(self):
        g = make_game(skills={"basic_force": 10})
        g.do("打坐")
        g.tick()
        self.assertIn("收功", texts(g.do("东")))
        self.assertFalse(g.player.meditating)


class BookTest(unittest.TestCase):
    def test_read_manual(self):
        g = make_game(inventory={"blade_manual": 1}, exp=100000)
        out = texts(g.do("研读 刀谱 50"))
        self.assertGreater(g.player.skills["basic_blade"], 10)
        self.assertLessEqual(g.player.skills["basic_blade"], 25)
        self.assertIn("刀谱", out)


class LevelCurveTest(unittest.TestCase):
    def test_need_points_grows(self):
        self.assertEqual(need_points(0), 5)
        self.assertLess(need_points(10), need_points(20))


if __name__ == "__main__":
    unittest.main()


class GrowthTest(unittest.TestCase):
    """What the arts add to the attributes, and what a level-up tells."""

    def test_attributes_grow_with_the_basic_skills_and_the_realms(self):
        g = make_game(skills={"basic_sword": 95, "basic_blade": 40, "basic_force": 98, "basic_dodge": 31,
                              "wuxin_sword": 100, "zhihuan": 60})
        p = g.player
        bonus = attr_bonus(WORLD, p)
        self.assertEqual(bonus["str"], 9)                   # the best basic attack skill
        self.assertEqual(bonus["con"], 9)
        self.assertEqual(bonus["dex"], 3)
        self.assertEqual(bonus["int"], (5 + 3) // 3)        # 境界 reached: five and three
        self.assertEqual(attr(WORLD, p, "str"), p.attrs["str"] + 9)
        self.assertIn(f"膂力 {p.attrs['str'] + 9}（先天 {p.attrs['str']}，武功 +9）", texts(g.do("状态")))
        self.assertEqual(attr(WORLD, mob(make_game(room="wild_road"), "wolf"), "str"),
                         WORLD.npcs["wolf"].attrs["str"])    # NPCs are written as they are

    def test_a_level_up_tells_of_a_new_realm_and_a_stronger_body(self):
        g = make_game(skills={"basic_sword": 100, "basic_force": 79, "wuxin_sword": 79}, exp=10 ** 7, neili=100)
        p = g.player
        p.points["wuxin_sword"] = need_points(79, WORLD.grades[WORLD.skills["wuxin_sword"].grade].cost) - 1
        out = texts(g.do("enable sword wuxin_sword") + g.do("practice wuxin_sword 1"))
        self.assertIn("【境界】你的「无心出岫剑」到了 80 级，领悟了「抚孤松」", out)
        p.points["basic_force"] = need_points(79) - 1
        improve(g, WORLD.skills["basic_force"], 1)
        self.assertIn("你的根骨提升了！", texts(g._flush()))
