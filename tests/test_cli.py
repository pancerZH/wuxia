import random
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from wuxia import cli
from wuxia.engine import Game
from wuxia.engine.save import load_player
from wuxia.ui.app import WuxiaApp

from .helpers import WORLD, make_game


class CrashSaveTest(unittest.TestCase):
    def test_progress_is_saved_when_the_app_stops_on_an_error(self):
        def crashing_run(app):
            g = make_game(room="pine_forest", exp=123)
            app.game = Game(WORLD, g.player, random.Random(0), app.save_path)
            app._return_code = 1            # what Textual sets after an unhandled exception

        with tempfile.TemporaryDirectory() as tmp:
            save = Path(tmp) / "s.json"
            with mock.patch.object(WuxiaApp, "run", crashing_run), \
                    mock.patch("sys.stderr") as stderr:
                code = cli.main(["--save", str(save)])
            self.assertEqual(code, 1)
            p = load_player(save)
        self.assertEqual((p.room, p.exp), ("pine_forest", 123))
        self.assertIn("已自动保存", "".join(c.args[0] for c in stderr.write.call_args_list))


if __name__ == "__main__":
    unittest.main()
