"""Chapter 2 「剑会暗潮」 of 《断符行》: three-faction paths, arena, stealth/stealing, and 岳承钧 climax."""

import unittest

from wuxia.engine.game import quest_log

from .helpers import mob, texts
from .test_chapter5 import fight_out
from .test_duanfu_ch1 import P0_FLAGS
from .test_duanfu_p0 import DUANFU, duanfu_game

CH1_FLAGS = P0_FLAGS + [
    "event:ch1_arrived", "ch1_arrived", "ch1_post_open",
    "ch1_clue_body", "ch1_clue_lamp", "ch1_vault_clue", "kill:moya", "ch1_done",
]


def ch2_game(sect: str = "heisha", room: str = "ty_street", **kw):
    flags = CH1_FLAGS + (["event:ch2_arrived", "ch2_arrived"] if room != "lz_east" else []) + kw.pop("flags", [])
    inventory = {"left_tally": 1, "wax_seal": 1, "crow_order": 1, **kw.pop("inventory", {})}
    return duanfu_game(room=room, sect=sect, flags=flags, inventory=inventory, **kw)


class TaiyueRelocationAndPathsTest(unittest.TestCase):
    def test_masters_relocate_from_liangzhou_to_taiyue(self):
        g = duanfu_game(room="lz_heisha", sect="heisha", flags=CH1_FLAGS)
        self.assertIn("huajiuniang_lz", [m.npc.id for m in g.mobs_here()])
        g.player.room = "lz_east"
        g.do("东南")
        self.assertEqual(g.player.room, "ty_road")
        out = texts(g.do("东"))
        self.assertEqual(g.player.room, "ty_gate")
        self.assertIn("秋霜剑会", out)
        self.assertTrue(g.met("ch2_arrived"))
        # Liangzhou masters are away; Taiyue masters are present
        for lz_room, lz_id, ty_room, ty_id in [
            ("lz_jingan", "xiaolie_lz", "ty_jingan", "xiaolie_ty"),
            ("lz_taiyue", "suchenzhou_lz", "ty_foot", "suchenzhou_ty"),
            ("lz_heisha", "huajiuniang_lz", "ty_heisha", "huajiuniang_ty"),
        ]:
            g.player.room = lz_room
            self.assertNotIn(lz_id, [m.npc.id for m in g.mobs_here()])
            g.player.room = ty_room
            self.assertIn(ty_id, [m.npc.id for m in g.mobs_here()])

    def test_jingan_envoy_badge_path_to_treaty_copy(self):
        g = ch2_game("jingan", room="ty_jingan",
                     inventory={"shuoxue_blade": 1, "yulin_armor": 1},
                     weapon="shuoxue_blade", armor="yulin_armor",
                     skills={"basic_blade": 78, "shuangtai_blade": 75, "basic_dodge": 72,
                             "basic_parry": 72, "basic_force": 72, "liulv_force": 70},
                     enabled={"blade": "shuangtai_blade", "parry": "shuangtai_blade", "force": "liulv_force"})
        self.assertIn("随行腰牌", texts(g.do("问 萧烈 腰牌")))
        self.assertIn("envoy_badge", g.player.inventory)
        g.player.room = "ty_square"
        self.assertIn("闲人止步", texts(g.do("东")))
        self.assertIn("放行", texts(g.do("问 剑会司礼弟子 迎宾别院")))
        g.do("东")
        self.assertEqual(g.player.room, "ty_guest_yard")
        # Trunk blocked while guard stands watch
        self.assertIn("拔出半截弯刀", texts(g.do("调查 兵部密匣")))
        g.do("杀 兵部随行护卫")
        out = fight_out(g)
        self.assertIn("北狄粗话", out)
        out = texts(g.do("调查 兵部密匣"))
        self.assertIn("霜降密约抄本", out)
        self.assertIn("treaty_copy", g.player.inventory)
        self.assertTrue(g.met("ch2_proof"))

    def test_taiyue_arena_path_and_hanyu_gloves_reward(self):
        g = ch2_game("taiyue", room="ty_square",
                     inventory={"taiyue_longsword": 1, "yulin_armor": 1},
                     weapon="taiyue_longsword", armor="yulin_armor",
                     skills={"basic_sword": 82, "tingxue_sword": 78, "basic_dodge": 75,
                             "basic_parry": 75, "basic_force": 75, "chengming_force": 75},
                     enabled={"sword": "tingxue_sword", "parry": "tingxue_sword", "force": "chengming_force"})
        self.assertIn("英雄榜", texts(g.do("问 剑会司礼弟子 论剑")))
        self.assertTrue(any("秋霜论剑" in line for line in quest_log(g)))
        g.do("西")
        self.assertEqual(g.player.room, "ty_arena")
        self.assertNotIn("linzhiyuan", [m.npc.id for m in g.mobs_here()])
        g.do("杀 白清寒")
        fight_out(g)
        self.assertTrue(g.met("kill:baiqinghan"))
        self.assertIn("linzhiyuan", [m.npc.id for m in g.mobs_here()])
        g.player.hp, g.player.neili = g.player.max_hp, g.player.max_neili
        g.do("杀 林致远")
        out = fight_out(g)
        self.assertIn("内阁令", out)
        self.assertIn("寒玉青霜剑", out)
        self.assertNotIn("寒玉护手", out)
        g.do("拿 内阁令")
        g.do("拿 寒玉青霜剑")
        self.assertIn("inner_token", g.player.inventory)
        self.assertIn("hanyu_sword", g.player.inventory)
        # Enter 藏剑阁 from front door with 内阁令
        g.do("东")
        self.assertIn("敞开", texts(g.do("问 剑会司礼弟子 藏剑阁")))
        g.do("西北")
        self.assertEqual(g.player.room, "ty_library")
        out = texts(g.do("调查 掌门密匣"))
        self.assertIn("霜降密约抄本", out)
        self.assertTrue(g.met("ch2_proof"))

        # Verify 黑沙帮 gets 寒玉护手 and 靖安司 gets 寒玉雁翎刀 from the same arena boss
        for sect, want_id, want_name in [
            ("heisha", "hanyu_gloves", "寒玉护手"),
            ("jingan", "hanyu_blade", "寒玉雁翎刀"),
        ]:
            g2 = ch2_game(sect, room="ty_arena", flags=["kill:baiqinghan"],
                          inventory={"xuanyuan_gloves": 1, "jinsi_armor": 1},
                          weapon="xuanyuan_gloves", armor="jinsi_armor",
                          attrs={"str": 45, "con": 45, "dex": 40, "int": 30},
                          skills={"basic_unarmed": 90, "guixu_palm": 85, "basic_dodge": 85, "basic_parry": 85, "basic_force": 85},
                          enabled={"unarmed": "guixu_palm", "parry": "guixu_palm"})
            g2.do("杀 林致远")
            out2 = fight_out(g2)
            self.assertIn(want_name, out2)
            g2.do(f"拿 {want_name}")
            self.assertIn(want_id, g2.player.inventory)

    def test_heisha_backpath_cellar_stealing_and_ledger_quest(self):
        g = ch2_game("heisha", room="ty_heisha")
        self.assertIn("运酒腰牌", texts(g.do("问 花九娘 腰牌")))
        self.assertIn("wine_badge", g.player.inventory)
        g.player.room = "ty_backpath"
        self.assertIn("偏门从里面闩着", texts(g.do("北")))
        self.assertIn("拉开门栓", texts(g.do("调查 酒库偏门")))
        g.do("北")
        self.assertEqual(g.player.room, "ty_cellar")
        # Side quest: find 大哥旧账
        self.assertIn("霜降转运残账", texts(g.do("调查 暗底酒箱")))
        self.assertIn("transport_ledger", g.player.inventory)
        # Climb vent up to 藏剑阁 (hidden exit before opening)
        self.assertNotIn("up", g.exits())
        self.assertIn("直通上方藏剑阁", texts(g.do("调查 通气暗窗")))
        self.assertIn("up", g.exits())
        g.do("上")
        self.assertEqual(g.player.room, "ty_library")
        # Steal both sword manuals as 黑沙帮
        self.assertIn("听雪剑·手抄本", texts(g.do("调查 藏剑书架")))
        self.assertIn("青萍残式", texts(g.do("调查 藏剑书架")))
        self.assertIn("tingxue_copy", g.player.inventory)
        self.assertIn("qingping_fragment", g.player.inventory)
        # Also get treaty proof
        self.assertIn("霜降密约抄本", texts(g.do("调查 掌门密匣")))
        self.assertTrue(g.met("ch2_proof"))
        # Turn in ledger to 花九娘
        g.player.room = "ty_heisha"
        out = texts(g.do("问 花九娘 旧账"))
        self.assertIn("大漠雪莲膏", out)
        self.assertTrue(g.met("ch2_ledger_done"))
        self.assertEqual(g.player.vars["favor_hua"], 2)


