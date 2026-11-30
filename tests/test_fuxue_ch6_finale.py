"""Chapter 6 「天岳会盟」 and Finale 「三年棋尽」 of 《千山覆雪》 (wuxia/worlds/fuxue)."""

import unittest

from wuxia.engine import Game, load_world

from .helpers import texts
from .test_fuxue_ch2_ch3 import ch2_game
from .test_fuxue_ch4_ch5 import ch5_game, play_fight

FUXUE = load_world("fuxue")


def ch6_game(room: str = "ch6_tianyue_town", sect: str = "qixia", **kw) -> Game:
    attrs = kw.pop("attrs", {"str": 30, "con": 30, "dex": 30, "int": 30})
    flags = kw.pop("flags", [
        "p0_helped_meng", "p0_temple_done", "p0_heard_sects", "p0_done",
        "ch1_winter", "ch1_exam_done", "qx_exam_passed", "zh_exam_passed", "cm_exam_passed",
        "ch1_prisoners_freed", "ch1_done", "sq_forge_ch1_done",
        "ch2_spring", "ch2_done", "sq_guhong_ch2_done",
        "ch3_autumn", "ch3_done", "sq_forge_ch3_done", "ch3_mouse_exposed",
        "ch4_winter", "ch4_boss_beaten", "ch4_meng_farewell", "ch4_meng_sacrificed", "ch4_done",
        "sq_guhong_ch4_done", "ch5_spring", "ch5_mouse_flipped", "ch5_poison_array_broken",
        "ch5_cave_passed", "ch5_alliance_list_found", "sq_guhong_picked", "sq_guhong_done",
        "sq_forge_done", "sq_forge_god_picked", "ch5_sect_trial_done", "ch5_done",
        "ch6_summer",
    ])
    skills = kw.pop("skills", {
        "qixia": {"basic_sword": 116, "shuanglin_sword": 85, "yujing_sword": 102, "zhaoxue_sword": 116,
                  "basic_force": 116, "suxia_force": 85, "qingwei_force": 100, "taisu_force": 116,
                  "basic_dodge": 114, "lingyan_step": 85, "zhichi_step": 105, "basic_parry": 116},
        "zhenhe": {"basic_blade": 116, "pilang_blade": 92, "yinxue_blade": 102, "nutao_art": 116,
                   "basic_staff": 116, "suojiang_staff": 92, "qingtian_staff": 100,
                   "basic_force": 116, "zhenchuan_force": 85, "dahe_force": 102, "taisu_force": 116,
                   "basic_dodge": 114, "luebo_step": 85, "canglan_step": 105, "basic_parry": 116},
        "cangming": {"basic_unarmed": 116, "canxing_hand": 85, "chiyuan_palm": 102, "dari_palm": 116,
                     "basic_force": 116, "hanming_force": 85, "xuanyuan_force": 102, "taisu_force": 116,
                     "basic_dodge": 114, "anchao_step": 85, "taming_step": 105, "basic_parry": 116},
    }[sect])
    enabled = kw.pop("enabled", {
        "qixia": {"sword": "zhaoxue_sword", "parry": "zhaoxue_sword", "force": "taisu_force", "dodge": "zhichi_step"},
        "zhenhe": {"blade": "nutao_art", "parry": "nutao_art", "force": "taisu_force", "dodge": "canglan_step"},
        "cangming": {"unarmed": "dari_palm", "parry": "dari_palm", "force": "taisu_force", "dodge": "taming_step"},
    }[sect])
    weapon = kw.pop("weapon", {
        "qixia": "god_shuanghua_sword", "zhenhe": "god_zhenyue_blade", "cangming": "god_hanxing_gloves",
    }[sect])
    inv = kw.pop("inventory", {
        weapon: 1, "qianji_armor": 1, "zhuan_order": 1,
        "meng_blood_note": 1, "meng_tassel": 1, "yuheng_secret_letter": 1,
        "kumu_confession": 1, "blood_alliance_list": 1,
        "chiyuan_panacea": 10, "xuelian_elixir": 6, "yuanshen_dan": 6, "keen_eye_pill": 3,
    })
    return ch5_game(
        room=room, sect=sect, attrs=attrs, flags=flags, skills=skills, enabled=enabled,
        weapon=weapon, armor=kw.pop("armor", "qianji_armor"), inventory=inv,
        exp=kw.pop("exp", 5200000), pot=kw.pop("pot", 6000), money=kw.pop("money", 8000),
        vars=kw.pop("vars", {"merit": 85, "renown": 82, "alignment": 20, "favor_jiang": 8, "favor_meng": 7}),
        **kw,
    )


