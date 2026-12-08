"""End-to-end tests for 《长夜歌》 (changye): invariants, twisting story beats across all 8 chapters,
14-master lore investigation, Boss weak spots, Xiaoman survival branch, Xie Yun awakening, and all 4 endings."""

from __future__ import annotations

import random
import re
import unittest

from wuxia.engine import Game, load_world, skills
from wuxia.engine.loader import all_topics, prop_topics
from wuxia.engine.model import Player

CHANGYE = load_world("changye")


def cy_game(room: str | None = None, *, seed: int = 7, **kw) -> Game:
    w = CHANGYE
    p = Player(
        name="明心",
        attrs=kw.pop("attrs", {"str": 22, "con": 22, "dex": 20, "int": 20}),
        hp=kw.pop("hp", 360), max_hp=kw.pop("max_hp", 360),
        neili=kw.pop("neili", 200), max_neili=kw.pop("max_neili", 200),
        room=room or w.start,
        money=kw.pop("money", w.start_money),
        pot=kw.pop("pot", w.start_pot),
        exp=kw.pop("exp", 0),
        inventory=kw.pop("inventory", {i: w.start_items.count(i) for i in set(w.start_items)}),
        flags=kw.pop("flags", []),
        vars=kw.pop("vars", {}),
        skills=kw.pop("skills", {}),
        enabled=kw.pop("enabled", {}),
        weapon=kw.pop("weapon", ""),
        armor=kw.pop("armor", ""),
    )
    for k, v in kw.items():
        setattr(p, k, v)
    g = Game(w, p, rng=random.Random(seed))
    skills.refresh(w, p)
    if p.skills:
        cap = skills.neili_cap(w, p)
        if cap > p.max_neili:
            p.max_neili = int(cap * 0.85)
            p.neili = p.max_neili
    p.jing = p.max_jing
    return g


def fight_to_win(g: Game, target_name: str, max_rounds: int = 120) -> str:
    logs = []
    if not g.fighting:
        logs += [m.text for m in g.do(f"杀 {target_name}")]
    if g.held:
        logs += [m.text for m in g.do(f"杀 {target_name}")]
    for _ in range(max_rounds):
        if not g.fighting:
            return "\n".join(logs)
        if g.player.hp < g.player.max_hp * 0.45:
            for pill in ("雪崖纯阳丹", "玉露还阳丹", "清毒解瘴散", "金创药"):
                if any(g.world.items[k].name == pill and n > 0 for k, n in g.player.inventory.items()):
                    logs += [m.text for m in g.do(f"吃 {pill}")]
                    break
        if g.fighting:
            fsk = g.player.enabled.get("force")
            if (fsk and g.player.hp < g.player.max_hp * 0.60
                    and not g.player.cooldowns.get(fsk)
                    and g.world.skills[fsk].perform
                    and g.player.neili >= g.world.skills[fsk].perform.cost):
                logs += [m.text for m in g.do(f"绝招 {g.world.skills[fsk].name}")]
        if g.fighting:
            wsk = g.player.enabled.get(g.world.items[g.player.weapon].skill_type if g.player.weapon else "unarmed")
            if (wsk and not g.player.cooldowns.get(wsk)
                    and g.world.skills[wsk].perform
                    and g.player.neili >= g.world.skills[wsk].perform.cost):
                logs += [m.text for m in g.do(f"绝招 {g.world.skills[wsk].name}")]
        if g.fighting:
            logs += [m.text for m in g.tick()]
    raise AssertionError(f"fight with {target_name} did not finish in {max_rounds} rounds")


