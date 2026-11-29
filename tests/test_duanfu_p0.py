"""Prologue 「霜降孤城」 of the second world pack 《断符行》 (wuxia/worlds/duanfu)."""

import random
import unittest

from wuxia.engine import Game, load_world, new_player
from wuxia.engine.game import quest_log
from wuxia.engine.skills import refresh

from .helpers import mob, texts
from .test_chapter5 import fight_out
from .test_encounters import Lucky

DUANFU = load_world("duanfu")


def duanfu_game(room: str = "cellar", **kw) -> Game:
    attrs = kw.pop("attrs", {"str": 16, "con": 16, "dex": 16, "int": 18})
    p = new_player(DUANFU, "陆远", attrs)
    p.room = room
    for k, v in kw.items():
        setattr(p, k, v)
    refresh(DUANFU, p)
    p.hp, p.jing = p.max_hp, p.max_jing
    return Game(DUANFU, p, random.Random(0))


class EscapePrologueTest(unittest.TestCase):
    def test_cellar_escape_by_key_or_strength_and_ruins_clues(self):
        g = duanfu_game(attrs={"str": 15, "con": 15, "dex": 15, "int": 18})
        self.assertIn("铁插销", texts(g.do("上")))
        self.assertIn("膂力不足", texts(g.do("调查 地窖木盖")))
        out = texts(g.do("调查 老亲兵"))
        self.assertIn("玄铁虎符·左半", out)
        self.assertIn("left_tally", g.player.inventory)
        self.assertIn("cellar_key", g.player.inventory)
        out = texts(g.do("调查 地窖木盖"))
        self.assertIn("用上了地窖铁钥", out)
        g.do("上")
        self.assertEqual(g.player.room, "fort_ruins")
        self.assertIn("太岳", texts(g.do("调查 焦炭盆")))
        self.assertIn("burnt_paper", g.player.inventory)
        out = texts(g.do("调查 断碑"))
        self.assertIn("非敌袭也", out)                       # int>=18 catches the deeper clue
        self.assertIn("p0_beacon", g.progress)

        # High strength breaks the rusted latch without the key
        strong = duanfu_game(attrs={"str": 21, "con": 15, "dex": 15, "int": 15})
        self.assertIn("应声崩断", texts(strong.do("调查 地窖木盖")))
        strong.do("上")
        self.assertEqual(strong.player.room, "fort_ruins")

    def test_gate_can_be_sneaked_quietly_or_fought_with_heat(self):
        # Sneak through the dry ditch: no heat gained
        sneak = duanfu_game(room="fort_gate", flags=["p0_escaped_cellar"])
        self.assertIn("官兵横刀", texts(sneak.do("南")))
        self.assertIn("悄无声息", texts(sneak.do("调查 排水暗沟")))
        self.assertEqual(sneak.player.vars.get("heat", 0), 0)
        sneak.do("南")
        self.assertEqual(sneak.player.room, "snow_road")

        # Fight through the patrol: opens gate via won-event and raises 风声
        bold = duanfu_game(room="fort_gate", flags=["p0_escaped_cellar"],
                           skills={"basic_blade": 35, "basic_dodge": 30, "basic_parry": 30, "basic_force": 30},
                           weapon="iron_blade", inventory={"iron_blade": 1})
        bold.do("杀 搜捕官兵")
        out = fight_out(bold)
        self.assertIn("你的风声增加了 1 点", out)
        self.assertEqual(bold.player.vars["heat"], 1)
        self.assertTrue(bold.met("p0_gate_passed"))
        bold.do("南")
        self.assertEqual(bold.player.room, "snow_road")


class SideQuestAndEncounterTest(unittest.TestCase):
    def test_beacon_mud_clue_and_yinbing_encounter(self):
        g = duanfu_game(room="beacon_hill", flags=["p0_beacon_clue"], skills={"basic_force": 20},
                        neili=0, max_neili=100)
        g.rng = Lucky()
        out = texts(g.do("调查 冷灰灶台"))
        self.assertIn("灌满了湿泥", out)
        self.assertIn("old_horse_tag", g.player.inventory)
        self.assertIn("「未燃之燧」完成", out)
        g.do("打坐")
        out = texts(g.tick())
        self.assertIn("【奇遇】", out)
        self.assertIn("饮冰诀手抄本", out)
        self.assertIn("yinbing_manual", g.player.inventory)

    def test_interpreter_three_choices(self):
        # 1. Save him -> chivalry +1, heat +1, nomad_pass
        save = duanfu_game(room="fl_inn")
        self.assertIn("堆柴禾", texts(save.do("北")))
        save.do("问 客栈掌柜 通译")
        save.do("北")
        self.assertIn("青色剑穗", texts(save.do("问 陈平 黑水堡")))
        save.do("问 陈平 去留")
        out = texts(save.do("答 1"))
        self.assertIn("北狄商队腰牌", out)
        self.assertIn("nomad_pass", save.player.inventory)
        self.assertEqual((save.player.vars["chivalry"], save.player.vars["heat"]), (1, 1))
        self.assertNotIn("interp", [m.npc.id for m in save.mobs_here()])

        # 3. Betray him -> chivalry -2, heat -1
        betray = duanfu_game(room="fl_backyard", flags=["p0_interp_heard"])
        betray.do("问 陈平 去留")
        out = texts(betray.do("答 3"))
        self.assertIn("你的侠义减少了 2 点", out)
        self.assertEqual((betray.player.vars["chivalry"], betray.player.vars["heat"]), (-2, -1))
        self.assertNotIn("nomad_pass", betray.player.inventory)

    def test_high_heat_unlocks_broker_intel_and_guard_suspicion(self):
        low = duanfu_game(room="fl_heisha")
        self.assertIn("闯出点风声", texts(low.do("问 黑沙账房 凉州")))
        high = duanfu_game(room="fl_heisha", vars={"heat": 2})
        self.assertIn("京城密探", texts(high.do("问 黑沙账房 凉州")))


