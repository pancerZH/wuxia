"""Chapter 1 「驿馆迷局」 of 《断符行》: three-faction entry, locked-room forensics, 严恪, 墨鸦."""

import unittest

from wuxia.engine.game import quest_log

from .helpers import mob, texts
from .test_chapter5 import fight_out
from .test_duanfu_p0 import DUANFU, duanfu_game
from .test_encounters import Lucky

P0_FLAGS = ["p0_tally", "p0_escaped_cellar", "p0_gate_passed", "event:fl_arrived",
            "p0_heard_factions", "p0_met_master", "p0_done"]


def ch1_game(sect: str = "heisha", room: str = "lz_north_gate", **kw):
    flags = P0_FLAGS + (["event:ch1_arrived", "ch1_arrived"] if room != "fl_square" else []) + kw.pop("flags", [])
    inventory = {"left_tally": 1, **kw.pop("inventory", {})}
    return duanfu_game(room=room, sect=sect, flags=flags, inventory=inventory, **kw)


class EntryAndRelocationTest(unittest.TestCase):
    def test_masters_relocate_to_liangzhou_without_duplicates(self):
        g = duanfu_game(room="fl_heisha", sect="heisha", flags=P0_FLAGS)
        self.assertIn("huajiuniang", [m.npc.id for m in g.mobs_here()])
        g.player.room = "lz_road"
        out = texts(g.do("南"))
        self.assertIn("符在灯下", out)
        self.assertIn("ch1_arrived", g.player.flags)
        g.player.room = "fl_heisha"
        self.assertNotIn("huajiuniang", [m.npc.id for m in g.mobs_here()])
        g.player.room = "lz_heisha"
        self.assertIn("huajiuniang_lz", [m.npc.id for m in g.mobs_here()])

    def test_three_factions_enter_the_post_house_three_ways(self):
        # 1. 靖安司: front gate directly
        g = ch1_game("jingan", room="lz_post_gate")
        self.assertIn("封馆", texts(g.do("北")))
        self.assertIn("萧指挥使", texts(g.do("问 守门校尉 查案")))
        g.do("北")
        self.assertEqual(g.player.room, "lz_post_hall")
        self.assertTrue(g.met("ch1_post_open"))

        # 2. 太岳剑宗: recommendation letter from 文渊书院
        g = ch1_game("taiyue", room="lz_academy")
        self.assertIn("书院荐信", texts(g.do("问 许砚之 官驿")))
        self.assertIn("academy_letter", g.player.inventory)
        g.player.room = "lz_post_gate"
        self.assertIn("许老山长", texts(g.do("问 守门校尉 查案")))
        self.assertNotIn("academy_letter", g.player.inventory)
        g.do("北")
        self.assertEqual(g.player.room, "lz_post_hall")

        # 3. 黑沙帮: canal map + back lane grate (hidden exit)
        g = ch1_game("heisha", room="lz_heisha")
        self.assertIn("官驿暗渠图", texts(g.do("问 花九娘 暗渠图")))
        g.player.room = "lz_post_lane"
        self.assertNotIn("north", g.exits())
        self.assertIn("铁栅竟无声滑开", texts(g.do("调查 排水铁栅")))
        self.assertIn("north", g.exits())
        out = texts(g.do("北"))
        self.assertEqual(g.player.room, "lz_post_hall")
        self.assertIn("避开了正门守卫", out)
        self.assertTrue(g.met("ch1_post_open"))


