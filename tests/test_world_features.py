"""Room object interactions (Prop), numeric/counter conditions, and loading an independent world pack."""

import asyncio
import json
import random
import tempfile
import unittest
from pathlib import Path

from textual.widgets import Button

from wuxia.engine import Game, WorldError, load_world, new_player
from wuxia.engine.save import load_player, save_player
from wuxia.ui.app import WuxiaApp
from wuxia.ui.screens import MenuScreen
from wuxia.ui.widgets import SkillsView, StatusPanel

from .helpers import texts
from .test_ui import SIZE, button, find_link, until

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


if __name__ == "__main__":
    unittest.main()