class SteleAndSideGiftsTest(unittest.TestCase):
    def test_broken_sword_stele_teaches_duanbei_and_moves_suchenzhou(self):
        # High int grasps 断碑手残卷 directly
        g = ch2_game("heisha", room="ty_backpath",
                     attrs={"str": 22, "con": 22, "dex": 24, "int": 24})
        out = texts(g.do("调查 残剑断碑"))
        self.assertIn("断碑手残卷", out)
        self.assertIn("duanbei_manual", g.player.inventory)
        self.assertTrue(g.met("ch2_stele_found"))
        g.do("读 断碑手残卷")
        self.assertIn("duanbei_hand", g.player.skills)
        # Tell 苏沉舟 at mountain foot
        g.player.room = "ty_foot"
        out = texts(g.do("问 苏沉舟 残碑"))
        self.assertIn("乱他心神", out)
        self.assertTrue(g.met("ch2_stele_told"))
        self.assertEqual(g.player.vars["favor_su"], 2)

    def test_non_heisha_gets_taying_copy_from_ledger_quest(self):
        g = ch2_game("jingan", room="ty_heisha", inventory={"transport_ledger": 1}, flags=["ch2_ledger_start"])
        out = texts(g.do("问 花九娘 旧账"))
        self.assertIn("踏影行身法图", out)
        self.assertIn("taying_copy", g.player.inventory)
        g.do("读 踏影行身法图")
        self.assertIn("taying_step", g.player.skills)


