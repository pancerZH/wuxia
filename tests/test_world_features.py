"""Room object interactions (Prop), numeric/counter conditions, and loading an independent world pack."""

import asyncio
import json
import random
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from textual.widgets import Button

from tools.build_web import export
from wuxia.engine import Game, WorldError, load_world, new_player
from wuxia.engine.save import load_player, save_player
from wuxia.ui.app import WuxiaApp
from wuxia.ui.menus import item_menu, learn_menu
from wuxia.ui.screens import MenuScreen
from wuxia.ui.widgets import SkillsView, StatusPanel

from .helpers import texts
from .test_ui import SIZE, button, find_link, until
from .webdiff import Recorder

WORLD_TOML = """
name = "孤山试剑"
intro = "孤山雪夜，一盏孤灯。"
start = "courtyard"
respawn = "courtyard"
start_money = 30
start_items = ["iron_key"]

[skill_types]
unarmed = "拳脚"
force = "内功"
dodge = "轻功"
parry = "招架"

[vars]
chivalry = "侠义"

[events.snow_omen]
room = "secret_room"
sets = ["entered_secret"]
changes = { chivalry = 2 }
text = "密室里的长明灯无风自动。"
"""

SKILLS_TOML = """
[basic_unarmed]
name = "基本拳脚"
types = ["unarmed"]
basic = true
moves = [{ name = "直拳", text = "$N一拳打向$n的$l", power = 10 }]

[basic_force]
name = "基本内功"
types = ["force"]
basic = true

[basic_dodge]
name = "基本轻功"
types = ["dodge"]
basic = true

[basic_parry]
name = "基本招架"
types = ["parry"]
basic = true
"""

ITEMS_TOML = """
[iron_key]
name = "铜钥匙"
kind = "misc"
desc = "一把生锈的铜钥匙。"
unique = true

[jade_seal]
name = "玉印"
kind = "misc"
desc = "刻着古篆的玉印。"
unique = true
"""

NPCS_TOML = """
[elder]
name = "守山人"
desc = "一个披着蓑衣的老人。"
talk = ["雪越下越大了。"]

[[elder.ask."侠义"]]
need = ["var:chivalry>=2"]
text = "你行得正，老夫信你。"

[[elder.ask."侠义"]]
text = "先做件像样的事再说。"

[[elder.ask."考校"]]
need = ["skill:basic_unarmed>=10", "money>=20"]
changes = { favor = 1 }
text = "根基不错，也带了盘缠。"

[[elder.ask."考校"]]
text = "还差些火候。"

[[elder.ask."好感"]]
need = ["var:favor>=1"]
text = "老夫看你顺眼。"

[[elder.ask."抉择"]]
text = "路边有个冻僵的过客，你管不管？"

[[elder.ask."抉择".replies]]
label = "救他。"
changes = { chivalry = 1, favor = 1 }
text = "好心肠。"

[[elder.ask."抉择".replies]]
label = "不管。"
changes = { chivalry = -1 }
text = "江湖人，各扫门前雪。"
"""

ROOMS_TOML = """
[courtyard]
name = "雪院"
area = "孤山"
desc = "一座积满白雪的小院，墙边立着一块石碑，屋檐下放着一只铁匣。"
exits = { north = "secret_room" }
npcs = ["elder"]
locks = { north = { need = ["stone_moved"], text = "北边是整面青石墙，没有门。" } }

[[courtyard.objects]]
id = "stele"
name = "青石碑"
desc = "石碑半埋在雪里，似乎能推动。"

[[courtyard.objects.actions."推动"]]
need = ["attr:str>=20"]
sets = ["stone_moved"]
text = "你双掌抵住石碑一推，青石缓缓移开，露出北边的暗道！"

[[courtyard.objects.actions."推动"]]
text = "你使足了力气，石碑纹丝不动。"

[[courtyard.objects]]
id = "casket"
name = "铁匣"
desc = "一只沉甸甸的铁匣，挂着一把铜锁。"
away = ["casket_done"]

[[courtyard.objects.actions."打开"]]
need = ["has:iron_key"]
takes = ["iron_key"]
text = "咔哒一声，铜锁开了。匣里放着一枚玉印，你打算怎么办？"

[[courtyard.objects.actions."打开".replies]]
label = "收下玉印。"
sets = ["casket_done"]
gives = ["jade_seal"]
changes = { chivalry = -1 }
text = "你把玉印揣进怀里，铁匣啪地合上滑进了地缝。"

[[courtyard.objects.actions."打开".replies]]
label = "合上不取。"
sets = ["casket_done"]
changes = { chivalry = 2 }
text = "你不动声色地把铁匣合上，任它沉回暗格。"

[[courtyard.objects.actions."打开"]]
text = "铁匣锁着，没有钥匙打不开。"

[secret_room]
name = "暗室"
area = "孤山"
desc = "石碑后的一间小小石室。"
exits = { south = "courtyard" }
"""