def finale_game(room: str = "ch7_yuheng_trail", sect: str = "qixia", **kw) -> Game:
    flags = kw.pop("flags", [
        "p0_done", "ch1_done", "ch2_done", "ch3_done", "ch4_done", "ch5_done",
        "ch5_sect_trial_done", "ch6_summer", "ch6_tea_exposed", "ch6_ambush_broken",
        "ch6_ally_qx", "ch6_ally_zh", "ch6_ally_cm", "ch6_three_sects_united",
        "ch6_table_flipped", "ch6_truth_exposed", "ch6_done", "ch7_autumn",
    ])
    skills = kw.pop("skills", {
        "qixia": {"basic_sword": 120, "yujing_sword": 105, "zhaoxue_sword": 120,
                  "basic_force": 120, "taisu_force": 120,
                  "basic_dodge": 120, "zhichi_step": 105, "basic_parry": 120},
        "zhenhe": {"basic_blade": 120, "nutao_art": 120, "basic_force": 120, "taisu_force": 120,
                   "basic_dodge": 120, "canglan_step": 105, "basic_parry": 120},
        "cangming": {"basic_unarmed": 120, "dari_palm": 120, "basic_force": 120, "taisu_force": 120,
                     "basic_dodge": 120, "taming_step": 105, "basic_parry": 120},
    }[sect])
    inv = kw.pop("inventory", {
        {"qixia": "god_shuanghua_sword", "zhenhe": "god_zhenyue_blade", "cangming": "god_hanxing_gloves"}[sect]: 1,
        "xie_cloud_armor": 1, "meng_blood_note": 1, "meng_tassel": 1,
        "yuheng_secret_letter": 1, "kumu_confession": 1, "blood_alliance_list": 1,
        "yan_injury_record": 1, "chiyuan_panacea": 12, "yuanshen_dan": 6, "keen_eye_pill": 3,
    })
    return ch6_game(
        room=room, sect=sect, flags=flags, skills=skills,
        armor=kw.pop("armor", "xie_cloud_armor"), inventory=inv,
        attrs=kw.pop("attrs", {"str": 32, "con": 32, "dex": 32, "int": 32}),
        exp=kw.pop("exp", 6500000),
        **kw,
    )


