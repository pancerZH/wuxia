"""Chapter 3 「寒江暗市 · 沉舟渡」 of 《断符行》: heat fork, 陈平 payoff, 老军医, 拓跋烈 & 魏无咎."""

import unittest

from wuxia.engine.game import quest_log

from .helpers import mob, texts
from .test_chapter5 import fight_out
from .test_duanfu_ch2 import CH1_FLAGS
from .test_duanfu_p0 import DUANFU, duanfu_game
from .test_encounters import Lucky

CH2_FLAGS = CH1_FLAGS + [
    "event:ch2_arrived", "ch2_arrived", "ch2_proof",
    "ch2_confronted", "ch2_escaped_mountain", "ch2_done",
]


def ch3_game(sect: str = "heisha", room: str = "cz_town", **kw):
    flags = CH2_FLAGS + (["event:ch3_arrived", "ch3_arrived"] if room != "ty_gate" else []) + kw.pop("flags", [])
    inventory = {"left_tally": 1, "treaty_copy": 1, **kw.pop("inventory", {})}
    return duanfu_game(room=room, sect=sect, flags=flags, inventory=inventory, **kw)


class ChenzhouRelocationAndHeatForkTest(unittest.TestCase):
    def test_masters_relocate_to_chenzhou_and_lantern_meditation_gives_talang(self):
        g = duanfu_game(room="ty_heisha", sect="heisha", flags=CH2_FLAGS)
        self.assertIn("huajiuniang_ty", [m.npc.id for m in g.mobs_here()])
        g.player.room = "ty_gate"
        g.do("南")
        self.assertEqual(g.player.room, "cz_road")
        out = texts(g.do("南"))
        self.assertEqual(g.player.room, "cz_ferry_gate")
        self.assertIn("沉舟渡", out)
        self.assertTrue(g.met("ch3_arrived"))
        # Taiyue masters moved away; Chenzhou masters are present
        for ty_room, ty_id, cz_room, cz_id in [
            ("ty_jingan", "xiaolie_ty", "cz_jingan", "xiaolie_cz"),
            ("ty_foot", "suchenzhou_ty", "cz_taiyue", "suchenzhou_cz"),
            ("ty_heisha", "huajiuniang_ty", "cz_heisha", "huajiuniang_cz"),
        ]:
            g.player.room = ty_room
            self.assertNotIn(ty_id, [m.npc.id for m in g.mobs_here()])
            g.player.room = cz_room
            self.assertIn(cz_id, [m.npc.id for m in g.mobs_here()])
        # Stone lantern meditation encounter -> 踏浪凌波图
        g.player.room = "cz_ferry_gate"
        g.do("调查 古渡石灯")
        g.player.skills["basic_force"] = 40
        g.player.max_neili, g.player.neili = 200, 0
        g.rng = Lucky()
        g.do("打坐")
        out = texts(g.tick())
        self.assertIn("踏浪凌波图", out)
        self.assertIn("talang_manual", g.player.inventory)
        g.do("读 踏浪凌波图")
        self.assertIn("talang_step", g.player.skills)

    def test_low_heat_avoids_bridge_ambush_and_passes_dock_peacefully(self):
        g = ch3_game("taiyue", room="cz_ferry_gate", vars={"heat": 2, "chivalry": 3})
        # Low heat -> bridge is clear, no ambush!
        g.do("东")
        self.assertEqual(g.player.room, "cz_pier_bridge")
        self.assertEqual(g.fighting, [])
        self.assertEqual(g.mobs_here(), [])
        # Broker denies black vault to low-heat non-heisha
        g.player.room = "cz_broker_hall"
        self.assertIn("风声又太素净", texts(g.do("问 沉舟老鬼 禁器")))
        self.assertFalse(g.met("ch3_vault_open"))
        # Peaceful dock pass with low heat + left_tally
        g.player.room = "cz_dock"
        self.assertIn("横刀拦住跳板", texts(g.do("北")))
        self.assertIn("往北上船吧", texts(g.do("问 北狄亲兵校尉 通关")))
        self.assertTrue(g.met("ch3_chamber_open"))
        g.do("北")
        self.assertEqual(g.player.room, "cz_chamber")

    def test_high_heat_triggers_ambush_but_unlocks_black_vault_and_hull_tunnel(self):
        g = ch3_game(
            "jingan", room="cz_ferry_gate",
            vars={"heat": 6, "chivalry": 4},
            inventory={"hanjiang_blade": 1, "xuanlin_armor": 1},
            weapon="hanjiang_blade", armor="xuanlin_armor",
            attrs={"str": 42, "con": 40, "dex": 38, "int": 28},
            skills={"basic_blade": 92, "taibai_blade": 88, "basic_dodge": 85,
                    "yedu_step": 82, "basic_parry": 86, "basic_force": 86, "liulv_force": 84},
            enabled={"blade": "taibai_blade", "parry": "taibai_blade",
                     "dodge": "yedu_step", "force": "liulv_force"},
            money=4000,
        )
        # Quest log adapts to high heat
        log = "\n".join(quest_log(g))
        self.assertIn("风声极高", log)
        # Stepping onto bridge triggers high-heat 2v1 ambush!
        out = texts(g.do("东"))
        self.assertEqual(g.player.room, "cz_pier_bridge")
        self.assertIn("风声传遍关内", out)
        self.assertEqual(len(g.fighting), 2)
        g.do("动手")
        fight_out(g)
        self.assertTrue(g.met("kill:cz_ambush_a"))
        # High heat unlocks black vault & forbidden gear (狼牙玄铁指虎 35 dmg!)
        g.player.room = "cz_broker_hall"
        self.assertNotIn("east", g.exits())
        self.assertIn("黑市密仓", texts(g.do("问 沉舟老鬼 禁器")))
        self.assertIn("船底暗舱", texts(g.do("问 沉舟老鬼 暗室")))
        self.assertIn("east", g.exits())
        g.do("北")
        self.assertEqual(g.player.room, "cz_black_vault")
        g.do("买 狼牙玄铁指虎")
        self.assertIn("你戴上了狼牙玄铁指虎", texts(g.do("装备 狼牙玄铁指虎")))
        # Take smuggler's under-hull tunnel straight into cz_chamber
        g.do("南")
        g.do("东")
        self.assertEqual(g.player.room, "cz_hull_tunnel")
        self.assertIn("沉舟暗室", texts(g.do("调查 暗舱木闸")))
        g.do("南")
        self.assertEqual(g.player.room, "cz_chamber")