def write_world(folder: Path, **overrides: str) -> Path:
    files = {
        "world.toml": WORLD_TOML,
        "skills.toml": SKILLS_TOML,
        "items.toml": ITEMS_TOML,
        "npcs.toml": NPCS_TOML,
        "rooms.toml": ROOMS_TOML,
    }
    files.update(overrides)
    for name, content in files.items():
        (folder / name).write_text(content, encoding="utf-8")
    return folder


class NumericConditionAndPropTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.world = load_world(str(write_world(Path(self.tmp.name))))

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, **kw) -> Game:
        attrs = kw.pop("attrs", {"str": 15, "con": 15, "dex": 15, "int": 15})
        p = new_player(self.world, "过客", attrs)
        for k, v in kw.items():
            setattr(p, k, v)
        return Game(self.world, p, random.Random(0))

    def test_attr_check_and_prop_unlock_exit(self):
        g = self.make(attrs={"str": 16, "con": 15, "dex": 15, "int": 15})
        self.assertIn("景物：青石碑、铁匣", texts(g.do("看")))
        self.assertIn("石碑半埋在雪里", texts(g.do("看 青石碑")))
        self.assertIn("纹丝不动", texts(g.do("调查 青石碑")))        # single action runs directly
        self.assertNotIn("stone_moved", g.player.flags)
        # Attribute growth from basic skill counts toward attr:str>=20 (16 + 40 // 10 = 20)
        g.player.skills["basic_unarmed"] = 40
        out = texts(g.do("调查 青石碑 推动"))
        self.assertIn("露出北边的暗道", out)
        self.assertIn("stone_moved", g.player.flags)
        out = texts(g.do("北"))
        self.assertEqual(g.player.room, "secret_room")
        self.assertIn("你的侠义增加了 2 点", out)
        self.assertEqual(g.player.vars["chivalry"], 2)

    def test_prop_takes_item_opens_replies_and_away_hides_it(self):
        g = self.make()
        out = texts(g.do("调查 铁匣 打开"))
        self.assertIn("你用上了铜钥匙", out)
        self.assertNotIn("iron_key", g.player.inventory)
        self.assertEqual([r.label for r in g.replies()], ["收下玉印。", "合上不取。"])
        out = texts(g.do("答 2"))
        self.assertIn("你的侠义增加了 2 点", out)
        self.assertEqual(g.player.vars["chivalry"], 2)
        self.assertNotIn("jade_seal", g.player.inventory)
        self.assertNotIn("casket", [pr.id for pr in g.props_here()])   # hidden by away=["casket_done"]

    def test_numeric_conditions_and_named_vs_hidden_vars(self):
        g = self.make(skills={"basic_unarmed": 5}, money=10)
        self.assertIn("先做件像样的事", texts(g.do("问 守山人 侠义")))
        self.assertIn("还差些火候", texts(g.do("问 守山人 考校")))
        g.player.skills["basic_unarmed"] = 10
        g.player.money = 25
        out = texts(g.do("问 守山人 考校"))
        self.assertIn("根基不错", out)
        self.assertNotIn("favor", out)                                # hidden var stays silent
        self.assertEqual(g.player.vars["favor"], 1)
        self.assertIn("看你顺眼", texts(g.do("问 守山人 好感")))
        g.do("问 守山人 抉择")
        out = texts(g.do("答 1"))
        self.assertIn("你的侠义增加了 1 点", out)
        g.do("问 守山人 抉择")
        out = texts(g.do("答 2"))
        self.assertIn("你的侠义减少了 1 点", out)
        self.assertEqual(g.player.vars["chivalry"], 0)
        self.assertIn("侠义 0", texts(g.do("状态")))

    def test_vars_round_trip_in_save_and_old_saves_load_cleanly(self):
        g = self.make(vars={"chivalry": 3, "favor": -2})
        path = Path(self.tmp.name) / "save.json"
        save_player(g.player, path)
        loaded = load_player(path)
        self.assertEqual(loaded.vars, {"chivalry": 3, "favor": -2})
        # Simulate an older save without a "vars" key
        raw = json.loads(path.read_text(encoding="utf-8"))
        del raw["vars"]
        path.write_text(json.dumps(raw), encoding="utf-8")
        self.assertEqual(load_player(path).vars, {})