class LockedRoomAndSideQuestTest(unittest.TestCase):
    def test_locked_room_forensics_and_archive_unlock_salt_vault(self):
        g = ch1_game("heisha", room="lz_inn_room", flags=["ch1_post_open"],
                     attrs={"str": 16, "con": 16, "dex": 16, "int": 16})
        # Low int needs to inspect the body before finding the lamp catch
        self.assertIn("一时摸不着门道", texts(g.do("调查 青铜烛台")))
        self.assertIn("乌青针孔", texts(g.do("调查 周推官遗体")))
        out = texts(g.do("调查 青铜烛台"))
        self.assertIn("兵部私印蜡丸", out)
        self.assertIn("wax_seal", g.player.inventory)
        self.assertIn("蚕丝勒痕", texts(g.do("调查 雕花木窗")))
        self.assertTrue(g.met("ch1_clue_window"))
        g.player.room = "lz_post_archive"
        self.assertIn("废盐仓", texts(g.do("调查 马牌底簿")))
        self.assertTrue(g.met("ch1_vault_clue"))

    def test_save_orphan_and_confront_yanke(self):
        g = ch1_game("jingan", room="lz_alley", flags=["ch1_clue_lamp"],
                     inventory={"wax_seal": 1, "hantie_blade": 1, "chain_armor": 1},
                     weapon="hantie_blade", armor="chain_armor",
                     skills={"basic_blade": 65, "shuangtai_blade": 60, "basic_dodge": 60,
                             "basic_parry": 60, "basic_force": 60, "liulv_force": 55},
                     enabled={"blade": "shuangtai_blade", "parry": "shuangtai_blade", "force": "liulv_force"})
        self.assertIn("不知里面藏着什么人", texts(g.do("北")))
        g.do("问 胡三爷 荒院")
        g.do("北")
        self.assertEqual(g.player.room, "lz_hideout")
        fight_out(g)
        out = texts(g.do("问 周婉儿 底稿"))
        self.assertIn("真笔迹底稿", out)
        self.assertIn("true_draft", g.player.inventory)
        self.assertEqual(g.player.vars["chivalry"], 2)
        self.assertNotIn("zhou_waner", [m.npc.id for m in g.mobs_here()])

        # Confront 严恪 in 靖安司 and push back against his intimidation
        g.player.hp = g.player.max_hp
        g.player.room = "lz_jingan"
        g.do("问 严恪 周文远")
        out = texts(g.do("答 1"))
        self.assertIn("好大的狗胆", out)
        self.assertEqual((g.player.vars["chivalry"], g.player.vars["heat"]), (4, 2))
        out = texts(g.do("杀 严恪"))
        self.assertIn("真笔迹底稿", out)
        self.assertEqual(mob(g, "yanke").effects["distracted"][0], 2)
        out = fight_out(g)
        self.assertIn("仓皇退入后堂", out)
        self.assertTrue(g.met("kill:yanke"))


class BossAndFinishTest(unittest.TestCase):
    def test_moya_weaknesses_loot_chest_and_faction_completion(self):
        g = ch1_game("heisha", room="lz_salt_yard",
                     flags=["ch1_post_open", "ch1_clue_body", "ch1_clue_lamp", "ch1_clue_window",
                            "ch1_vault_clue", "ch1_orphan_saved", "ch1_moya_weak"],
                     inventory={"wax_seal": 1, "steel_gloves": 1, "chain_armor": 1},
                     weapon="steel_gloves", armor="chain_armor",
                     skills={"basic_unarmed": 75, "chensha_palm": 70, "basic_dodge": 70,
                             "basic_parry": 70, "basic_force": 70, "xifeng_force": 60, "taying_step": 65},
                     enabled={"unarmed": "chensha_palm", "parry": "chensha_palm",
                              "dodge": "taying_step", "force": "xifeng_force"})
        out = texts(g.do("南"))
        self.assertIn("封死了他袖底飞针", out)
        self.assertIn("灭口灭了个空", out)
        self.assertIn("右腕旧伤", out)
        boss = mob(g, "moya")
        self.assertEqual(boss.effects["flaw"][0], 3)
        self.assertEqual(boss.effects["distracted"][0], 2)
        fight_out(g)
        g.do("拿 all")
        self.assertIn("crow_gloves", g.player.inventory)
        self.assertIn("crow_order", g.player.inventory)
        self.assertIn("横江棍谱", texts(g.do("调查 盐霜木箱")))
        self.assertIn("hengjiang_manual", g.player.inventory)

        # Report to 花九娘 -> chapter 1 done + learns 沉沙掌
        g.player.room = "lz_heisha"
        out = texts(g.do("问 花九娘 密令"))
        self.assertIn("【第一章 · 驿馆迷局 完】", out)
        self.assertTrue(g.met("ch1_done"))
        self.assertEqual(g.player.vars["favor_hua"], 1)
        self.assertTrue(any("驿馆迷局】已完成" in line for line in quest_log(g)))

    def test_wandering_arts_in_liangzhou_books_tavern_and_academy(self):
        # Bookshop sells 开山拳谱, 草上飞步图, 分水剑谱
        g = ch1_game("heisha", room="lz_books", money=600)
        g.do("买 分水剑谱")
        g.do("买 开山拳谱")
        self.assertIn("fenshui_manual", g.player.inventory)
        self.assertIn("kaishan_manual", g.player.inventory)
        # Treating 魏大刀 to liquor gives 破阵刀谱
        g.player.room = "lz_tavern"
        g.add_item("lz_liquor")
        out = texts(g.do("问 魏大刀 烧刀子"))
        self.assertIn("破阵刀谱", out)
        self.assertIn("pozhen_manual", g.player.inventory)
        # Meditating at 文渊书院 after reading the stele gives 龟息功残卷
        g.player.room = "lz_academy"
        g.player.skills["basic_force"] = 20
        g.player.max_neili, g.player.neili = 100, 0
        g.do("调查 春秋直笔碑")
        g.rng = Lucky()
        g.do("打坐")
        out = texts(g.tick())
        self.assertIn("龟息功残卷", out)
        self.assertIn("guixi_manual", g.player.inventory)


if __name__ == "__main__":
    unittest.main()