class InterpPayoffAndMedicQuestTest(unittest.TestCase):
    def test_saved_interp_reunion_in_teahouse_gives_tuoba_token(self):
        g = ch3_game("taiyue", room="cz_teahouse", flags=["p0_saved_interp"], vars={"heat": 6})
        self.assertIn("chenping_cz", [m.npc.id for m in g.mobs_here()])
        out = texts(g.do("问 陈平 拓跋烈"))
        self.assertIn("狼牙信物", out)
        self.assertIn("tuoba_token", g.player.inventory)
        self.assertEqual(g.player.vars["favor_tuoba"], 2)
        self.assertTrue(g.met("ch3_medic_heard"))
        # Even with high heat, tuoba_token opens cz_dock peacefully!
        g.player.room = "cz_dock"
        self.assertIn("拓跋将军的贵客", texts(g.do("问 北狄亲兵校尉 通关")))
        self.assertTrue(g.met("ch3_chamber_open"))

    def test_save_old_medic_gives_hansui_force_and_endgame_witness(self):
        g = ch3_game(
            "heisha", room="cz_reed_shore",
            flags=["ch3_medic_heard"],
            inventory={"langya_gloves": 1, "wujin_armor": 1},
            weapon="langya_gloves", armor="wujin_armor",
            attrs={"str": 42, "con": 42, "dex": 40, "int": 28},
            skills={"basic_unarmed": 92, "guixu_palm": 88, "basic_dodge": 86,
                    "taying_step": 84, "basic_parry": 86, "basic_force": 88, "changyedeng_force": 86},
            enabled={"unarmed": "guixu_palm", "parry": "guixu_palm",
                     "dodge": "taying_step", "force": "changyedeng_force"},
            exp=90000, pot=5000,
        )
        out = texts(g.do("西"))
        self.assertEqual(g.player.room, "cz_reed_boat")
        self.assertEqual(len(g.fighting), 2)
        g.do("动手")
        fight_out(g)
        out = texts(g.do("问 沈青崖 黑水堡"))
        self.assertIn("寒岁长生经", out)
        self.assertIn("hansui_manual", g.player.inventory)
        self.assertTrue(g.met("saved_medic"))
        self.assertEqual(g.player.vars["chivalry"], 2)
        g.do("读 寒岁长生经")
        self.assertIn("hansui_force", g.player.skills)
        # Inspect medic case confirms frostfall mud conspiracy
        self.assertIn("暗灌湿泥", texts(g.do("调查 旧军医药箱")))
        self.assertTrue(g.met("ch3_medic_notes"))


