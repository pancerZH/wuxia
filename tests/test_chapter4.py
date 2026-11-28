"""Chapter 4 「大觉禅寺」: the road north, the doubting temple, the false monk, the guardian."""

import unittest

from wuxia.engine import combat
from wuxia.engine.game import quest_log

from .helpers import WORLD, make_game, mob, texts
from .test_encounters import Lucky

CH3 = ["ch3_done", "jg_guest", "event:jiangling", "ch3_trial", "ch3_audience", "kill:qinzhao",
       "kill:yexiao_captain", "ch2_done", "kill:guimian"]


def ch4_game(**kw):
    """A 云岫 disciple who has finished chapter 3."""
    flags = kw.pop("flags", [])
    return make_game(sect="yunxiu", flags=CH3 + flags, obtained=["token", "yexiao_token", "longguang_book"],
                     inventory={"yexiao_token": 1, **kw.pop("inventory", {})}, **kw)


class RoadNorthTest(unittest.TestCase):
    def test_the_pass_opens_the_road_and_the_messenger_is_found(self):
        g = ch4_game(room="jl_north")
        self.assertIn("没有路引", texts(g.do("西北")))
        self.assertEqual(g.player.room, "jl_north")
        g.player.room = "jg_hall"
        self.assertIn("裴衡把剑宫路引交给了你", texts(g.do("问 裴衡 北上")))
        self.assertNotIn("交给了你", texts(g.do("问 裴衡 北上")))       # only once
        self.assertEqual(g.progress["north_road"], 1)
        g.player.room = "jl_north"
        g.do("西北")
        out = texts(g.do("北"))
        self.assertEqual(g.player.room, "bd_teahouse")
        self.assertIn("天枢剑宫的弟子", out)
        self.assertNotIn("【奇遇】", out)                               # a story beat
        self.assertIn("dajue", g.progress)
        self.assertIn("监寺寂空", texts(g.do("问 楚原 报信")))
        self.assertIn("ch4_messenger", g.player.flags)

    def test_knocked_out_in_the_north_you_wake_up_in_the_inn(self):
        g = ch4_game(room="bd_ridge")
        combat._player_down(g)
        self.assertEqual(g.player.room, "hy_inn")


class TempleTest(unittest.TestCase):
    def test_from_the_gate_to_the_false_monk(self):
        g = ch4_game(room="dj_gate", flags=["ch4_messenger"])
        self.assertIn("说个明白", texts(g.do("北")))
        g.do("问 知客僧 夜枭堂")
        g.do("北")
        self.assertEqual(g.player.room, "dj_yard")
        self.assertIn("来的都是客", texts(g.do("问 小沙弥 挂单僧")))      # nothing to tell yet
        g.player.room = "dj_hall"
        self.assertIn("哪一个不是老衲看着剃度的", texts(g.do("问 寂空 夜枭堂")))
        g.player.room = "dj_yard"
        self.assertIn("往塔林去", texts(g.do("问 小沙弥 挂单僧")))
        g.player.room = "dj_pagoda"
        self.assertNotIn("juefei", [m.npc.id for m in g.mobs_here()])  # one clue is not enough
        g.player.room = "dj_kitchen"
        self.assertIn("少了两坛", texts(g.do("问 饭头僧 挂单僧")))
        g.player.room = "dj_hall"
        out = texts(g.do("北"))
        self.assertIn("嘴都不严", out)                                   # he attacks
        self.assertTrue(g.fighting)
        monk = mob(g, "juefei")
        monk.hp = 0
        g.tick()
        g.do("get all")
        self.assertIn("yexiao_order", g.player.inventory)
        self.assertIn("stone_room", g.progress)

    def test_the_order_opens_the_back_hill_and_the_discipline_hall(self):
        g = ch4_game(room="dj_hall", flags=["ch4_gate", "ch4_doubt", "ch4_clue1", "ch4_clue2", "kill:juefei"],
                     inventory={"yexiao_order": 1}, money=100)
        self.assertIn("闲人免进", texts(g.do("西")))
        self.assertIn("今夜就是十五", texts(g.do("问 寂空 密令")))
        g.do("西")
        self.assertEqual(g.player.room, "dj_jielv")
        g.do("学 六如掌 3")
        self.assertGreater(g.player.skills.get("liuru_palm", 0), 0)       # no need to join the temple
        g.player.room = "dj_pagoda"
        g.do("北")
        out = texts(g.do("北"))
        self.assertEqual(g.player.room, "dj_cave")
        self.assertIn("今夜正好多送一个人上路", out)
        self.assertTrue(g.fighting)

    def test_the_abbot_rewards_once_and_points_to_the_next_family(self):
        g = ch4_game(room="dj_cave", flags=["ch4_proof", "kill:hanshanke", "kill:juefei", "event:ch4_teahouse"])
        out = texts(g.do("问 寂照 夜枭堂"))
        self.assertIn("寂照把照空心经交给了你", out)
        self.assertIn("【第四章 · 大觉禅寺 完】", out)
        self.assertIn("梅花", out)
        self.assertNotIn("交给了你", texts(g.do("问 寂照 夜枭堂")))
        self.assertEqual(g.player.inventory["zhaokong_book"], 1)
        self.assertIn("（未完待续）", quest_log(g)[0])