class LoaderValidationTest(unittest.TestCase):
    def test_invalid_numeric_conditions_and_duplicate_objects_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad_npcs = NPCS_TOML + """
[[elder.ask."错条件"]]
need = ["var:never_set>=1", "attr:luck>=5", "money>=abc", "attr:str"]
text = "不该通过。"
"""
            bad_rooms = ROOMS_TOML + """
[[courtyard.objects]]
id = "stele"
name = "重名碑"
"""
            write_world(Path(tmp), **{"npcs.toml": bad_npcs, "rooms.toml": bad_rooms})
            with self.assertRaises(WorldError) as ctx:
                load_world(tmp)
        problems = "\n".join(ctx.exception.problems)
        self.assertIn("var 'never_set'", problems)
        self.assertIn("unknown attribute in condition 'luck'", problems)
        self.assertIn("non-integer bound", problems)
        self.assertIn("needs a comparison", problems)
        self.assertIn("duplicate object id", problems)


class WorldUITest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        asyncio.get_running_loop().set_debug(False)
        self.tmp = tempfile.TemporaryDirectory()
        self.world = load_world(str(write_world(Path(self.tmp.name))))
        self.save = Path(self.tmp.name) / "ui.save.json"

    async def asyncTearDown(self):
        self.tmp.cleanup()

    async def test_ui_shows_named_vars_generic_empty_skills_and_clickable_props(self):
        p = new_player(self.world, "雪客", {"str": 15, "con": 15, "dex": 15, "int": 15})
        save_player(p, self.save)
        app = WuxiaApp(self.world, self.save, tick=None)
        async with app.run_test(size=SIZE) as pilot:
            # Generic empty-skills hint (no hardcoded 镇远武馆 / 王教头)
            skills_text = str(app.query_one(SkillsView).content)
            self.assertNotIn("王教头", skills_text)
            self.assertIn("基本功夫", skills_text)
            # Named var shown in status panel
            self.assertIn("侠义", str(app.query_one(StatusPanel).content))
            # Click room object -> menu opens -> act -> reply button -> var updates
            pos = find_link(app, "app.prop('casket')")
            self.assertIsNotNone(pos)
            await pilot.click(offset=pos)
            await pilot.pause()
            self.assertIsInstance(app.screen, MenuScreen)
            await pilot.click(button(app.screen, "打开"))
            self.assertTrue(await until(pilot, lambda: any(str(b.label) == "答「收下玉印。」" for b in app.screen.query(Button))))
            await pilot.click(button(app.screen, "答「收下玉印。」"))
            await pilot.pause()
            self.assertIn("jade_seal", app.game.player.inventory)
            self.assertEqual(app.game.player.vars["chivalry"], -1)
            self.assertIn("-1", str(app.query_one(StatusPanel).content))


GATE_WORLD_TOML = WORLD_TOML.replace(
    'chivalry = "侠义"',
    'chivalry = "侠义"\nmerit = "门派功勋"',
) + """
[sects]
qixia = "栖霞剑宗"
other = "外门"
"""

GATE_SKILLS_TOML = SKILLS_TOML + """
[hanxing_palm]
name = "寒星掌"
types = ["unarmed"]
grade = 0
moves = [{ name = "寒星落", text = "$N一掌拍向$n的$l", power = 20 }]

[taisu_force]
name = "太素心经"
types = ["force"]
grade = 0
"""

GATE_ITEMS_TOML = ITEMS_TOML + """
[book_taisu]
name = "太素残卷"
kind = "book"
desc = "字迹苍劲的古绢残卷。"
skill = "taisu_force"
cap = 60
unique = true
need = ["attr:int>=20", "skill:basic_force>=30"]
need_text = "你细看良久，只觉行气法门艰深晦涩，眼下悟性与内功根基皆不足以参悟。"
"""

