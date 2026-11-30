"""Prologue 「初踏风尘」 and Chapter 1 「立身之功」 of the third world pack 《千山覆雪》 (wuxia/worlds/fuxue)."""

import random
import tempfile
import unittest
from pathlib import Path

from wuxia.engine import Game, load_world, new_player
from wuxia.engine.skills import refresh

from .helpers import texts
from .test_chapter5 import fight_out
from .test_encounters import Lucky

FUXUE = load_world("fuxue")


def fuxue_game(room: str = "qs_teahouse", **kw) -> Game:
    attrs = kw.pop("attrs", {"str": 16, "con": 16, "dex": 16, "int": 18})
    p = new_player(FUXUE, "沈客", attrs)
    p.room = room
    for k, v in kw.items():
        setattr(p, k, v)
    refresh(FUXUE, p)
    p.hp, p.jing = p.max_hp, p.max_jing
    return Game(FUXUE, p, random.Random(0))


class FuxuePrologueTest(unittest.TestCase):
    def test_teahouse_rescue_temple_ambush_and_yan_qinghe(self):
        g = fuxue_game(skills={"basic_unarmed": 16, "basic_dodge": 14, "basic_parry": 14})
        g.do("杀 泼皮张五")
        fight_out(g)
        g.do("杀 泼皮李二")
        out = fight_out(g)
        self.assertIn("p0_bully_beaten", g.player.flags)
        self.assertIn("寒酸书生", out)

        out = texts(g.do("问 孟疏桐 解围"))
        self.assertIn("孟疏桐", out)
        self.assertIn("p0_helped_meng", g.player.flags)
        self.assertEqual(g.player.vars["favor_meng"], 2)

        # North to old temple, inspect courier, fight assassin, meet Yan Qinghe
        g.do("北")
        g.do("北")
        self.assertEqual(g.player.room, "qs_old_temple")
        out = texts(g.do("调查 负伤信使"))
        self.assertIn("赤渊旧录残页", out)
        self.assertIn("chiyuan_page", g.player.inventory)
        self.assertIn("p0_found_page", g.player.flags)
        # Newly appeared aggressive assassin immediately engages (held), blocking plain exit
        self.assertTrue(g.fighting)
        self.assertTrue(g.held)
        self.assertIn("战斗中", texts(g.do("南")))
        self.assertEqual(g.player.room, "qs_old_temple")

        out = fight_out(g)
        self.assertIn("p0_assassin_beaten", g.player.flags)
        self.assertIn("须发微霜", out)

        out = texts(g.do("问 晏清河 谢恩"))
        self.assertIn("玉衡峰上的热茶", out)
        self.assertIn("p0_temple_done", g.player.flags)
        # Yan Qinghe stays even if player already heard about sects, departing only after p0_done
        g.set_flag("p0_heard_sects")
        self.assertIn("yan_qinghe", [m.npc.id for m in g.mobs_here()])
        self.assertIn("三十年前的旧灰", texts(g.do("问 晏清河 残页")))
        g.set_flag("p0_done")
        self.assertNotIn("yan_qinghe", [m.npc.id for m in g.mobs_here()])

    def test_town_first_and_early_apprenticeship_still_require_both_encounters(self):
        g = fuxue_game(skills={"basic_unarmed": 35, "basic_dodge": 35, "basic_parry": 35})
        for cmd in ["东", "东", "北", "问 迎风掌柜 门派"]:
            g.do(cmd)
        self.assertEqual(g.progress["p0_arrival"], 0)
        self.assertNotIn("p0_sect", g.progress)
        self.assertEqual(g.player.exp, 0)
        for cmd in ["南", "东", "北", "问 林鹤年 拜师", "北", "杀 竹林窃贼"]:
            g.do(cmd)
        fight_out(g)
        for cmd in ["南", "拜师 林鹤年", "南", "西", "西", "西", "北", "北", "调查 负伤信使"]:
            g.do(cmd)
        fight_out(g)
        self.assertEqual(g.player.sect, "qixia")
        # The player walks past Yan and tries to hand over the page first.
        for cmd in ["南", "南", "东", "东", "东", "北", "问 林鹤年 残页"]:
            g.do(cmd)
        self.assertIn("chiyuan_page", g.player.inventory)
        self.assertNotIn("p0_done", g.player.flags)
        for cmd in ["南", "西", "西", "西", "北", "北", "问 晏清河 谢恩", "南", "南"]:
            g.do(cmd)
        self.assertEqual(g.progress["p0_arrival"], 0)
        g.do("问 老茶博士 茶钱")
        self.assertIsNone(g.find_mob("泼皮张五"))
        g.do("问 孟疏桐 解围")
        self.assertIn("p0_helped_meng", g.player.flags)
        for cmd in ["东", "东", "北", "南", "东", "北", "问 林鹤年 残页", "南", "东南"]:
            g.do(cmd)
        self.assertEqual(g.progress["p0_arrival"], 3)
        self.assertIn("ch1_winter", g.player.flags)

    def test_cangming_can_hear_the_runaway_and_return_with_or_without_him(self):
        for reply, flag, verdict in [(1, "cm_spared_runaway", "船为止"), (2, "cm_runaway_returned", "守一个月水门")]:
            with self.subTest(reply=reply):
                g = fuxue_game(room="cm_hall")
                for cmd in ["问 花见愁 拜师", "北", "西", "问 叛教逃奴 玄铁令", f"答 {reply}"]:
                    g.do(cmd)
                self.assertIn(flag, g.player.flags)
                self.assertNotIn("kill:cm_traitor", g.player.flags)
                self.assertIsNone(g.find_mob("叛教逃奴"))
                for cmd in ["东", "南", "拜师 花见愁"]:
                    g.do(cmd)
                self.assertEqual(g.player.sect, "cangming")
                self.assertIn(verdict, texts(g.do("问 花见愁 逃奴")))

    def test_missing_unique_items_from_older_saves_can_be_recovered_once(self):
        cases = [
            ("qx_bamboo", "qx_raider", "栖霞青玉剑穗", "qx_sword_tassel"),
            ("zh_dock", "zh_pirate", "镇河水运筹牌", "zh_tally"),
            ("cm_den", "cm_traitor", "沧溟玄铁令", "cm_iron_token"),
            ("ch1_main_hall", "chen_fu", "椅边密信", "gorge_secret_letter"),
        ]
        for room, foe, prop, item in cases:
            with self.subTest(room=room):
                g = fuxue_game(room=room, flags=[f"kill:{foe}"])
                g.do(f"调查 {prop}")
                self.assertEqual(g.player.inventory[item], 1)
                self.assertIsNone(g.find_prop(prop))
                self.assertIsNone(g.find_mob(foe))

    def test_mouse_immortal_expose_and_ration_trade(self):
        # High int exposes Mouse Immortal for free
        clever = fuxue_game(room="qs_square", attrs={"str": 15, "con": 15, "dex": 15, "int": 18})
        clever.do("问 钱半仙 天机")
        out = texts(clever.do("答 1"))
        self.assertIn("钱老耗", out)
        self.assertIn("p0_mouse_exposed", clever.player.flags)
        self.assertEqual(clever.player.vars.get("renown"), 1)

        # Lower int trades a dry ration for the tip
        plain = fuxue_game(room="qs_square", attrs={"str": 15, "con": 15, "dex": 15, "int": 15})
        before = plain.player.inventory["dry_ration"]
        plain.do("问 钱半仙 天机")
        out = texts(plain.do("答 1"))
        self.assertIn("胡饼", out)
        self.assertIn("p0_mouse_paid", plain.player.flags)
        self.assertEqual(plain.player.inventory["dry_ration"], before - 1)