class YueChengjunClimaxTest(unittest.TestCase):
    def _ready_hero(self, sect: str = "heisha"):
        return ch2_game(
            sect, room="ty_hall",
            flags=["ch2_proof", "ch2_stele_told"],
            inventory={"treaty_copy": 1, "hanyu_gloves": 1, "yulin_armor": 1},
            weapon="hanyu_gloves", armor="yulin_armor",
            attrs={"str": 36, "con": 36, "dex": 34, "int": 26},
            skills={"basic_unarmed": 88, "chensha_palm": 82, "basic_dodge": 80,
                    "taying_step": 78, "basic_parry": 82, "basic_force": 82, "guixi_force": 78},
            enabled={"unarmed": "chensha_palm", "parry": "chensha_palm",
                     "dodge": "taying_step", "force": "guixi_force"},
            exp=50000, pot=5000,
        )

    def test_defy_moral_blackmail_triggers_lockdown_and_completion(self):
        g = self._ready_hero("heisha")
        out = texts(g.do("问 岳承钧 密约"))
        self.assertIn("三十万黎民", out)
        # Choose reply 1: defy his moral blackmail outright!
        out = texts(g.do("答 1"))
        self.assertIn("封锁青松十八盘", out)
        self.assertTrue(g.met("ch2_defied_yue"))
        self.assertTrue(g.met("ch2_confronted"))
        self.assertEqual((g.player.vars["chivalry"], g.player.vars["heat"]), (3, 2))
        # Fighting 岳承钧 triggers the stele oath weakness!
        out = texts(g.do("杀 岳承钧"))
        self.assertIn("如遭雷击", out)
        self.assertEqual(mob(g, "yuechengjun").effects["distracted"][0], 2)
        fight_out(g)
        self.assertTrue(g.met("kill:yuechengjun"))
        # Defy branch is NOT done yet: must break through the mountain lockdown at ty_steps!
        self.assertFalse(g.met("ch2_escaped_mountain"))
        g.player.hp, g.player.neili = g.player.max_hp, g.player.max_neili
        g.do("南")
        self.assertEqual(g.player.room, "ty_square")
        out = texts(g.do("南"))
        self.assertEqual(g.player.room, "ty_steps")
        self.assertIn("太岳封山", out)
        self.assertEqual(len(g.fighting), 2)  # both 秦岳 and 执法堂剑首 ambush!
        g.do("动手")
        out = fight_out(g)
        self.assertIn("硬生生撕开了一道血口", out)
        self.assertTrue(g.met("ch2_escaped_mountain"))
        g.do("拿 青铜玄甲")
        self.assertIn("xuan_armor", g.player.inventory)
        # Finish Ch2 with 花九娘 and learn Tier-1 arts 归墟掌 & 长夜灯
        g.player.room = "ty_heisha"
        out = texts(g.do("问 花九娘 密约"))
        self.assertIn("第二章 · 剑会暗潮 完", out)
        self.assertTrue(g.met("ch2_done"))
        self.assertIn("沉舟渡", out)
        self.assertIn("归墟掌", texts(g.do("学 归墟掌 1")))
        self.assertIn("长夜灯", texts(g.do("学 长夜灯 1")))
        self.assertIn("guixu_palm", g.player.skills)
        self.assertIn("changyedeng_force", g.player.skills)
        self.assertTrue(any("剑会暗潮】已完成" in line for line in quest_log(g)))

    def test_restrained_branch_finishes_without_lockdown(self):
        g = self._ready_hero("taiyue")
        g.do("问 岳承钧 密约")
        out = texts(g.do("答 2"))
        self.assertIn("逼退老夫", out)
        self.assertTrue(g.met("ch2_confronted"))
        self.assertFalse(g.met("ch2_defied_yue"))
        g.do("杀 岳承钧")
        out = fight_out(g)
        self.assertIn("终究没敢当着天下群雄下令封山", out)
        self.assertTrue(g.met("ch2_escaped_mountain"))
        # ty_steps stays quiet without lockdown enforcers
        g.do("南")
        g.do("南")
        self.assertEqual(g.player.room, "ty_steps")
        self.assertEqual(g.fighting, [])
        self.assertEqual(g.mobs_here(), [])
        # Wrap up with 苏沉舟 and learn Tier-1 sword art
        g.do("南")
        self.assertEqual(g.player.room, "ty_foot")
        out = texts(g.do("问 苏沉舟 密约"))
        self.assertIn("第二章 · 剑会暗潮 完", out)
        self.assertTrue(g.met("ch2_done"))
        self.assertIn("青萍照胆剑", texts(g.do("学 青萍照胆剑 1")))

    def test_attacking_yuechengjun_directly_without_reply_does_not_softlock(self):
        g = self._ready_hero("heisha")
        g.do("杀 岳承钧")
        out = fight_out(g)
        self.assertIn("懒得再听岳承钧搬出什么满口大义", out)
        self.assertTrue(g.met("ch2_confronted"))
        self.assertTrue(g.met("ch2_escaped_mountain"))
        g.player.room = "ty_heisha"
        out = texts(g.do("问 花九娘 密约"))
        self.assertIn("第二章 · 剑会暗潮 完", out)
        self.assertTrue(g.met("ch2_done"))

    def test_taiyue_bookseller_and_smithy_have_ch2_gear_and_wandering_arts(self):
        g = ch2_game("jingan", room="ty_books", money=3000)
        for book, skill in [
            ("铁线拳谱", "tiexian_fist"),
            ("惊鸿剑谱", "jinghong_sword"),
            ("松鹤延年功谱", "songhe_force"),
        ]:
            g.do(f"买 {book}")
            g.do(f"读 {book}")
            self.assertIn(skill, g.player.skills)
        g.player.room = "ty_smithy"
        g.do("买 玄钢指套")
        self.assertIn("你戴上了玄钢指套", texts(g.do("装备 玄钢指套")))
        # Check every Chapter 2 combat NPC has no healing force enabled
        for nid in ("ty_rider", "baiqinghan", "linzhiyuan", "ty_guard_envoy",
                    "ty_library_watch", "yuechengjun", "ty_enforcer", "ty_enforcer_a"):
            self.assertNotIn("force", DUANFU.npcs[nid].enabled)
        # 关内黑骑 rare loot: 冰心雪莲子 (+2 int) & 玄铁斩马刀
        rider_loot = {item for item, _ in DUANFU.npcs["ty_rider"].loot}
        self.assertTrue({"qingxin_dan", "zhanma_blade"} <= rider_loot)
        before_int = g.player.attrs["int"]
        g.add_item("qingxin_dan")
        g.do("用 冰心雪莲子")
        self.assertEqual(g.player.attrs["int"], before_int + 2)

    def test_quest_step_text_adapts_to_player_sect(self):
        for sect, want, forbid in [
            ("taiyue", "登秋霜论剑台", "运酒腰牌"),
            ("jingan", "随行腰牌", "运酒腰牌"),
            ("heisha", "运酒腰牌", "随行腰牌"),
        ]:
            g = ch2_game(sect, room="ty_street")
            log = "\n".join(quest_log(g))
            self.assertIn(want, log)
            self.assertNotIn(forbid, log)


if __name__ == "__main__":
    unittest.main()