class FuxueChapter6Test(unittest.TestCase):
    def test_ch6_entry_migration_and_merchant_stock(self):
        g = ch6_game(room="ch6_tianyue_road", flags=["p0_done", "ch5_spring", "ch5_done"])
        out = texts(g.do("北"))
        self.assertIn("第三年 · 夏", out)
        self.assertIn("ch6_summer", g.player.flags)
        # Jiang Wanzhou and Ch 5 sect masters migrated out of Ch 5
        g.player.room = "ch5_refuge_camp"
        self.assertNotIn("jiang_wanzhou_ch5", [m.npc.id for m in g.mobs_here()])
        g.player.room = "ch5_trial_shrine"
        self.assertNotIn("qx_master_ch5", [m.npc.id for m in g.mobs_here()])
        # Ch 6 merchant sells tianyue_mingtong_elixir with stock = 2
        g.player.room = "ch6_tianyue_inn"
        self.assertIn("天岳澄神丹", texts(g.do("list 天岳行商")))
        self.assertIn("只剩 2 件", texts(g.do("买 天岳行商 天岳澄神丹 3")))
        texts(g.do("买 天岳行商 天岳澄神丹 2"))
        self.assertIn("已经卖光了", texts(g.do("买 天岳行商 天岳澄神丹")))
        texts(g.do("吃 天岳澄神丹"))
        self.assertAlmostEqual(g.player.traits["hit"], 0.04)

    def test_ch6_three_sect_alliance_sabotage_and_xie_xuanyi_boss(self):
        g = ch6_game(room="ch6_tianyue_inn", sect="cangming")
        # Get silver needle from Jiang Wanzhou
        texts(g.do("问 姜晚舟 散功茶"))
        self.assertIn("ch6_tea_test_needle", g.player.inventory)

        # Xie Xuanyi greets arriving heroes at ch6_mountain_gate before the table flips
        g.player.room = "ch6_mountain_gate"
        self.assertIn("xie_xuanyi_gate", [m.npc.id for m in g.mobs_here()])
        self.assertIn("奉家师之命", texts(g.do("问 谢玄衣 会盟")) + texts(g.do("聊 谢玄衣")))

        # Rally all 3 sect masters in ch6_allies_yard
        g.player.room = "ch6_allies_yard"
        texts(g.do("问 厉无涯 结盟"))
        texts(g.do("问 沈明渊 结盟"))
        texts(g.do("问 雷震川 结盟"))
        self.assertIn("ch6_three_sects_united", g.player.flags)

        # Expose poisoned tea in ch6_tea_pavilion
        g.player.room = "ch6_tea_pavilion"
        texts(g.do("问 玉衡奉茶管事 验茶"))
        texts(g.do("答 1"))
        play_fight(g, "dari_palm")
        texts(g.do("调查 会盟铜茶鼎 查验茶汤"))
        self.assertIn("ch6_tea_exposed", g.player.flags)
        self.assertIn("ch6_poisoned_tea", g.player.inventory)
        # Challenging Xie Xuanyi at the gate about the poisoned tea draws indignant denial
        g.player.room = "ch6_mountain_gate"
        self.assertIn("休得信口雌黄", texts(g.do("问 谢玄衣 散功茶")))
        g.player.room = "ch6_tea_pavilion"

        # Sabotage crossbow ridge & collect Yan injury record
        texts(g.do("北"))
        play_fight(g, "dari_palm")
        texts(g.do("北"))
        self.assertEqual(g.player.room, "ch6_ambush_ridge")
        g.player.hp, g.player.neili = g.player.max_hp, g.player.max_neili
        play_fight(g, "dari_palm")
        texts(g.do("调查 连弩伏阵 捣毁弩阵"))
        texts(g.do("调查 哨岗暗箱 翻查暗箱"))
        self.assertIn("ch6_ambush_broken", g.player.flags)
        self.assertIn("yan_injury_record", g.player.inventory)

        # Flip table in ch6_assembly_plaza -> plaza_guard kept away by 3-sect alliance -> fight Xie Xuanyi
        g.player.room = "ch6_assembly_plaza"
        g.player.hp, g.player.neili = g.player.max_hp, g.player.max_neili
        self.assertIn("演武大坪", texts(g.do("北")))
        texts(g.do("问 晏清河 当众对质"))
        out = texts(g.do("答 1"))
        self.assertIn("ch6_table_flipped", g.player.flags)
        self.assertIn("ch6_truth_exposed", g.player.flags)
        self.assertIn("连弩伏阵", out)
        self.assertIn("散功茶", out)
        self.assertNotIn("plaza_guard", [m.npc.id for m in g.mobs_here()])
        # Once table flips, Xie Xuanyi leaves the mountain gate to fight on the plaza
        g.player.room = "ch6_mountain_gate"
        self.assertNotIn("xie_xuanyi_gate", [m.npc.id for m in g.mobs_here()])
        g.player.room = "ch6_assembly_plaza"
        play_fight(g, "dari_palm")
        self.assertIn("ch6_done", g.player.flags)
        texts(g.do("捡 玉衡剑首袍"))
        self.assertIn("xie_cloud_armor", g.player.inventory)
        # North opens into Ch 7 Finale
        out = texts(g.do("北"))
        self.assertEqual(g.player.room, "ch7_yuheng_trail")
        self.assertIn("第三年 · 深秋", out)
        self.assertIn("山仓陶九", out)
        self.assertIn("ch7_autumn", g.player.flags)