class FuxueThreeSectsAndGatesTest(unittest.TestCase):
    def _verify_sect_onboarding_and_tier2_gates(
        self,
        sect_id: str,
        hall: str,
        trial_room: str,
        trial_mob: str,
        token: str,
        gift_weapon: str,
        master_name: str,
        ring_room: str,
        exam_mob: str,
        attack_type: str,
        basic_skill: str,
        tier1_skill: str,
        tier1_force: str,
        tier2_skill: str,
        tier2_name: str,
        tier2_aux_skills: list[str],
    ):
        g = fuxue_game(
            room=hall,
            flags=["p0_helped_meng", "p0_found_page", "p0_assassin_beaten", "p0_temple_done", "p0_heard_sects"],
            inventory={"chiyuan_page": 1, "dry_ration": 2},
            skills={"basic_unarmed": 20, "basic_sword": 20, "basic_blade": 20, "basic_staff": 20,
                    "basic_dodge": 20, "basic_parry": 20, "basic_force": 20},
            exp=80000,
            pot=400,
        )
        g.do(f"问 {master_name} 拜师")
        self.assertIn("p0_met_master", g.player.flags)

        # Complete trial and apprentice
        g.player.room = trial_room
        g.do(f"杀 {trial_mob}")
        fight_out(g)
        self.assertIn(token, g.player.inventory)
        self.assertNotIn(token, g.ground_here())

        g.player.room = hall
        out = texts(g.do(f"拜师 {master_name}"))
        self.assertEqual(g.player.sect, sect_id)
        self.assertIn(master_name, out)
        self.assertIn(gift_weapon, g.player.inventory)

        # Turn in chiyuan_page -> p0_done + initial merit
        out = texts(g.do(f"问 {master_name} 残页"))
        self.assertIn("p0_done", g.player.flags)
        self.assertEqual(g.player.vars["merit"], 4)

        # Tier-2 skill is blocked by per-skill teach_needs (merit + basic skill + exam)
        out = texts(g.do(f"学 {tier2_name} 1"))
        self.assertNotIn("请教了 1 次", out)
        self.assertNotIn(tier2_skill, g.player.skills)

        # Equip sect weapon, train tier-1 arts, and pass sect exam on the ring
        g.do(f"wield {gift_weapon}")
        g.player.skills[basic_skill] = 35
        g.player.skills[tier1_skill] = 32
        g.player.skills[tier1_force] = 30
        g.player.skills["basic_dodge"] = 32
        g.player.skills["basic_parry"] = 32
        g.player.skills["basic_force"] = 32
        g.do(f"enable {attack_type} {tier1_skill}")
        g.do(f"enable parry {tier1_skill}")
        g.do(f"enable force {tier1_force}")
        refresh(FUXUE, g.player)
        g.player.hp, g.player.neili = g.player.max_hp, g.player.max_neili

        g.player.room = ring_room
        g.do(f"杀 {exam_mob}")
        out = fight_out(g)
        self.assertIn("ch1_exam_done", g.player.flags)
        self.assertEqual(g.player.vars["merit"], 8)

        # Still needs merit>=12 for tier-2 attack art and merit>=10 for tier-2 force/dodge arts
        g.player.room = hall
        out = texts(g.do(f"学 {tier2_name} 1"))
        self.assertNotIn("请教了 1 次", out)

        g.player.vars["merit"] = 12
        out = texts(g.do(f"学 {tier2_name} 1"))
        self.assertIn(f"请教了 1 次「{tier2_name}」", out)
        self.assertIn(tier2_skill, g.player.skills)

        for aux in tier2_aux_skills:
            out = texts(g.do(f"学 {FUXUE.skills[aux].name} 1"))
            self.assertIn("请教了 1 次", out)
            self.assertIn(aux, g.player.skills)

    def test_qixia_onboarding_and_tier2_gates(self):
        self._verify_sect_onboarding_and_tier2_gates(
            sect_id="qixia", hall="qx_yard", trial_room="qx_bamboo", trial_mob="竹林窃贼",
            token="qx_sword_tassel", gift_weapon="qixia_sword", master_name="林鹤年",
            ring_room="qx_ring", exam_mob="沈青砚", attack_type="sword",
            basic_skill="basic_sword", tier1_skill="qingzhu_sword", tier1_force="zhaolu_force",
            tier2_skill="shuanglin_sword", tier2_name="霜林剑",
            tier2_aux_skills=["lingyan_step", "suxia_force"],
        )

    def test_zhenhe_onboarding_staff_and_tier2_gates(self):
        self._verify_sect_onboarding_and_tier2_gates(
            sect_id="zhenhe", hall="zh_yard", trial_room="zh_dock", trial_mob="渡口水匪",
            token="zh_tally", gift_weapon="zhenhe_blade", master_name="戚铁山",
            ring_room="zh_ring", exam_mob="周大柱", attack_type="blade",
            basic_skill="basic_blade", tier1_skill="shunfeng_blade", tier1_force="panshi_force",
            tier2_skill="pilang_blade", tier2_name="劈浪刀",
            tier2_aux_skills=["zhenchuan_force", "luebo_step"],
        )
        # Also verify staff weapon gift and suojiang_staff gate
        g = fuxue_game(room="zh_yard", sect="zhenhe", exp=80000, pot=200,
                       flags=["p0_done", "zh_exam_passed"], vars={"merit": 12},
                       skills={"basic_staff": 30})
        out = texts(g.do("问 戚铁山 长棍"))
        self.assertIn("铁箍撑篙棍", out)
        self.assertIn("zhenhe_staff", g.player.inventory)
        out = texts(g.do("学 锁江棍 1"))
        self.assertIn("请教了 1 次「锁江棍」", out)

    def test_cangming_onboarding_and_tier2_gates(self):
        self._verify_sect_onboarding_and_tier2_gates(
            sect_id="cangming", hall="cm_hall", trial_room="cm_den", trial_mob="叛教逃奴",
            token="cm_iron_token", gift_weapon="cangming_gloves", master_name="花见愁",
            ring_room="cm_ring", exam_mob="殷九", attack_type="unarmed",
            basic_skill="basic_unarmed", tier1_skill="hanya_hand", tier1_force="qianyuan_force",
            tier2_skill="canxing_hand", tier2_name="残星手",
            tier2_aux_skills=["anchao_step", "hanming_force"],
        )

    def test_other_sect_masters_refuse_apprenticeship_once_joined(self):
        # Joined Qixia -> Zhenhe & Cangming masters refuse with sect-aware lines
        g = fuxue_game(room="zh_yard", sect="qixia")
        self.assertIn("栖霞剑宗", texts(g.do("问 戚铁山 拜师")))
        g.player.room = "cm_hall"
        self.assertIn("栖霞剑宗", texts(g.do("问 花见愁 拜师")))
        # Joined Cangming -> Qixia & Zhenhe masters refuse
        g2 = fuxue_game(room="qx_yard", sect="cangming")
        self.assertIn("沧溟暗堂", texts(g2.do("问 林鹤年 拜师")))
        g2.player.room = "zh_yard"
        self.assertIn("沧溟教", texts(g2.do("问 戚铁山 拜师")))
        # Joined Zhenhe -> Qixia & Cangming masters refuse
        g3 = fuxue_game(room="qx_yard", sect="zhenhe")
        self.assertIn("镇河帮", texts(g3.do("问 林鹤年 拜师")))
        g3.player.room = "cm_hall"
        self.assertIn("镇河帮", texts(g3.do("问 花见愁 拜师")))

        # Sparring another sect's exam master uses neutral lines and does not grant sect exam credit
        g4 = fuxue_game(
            room="qx_ring", sect="zhenhe", exp=80000,
            skills={"basic_blade": 35, "shunfeng_blade": 32, "basic_force": 32, "panshi_force": 30,
                    "basic_dodge": 32, "basic_parry": 32},
            enabled={"blade": "shunfeng_blade", "parry": "shunfeng_blade", "force": "panshi_force"},
            weapon="zhenhe_blade", inventory={"zhenhe_blade": 1},
        )
        self.assertIn("别派同道", texts(g4.do("交谈 沈青砚")))
        g4.do("杀 沈青砚")
        out = fight_out(g4)
        self.assertIn("承让了", out)
        self.assertNotIn("师弟", out)
        self.assertNotIn("qx_exam_passed", g4.player.flags)
        self.assertNotIn("ch1_exam_done", g4.player.flags)