class ChangyeWorldTests(unittest.TestCase):
    def test_world_invariants(self):
        w = CHANGYE
        self.assertEqual(w.name, "长夜歌")
        self.assertGreaterEqual(len(w.rooms), 100)

        # Full reachability from start
        seen, q = {w.start}, [w.start]
        while q:
            r = q.pop()
            for dest in w.rooms[r].exits.values():
                if dest not in seen:
                    seen.add(dest)
                    q.append(dest)
        self.assertEqual(set(w.rooms) - seen, set())

        # Skill stages adhere to standards: g1>=1, g2>=2, g3>=4, g4>=5
        req = {1: 1, 2: 2, 3: 4, 4: 5}
        for sid, s in w.skills.items():
            if not s.basic:
                self.assertGreaterEqual(len(s.stages), req[s.grade], f"{sid} grade {s.grade}")

        # No room has >=2 aggressive mobs; no NPC name contains whitespace; no multi-flag away traps
        for r in w.rooms.values():
            aggro = [nid for nid in r.npcs if w.npcs[nid].aggressive]
            self.assertLessEqual(len(aggro), 1, f"{r.id} has multiple aggressive NPCs: {aggro}")
            self.assertFalse(re.search(r"[（(].*[）)]", r.desc), f"meta tag in room desc {r.id}")
            for pr in r.objects:
                self.assertLessEqual(len(pr.away), 1, f"{r.id}:{pr.id} multi-away")
                for t in prop_topics(pr):
                    if t.label:
                        self.assertFalse(re.search(r"[（(].*[）)]", t.label), f"meta tag in label: {t.label}")
                    self.assertNotIn("已查明", t.text, f"meta notice leaked into prop text {r.id}:{pr.id}")
        for n in w.npcs.values():
            self.assertNotIn(" ", n.name, f"NPC {n.id} name has space")
            self.assertLessEqual(len(n.away), 1, f"NPC {n.id} multi-away: {n.away}")
            if n.teaches:
                self.assertEqual(n.price, 0, f"teacher {n.id} should be free (price=0)")
            for t in all_topics(n):
                if t.label:
                    self.assertFalse(re.search(r"[（(].*[）)]", t.label), f"meta tag in label: {t.label}")
                if t.text.startswith("（") and "）" in t.text:
                    act = t.text[1:].split("）", 1)[0]
                    self.assertFalse(re.search(r"(道|开口)$", act), f"said() double verb on {n.id}: {act}")
                self.assertNotIn("已查明", t.text, f"meta notice leaked into NPC text {n.id}")
                self.assertNotIn("好汉", t.text, f"gendered term in {n.id}")
            if n.defeat:
                self.assertNotIn("好汉", n.defeat, f"gendered term in {n.id} defeat")

        # Unique stage names across all skills
        seen_stages: dict[str, str] = {}
        for sid, s in w.skills.items():
            for st in s.stages:
                self.assertNotIn(st.name, seen_stages, f"duplicate stage {st.name} in {sid} and {seen_stages.get(st.name)}")
                seen_stages[st.name] = sid

        # No 4th-wall or major identity spoilers in quest step text
        for q in w.quests:
            for st in q.steps:
                self.assertNotIn("第六章", st.text)
                self.assertFalse(re.search(r"[（(]", st.text), f"meta bracket in quest {q.id}: {st.text}")
                for forbidden in ("周不渡", "葛玄度", "真假僧", "许青"):
                    self.assertNotIn(forbidden, st.text, f"spoiler {forbidden} in quest {q.id}")

        # Key bosses Ch1-Ch8 have neili > 0 so their performs fire
        for bid in ("boss_zhao_fake", "boss_chiyanlang", "boss_guiniangzi", "npc_song_ch3",
                    "boss_hulie", "boss_weiwuchang", "boss_xieyun", "boss_leizhen",
                    "boss_chenajiu", "boss_jiwujiu"):
            self.assertGreater(w.npcs[bid].neili, 0, f"{bid} missing neili")

        # Safe Kuliudu respawn point
        self.assertEqual(w.area_respawn["枯柳渡"], "ch1_kuliudu_gate")

    def test_ch1_to_ch4_twisting_progression_and_weaks(self):
        g = cy_game(
            skills={"basic_sword": 72, "qingping_sword": 70, "basic_force": 72, "yinbing_force": 70,
                    "basic_dodge": 70, "shuyu_step": 68, "basic_parry": 70},
            enabled={"sword": "qingping_sword", "force": "yinbing_force", "dodge": "shuyu_step", "parry": "qingping_sword"},
            inventory={"dry_ration": 2, "jinchuang": 4, "qingdu_pill": 4, "huixue_dan": 4, "snow_cloak": 1, "qingping_jian": 1},
            weapon="qingping_jian",
            armor="snow_cloak",
            money=400,
        )
        g.player.hp = g.player.max_hp
        g.player.neili = g.player.max_neili

        # Ch1: Hut -> Village -> Kuliudu -> Fake Master Zhao -> Ge & Zhou hints -> Culvert boss
        g.do("调查 焦黑木匣 打开")
        self.assertIn("charred_wood_tag", g.player.inventory)
        self.assertIn("book_canfeng", g.player.inventory)
        for cmd in ("南", "南", "东", "问 老村长 凶手", "调查 血泊断剑 查验", "西", "南", "南"):
            g.do(cmd)
        self.assertEqual(g.player.room, "ch1_kuliudu_gate")
        for cmd in ("南", "西", "问 冯顺 七年前", "问 冯顺 无双剑", "问 石小满 练刀", "答 1", "东", "北", "东", "上"):
            g.do(cmd)
        self.assertEqual(g.player.room, "ch1_ridge_camp")
        fight_to_win(g, "赵大胡子")
        g.do("调查 赃物包裹 翻检")
        self.assertIn("blood_vial", g.player.inventory)
        # Check Ge Laotou & Zhou Laoque
        for cmd in ("下", "西", "南", "西", "北", "问 葛老头 血灰药瓶", "调查 泛黄药渣簿 翻阅",
                    "南", "东", "南", "问 周老瘸 血灰药瓶", "东"):
            g.do(cmd)
        self.assertIn("ge_detox_pack", g.player.inventory)
        fight_to_win(g, "赤眼狼")
        self.assertIn("ch1_done", g.player.flags)
        self.assertIn("iron_nine_token", g.player.inventory)

        # Ch2: Black Hill -> Hunter -> Wolf den -> Scouts -> Yanyu skeleton (bell weak) -> Red cloth -> Guiniangzi
        for cmd in ("西", "北", "北", "西", "西", "问 老猎户 山鬼", "东", "西北", "北", "调查 剥皮狼骸 查验", "南",
                    "西", "西", "调查 黑衣探子横尸 搜检",
                    "西北", "里", "调查 红衣枯骨 查验", "外", "东南", "西", "西", "调查 残破红布条 细看"):
            g.do(cmd)
        self.assertIn("book_shuyu", g.player.inventory)
        self.assertIn("book_hengjiang", g.player.inventory)
        self.assertIn("book_gudeng", g.player.inventory)
        self.assertIn("book_tingxue", g.player.inventory)
        self.assertIn("yanyu_bell", g.player.inventory)
        g.player.hp = g.player.max_hp
        enter_out = "\n".join(m.text for m in g.do("西"))
        out = enter_out + "\n" + fight_to_win(g, "鬼娘子")
        self.assertIn("红罗刹残破铜铃", out)
        g.do("调查 窟角残物 拾取")
        self.assertIn("ch2_done", g.player.flags)
        # Open shortcut back to entry
        for cmd in ("东", "北", "调查 粗麻藤梯 放下", "东"):
            g.do(cmd)
        self.assertEqual(g.player.room, "ch2_hill_entry")

        # Ch3: Qingshi -> Song Qingshang duel & ally -> Xuehan / Fan lore -> Break bellows -> Hu Lie -> Roster
        for cmd in ("东", "东", "东", "东", "东"):
            g.do(cmd)
        self.assertEqual(g.player.room, "ch3_drill_ground")
        g.do("问 听雪夫人 来历")
        g.player.hp = g.player.max_hp
        fight_to_win(g, "听雪夫人")
        self.assertIn("ch3_song_allied", g.player.flags)
        for cmd in ("北", "调查 白马断枪与残碑 查验", "南", "东", "东", "调查 阎罗残刃与血布 查验", "西", "北"):
            g.do(cmd)
        fight_to_win(g, "司炉死士")
        g.do("调查 毒烟风箱 砸毁")
        self.assertIn("ch3_bellows_broken", g.player.flags)
        for cmd in ("南", "南"):
            g.do(cmd)
        fight_to_win(g, "燃髓死士")
        g.player.hp = g.player.max_hp
        enter_out = "\n".join(m.text for m in g.do("东"))
        out = enter_out + "\n" + fight_to_win(g, "胡烈")
        self.assertIn("毒烟风箱", out)
        g.do("东")
        g.do("调查 残火铁柜 抢救")
        self.assertIn("ch3_done", g.player.flags)
        g.do("西")
        g.do("下")
        g.do("问 被囚散客 解救")
        self.assertIn("captive_elixir", g.player.inventory)
        self.assertNotIn("npc_kiln_captive", [m.npc.id for m in g.mobs_here()])

        # Ch4: North Cliff -> Expose fake monk -> Ice cave blade shard -> Baimei/Xueshou -> Break braziers -> Wei Wuchang -> Wuwang relic
        for cmd in ("上", "北", "北", "北", "调查 亭后新雪堆 扒开", "问 慧明和尚 真僧"):
            g.do(cmd)
        self.assertIn("ch4_exposed_monk", g.player.flags)
        fight_to_win(g, "慧明和尚")
        # Because fake monk was exposed, ice cave ambush is skipped!
        g.do("西")
        self.assertFalse(g.fighting)
        g.do("调查 冰缝断刀 拔出")
        self.assertIn("old_blade_shard", g.player.inventory)
        for cmd in ("北", "调查 同归石室与绝笔 查验", "东", "北"):
            g.do(cmd)
        fight_to_win(g, "血盆守卫")
        g.do("调查 血炉铜盆 掀翻")
        g.do("南")
        g.player.hp = g.player.max_hp
        enter_out = "\n".join(m.text for m in g.do("上"))
        out = enter_out + "\n" + fight_to_win(g, "魏无常")
        self.assertIn("血炉铜盆", out)
        g.do("东")
        g.do("调查 无妄坐化金身与禅杖 瞻仰拓印")
        self.assertIn("ch4_cliff_done", g.player.flags)
        self.assertIn("snow_rubbing", g.player.inventory)

        # Return to Kuliudu ferry -> expose Zhou Laoque -> Snow assassins -> Zhou Budu reveals
        g.player.room = "ch1_ferry"
        g.do("问 周老瘸 断刀残片")
        self.assertIn("ch4_ambush_triggered", g.player.flags)
        g.player.hp = g.player.max_hp
        fight_to_win(g, "雪夜伪魔死士")
        self.assertIn("ch4_zhou_revealed", g.player.flags)
        g.do("问 周老瘸 七年前")
        self.assertIn("ch4_done", g.player.flags)
        self.assertIn("book_shibu", g.player.inventory)

    def test_ch5_xieyun_awakening_and_plain_paths(self):
        # Path 1: Full relics -> double weak + awakening
        g = cy_game(
            room="ch5_bamboo_road",
            flags=["ch4_done"],
            inventory={"charred_wood_tag": 1, "qingping_jian": 1, "snow_cloak": 1, "xumi_dan": 4},
            weapon="qingping_jian",
            armor="snow_cloak",
            skills={"basic_sword": 92, "qingping_sword": 90, "basic_force": 92, "hansui_force": 90,
                    "basic_dodge": 90, "yedu_step": 88, "basic_parry": 90},
            enabled={"sword": "qingping_sword", "force": "hansui_force", "dodge": "yedu_step", "parry": "qingping_sword"},
        )
        g.player.hp = g.player.max_hp
        g.player.neili = g.player.max_neili
        g.do("南")
        g.do("问 许青 过桥")
        fight_to_win(g, "许青")
        self.assertIn("ch5_xuqing_known", g.player.flags)
        g.do("南")
        g.do("问 许青 师父")
        g.do("调查 破旧木箱 打开")
        g.do("问 听雪夫人 旧物")
        g.do("南")
        g.player.hp = g.player.max_hp
        enter_out = "\n".join(m.text for m in g.do("南"))
        out = enter_out + "\n" + fight_to_win(g, "谢云")
        self.assertIn("许青七年诊录", out)
        self.assertIn("焦木识字牌", out)
        self.assertIn("ch5_xieyun_awake", g.player.flags)
        g.do("东")
        g.do("调查 谢云之墓 拜别")
        self.assertIn("ch5_done", g.player.flags)
        self.assertIn("wushuang_sword_wp", g.player.inventory)

        # Path 2: Without relics -> plain settlement (no awakening)
        g2 = cy_game(
            room="ch5_chain_gate",
            flags=["ch4_done", "ch5_xuqing_known", "ch5_xuqing_asked"],
            inventory={"qingping_jian": 1, "ash_battle_armor": 1, "xumi_dan": 4},
            weapon="qingping_jian",
            armor="ash_battle_armor",
            skills={"basic_sword": 100, "qingping_sword": 98, "basic_force": 100, "hansui_force": 98,
                    "basic_dodge": 98, "yedu_step": 96, "basic_parry": 98},
            enabled={"sword": "qingping_sword", "force": "hansui_force", "dodge": "yedu_step", "parry": "qingping_sword"},
        )
        g2.player.hp = g2.player.max_hp
        g2.player.neili = g2.player.max_neili
        g2.do("南")
        fight_to_win(g2, "谢云")
        self.assertIn("ch5_xieyun_settled", g2.player.flags)
        self.assertNotIn("ch5_xieyun_awake", g2.player.flags)

    def test_ch6_xiaoman_survival_and_death_branches(self):
        # Alive branch: player gave Xiaoman armor beforehand
        g_alive = cy_game(
            room="ch1_smithy",
            money=300,
            flags=["ch5_done"],
            inventory={"wushuang_sword_wp": 1, "snow_cloak": 1, "xumi_dan": 4},
            weapon="wushuang_sword_wp",
            armor="snow_cloak",
            skills={"basic_sword": 100, "wushuang_sword": 98, "basic_force": 100, "hansui_force": 98,
                    "basic_dodge": 98, "yedu_step": 96, "basic_parry": 98},
            enabled={"sword": "wushuang_sword", "force": "hansui_force", "dodge": "yedu_step", "parry": "wushuang_sword"},
        )
        g_alive.player.hp = g_alive.player.max_hp
        g_alive.player.neili = g_alive.player.max_neili
        g_alive.do("买 精铁护心甲")
        self.assertIn("xiaoman_armor", g_alive.player.inventory)
        for cmd in ("西", "西", "问 石小满 赠甲"):
            g_alive.do(cmd)
        self.assertIn("ch5_gave_xiaoman_armor", g_alive.player.flags)

        # Go to Stele Bank -> Suchenbi + Duan wall + Sunken dock alert -> back to Kuliudu raid
        for cmd in ("东", "南", "东南", "南", "调查 苏沉璧孤冢石匣 凭吊查验", "北", "东", "东",
                    "调查 段长风绝笔血壁 拓印血书", "南", "调查 新鲜断缆与赤泥印 查验"):
            g_alive.do(cmd)
        self.assertIn("ch6_raid_alert", g_alive.player.flags)
        g_alive.player.room = "ch1_ferry"
        g_alive.do("北")
        fight_to_win(g_alive, "血夜先锋死士")
        g_alive.do("西")
        fight_to_win(g_alive, "破棚血衣杀手")
        self.assertIn("ch6_xiaoman_alive", g_alive.player.flags)
        # Clinic -> Back yard -> Lei Zhen -> Ge Xuandu reveals
        g_alive.do("北")
        g_alive.do("北")
        g_alive.player.hp = g_alive.player.max_hp
        fight_to_win(g_alive, "雷震")
        g_alive.do("问 葛玄度 真相")
        self.assertIn("ch6_done", g_alive.player.flags)
        self.assertIn("ge_med_scroll", g_alive.player.inventory)
        self.assertIn("valley_seal_key", g_alive.player.inventory)

        # Dead branch: player never gave Xiaoman armor (must defeat street vanguard first)
        g_dead = cy_game(
            room="ch1_street",
            flags=["ch5_done", "ch6_raid_alert", "kill:mob_raid_vanguard"],
            inventory={"wushuang_sword_wp": 1, "snow_cloak": 1, "xumi_dan": 4},
            weapon="wushuang_sword_wp",
            armor="snow_cloak",
            skills={"basic_sword": 100, "wushuang_sword": 98, "basic_force": 100, "hansui_force": 98,
                    "basic_dodge": 98, "yedu_step": 96, "basic_parry": 98},
            enabled={"sword": "wushuang_sword", "force": "hansui_force", "dodge": "yedu_step", "parry": "wushuang_sword"},
        )
        g_dead.player.hp = g_dead.player.max_hp
        g_dead.player.neili = g_dead.player.max_neili
        g_dead.do("西")
        fight_to_win(g_dead, "破棚血衣杀手")
        self.assertIn("ch6_xiaoman_dead", g_dead.player.flags)
        # Xiaoman should now be gone and broken blade Prop visible
        present_ids = [m.npc.id for m in g_dead.mobs_here()]
        self.assertNotIn("npc_xiaoman", present_ids)
        out = "\n".join(m.text for m in g_dead.do("调查 豁口断刀 凭吊"))
        self.assertIn("退过半步", out)

    def test_ch7_ch8_bosses_and_all_four_endings(self):
        def make_endgame_hero(*, jiulu: int = 14, weiguang: int = 8, awake: bool = True):
            flags = ["ch6_done", "ch6_xiaoman_alive"]
            if awake:
                flags.append("ch5_xieyun_awake")
            g = cy_game(
                room="ch6_clinic_yard",
                flags=flags,
                vars={"jiulu": jiulu, "weiguang": weiguang},
                inventory={
                    "wushuang_sword_wp": 1, "ash_battle_armor": 1,
                    "snow_rubbing": 1, "duan_rubbing": 1, "ge_med_scroll": 1,
                    "valley_seal_key": 1, "xumi_dan": 6,
                },
                weapon="wushuang_sword_wp",
                armor="ash_battle_armor",
                skills={"basic_sword": 115, "zhaoxue_sword": 115, "basic_force": 115, "shanhe_force": 115,
                        "basic_dodge": 112, "taixu_step": 110, "basic_parry": 115},
                enabled={"sword": "zhaoxue_sword", "force": "shanhe_force", "dodge": "taixu_step", "parry": "zhaoxue_sword"},
            )
            g.player.hp = g.player.max_hp
            g.player.neili = g.player.max_neili
            return g

        # Full Ch7 + Ch8 run -> True Ending (choice 4)
        g = make_endgame_hero()
        for cmd in ("北", "北"):
            g.do(cmd)
        self.assertIn("ch7_entered", g.player.flags)
        # Explore camps + Ash Pit merge
        for cmd in ("北", "北", "西", "调查 正道残旗与刻石 细察参悟", "东", "东", "调查 炉边血镣与残方 查验",
                    "西", "北", "调查 焚典灰坑暗匣 参悟合卷", "东", "调查 石龛玄铁匣 取出", "西", "北"):
            g.do(cmd)
        self.assertIn("ch7_merged_arts", g.player.flags)
        self.assertIn("book_zhaohanqing", g.player.inventory)
        self.assertIn("guixu_bracers", g.player.inventory)
        fight_to_win(g, "决战台血亲卫")
        g.player.hp = g.player.max_hp
        enter_chen = "\n".join(m.text for m in g.do("北"))
        out_chen = enter_chen + "\n" + fight_to_win(g, "陈阿九")
        self.assertIn("逆脉药理手札", out_chen)
        self.assertIn("魔道残坛", out_chen)
        self.assertIn("ch7_chen_dead", g.player.flags)

        # Ch8: Enter Ice Crypt -> Yongye Throne (3 weak spots) -> Dawn Cliff -> True Ending
        for cmd in ("里", "北", "东", "调查 七口玄铁秘匣 凝视", "西", "北"):
            g.do(cmd)
        g.player.hp = g.player.max_hp
        g.player.neili = g.player.max_neili
        enter_ji = "\n".join(m.text for m in g.do("北"))
        out_ji = enter_ji + "\n" + fight_to_win(g, "姬无咎")
        self.assertIn("纯阳禅意", out_ji)
        self.assertIn("段长风石壁血书", out_ji)
        self.assertIn("逆脉药理手札", out_ji)
        self.assertIn("ch8_ji_dead", g.player.flags)

        g.do("北")
        g.do("调查 秘籍玄铁匣与残灯 抉择前路")
        self.assertEqual(len(g.replies()), 4)  # All 4 endings offered
        g.do("答 4")
        self.assertIn("ending_true_dawn", g.player.flags)
        song_talk = "\n".join(m.text for m in g.do("聊 听雪夫人"))
        self.assertIn("立碑还故人清白", song_talk)

        # Verify choices 1, 2, 3 and that choice 4 is hidden when requirements aren't met
        for idx, flag, kw in [
            (1, "ending_rekindle", "神功重现"),
            (2, "ending_extinguish", "烧干净了"),
            (3, "ending_keeper", "独守此谷"),
        ]:
            gx = cy_game(room="ch8_dawn_cliff", flags=["ch8_ji_dead"], vars={"jiulu": 6, "weiguang": 2})
            gx.do("调查 秘籍玄铁匣与残灯 抉择前路")
            self.assertEqual(len(gx.replies()), 3)  # True ending gated off
            gx.do(f"答 {idx}")
            self.assertIn(flag, gx.player.flags)
            talk = "\n".join(m.text for m in gx.do("聊 听雪夫人"))
            self.assertIn(kw, talk)

    def test_p0_p1_regressions(self):
        # 1. Starter economy: blade/staff/unarmed can buy weapon and learn skills cleanly at Lv0
        for wtype, wp_name, bskill, sskill in [
            ("blade", "枯柳环刀", "基本刀法", "行路刀"),
            ("staff", "白蜡短棍", "基本棍法", "齐眉短棍"),
            ("unarmed", "牛皮护手", "基本拳脚", "通背拳"),
        ]:
            g = cy_game(room="ch1_smithy")
            g.player.hp, g.player.jing, g.player.neili = g.player.max_hp, g.player.max_jing, g.player.max_neili
            g.do(f"买 {wp_name}")
            self.assertIn(wtype, CHANGYE.items[next(k for k in g.player.inventory if CHANGYE.items[k].name == wp_name)].skill_type)
            g.do(f"学 {bskill} 10")
            g.do(f"学 {sskill} 10")
            self.assertGreaterEqual(g.player.skills.get(f"basic_{wtype}", 0), 8)

        # 2. Three Props cannot infinitely farm jiulu
        g1 = cy_game(room="ch1_village_square")
        g1.do("调查 血泊断剑 查验")
        g1.do("调查 血泊断剑 查验")
        g1.do("调查 血泊断剑 查验")
        self.assertEqual(g1.player.vars.get("jiulu", 0), 1)

        g2 = cy_game(room="ch1_clinic", flags=["ch1_showed_vial"])
        g2.do("调查 泛黄药渣簿 翻阅")
        g2.do("调查 泛黄药渣簿 翻阅")
        self.assertEqual(g2.player.vars.get("jiulu", 0), 1)

        g3 = cy_game(room="ch2_dead_scouts")
        g3.do("调查 黑衣探子横尸 搜检")
        g3.do("调查 黑衣探子横尸 搜检")
        self.assertEqual(g3.player.vars.get("jiulu", 0), 1)

        # 3. Ch6 clinic north lock blocks skipping tea shed even after ch6_raid_alert
        g_raid = cy_game(room="ch1_clinic", flags=["ch5_done", "ch6_raid_alert"])
        g_raid.do("北")
        self.assertEqual(g_raid.player.room, "ch1_clinic")
        g_raid.player.flags.extend(["kill:mob_raid_vanguard", "ch6_xiaoman_settled"])
        g_raid.do("北")
        self.assertEqual(g_raid.player.room, "ch6_clinic_yard")

        # 4. q_side_fourteen must NOT complete if any of the 14 masters is missing
        all_fourteen_flags = [
            "ch1_asked_seven_years",
            "ch2_checked_yanyu", "ch2_done", "ch3_song_allied", "ch3_checked_xuehan", "ch3_checked_fan",
            "ch4_checked_baimei", "ch4_cliff_done", "ch4_done",
            "ch5_done", "ch6_checked_suchenbi", "ch6_checked_duan", "ch6_done", "ch8_ji_dead",
        ]
        q14 = next(q for q in CHANGYE.quests if q.id == "q_side_fourteen")
        g_miss = cy_game(room="ch8_dawn_cliff", flags=[f for f in all_fourteen_flags if f != "ch6_checked_suchenbi"])
        self.assertLess(g_miss.quest_progress()["q_side_fourteen"], len(q14.steps))
        g_full = cy_game(room="ch8_dawn_cliff", flags=list(all_fourteen_flags))
        self.assertEqual(g_full.quest_progress()["q_side_fourteen"], len(q14.steps))

        # 5. Zhou Laoque blade shard transition branch & Ch7 shibu_blade_wp availability & basic_staff teaching
        g_zhou = cy_game(room="ch1_ferry", inventory={"old_blade_shard": 1})
        out = "\n".join(m.text for m in g_zhou.do("问 周老瘸 断刀残片"))
        self.assertIn("无妄禅师", out)
        self.assertIn("basic_staff", CHANGYE.npcs["npc_zhoubudu"].teaches)

        g_ch7_blade = cy_game(room="ch7_camp_ally", flags=["ch5_done", "ch6_done", "ch7_entered"])
        g_ch7_blade.do("问 周不渡 宝刀")
        self.assertIn("shibu_blade_wp", g_ch7_blade.player.inventory)

        # 6. xiaoman_armor can be rebought if dropped (no stock=1 softlock)
        g_armor = cy_game(room="ch1_smithy", money=500)
        g_armor.do("买 精铁护心甲")
        g_armor.do("丢 精铁护心甲")
        g_armor.do("买 精铁护心甲")
        self.assertEqual(g_armor.player.inventory.get("xiaoman_armor", 0), 1)

        # 7. Zero clones in Ch7 camp after ch8_ji_dead & no zombie headman after ch1_village_seen
        g_head = cy_game(room="ch1_village_square")
        g_head.do("问 老村长 凶手")
        self.assertNotIn("npc_old_headman", [m.npc.id for m in g_head.mobs_here()])

        g_camp = cy_game(room="ch7_camp_ally", flags=["ch6_xiaoman_alive", "ch8_ji_dead"])
        camp_ids = {m.npc.id for m in g_camp.mobs_here()}
        for gone in ("npc_song_ch7", "npc_zhou_ch7", "npc_xuqing_ch7", "npc_xiaoman_ch7"):
            self.assertNotIn(gone, camp_ids)

        # 8. Post-ending vault / stele / Ge Xuandu / Hu Si reactions across endings
        g_ext = cy_game(room="ch8_scroll_vault", flags=["ch8_ji_dead", "ending_done", "ending_extinguish"])
        vault_ids = {pr.id for pr in g_ext.props_here()}
        self.assertIn("burned_iron_chests", vault_ids)
        self.assertNotIn("seven_iron_chests", vault_ids)

        g_ge = cy_game(room="ch6_clinic_yard", flags=["ch6_raid_alert", "kill:boss_leizhen", "ch6_done", "ending_done", "ending_true_dawn"])
        ge_talk = "\n".join(m.text for m in g_ge.do("聊 葛玄度"))
        self.assertIn("焚尽禁药", ge_talk)

        g_husi = cy_game(room="ch7_camp_ally", flags=["ch8_ji_dead", "ending_done", "ending_keeper"])
        husi_talk = "\n".join(m.text for m in g_husi.do("聊 胡四"))
        self.assertIn("孤身守在这死谷口", husi_talk)

    def test_husi_forging_fees_and_ch6_demonic_force(self):
        # 1. Ch1 Hu Si forging Baima staff costs 480 silver; poor player keeps tassel
        g_poor = cy_game(room="ch1_smithy", inventory={"xuehan_tassel": 1}, money=300)
        out = "\n".join(m.text for m in g_poor.do("问 胡四 修兵"))
        self.assertIn("四百八十两", out)
        self.assertIn("xuehan_tassel", g_poor.player.inventory)
        self.assertNotIn("baima_spear_staff", g_poor.player.inventory)
        self.assertEqual(g_poor.player.money, 300)

        g_poor.player.money = 500
        out2 = "\n".join(m.text for m in g_poor.do("问 胡四 修兵"))
        self.assertIn("480 两银子", out2)
        self.assertNotIn("xuehan_tassel", g_poor.player.inventory)
        self.assertIn("baima_spear_staff", g_poor.player.inventory)
        self.assertEqual(g_poor.player.money, 20)

        # 2. Ch7 Hu Si forging Ash Battle Armor (1600) and Zen Staff (1200)
        g_ch7 = cy_game(room="ch7_camp_ally", flags=["ch6_done", "ch7_entered"],
                        inventory={"snow_rubbing": 1}, money=1000)
        out_a_fail = "\n".join(m.text for m in g_ch7.do("问 胡四 战袍"))
        self.assertIn("一千六百两", out_a_fail)
        self.assertNotIn("ash_battle_armor", g_ch7.player.inventory)
        self.assertEqual(g_ch7.player.money, 1000)

        out_s_fail = "\n".join(m.text for m in g_ch7.do("问 胡四 降魔杖"))
        self.assertIn("一千二百两", out_s_fail)
        self.assertNotIn("zhaoxue_zen_staff", g_ch7.player.inventory)
        self.assertEqual(g_ch7.player.money, 1000)

        g_ch7.player.money = 3000
        g_ch7.do("问 胡四 战袍")
        self.assertIn("ash_battle_armor", g_ch7.player.inventory)
        self.assertEqual(g_ch7.player.money, 1400)
        g_ch7.do("问 胡四 降魔杖")
        self.assertIn("zhaoxue_zen_staff", g_ch7.player.inventory)
        self.assertEqual(g_ch7.player.money, 200)

        # 3. Ch6 Stele Merchant sells one-of-a-kind Grade-3 demonic force manual (2600 silver)
        g_ch6 = cy_game(room="ch6_stone_hut", flags=["ch5_done"], money=6000, pot=500,
                        skills={"basic_force": 50})
        ask_out = "\n".join(m.text for m in g_ch6.do("问 江渡老商 孤本"))
        self.assertIn("九幽玄阴经", ask_out)
        self.assertIn("沉船", ask_out)
        buy_out = "\n".join(m.text for m in g_ch6.do("买 九幽玄阴经孤本"))
        self.assertIn("2600 两银子", buy_out)
        self.assertEqual(g_ch6.player.money, 3400)
        self.assertEqual(g_ch6.player.inventory.get("book_jiuyou_force"), 1)
        # Limited to 1 copy even if dropped
        g_ch6.do("丢 九幽玄阴经孤本")
        sold_out = "\n".join(m.text for m in g_ch6.do("买 九幽玄阴经孤本"))
        self.assertIn("卖光了", sold_out)
        g_ch6.do("捡 九幽玄阴经孤本")
        g_ch6.do("研读 九幽玄阴经孤本")
        self.assertIn("jiuyou_force", g_ch6.player.skills)

        # 4. Perform 玄阴煞涌 heals and grants 2 stacks of sharp on self
        g_perf = cy_game(room="ch6_stone_hut",
                         skills={"basic_force": 80, "jiuyou_force": 80},
                         enabled={"force": "jiuyou_force"})
        g_perf.player.hp = g_perf.player.max_hp - 300
        g_perf.player.neili = g_perf.player.max_neili
        hp_before = g_perf.player.hp
        perf_out = "\n".join(m.text for m in g_perf.do("绝招 九幽玄阴经"))
        self.assertIn("玄阴煞涌", perf_out)
        self.assertGreater(g_perf.player.hp, hp_before)
        self.assertEqual(g_perf.player.effects.get("sharp", [0])[0], 2)


if __name__ == "__main__":
    unittest.main()