class FuxueFinaleTest(unittest.TestCase):
    def test_finale_prep_yan_boss_true_ending_and_mouse_epilogue(self):
        g = finale_game(room="ch7_old_pavilion", sect="qixia")
        texts(g.do("调查 平乱纪功碑 细读碑文"))
        self.assertIn("ch7_monument_checked", g.player.flags)
        texts(g.do("调查 落雪石案 系穗默誓"))
        self.assertIn("ch7_meng_vow_made", g.player.flags)

        # Heart steps: 3-sect alliance removes yuheng_elder_b!
        g.player.room = "ch7_yuheng_trail"
        texts(g.do("北"))
        self.assertNotIn("yuheng_elder_b", [m.npc.id for m in g.mobs_here()])
        play_fight(g, "zhaoxue_sword")
        self.assertIn("kill:yuheng_elder_a", g.player.flags)

        # Scripture hall: break energy array & get network ledger
        g.player.hp, g.player.neili = g.player.max_hp, g.player.max_neili
        texts(g.do("西"))
        play_fight(g, "zhaoxue_sword")
        texts(g.do("调查 玉衡密匣与铜炉 毁炉取录"))
        self.assertIn("ch7_array_broken", g.player.flags)
        self.assertIn("yuheng_network_ledger", g.player.inventory)

        # Summit hall: confront Yan Qinghe -> all 3 weaknesses trigger -> defeat 120-level Final Boss!
        g.player.room = "ch7_gate_arch"
        g.player.hp, g.player.neili = g.player.max_hp, g.player.max_neili
        texts(g.do("北"))
        self.assertEqual(g.player.room, "ch7_summit_hall")
        self.assertNotIn("开个价", texts(g.do("问 晏清河 三年棋局")))
        out = texts(g.do("答 1"))
        self.assertIn("聚气铜炉", out)
        self.assertIn("左肺旧伤", out)
        self.assertIn("三十载清名", out)
        play_fight(g, "zhaoxue_sword")
        self.assertIn("ch7_boss_beaten", g.player.flags)
        texts(g.do("捡 玉衡青霜剑"))
        self.assertIn("yuheng_jade_sword", g.player.inventory)

        # Snow terrace: choose Hidden True Ending!
        self.assertIn("未损分毫", texts(g.do("北")))
        self.assertEqual(g.player.room, "ch7_snow_terrace")
        out = texts(g.do("调查 山巅残局 公开铁证共立新约"))
        self.assertIn("千山旧雪清", out)
        self.assertIn("守阁弟子的名字", out)
        self.assertNotIn("茶", out.split("【记事】")[0])
        self.assertIn("ending_true", g.player.flags)
        self.assertIn("ch7_done", g.player.flags)

        # Mouse Immortal migrated from Ch 5 camp to Jiangnan Epilogue Tea Stall
        g.player.room = "ch5_refuge_camp"
        self.assertNotIn("mouse_ch5", [m.npc.id for m in g.mobs_here()])
        g.player.room = "ch7_snow_terrace"
        texts(g.do("东"))
        self.assertEqual(g.player.room, "ch7_jiangnan_tea")
        self.assertIn("mouse_epilogue", [m.npc.id for m in g.mobs_here()])
        self.assertIn("咫尺天涯", texts(g.do("问 钱老耗 江湖")))
        out = texts(g.do("调查 官道旧茶桌 斟茶敬故人"))
        self.assertIn("全剧终", out)
        self.assertIn("三碗，六文", out)
        self.assertIsNotNone(g.find_mob("姜晚舟"))
        self.assertIsNone(g.find_mob("钱老耗"))
        self.assertNotIn("全剧终", texts(g.do("调查 官道旧茶桌 斟茶敬故人")))
        self.assertIn("ch7_tea_poured", g.player.flags)

    def test_other_terrace_endings(self):
        # Ending 1 (Sword), Ending 2 (Dominate), Ending 3 (Wander)
        for action, flag, title in [
            ("斩断棋案荡清伪神", "ending_sword", "剑荡伪神"),
            ("收起总录执棋换天", "ending_dominate", "执棋换天"),
            ("掷令深崖拂衣远去", "ending_wander", "拂衣远去"),
        ]:
            g = finale_game(room="ch7_snow_terrace", vars={"merit": 80, "renown": 60, "alignment": -10, "favor_jiang": 5})
            g.set_flag("ch7_boss_beaten")
            out = texts(g.do(f"调查 山巅残局 {action}"))
            self.assertIn(title, out)
            self.assertIn(flag, g.player.flags)
            self.assertIn("ch7_done", g.player.flags)

            texts(g.do("东"))
            self.assertIsNone(g.find_mob("姜晚舟"))
            self.assertNotIn("掀翻", texts(g.do("交谈 钱老耗")))
            self.assertIn("四文", texts(g.do("调查 官道旧茶桌 斟茶敬故人")))

    def test_recruitment_earned_through_choices_and_mouse_departure(self):
        # Keep the same player's counters across chapter checkpoints. Chapter 2
        # starts with the positive alignment earned while helping people in year one.
        g = ch2_game(room="ch2_teahouse")
        self.assertGreater(g.player.vars["alignment"], 0)
        g.set_flag("ch2_cuiwei_checked")
        g.do("问 钱老耗 太湖")
        self.assertIn("指印", texts(g.do("答 按上指印")))
        g.player.room = "ch3_sunken_ship"
        g.do("调查 半张银票 辨认")
        g.do("调查 半张银票 逼船工画押")
        balance = g.player.vars["alignment"]
        g.do("调查 半张银票 逼船工画押")
        self.assertEqual(g.player.vars["alignment"], balance)
        g.player.room = "ch5_refuge_camp"
        g.set_flag("ch5_spring")
        g.do("问 钱老耗 反水")
        g.do("问 钱老耗 轻功")
        self.assertIn("前一个东家", texts(g.do("答 已经死了")))
        self.assertLessEqual(g.player.vars["alignment"], -15)

        g.player.room = "ch7_yuheng_trail"
        g.set_flag("ch6_done")
        g.do("南")
        self.assertIn("最后一车", texts(g.do("北")))
        g.player.room = "ch7_summit_hall"
        g.do("问 晏清河 三年棋局")
        self.assertIn("山仓点卯簿", texts(g.do("答 开个价")))
        self.assertNotIn("ch7_done", g.player.flags)
        self.assertIn("双弈遮天", texts(g.do("答 我签")))
        self.assertFalse(g.fighting)
        g.do("北")
        g.do("东")
        self.assertIn("白玉暗令", texts(g.do("问 钱老耗 江湖")))
        self.assertIsNone(g.find_mob("钱老耗"))
        self.assertNotIn("白玉暗令", texts(g.do("问 钱老耗 江湖")))
        self.assertIn("全剧终", texts(g.do("调查 官道旧茶桌 斟茶敬故人")))

    def test_recruitment_can_backstab_or_refuse_at_the_register(self):
        for reply, backstab in [("我指给你看", True), ("没脸签", False)]:
            with self.subTest(reply=reply):
                g = finale_game(room="ch7_summit_hall", vars={"alignment": -15})
                g.do("问 晏清河 三年棋局")
                g.do("答 开个价")
                out = texts(g.do(f"答 {reply}"))
                self.assertEqual("近身暴起反噬" in out, backstab)
                self.assertEqual("ch7_backstab_yan" in g.player.flags, backstab)
                self.assertTrue(g.fighting)
                self.assertNotIn("ch7_done", g.player.flags)

    def test_ch6_grinding_rare_elite_and_final_standards(self):
        self.assertEqual(FUXUE.npcs["tianyue_blade_king"].chance, 0.3)
        self.assertEqual(FUXUE.items["tianyue_gold_pouch"].money, 520)
        self.assertTrue(FUXUE.items["tianyue_spirit_pill"].unique)
        self.assertTrue(FUXUE.items["yuheng_lotus_seed"].unique)
        self.assertFalse(FUXUE.npcs["tianyue_guard_a"].aggressive)
        self.assertEqual(len(FUXUE.skills["yuheng_sword"].stages), 5)

    def test_additional_ruthless_alignment_paths(self):
        # 1. Ch 1 peddler extortion (-4 + peddler_hush_purse)
        g = ch6_game(room="ch1_post_inn", flags=["p0_done", "ch1_winter"],
                     inventory={"merchant_pouch": 1}, vars={"alignment": 8, "renown": 20})
        texts(g.do("问 过路货郎 索要重酬"))
        self.assertEqual(g.player.vars["alignment"], 4)
        self.assertIn("peddler_hush_purse", g.player.inventory)
        self.assertIn("sq_thief_extorted", g.player.flags)

        # 2. Ch 4 ant tunnel redirect toxic smoke (-6, still sets ch4_ant_trap_broken)
        g.player.room = "ch4_ant_tunnel"
        g.set_flag("kill:ant_sapper_a")
        g.set_flag("kill:ant_sapper_b")
        texts(g.do("调查 毒烟火油罐 反引毒烟"))
        self.assertEqual(g.player.vars["alignment"], -2)
        self.assertIn("ch4_ant_trap_broken", g.player.flags)
        self.assertIn("ch4_smoke_reversed", g.player.flags)

        # 3. Ch 5 bone sanctum pocket blackmail files (-6)
        g.player.room = "ch5_bone_sanctum"
        g.set_flag("kill:kumu_ch5")
        texts(g.do("调查 各派暗桩私册 抄录私藏"))
        self.assertEqual(g.player.vars["alignment"], -8)
        self.assertIn("ch5_blackmail_kept", g.player.flags)

        # 4. Ch 6 tea steward extortion (-6 + poisoned tea + hush gold, steward flees)
        g.player.room = "ch6_tea_pavilion"
        g.set_flag("ch6_summer")
        texts(g.do("问 玉衡奉茶管事 敲诈封口"))
        self.assertEqual(g.player.vars["alignment"], -14)
        self.assertIn("ch6_tea_exposed", g.player.flags)
        self.assertIn("ch6_poisoned_tea", g.player.inventory)
        self.assertIn("steward_hush_gold", g.player.inventory)
        self.assertNotIn("tea_steward", [m.npc.id for m in g.mobs_here()])


if __name__ == "__main__":
    unittest.main()