class FuxueChapter1Test(unittest.TestCase):
    def test_winter_transition_npcs_evolve_without_duplicates(self):
        g = fuxue_game(room="qs_east_street", sect="qixia", flags=["p0_helped_meng", "p0_temple_done", "p0_heard_sects", "p0_done"])
        out = texts(g.do("东南"))
        self.assertIn("第一年 · 冬", out)
        self.assertIn("ch1_winter", g.player.flags)

        # Old teahouse Meng Shutong is away; winter Meng Shutong appears at qs_inn
        g.player.room = "qs_teahouse"
        self.assertNotIn("meng_shutong", [m.npc.id for m in g.mobs_here()])
        g.player.room = "qs_inn"
        self.assertIn("meng_shutong_w1", [m.npc.id for m in g.mobs_here()])
        out = texts(g.do("问 孟疏桐 近况"))
        self.assertIn("见习护院", out)
        self.assertIn("meng_w1_drink", g.player.flags)

        # Mouse Immortal has already slipped away for winter
        g.player.room = "qs_square"
        self.assertNotIn("mouse_immortal", [m.npc.id for m in g.mobs_here()])

        # Jiang Wanzhou switches to winter look & dialogue
        g.player.room = "qs_herb_stall"
        self.assertIn("青布棉袄", texts(g.do("看 姜晚舟")))
        self.assertIn("江南", texts(g.do("问 姜晚舟 钱半仙")))

    def test_gorge_scout_weaknesses_boss_and_book_need_gate(self):
        g = fuxue_game(
            room="ch1_post_inn",
            sect="qixia",
            flags=["p0_done", "ch1_winter", "qx_exam_passed"],
            vars={"merit": 12},
            attrs={"str": 17, "con": 17, "dex": 17, "int": 18},
            skills={"basic_sword": 36, "shuanglin_sword": 36, "basic_force": 36, "zhaolu_force": 36,
                    "basic_dodge": 36, "lingyan_step": 34, "basic_parry": 36},
            enabled={"sword": "shuanglin_sword", "parry": "shuanglin_sword", "force": "zhaolu_force", "dodge": "lingyan_step"},
            weapon="coldiron_sword",
            armor="winter_mail",
            inventory={"coldiron_sword": 1, "winter_mail": 1, "jinchuang": 4, "antidote_pill": 3},
            exp=120000,
            pot=200,
        )
        g.do("问 重伤老镖师 劫案")
        self.assertIn("ch1_heard_raid", g.player.flags)

        # Enter gorge entry -> aggressive gate sentry attacks first
        g.do("东")
        self.assertTrue(g.fighting)
        fight_out(g)
        self.assertIn("陡峭雪崖", texts(g.do("看")))
        out = texts(g.do("调查 陡峭雪崖"))
        self.assertIn("绝壁暗栈", out)
        g.do("北")
        g.do("东")
        self.assertEqual(g.player.room, "ch1_back_camp")
        self.assertIn("药瘴", texts(g.do("调查 毒药木桶")))
        self.assertIn("白玉暗纹", texts(g.do("调查 铁皮账箱")))
        self.assertIn("ch1_poison_burned", g.player.flags)
        self.assertIn("ch1_camp_scouted", g.player.flags)

        # Returning down into front camp: burning barrels drew off sentry_b, leaving only sentry_a
        g.do("南")
        self.assertEqual([m.npc.id for m in g.mobs_here()], ["snake_sentry_a"])
        self.assertTrue(g.fighting)
        fight_out(g)

        # Free prisoners in cell to learn Chen Fu's flaw and obtain escort badge
        g.do("南")
        g.do("杀 柴房看守")
        fight_out(g)
        out = texts(g.do("问 被困商旅与同门 松绑"))
        self.assertIn("栖霞外院弟子", out)
        self.assertIn("ch1_prisoners_freed", g.player.flags)
        self.assertIn("ch1_knows_chenfu_flaw", g.player.flags)
        self.assertIn("old_escort_badge", g.player.inventory)

        # Fight Chen Fu in main hall: both weak entries trigger on enter
        g.player.max_neili = g.player.neili = 250
        g.player.hp = g.player.max_hp
        g.do("北")
        # Front camp sentry_a is still down (respawn=45), so go straight east to main hall
        enter_out = texts(g.do("东"))
        self.assertEqual(g.player.room, "ch1_main_hall")
        self.assertIn("药瘴", enter_out)
        self.assertIn("露出破绽", enter_out)
        g.do("绝招 霜林剑")
        out = fight_out(g)
        self.assertIn("kill:chen_fu", g.player.flags)
        self.assertEqual(g.player.inventory["gorge_secret_letter"], 1)
        self.assertNotIn("gorge_secret_letter", g.ground_here())
        for iid in ("bilin_manual", "gorge_armor"):
            g.do(f"get {iid}")
            self.assertIn(iid, g.player.inventory)

        # Bilin manual requires basic_sword>=35 and attr:dex>=18 (17 + 36//10 = 20 >= 18)
        # First test blocked when basic_sword is lowered below 35
        g.player.skills["basic_sword"] = 30
        out = texts(g.do("研读 碧鳞剑残谱 1"))
        self.assertIn("参悟不透", out)
        self.assertNotIn("bilin_sword", g.player.skills)
        # Raise back to 36 -> succeeds
        g.player.skills["basic_sword"] = 36
        out = texts(g.do("研读 碧鳞剑残谱 1"))
        self.assertIn("研读了 1 遍", out)
        self.assertIn("bilin_sword", g.player.skills)

        with tempfile.TemporaryDirectory() as tmp:
            g.save_path = Path(tmp) / "game.json"
            g.do("存档 1")
            self.assertIn("已读取", texts(g.do("读档 1")))
        self.assertEqual(g.player.inventory["gorge_secret_letter"], 1)
        # Return to master Lin Henian -> completes ch1_done and unlocks south pass
        g.player.room = "qx_yard"
        out = texts(g.do("问 林鹤年 密信"))
        self.assertIn("ch1_done", g.player.flags)
        self.assertIn("yan_commend_letter", g.player.inventory)
        self.assertIn("来春姑苏", out)

        g.player.room = "ch1_main_hall"
        g.do("东")
        self.assertEqual(g.player.room, "ch1_south_pass")

    def test_reporting_before_rescue_leaves_the_case_open_in_all_sects(self):
        for sect, master, hall, letter in [
            ("qixia", "林鹤年", "qx_yard", "yan_commend_letter"),
            ("zhenhe", "戚铁山", "zh_yard", "yan_commend_letter"),
            ("cangming", "花见愁", "cm_hall", "yan_censure_letter"),
        ]:
            with self.subTest(sect=sect):
                g = fuxue_game(room=hall, sect=sect, inventory={"gorge_secret_letter": 1},
                               flags=["p0_done", "ch1_winter", "kill:chen_fu", "kill:snake_guard_cell"])
                g.do(f"问 {master} 密信")
                self.assertIn("ch1_reported_letter", g.player.flags)
                self.assertNotIn("ch1_done", g.player.flags)
                self.assertIn("gorge_secret_letter", g.player.inventory)
                self.assertIn("师父追问", texts(g.do("任务")))
                g.player.room = "ch1_cell"
                self.assertIn("赶回去", texts(g.do("问 被困商旅与同门 松绑")))
                self.assertNotIn("ch1_knows_chenfu_flaw", g.player.flags)
                g.player.room = hall
                g.do(f"问 {master} 密信")
                self.assertIn("ch1_done", g.player.flags)
                self.assertNotIn("gorge_secret_letter", g.player.inventory)
                self.assertIn(letter, g.player.inventory)
                if sect == "cangming":
                    self.assertIn("暂免清剿", texts(g.do("看 玉衡峰手谕")))

    def test_large_sidequest_forge_ch1_and_minor_sidequests(self):
        # 1. Cold-iron forge arc (ch1): save Ouye Heng, get antidote from Jiang Wanzhou, claim map + weapon
        g = fuxue_game(
            room="ch1_cold_pool",
            sect="zhenhe",
            flags=["p0_done", "ch1_winter"],
            skills={"basic_blade": 32, "shunfeng_blade": 30, "basic_force": 30, "panshi_force": 28,
                    "basic_dodge": 28, "basic_parry": 28},
            enabled={"blade": "shunfeng_blade", "parry": "shunfeng_blade", "force": "panshi_force"},
            weapon="zhenhe_blade",
            armor="winter_mail",
            inventory={"zhenhe_blade": 1, "winter_mail": 1, "jinchuang": 3},
            exp=60000,
            pot=200,
        )
        g.do("南")
        self.assertIn("sq_forge_met", g.player.flags)
        g.do("动手")
        fight_out(g)
        self.assertIn("sq_forge_thugs_cleared", g.player.flags)

        # Get antidote from Jiang Wanzhou
        g.player.room = "qs_herb_stall"
        out = texts(g.do("问 姜晚舟 解毒"))
        self.assertIn("七草清蛇散", out)
        self.assertIn("ouye_antidote", g.player.inventory)

        # Heal Ouye Heng, ask another topic first (clearing choice), then reclaim weapon via 选兵
        g.player.room = "ch1_forge_ruin"
        g.do("问 欧冶衡 疗毒")
        g.do("问 欧冶衡 玄炉坊")
        self.assertEqual(g.replies(), [])
        g.do("问 欧冶衡 选兵")
        out = texts(g.do("答 2"))
        self.assertIn("断霜雁翅刀", out)
        self.assertIn("sq_forge_ch1_done", g.player.flags)
        self.assertIn("sq_forge_weapon_picked", g.player.flags)
        self.assertIn("furnace_map", g.player.inventory)
        self.assertIn("coldiron_blade", g.player.inventory)
        self.assertNotIn("选兵", g.topics(next(m for m in g.mobs_here() if m.npc.id == "ouye_heng")))

        # 2. Escort badge sidequest -> xinglu_manual with book need gate
        g.player.room = "ch1_post_inn"
        g.do("问 重伤老镖师 劫案")
        g.do("问 重伤老镖师 镖牌")
        g.add_item("old_escort_badge")
        out = texts(g.do("问 重伤老镖师 镖牌"))
        self.assertIn("行路刀谱", out)
        self.assertIn("sq_escort_done", g.player.flags)
        self.assertIn("xinglu_manual", g.player.inventory)
        out = texts(g.do("研读 行路刀谱 1"))
        self.assertIn("研读了 1 遍", out)

        # 3. Pine slope thief sidequest -> ruthless choice yields pouch & yanzi_manual + alignment drop
        g.do("问 过路货郎 失窃")
        g.player.room = "ch1_pine_slope"
        g.do("问 胡轻烟 锦囊")
        out = texts(g.do("答 2"))
        self.assertIn("燕子三抄水图谱", out)
        self.assertIn("merchant_pouch", g.player.inventory)
        self.assertIn("yanzi_manual", g.player.inventory)
        self.assertLess(g.player.vars["alignment"], 2)

        # Fighting Hu Qingyan also awards both items immediately via won-event
        g_fight = fuxue_game(
            room="ch1_pine_slope", sect="cangming", flags=["p0_done", "ch1_winter", "sq_thief_started"],
            skills={"basic_unarmed": 35, "hanya_hand": 32, "basic_dodge": 30, "basic_parry": 30, "basic_force": 30},
            enabled={"unarmed": "hanya_hand", "parry": "hanya_hand"},
            weapon="cangming_gloves", inventory={"cangming_gloves": 1},
        )
        g_fight.do("问 胡轻烟 锦囊")
        g_fight.do("答 1")
        self.assertIn("hu_qingyan#1", g_fight.fighting)
        out = fight_out(g_fight)
        self.assertIn("燕子三抄水图谱", out)
        self.assertIn("merchant_pouch", g_fight.player.inventory)
        self.assertIn("yanzi_manual", g_fight.player.inventory)

        # Shrine meditation encounter
        g.player.room = "ch1_old_shrine"
        g.rng = Lucky()
        g.do("打坐")
        out = texts(g.tick())
        self.assertIn("【奇遇】", out)


if __name__ == "__main__":
    unittest.main()
