"""The web version's JS engine (web/js/engine) plays exactly like this Python engine.

Traces of the Python engine (tests/webdiff.py) are replayed by node on the JS port, which has
to print the same messages and reach the same states. Skipped where node is not installed.
"""

import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.build_web import export

from .bot import Bot
from .helpers import WORLD, make_game
from .test_duanfu_ch1 import ch1_game
from .test_duanfu_ch2 import ch2_game
from .test_duanfu_ch3 import ch3_game
from .test_duanfu_ch4 import ch4_game, endgame_hero
from .test_duanfu_p0 import DUANFU, duanfu_game
from .test_fuxue_ch2_ch3 import ch2_game as fx_ch2_game, ch3_game as fx_ch3_game
from .test_fuxue_ch4_ch5 import ch4_game as fx_ch4_game, ch5_game as fx_ch5_game
from .test_fuxue_ch6_finale import ch6_game as fx_ch6_game, finale_game as fx_finale_game
from .test_fuxue_p0_ch1 import FUXUE, fuxue_game
from .test_changye import CHANGYE, cy_game
from .test_kuangdao import KUANGDAO, kd_game
from .webdiff import Mulberry, Recorder, monkey_trace

NODE = shutil.which("node")
REPLAY = Path(__file__).resolve().parent.parent / "web" / "test" / "replay.mjs"