class TuobaAndWeiWujiuClimaxTest(unittest.TestCase):
    def test_tuobalie_duel_revelation_weiwujiu_boss_and_ch3_finish(self):
        g = ch3_game(
            "heisha", room="cz_chamber",
            flags=["p0_saved_interp", "ch3_chamber_open", "saved_medic"],
            vars={"heat": 3, "chivalry": 6},
            inventory={"langya_gloves": 1, "wujin_armor": 1},
            weapon="langya_gloves", armor="wujin_armor",
            attrs={"str": 44, "con": 44, "dex": 42, "int": 30},
            skills={"basic_unarmed": 96, "guixu_palm": 92, "basic_dodge": 90,
                    "taying_step": 88, "basic_parry": 90, "basic_force": 92, "changyedeng_force": 90},
            enabled={"unarmed": "guixu_palm", "parry": "guixu_palm",
                     "dodge": "taying_step", "force": "changyedeng_force"},
            exp=120000, pot=8000,
        )
        # Duel 拓跋烈 (saved_interp triggers respectful restraint weak)
        self.assertIn("陆铮", texts(g.do("问 拓跋烈 虎符")))
        out = texts(g.do("杀 拓跋烈"))
        self.assertIn("七分力", out)
        self.assertEqual(mob(g, "tuobalie").effects["distracted"][0], 1)
        out = fight_out(g)
        self.assertIn("白狼关", out)
        self.assertTrue(g.met("ch3_got_right_tally"))
        self.assertIn("right_tally", g.player.inventory)
        self.assertIn("bailang_letter", g.player.inventory)
        self.assertIn("tianlang_manual", g.player.inventory)
        # Post-duel 拓跋烈 stays to talk about 互市
        self.assertIn("tuobalie_talk", [m.npc.id for m in g.mobs_here()])
        out = texts(g.do("问 拓跋烈 互市"))
        self.assertIn("光明互市之约", out)
        self.assertTrue(g.met("ch3_tuoba_pact"))
        self.assertEqual(g.player.vars["favor_tuoba"], 3)

        # Heading back across 寒江栈桥 triggers 魏无咎 boss ambush (with saved_medic weakness!)
        g.player.hp, g.player.neili = g.player.max_hp, g.player.max_neili
        g.player.room = "cz_market"
        out = texts(g.do("西"))
        self.assertEqual(g.player.room, "cz_pier_bridge")
        self.assertIn("片纸不得出沉舟渡", out)
        self.assertIn("沈青崖", out)
        self.assertEqual(mob(g, "weiwujiu").effects["distracted"][0], 2)
        g.do("动手")
        out = fight_out(g)
        self.assertIn("丙午·霜降", out)
        self.assertTrue(g.met("ch3_escaped_market"))
        g.do("拿 密院金丝软甲")
        self.assertIn("miyuan_armor", g.player.inventory)

        # Complete Chapter 3 with 花九娘 and verify 105 teaching cap
        g.player.room = "cz_heisha"
        out = texts(g.do("问 花九娘 双符"))
        self.assertIn("第三章 · 寒江暗市 完", out)
        self.assertTrue(g.met("ch3_done"))
        self.assertTrue(any("寒江暗市】已完成" in line for line in quest_log(g)))
        self.assertEqual(mob(g, "huajiuniang_cz").skills["guixu_palm"], 105)

    def test_dark_market_books_rare_pills_and_no_healing_force_on_enemies(self):
        g = ch3_game("heisha", room="cz_books", money=3000)
        for book, skill in [("江流截脉手谱", "jiangliu_hand"), ("八方游龙棍谱", "bafang_staff")]:
            g.do(f"买 {book}")
            g.do(f"读 {book}")
            self.assertIn(skill, g.player.skills)
        # Rare attribute pills work (+2 str, +2 con, +2 dex)
        for item, attr_name in [("longyan_guo", "str"), ("lingzhi_wine", "con"), ("qingfeng_dan", "dex")]:
            before = g.player.attrs[attr_name]
            g.add_item(item)
            g.do(f"用 {DUANFU.items[item].name}")
            self.assertEqual(g.player.attrs[attr_name], before + 2)
        # Ensure zero Chapter 3 combat NPCs enable a healing force
        for nid in ("cz_spy_patrol", "cz_smuggler", "cz_ambush_a", "cz_ambush_b",
                    "cz_spy_a", "cz_spy_b", "cz_nomad_guard", "tuobalie", "weiwujiu"):
            self.assertNotIn("force", DUANFU.npcs[nid].enabled)


if __name__ == "__main__":
    unittest.main()
