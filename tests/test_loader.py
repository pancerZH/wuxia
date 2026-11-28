import shutil
import tempfile
import unittest
from pathlib import Path

from wuxia.engine import WorldError, load_world
from wuxia.engine.loader import WORLDS_DIR, check_world

from .helpers import WORLD


class LoaderTest(unittest.TestCase):
    def test_bundled_world_is_consistent(self):
        self.assertEqual(check_world(WORLD), [])
        self.assertEqual(len(WORLD.rooms), 40)
        self.assertEqual(WORLD.basics["sword"], "basic_sword")

    def test_dangling_references_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "broken"
            shutil.copytree(WORLDS_DIR / "yunxiu", folder)
            rooms = folder / "rooms.toml"
            rooms.write_text(rooms.read_text(encoding="utf-8").replace(
                'exits = { east = "street_w" }', 'exits = { east = "nowhere", sideways = "inn" }'), encoding="utf-8")
            npcs = folder / "npcs.toml"
            npcs.write_text(npcs.read_text(encoding="utf-8") + '\n[ghost]\nname = "鬼"\nhaunts = 1\n', encoding="utf-8")
            with self.assertRaises(WorldError) as ctx:
                load_world(str(folder))
        problems = "\n".join(ctx.exception.problems)
        self.assertIn("unknown exit room 'nowhere'", problems)
        self.assertIn("unknown direction 'sideways'", problems)
        self.assertIn("NPC ghost", problems)


if __name__ == "__main__":
    unittest.main()
