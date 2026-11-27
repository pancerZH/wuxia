"""Command line: `wuxia` plays, `wuxia check` validates a world pack."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .engine import WorldError, load_world


def default_save(world: str) -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "wuxia" / f"{Path(world).name}.save.json"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="wuxia", description="单机 MUD：用鼠标点着玩的武侠世界。")
    ap.add_argument("command", nargs="?", choices=["play", "check"], default="play",
                    help="play（默认）开始游戏；check 校验世界数据包")
    ap.add_argument("--world", default="yunxiu", help="世界数据包：内置名字或一个文件夹路径")
    ap.add_argument("--save", type=Path, help="存档文件（默认在 ~/.local/share/wuxia/ 下）")
    ap.add_argument("--new", action="store_true", help="不读存档，重新创建角色")
    args = ap.parse_args(argv)

    try:
        world = load_world(args.world)
    except WorldError as e:
        print(f"世界数据有 {len(e.problems)} 处问题：", file=sys.stderr)
        for p in e.problems:
            print("  " + p, file=sys.stderr)
        return 1
    if args.command == "check":
        print(f"{world.name}：{len(world.rooms)} 个房间、{len(world.npcs)} 种人物、"
              f"{len(world.items)} 种物品、{len(world.skills)} 门武功，校验通过。")
        return 0

    from .ui.app import WuxiaApp
    save = args.save or default_save(args.world)
    app = WuxiaApp(world, save, new=args.new)
    try:
        app.run()
    finally:
        app.autosave()          # also when the app stopped on an error
    if app.return_code:
        print(f"游戏出错退出了。进度已自动保存在 {save}，重新运行 wuxia 即可接着玩。", file=sys.stderr)
    return app.return_code or 0


if __name__ == "__main__":
    sys.exit(main())