class ArtsTest(unittest.TestCase):
    def test_staff_from_the_water_carrier(self):
        g = ch4_game(room="dj_steps", money=100, weapon="qimei_staff", inventory={"qimei_staff": 1})
        g.do("学 基本棍法 5")
        self.assertGreater(g.player.skills.get("basic_staff", 0), 0)
        g.player.skills["xunshan_staff"] = 5
        self.assertIn("巡山棍法", texts(g.do("激发 棍法 巡山棍法")))
        self.assertEqual(g.player.enabled["staff"], "xunshan_staff")

    def test_the_koan_and_a_sitting_in_the_meditation_hall(self):
        g = ch4_game(room="dj_chan", flags=["ch4_gate"], skills={"basic_force": 20}, neili=0, max_neili=100)
        g.rng = Lucky()
        g.do("打坐")
        g.tick()
        self.assertNotIn("banghe_book", g.player.inventory)
        self.assertIn("狗子还有佛性也无", texts(g.do("问 寂默 公案")))
        g.do("打坐")
        out = texts(g.tick())
        self.assertIn("【奇遇】", out)
        self.assertIn("banghe_book", g.player.inventory)

    def test_the_old_pagoda_hides_a_crypt(self):
        g = ch4_game(room="dj_hall", flags=["ch4_gate"])
        g.rng = Lucky()
        g.do("北")
        self.assertNotIn("down", g.exits())
        g.do("南")
        g.player.room = "dj_yard"
        self.assertIn("地宫", texts(g.do("问 小沙弥 老塔")))
        g.player.room = "dj_hall"
        self.assertIn("向下的石阶", texts(g.do("北")))
        g.do("下")
        self.assertEqual(g.player.room, "dj_crypt")
        g.do("get all")
        self.assertIn("puti_zi", g.player.inventory)

    def test_monks_spar_and_can_drop_the_staff_manual(self):
        g = ch4_game(room="dj_yard", flags=["ch4_gate"])
        g.rng = Lucky()
        monk = mob(g, "wuseng")
        g.fighting, monk.hp = [monk.iid], 0
        out = texts(g.tick())
        self.assertIn("施主好身手", out)
        self.assertIn("xunshan_manual", g.ground.get("dj_yard", {}))

    def test_the_merchant_comes_now_and_then(self):
        npc = WORLD.npcs["hushang"]
        self.assertLess(npc.chance, 1)
        self.assertIn("xuelian_dan", npc.sells)
        chief = WORLD.npcs["guadifeng"]
        self.assertLess(chief.chance, 1)
        self.assertIn("huxin_armor", dict(chief.loot))


if __name__ == "__main__":
    unittest.main()