class ThreeFactionsTest(unittest.TestCase):
    def test_each_faction_apprenticeship_and_tally_finish(self):
        cases = (
            ("fl_jingan", "xiaolie", "萧烈", "jingan", "bandit_badge", "jingan_blade", "favor_xiao"),
            ("fl_taiyue", "suchenzhou", "苏沉舟", "taiyue", "sword_pass", "taiyue_sword", "favor_su"),
            ("fl_heisha", "huajiuniang", "花九娘", "heisha", "old_horse_tag", "heisha_staff", "favor_hua"),
        )
        for room, npc_id, name, sect, req_item, gift, favor in cases:
            with self.subTest(sect=sect):
                g = duanfu_game(room=room, flags=["p0_escaped_cellar", "event:fl_arrived", "p0_heard_factions"],
                                inventory={"left_tally": 1, "burnt_paper": 1})
                g.do(f"问 {name} 拜师")
                self.assertIn("p0_met_master", g.player.flags)
                # Cannot join without the token
                g.do(f"拜师 {name}")
                self.assertEqual(g.player.sect, "")
                # Give token -> join -> receive weapon -> show tally -> prologue done
                g.add_item(req_item)
                out = texts(g.do(f"拜师 {name}"))
                self.assertEqual(g.player.sect, sect)
                self.assertEqual(g.player.master, npc_id)
                self.assertIn(gift, g.player.inventory)
                self.assertNotIn(req_item, g.player.inventory)
                out = texts(g.do(f"问 {name} 虎符"))
                self.assertIn("【序章 · 霜降孤城 完】", out)
                self.assertTrue(g.met("p0_done"))
                self.assertEqual(g.player.vars.get(favor), 1)
                self.assertTrue(any("孤身借势】已完成" in line for line in quest_log(g)))
                if sect == "heisha":
                    self.assertIn("黑沙铁护手", texts(g.do("问 花九娘 拳掌")))
                    self.assertIn("heisha_gloves", g.player.inventory)
                    g.do("学 平沙掌 1")
                    g.do("学 息风诀 1")
                    self.assertGreater(g.player.skills.get("pingsha_palm", 0), 0)
                    self.assertGreater(g.player.skills.get("xifeng_force", 0), 0)

    def test_taiyue_disciple_sparring_yields_sword_pass(self):
        g = duanfu_game(room="fl_taiyue",
                        skills={"basic_sword": 40, "basic_dodge": 35, "basic_parry": 35, "basic_force": 35},
                        weapon="iron_sword", inventory={"iron_sword": 1})
        g.do("杀 剑馆弟子")
        out = fight_out(g)
        self.assertIn("论剑木牌", out)
        self.assertNotIn("再也起不来了", out)
        g.do("拿 all")
        self.assertIn("sword_pass", g.player.inventory)

    def test_horse_thief_drops_bandit_badge(self):
        g = duanfu_game(room="beacon_hill",
                        skills={"basic_blade": 45, "basic_dodge": 40, "basic_parry": 40, "basic_force": 40},
                        weapon="iron_blade", inventory={"iron_blade": 1})
        g.do("杀 沙匪斥候")
        fight_out(g)
        g.do("拿 all")
        self.assertIn("bandit_badge", g.player.inventory)

    def test_unarmed_gloves_wear_message_and_fight_with_fist_art(self):
        g = duanfu_game(room="snow_road",
                        skills={"basic_unarmed": 25, "yilu_fist": 25, "basic_dodge": 20, "basic_parry": 20},
                        enabled={"unarmed": "yilu_fist"},
                        inventory={"leather_gloves": 1})
        self.assertIn("你戴上了熟牛皮护手", texts(g.do("装备 熟牛皮护手")))
        self.assertEqual(g.player.weapon, "leather_gloves")
        g.do("杀 雪兔")
        out = fight_out(g)
        self.assertTrue(any(mv.name in out for mv in DUANFU.skills["yilu_fist"].moves), out)


if __name__ == "__main__":
    unittest.main()