GATE_NPCS_TOML = NPCS_TOML + """
[sect_master]
name = "林长老"
desc = "栖霞传功长老。"
sect = "qixia"
skills = { basic_unarmed = 50, hanxing_palm = 60 }
teaches = ["basic_unarmed", "hanxing_palm"]

[sect_master.teach_needs]
hanxing_palm = ["var:merit>=10", "skill:basic_unarmed>=20"]

[sect_master.teach_refuse]
hanxing_palm = "寒星掌乃本门二流武学，须先夯实拳脚根基，再立十点功勋方可传你。"

[other_master]
name = "外门教头"
desc = "他派教头。"
sect = "other"
skills = { hanxing_palm = 70 }
teaches = ["hanxing_palm"]

[[sect_master.ask."功勋"]]
changes = { merit = 10 }
text = "你立下大功，老夫记你十点门派功勋。"
"""

GATE_ROOMS_TOML = ROOMS_TOML.replace('npcs = ["elder"]', 'npcs = ["other_master", "sect_master", "elder"]')


class TeachAndBookGatesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = write_world(
            Path(self.tmp.name),
            **{
                "world.toml": GATE_WORLD_TOML,
                "skills.toml": GATE_SKILLS_TOML,
                "items.toml": GATE_ITEMS_TOML,
                "npcs.toml": GATE_NPCS_TOML,
                "rooms.toml": GATE_ROOMS_TOML,
            },
        )
        self.world = load_world(str(self.folder))

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, **kw) -> Game:
        attrs = kw.pop("attrs", {"str": 15, "con": 15, "dex": 15, "int": 15})
        p = new_player(self.world, "试剑者", attrs)
        p.sect = "qixia"
        p.exp = 50000
        p.pot = 200
        for k, v in kw.items():
            setattr(p, k, v)
        return Game(self.world, p, random.Random(0))

    def test_per_skill_teach_needs_refusal_auto_train_and_menu(self):
        g = self.make(skills={"basic_unarmed": 10})
        # Basic skill is freely taught
        out = texts(g.do("学 基本拳脚 1"))
        self.assertIn("请教了 1 次「基本拳脚」", out)
        # Per-skill gate prefers the same-sect master's specific refusal over other_master's sect refusal
        out = texts(g.do("学 寒星掌 1"))
        self.assertIn("须先夯实拳脚根基，再立十点功勋方可传你", out)
        self.assertNotIn("并非本门弟子", out)
        # Auto-learn is also blocked
        out = texts(g.do("学 寒星掌 挂机"))
        self.assertIn("须先夯实拳脚根基", out)
        self.assertIsNone(g.training)
        # Menu shows locked hint for hanxing_palm but normal buttons for basic_unarmed
        master_iid = next(m.iid for m in g.mobs_here() if m.npc.id == "sect_master")
        other_iid = next(m.iid for m in g.mobs_here() if m.npc.id == "other_master")
        menu = learn_menu(g, master_iid)
        self.assertIn("（未达传授条件）", menu.body)
        self.assertIn(f"learn {master_iid} basic_unarmed auto", menu.body)
        self.assertNotIn(f"learn {master_iid} hanxing_palm auto", menu.body)
        # Explicit teacher targeting refuses from that specific teacher instead of picking sect_master
        out = texts(g.do(f"learn {other_iid} hanxing_palm 1"))
        self.assertIn("外门教头摇头道", out)
        self.assertIn("并非本门弟子", out)
        # Satisfy both skill and merit conditions
        g.player.skills["basic_unarmed"] = 20
        g.do("问 林长老 功勋")
        self.assertEqual(g.player.vars["merit"], 10)
        menu = learn_menu(g, master_iid)
        self.assertNotIn("（未达传授条件）", menu.body)
        self.assertIn(f"learn {master_iid} hanxing_palm auto", menu.body)
        out = texts(g.do(f"learn {master_iid} hanxing_palm 1"))
        self.assertIn("请教了 1 次「寒星掌」", out)
        # Auto-learn stops safely if condition is lost mid-training
        g.do(f"learn {master_iid} hanxing_palm auto")
        self.assertEqual(g.training, ("learn", "hanxing_palm"))
        self.assertEqual(g.train_teacher, master_iid)
        g.player.vars["merit"] = 0
        out = texts(g.tick())
        self.assertIn("这里已经没有人能教你「寒星掌」了", out)
        self.assertIsNone(g.training)
        self.assertEqual(g.train_teacher, "")

    def test_book_need_blocks_read_auto_read_and_updates_item_menu(self):
        g = self.make(skills={"basic_force": 15}, attrs={"str": 15, "con": 15, "dex": 15, "int": 18})
        g.add_item("book_taisu")
        # Blocked on normal read and auto read without spending jing or pot
        pot_before, jing_before = g.player.pot, g.player.jing
        out = texts(g.do("研读 太素残卷 1"))
        self.assertIn("眼下悟性与内功根基皆不足以参悟", out)
        self.assertEqual((g.player.pot, g.player.jing), (pot_before, jing_before))
        out = texts(g.do("研读 太素残卷 挂机"))
        self.assertIn("眼下悟性与内功根基皆不足以参悟", out)
        self.assertIsNone(g.training)
        # Item menu shows locked button instead of auto-read
        menu = item_menu(g, "book_taisu")
        self.assertEqual([o.label for o in menu.options], ["翻阅（火候未到）"])
        # Satisfy both int>=20 and basic_force>=30
        g.player.attrs["int"] = 20
        g.player.skills["basic_force"] = 30
        menu = item_menu(g, "book_taisu")
        self.assertIn("挂机研读", [o.label for o in menu.options])
        out = texts(g.do("研读 太素残卷 1"))
        self.assertIn("研读了 1 遍", out)
        self.assertIn("taisu_force", g.player.skills)

    def test_loader_rejects_bad_teach_needs_and_book_need(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad_items = GATE_ITEMS_TOML + """
[bad_misc]
name = "怪石"
kind = "misc"
need = ["var:nope>=1"]
"""
            bad_npcs = GATE_NPCS_TOML + """
[bad_master]
name = "错教头"
desc = "测试错误配置。"
skills = { basic_unarmed = 50 }
teaches = ["basic_unarmed"]

[bad_master.teach_needs]
taisu_force = ["var:never_defined>=1"]

[bad_master.teach_refuse]
no_such_skill = "不存在。"
"""
            write_world(
                Path(tmp),
                **{
                    "world.toml": GATE_WORLD_TOML,
                    "skills.toml": GATE_SKILLS_TOML,
                    "items.toml": bad_items,
                    "npcs.toml": bad_npcs,
                    "rooms.toml": GATE_ROOMS_TOML,
                },
            )
            with self.assertRaises(WorldError) as ctx:
                load_world(tmp)
        problems = "\n".join(ctx.exception.problems)
        self.assertIn("need is only supported on books", problems)
        self.assertIn("var 'nope'", problems)
        self.assertIn("which is not in teaches", problems)
        self.assertIn("var 'never_defined'", problems)
        self.assertIn("unknown skill 'no_such_skill'", problems)

    @unittest.skipUnless(shutil.which("node"), "the web engine checks need node")
    def test_js_engine_matches_python_on_teach_and_book_gates(self):
        data_dir = Path(self.tmp.name) / "webdata"
        export(str(self.folder), data_dir / "gate.json")
        p = new_player(self.world, "试剑者", {"str": 15, "con": 15, "dex": 15, "int": 18})
        p.sect = "qixia"
        p.exp = 50000
        p.pot = 200
        p.skills["basic_unarmed"] = 20
        p.skills["basic_force"] = 30
        p.inventory["book_taisu"] = 1
        rec = Recorder("gate test", "gate", p, 42)
        g = rec.start(self.world)
        for cmd in (
            "学 寒星掌 1",
            "学 寒星掌 挂机",
            "问 林长老 功勋",
            "学 寒星掌 3",
            "学 寒星掌 挂机",
            "研读 太素残卷 1",
            "研读 太素残卷 挂机",
        ):
            g.do(cmd)
            g.tick()
        # Unlock the book by boosting int via state in a second trace
        p2 = new_player(self.world, "试剑者", {"str": 15, "con": 15, "dex": 15, "int": 20})
        p2.sect = "qixia"
        p2.exp = 50000
        p2.pot = 200
        p2.skills["basic_force"] = 30
        p2.inventory["book_taisu"] = 1
        rec2 = Recorder("book unlocked", "gate", p2, 43)
        g2 = rec2.start(self.world)
        for cmd in ("研读 太素残卷 2", "研读 太素残卷 挂机"):
            g2.do(cmd)
            g2.tick()
        g2.do("停")

        files = []
        for i, trace in enumerate((rec.finish(), rec2.finish())):
            path = data_dir / f"trace{i}.json"
            path.write_text(json.dumps(trace, ensure_ascii=False), encoding="utf-8")
            files.append(str(path))
        replay = Path(__file__).resolve().parent.parent / "web" / "test" / "replay.mjs"
        r = subprocess.run([shutil.which("node"), str(replay), "--data", str(data_dir), *files],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout[-4000:] + r.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