@unittest.skipUnless(NODE, "the web engine checks need node")
class WebEngineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.data = Path(cls.tmp.name)
        for name in ("duanfu", "yunxiu", "fuxue", "kuangdao", "changye"):
            export(name, cls.data / f"{name}.json")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def replay(self, traces: list[dict]) -> None:
        files = []
        for i, trace in enumerate(traces):
            path = self.data / f"trace{i}.json"
            path.write_text(json.dumps(trace, ensure_ascii=False), encoding="utf-8")
            files.append(str(path))
        r = subprocess.run([NODE, str(REPLAY), "--data", str(self.data), *files],
                           capture_output=True, text=True, timeout=600)
        self.assertEqual(r.returncode, 0, r.stdout[-6000:] + r.stderr[-3000:])

    def test_generator_is_the_same_as_the_js_one(self):
        r = Mulberry(12345)
        # values from `new Rng(12345)` in web/js/engine/py.js
        self.assertEqual([r.randint(0, 999) for _ in range(5)], [int(x * 1000) for x in _js_randoms(12345, 5)])

    def test_duanfu_chapters_played_at_random(self):
        starts = {
            "p0": lambda: duanfu_game(),
            "p0-strong": lambda: duanfu_game(attrs={"str": 21, "con": 20, "dex": 18, "int": 15}),
            "ch1-jingan": lambda: ch1_game(sect="jingan"),
            "ch1-taiyue": lambda: ch1_game(sect="taiyue", room="lz_post_gate"),
            "ch2-heisha": lambda: ch2_game(),
            "ch2-taiyue": lambda: ch2_game(sect="taiyue"),
            "ch3": lambda: ch3_game(),
            "ch4": lambda: ch4_game(sect="jingan"),
            "finale": lambda: endgame_hero(),
        }
        traces = [monkey_trace(f"duanfu {name} seed {seed}", DUANFU, "duanfu", start().player, seed, 700)
                  for name, start in starts.items() for seed in (1, 2)]
        self.replay(traces)

    def test_yunxiu_played_at_random(self):
        traces = [monkey_trace(f"yunxiu seed {seed}", WORLD, "yunxiu", make_game().player, seed, 900)
                  for seed in (3, 4)]
        self.replay(traces)

    def test_yunxiu_main_line_played_by_the_bot(self):
        rec = Recorder("yunxiu bot", "yunxiu", make_game().player, 7)
        bot = Bot(rec.start(WORLD), max_ticks=8000)
        bot.chapter1()
        bot.chapter2()
        self.replay([rec.finish()])

    def test_fuxue_thief_challenge_and_runaway_settlement(self):
        traces = []
        for room, flags, actions in [
            ("ch1_pine_slope", ["sq_thief_started"], ["问 胡轻烟 锦囊", "答 1"]),
            ("cm_hall", [], ["问 花见愁 拜师", "北", "西", "杀 叛教逃奴", "问 叛教逃奴 玄铁令", "答 2"]),
        ]:
            rec = Recorder(room, "fuxue", fuxue_game(room=room, flags=flags).player, 7)
            g = rec.start(FUXUE)
            for cmd in actions:
                g.do(cmd)
            self.assertEqual(bool(g.fighting), room == "ch1_pine_slope")
            g.tick()
            traces.append(rec.finish())
        self.replay(traces)

    def test_hanshan_blockade_lifts_at_daybreak(self):
        p = fx_ch4_game(room="ch4_snow_bridge").player
        p.flags.extend(["ch4_ambush_sprung", "ch4_boss_beaten", "ch4_meng_farewell", "ch4_meng_sacrificed"])
        p.inventory.update(meng_tassel=1, meng_blood_note=1)
        rec = Recorder("hanshan gate", "fuxue", p, 7)
        g = rec.start(FUXUE)
        g.do("南")
        self.assertEqual(g.player.room, "ch4_snow_bridge")
        for cmd in ("北", "问 姜晚舟 雪夜", "南", "南", "东", "南", "南"):
            g.do(cmd)
        self.assertEqual(g.player.room, "ch4_temple_gate")
        self.replay([rec.finish()])

    def test_hit_gear_and_keen_eye_pill_match_js(self):
        p = fx_ch4_game(room="ch4_post_town", money=20000).player
        rec = Recorder("hit_gear_and_pill", "fuxue", p, 19)
        g = rec.start(FUXUE)
        for cmd in [
            "list",
            "看 寒玉听雪剑",
            "看 明目凝神丹",
            "看 天山明瞳果",
            "买 昆仑洗髓玉露",
            "买 昆仑洗髓玉露",
            "买 天山明瞳果 5",
            "买 天山明瞳果 3",
            "买 天山明瞳果",
            "list",
            "吃 天山明瞳果",
            "状态",
            "买 寒玉听雪剑",
            "装备 寒玉听雪剑",
            "买 明目凝神丹",
            "吃 明目凝神丹",
            "南",
            "西",
            "杀 寒山悍匪",
            "吃 明目凝神丹",
        ]:
            g.do(cmd)
        g.tick()
        g.tick()
        self.replay([rec.finish()])

    def test_high_level_auto_train_matches_js(self):
        p = fuxue_game(
            room="ch6_tianyue_inn", exp=200000, pot=2000,
            attrs={"str": 22, "con": 22, "dex": 22, "int": 30},
            skills={"basic_force": 110, "taisu_force": 100},
            enabled={"force": "taisu_force"},
            inventory={"taisu_complete": 1},
        ).player
        p.neili = p.max_neili = 1000
        rec = Recorder("fuxue_high_auto_train", "fuxue", p, 23)
        g = rec.start(FUXUE)
        g.do("研读 太素浑天诀全本 挂机")
        for _ in range(5):
            g.tick()
        g.do("停")
        g.do("练 太素浑天诀 挂机")
        for _ in range(5):
            g.tick()
        g.do("停")
        self.assertGreaterEqual(g.player.skills["taisu_force"], 101)
        self.replay([rec.finish()])

    def test_multi_vendor_trading_matches_js(self):
        rec = Recorder(
            "ch2_market_vendors", "fuxue",
            fx_ch2_game(room="ch2_market", money=90, inventory={"jinchuang": 2, "zhuan_order": 1}).player, 11,
        )
        g = rec.start(FUXUE)
        jiang = next(m for m in g.mobs_here() if m.npc.id == "jiang_wanzhou_ch2")
        for cmd in [
            "list",
            "list 姜晚舟",
            "list 路人甲",
            "看 百毒清心丸",
            f"buy {jiang.iid} baidu_pill",
            "买 百毒清心丸",
            f"buy {jiang.iid} jinchuang 5",
            f"sell {jiang.iid} zhuan_order",
            f"sell {jiang.iid} jinchuang",
        ]:
            g.do(cmd)
        self.replay([rec.finish()])

    def test_multi_target_fixes_match_js(self):
        # 1. Multi-teacher targeting in duanfu bj_inn (3 sect masters sharing basic_force)
        p_bj = ch4_game(sect="taiyue", room="bj_inn", pot=30, exp=50000).player
        rec_teach = Recorder("bj_inn_teachers", "duanfu", p_bj, 13)
        g = rec_teach.start(DUANFU)
        hua = next(m for m in g.mobs_here() if m.npc.id == "huajiuniang_bj")
        su = next(m for m in g.mobs_here() if m.npc.id == "suchenzhou_bj")
        for cmd in [
            f"learn {hua.iid} basic_force 1",
            f"learn {su.iid} basic_force 1",
            f"learn {su.iid} basic_force auto",
        ]:
            g.do(cmd)
        g.tick()
        g.do("stop")

        # 2. Practice dict order, filtered unwield/read, and no-arg perform fallback in yunxiu
        p_yx = make_game(
            room="wild_road", sect="yunxiu",
            inventory={"bamboo_sword": 1, "qingfeng_sword": 1, "longguang_book": 1},
            weapon="qingfeng_sword",
            skills={"basic_parry": 5, "basic_sword": 30, "yunxiu_sword": 15, "basic_force": 30, "guiyuan": 30},
            enabled={"parry": "yunxiu_sword", "sword": "yunxiu_sword", "force": "guiyuan"},
            exp=50000, pot=20, hp=60, neili=200, max_neili=200,
        ).player
        rec_yx = Recorder("yunxiu_target_fixes", "yunxiu", p_yx, 17)
        g2 = rec_yx.start(WORLD)
        rabbit = next(m for m in g2.mobs_here() if m.npc.id == "rabbit")
        for cmd in ["练 云岫剑法 1", "研读 剑 1", f"kill {rabbit.iid}", "绝招", "绝招", "flee", "卸下 剑"]:
            g2.do(cmd)

        self.replay([rec_teach.finish(), rec_yx.finish()])

    def test_fuxue_chapters_played_at_random(self):
        starts = {
            "p0": lambda: fuxue_game(),
            "ch1-qixia": lambda: fuxue_game(
                room="ch1_post_inn", sect="qixia", flags=["p0_done", "ch1_winter", "qx_exam_passed"],
                vars={"merit": 12}, skills={"basic_sword": 36, "shuanglin_sword": 34, "basic_force": 34, "basic_dodge": 34},
                enabled={"sword": "shuanglin_sword"}, weapon="qixia_sword", inventory={"qixia_sword": 1, "bilin_manual": 1},
                exp=80000, pot=150,
            ),
            "ch1-cangming": lambda: fuxue_game(
                room="cm_hall", sect="cangming", flags=["p0_done", "ch1_winter"],
                vars={"merit": 6}, skills={"basic_unarmed": 25, "hanya_hand": 25, "basic_dodge": 25},
                enabled={"unarmed": "hanya_hand"}, weapon="cangming_gloves", inventory={"cangming_gloves": 1},
                exp=40000, pot=150,
            ),
            "ch2-suzhou": lambda: fx_ch2_game(room="ch2_teahouse", sect="qixia"),
            "ch3-huaiyin": lambda: fx_ch3_game(room="ch3_warehouse", sect="zhenhe"),
            "ch4-hanshan": lambda: fx_ch4_game(room="ch4_sect_camp", sect="qixia"),
            "ch5-chiyuan": lambda: fx_ch5_game(room="ch5_refuge_camp", sect="cangming"),
            "ch6-tianyue": lambda: fx_ch6_game(room="ch6_tianyue_town", sect="zhenhe"),
            "ch7-finale": lambda: fx_finale_game(room="ch7_yuheng_trail", sect="qixia"),
        }
        traces = [monkey_trace(f"fuxue {name} seed {seed}", FUXUE, "fuxue", start().player, seed, 600)
                  for name, start in starts.items() for seed in (1, 2)]
        self.replay(traces)

    def test_kuangdao_mechanics_and_dual_camp_match_js(self):
        # 1. Kuangyi on_hit/on_hurt + scale_effect/consume_effect perform + weapon inspect
        p1 = kd_game(
            room="ch1_dojo",
            skills={"basic_blade": 50, "tuoling_blade": 50, "basic_force": 50, "xuantie_force": 50,
                    "basic_dodge": 40, "basic_parry": 40},
            enabled={"blade": "tuoling_blade", "parry": "tuoling_blade", "force": "xuantie_force"},
            inventory={"kuangdao_2_steady": 1, "liehuo_wine": 1},
            weapon="kuangdao_2_steady",
            hp=1200, max_hp=1200, neili=800, max_neili=800,
        ).player
        rec1 = Recorder("kuangdao_combat", "kuangdao", p1, 23)
        g1 = rec1.start(KUANGDAO)
        for cmd in ["看 淬火狂刀", "服用 大漠烈烧刀", "杀 镖局刀手"]:
            g1.do(cmd)
        g1.tick()
        g1.tick()
        g1.do("绝招")
        g1.tick()

        # 2. Ch 6 mixed dual-camp conflict & resolution
        p2 = kd_game(
            room="ch6_post",
            flags=["ch1_done", "ch2_done", "ch3_done", "ch4_done", "ch5_mochen_done",
                   "event:ev_enter_yumen", "ch2_saved_herders", "ch3_massacred_sect",
                   "ch4_honorable_duel", "ch5_saved_market"],
            vars={"foes_slain": 3, "favor_zhaoyue": 5, "favor_qingyan": -2, "favor_peibuji": 7,
                  "xiaxin": 14, "kuangsha": 8},
            skills={"basic_blade": 120, "tianfeng_blade": 120, "basic_force": 120, "guyan_force": 120,
                    "basic_dodge": 120, "zhufeng_step": 120, "basic_parry": 120},
            enabled={"blade": "tianfeng_blade", "parry": "tianfeng_blade", "force": "guyan_force", "dodge": "zhufeng_step"},
            inventory={"kuangdao_5_fierce": 1, "tianfeng_cloak": 1, "xin_key": 1},
            weapon="kuangdao_5_fierce", armor="tianfeng_cloak",
            hp=4200, max_hp=4200, neili=3200, max_neili=3200,
        ).player
        rec2 = Recorder("kuangdao_ch6_clash", "kuangdao", p2, 29)
        g2 = rec2.start(KUANGDAO)
        for cmd in ["北", "北", "问 顾清晏 拦路", "答 1"]:
            g2.do(cmd)
        for _ in range(6):
            g2.tick()

        # 3. Random exploration across kuangdao starting stages
        starts = {
            "p0": lambda: kd_game(),
            "ch1": lambda: kd_game(room="ch1_market", flags=["p0_got_blade", "p0_done"],
                                   inventory={"kuangdao_1": 1}, weapon="kuangdao_1",
                                   skills={"basic_blade": 30, "shaxing_blade": 28, "basic_force": 28},
                                   enabled={"blade": "shaxing_blade"}),
            "mid-xiyu": lambda: kd_game(room="ch2_bazaar", flags=["ch1_done", "ch1_forged_2"],
                                        inventory={"kuangdao_2_swift": 1}, weapon="kuangdao_2_swift",
                                        skills={"basic_blade": 60, "hengsha_blade": 58, "basic_force": 55},
                                        enabled={"blade": "hengsha_blade"}, hp=1200, max_hp=1200),
            "ch5-changan": lambda: kd_game(room="ch5_baima_tavern", flags=["ch1_done", "ch2_done", "ch3_done", "ch4_done"],
                                           vars={"foes_slain": 3}, inventory={"kuangdao_4_steady": 1}, weapon="kuangdao_4_steady",
                                           skills={"basic_blade": 95, "liesha_blade": 92, "basic_force": 90},
                                           enabled={"blade": "liesha_blade"}, hp=2400, max_hp=2400),
        }
        traces = [rec1.finish(), rec2.finish(),
                  *[monkey_trace(f"kuangdao {name} seed {seed}", KUANGDAO, "kuangdao", start().player, seed, 500)
                    for name, start in starts.items() for seed in (1, 2)]]
        self.replay(traces)

    def test_changye_story_and_random_match_js(self):
        # 1. Ch1 twists + Ch5 Xie Yun awakening weak spots + Ch8 Yongye triple weak spots
        p1 = cy_game(
            room="ch5_chain_gate",
            flags=["ch4_done", "ch5_xuqing_known", "ch5_xuqing_asked", "ch5_got_xuqing_relics", "ch5_got_plum_tassel"],
            inventory={"charred_wood_tag": 1, "xuqing_notes": 1, "broken_mirror": 1, "plum_sword_tassel": 1,
                       "qingping_jian": 1, "snow_cloak": 1, "xumi_dan": 4},
            weapon="qingping_jian", armor="snow_cloak",
            skills={"basic_sword": 92, "qingping_sword": 90, "basic_force": 92, "hansui_force": 90,
                    "basic_dodge": 90, "yedu_step": 88, "basic_parry": 90},
            enabled={"sword": "qingping_sword", "force": "hansui_force", "dodge": "yedu_step", "parry": "qingping_sword"},
        ).player
        p1.hp = p1.max_hp
        p1.neili = p1.max_neili
        rec1 = Recorder("changye_xieyun", "changye", p1, 31)
        g1 = rec1.start(CHANGYE)
        for cmd in ["南", "杀 谢云", "绝招"]:
            g1.do(cmd)
        for _ in range(5):
            g1.tick()

        # 2. Ch6 demonic manual stock=1 + Ch7 Hu Si paid forging (Topic.cost)
        p2 = cy_game(room="ch6_stone_hut", flags=["ch5_done"], money=6000, pot=400,
                     skills={"basic_force": 50}).player
        rec2 = Recorder("changye_ch6_manual", "changye", p2, 37)
        g2 = rec2.start(CHANGYE)
        for cmd in ["问 江渡老商 孤本", "买 九幽玄阴经孤本", "研读 九幽玄阴经孤本", "买 九幽玄阴经孤本"]:
            g2.do(cmd)

        p3 = cy_game(room="ch7_camp_ally", flags=["ch6_done", "ch7_entered"],
                     inventory={"snow_rubbing": 1}, money=3000).player
        rec3 = Recorder("changye_husi_fees", "changye", p3, 41)
        g3 = rec3.start(CHANGYE)
        for cmd in ["问 胡四 战袍", "问 胡四 降魔杖", "问 胡四 战袍"]:
            g3.do(cmd)

        # 3. Random exploration across changye stages
        starts = {
            "ch1": lambda: cy_game(),
            "ch2": lambda: cy_game(room="ch2_hill_entry", flags=["ch1_done"],
                                   inventory={"rusty_sword": 1, "travel_vest": 1}, weapon="rusty_sword", armor="travel_vest",
                                   skills={"basic_sword": 30, "canfeng_sword": 28, "basic_force": 28},
                                   enabled={"sword": "canfeng_sword"}),
            "ch6": lambda: cy_game(room="ch6_stele_bank", flags=["ch5_done"],
                                   inventory={"wushuang_sword_wp": 1, "snow_cloak": 1}, weapon="wushuang_sword_wp", armor="snow_cloak",
                                   skills={"basic_sword": 95, "wushuang_sword": 92, "basic_force": 92},
                                   enabled={"sword": "wushuang_sword"}),
        }
        traces = [rec1.finish(), rec2.finish(), rec3.finish(),
                  *[monkey_trace(f"changye {name} seed {seed}", CHANGYE, "changye", start().player, seed, 500)
                    for name, start in starts.items() for seed in (1, 2)]]
        self.replay(traces)

    def test_web_pages_have_required_elements_and_art(self):
        web_dir = REPLAY.parent.parent
        app_js = (web_dir / "js" / "ui" / "app.js").read_text(encoding="utf-8")
        required_ids = set(re.findall(r'\$\("#([a-zA-Z0-9_-]+)"\)', app_js))
        self.assertTrue(required_ids)

        for name, world in (("duanfu", DUANFU), ("fuxue", FUXUE), ("kuangdao", KUANGDAO), ("changye", CHANGYE)):
            page_dir = web_dir / name
            html = (page_dir / "index.html").read_text(encoding="utf-8")
            present_ids = set(re.findall(r'\bid="([^"]+)"', html))
            self.assertEqual(required_ids - present_ids, set(), f"{name}/index.html missing required ids")

            m = re.search(r"art:\s*\{(.*?)\}", html, re.S)
            self.assertIsNotNone(m, f"{name}/index.html missing art map")
            art = dict(re.findall(r'([\w\u4e00-\u9fff]+):\s*"([^"]+)"', m.group(1)))
            areas = {r.area for r in world.rooms.values() if r.area}
            self.assertEqual(areas - set(art), set(), f"{name}/index.html missing art for areas")
            for img in set(art.values()) | {"cover"}:
                self.assertTrue((page_dir / "img" / f"{img}.webp").is_file(), f"{name}/img/{img}.webp missing")
            # PWA manifest & icons
            self.assertIn('rel="manifest"', html, f"{name}/index.html missing manifest link")
            manifest = json.loads((page_dir / "manifest.webmanifest").read_text(encoding="utf-8"))
            self.assertEqual(manifest.get("display"), "standalone")
            for icon in manifest.get("icons", []):
                self.assertTrue((page_dir / icon["src"]).is_file(), f"{name}/{icon['src']} missing")

        # Root PWA files & service worker syntax
        root_manifest = json.loads((web_dir / "manifest.webmanifest").read_text(encoding="utf-8"))
        for icon in root_manifest.get("icons", []):
            self.assertTrue((web_dir / icon["src"]).is_file(), f"web/{icon['src']} missing")
        sw = web_dir / "sw.js"
        self.assertTrue(sw.is_file(), "web/sw.js missing")
        r = subprocess.run([NODE, "--check", str(sw)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


def _js_randoms(seed: int, n: int) -> list[float]:
    code = (f"import {{ Rng }} from '{REPLAY.parent.parent / 'js' / 'engine' / 'py.js'}';"
            f"const r = new Rng({seed}); console.log(JSON.stringify(Array.from({{length: {n}}}, () => r.random())));")
    out = subprocess.run([NODE, "--input-type=module", "-e", code], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


if __name__ == "__main__":
    unittest.main()
