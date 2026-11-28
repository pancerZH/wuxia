"""What chapters 1-3 gained: a hint of who paid the bandits, the master's secret, 秦照's
waist token, and a side quest in each chapter."""

import unittest

from .helpers import make_game, mob, texts
from .test_chapter5 import STRONG


def strong(**kw):
    return make_game(skills=STRONG, weapon="qingfeng_sword", exp=10 ** 7,
                     enabled={"sword": "wuxin_sword", "parry": "wuxin_sword", "force": "zhihuan"},
                     **{"inventory": {"qingfeng_sword": 1}, **kw})


def win(g, limit=200):
    out = ""
    for _ in range(limit):
        if not g.fighting:
            break
        out += texts(g.tick())
    return out


class EscortFlagTest(unittest.TestCase):
    def test_the_banner_from_the_bandit_hall(self):
        g = strong(room="inn")
        self.assertIn("镖旗", texts(g.do("问 老镖头 断指")))
        g.player.room = "rock_slope"
        out = texts(g.do("南"))
        out += win(g)
        self.assertIn("有人出一千两银子", out)                      # 过山虎 was paid for the token
        g.do("拿 镇远镖旗")
        g.player.room = "inn"
        out = texts(g.do("问 老镖头 镖旗"))
        self.assertIn("老镖头把护心镜交给了你", out)
        self.assertIn("「老镖头的镖旗」完成", out)
        self.assertNotIn("biaoqi", g.player.inventory)
        self.assertNotIn("交给了你", texts(g.do("问 老镖头 镖旗")))


class HermitTest(unittest.TestCase):
    def test_the_beggar_is_the_herb_boys_master(self):
        g = make_game(sect="yunxiu", room="yunshen", flags=["event:pine_song", "ch2_start", "ch2_letter"], money=10)
        self.assertIn("破庙", texts(g.do("问 采药童子 师父")))
        g.player.room = "ruined_temple"
        g.fighting = []
        self.assertIn("神像后头那位", texts(g.do("问 老乞丐 采药")))     # not while the spy hides there
        self.assertIn("只会讨饭", texts(g.do("学 云深步 1")))
        g.player.flags.append("kill:yexiao_spy")
        out = texts(g.do("问 老乞丐 采药"))
        self.assertIn("云深步", out)
        self.assertIn("「云深不知处」完成", out)
        g.do("学 云深步 1")
        self.assertIn("yunshen_step", g.player.skills)


class MasterTest(unittest.TestCase):
    def test_three_people_knew_the_stone_door(self):
        g = make_game(sect="yunxiu", room="main_hall", flags=["ch2_start", "ch2_letter", "kill:yexiao_spy", "kill:guimian"],
                      inventory={"yexiao_token": 1}, obtained=["yexiao_token"])
        self.assertIn("世上本只有三个人知道", texts(g.do("问 顾远山 夜枭堂")))
        self.assertIn("三十年前的一个朋友", texts(g.do("问 顾远山 石门")))


class NightDuelTest(unittest.TestCase):
    def test_qinzhao_asks_for_a_duel_and_gives_his_sword(self):
        g = strong(sect="yunxiu", room="jg_yard", flags=["ch3_trial", "kill:qinzhao", "jg_guest"])
        self.assertIn("古渡头", texts(g.do("问 秦照 约战")))
        g.player.room = "old_ferry"
        self.assertIn("qinzhao_night", [m.npc.id for m in g.mobs_here()])
        g.do("动手 秦照")
        mob(g, "qinzhao_night").hp = 1
        self.assertIn("痛快", win(g))
        self.assertNotIn("qinzhao_night", [m.npc.id for m in g.mobs_here()])
        g.player.room = "jg_yard"
        self.assertIn("秦照把天枢长剑交给了你", texts(g.do("问 秦照 约战")))
        self.assertEqual(g.progress["night_duel"], 2)


if __name__ == "__main__":
    unittest.main()
