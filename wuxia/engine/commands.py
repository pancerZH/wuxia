"""Command registry and parser. Handlers live in game.py, skills.py and combat.py."""

from __future__ import annotations

from typing import Callable

from .model import DIRECTIONS

COMMANDS: dict[str, Callable] = {}   # canonical verb -> handler(game, args)
ALIASES: dict[str, str] = {}         # any spelling -> canonical verb
PASSIVE: set[str] = set()            # verbs that do not interrupt meditation
HELP: list[tuple[str, str]] = []     # (spellings, description) for the help command

DIR_ALIASES = {d: d for d in DIRECTIONS} | {label: d for d, label in DIRECTIONS.items()} | {
    "n": "north", "s": "south", "e": "east", "w": "west", "u": "up", "d": "down",
    "ne": "northeast", "nw": "northwest", "se": "southeast", "sw": "southwest",
    "进": "enter", "出": "out",
}


def command(*names: str, help: str = "", passive: bool = False):
    def deco(fn):
        verb = names[0]
        COMMANDS[verb] = fn
        for n in names:
            ALIASES[n] = verb
        if passive:
            PASSIVE.add(verb)
        if help:
            HELP.append((" / ".join(names), help))
        return fn
    return deco


def parse(line: str) -> tuple[str | None, list[str]]:
    words = line.split()
    if not words:
        return None, []
    head, args = words[0], words[1:]
    if head.lower() in DIR_ALIASES and not args:
        return "go", [DIR_ALIASES[head.lower()]]
    if (verb := ALIASES.get(head.lower())):
        return verb, args
    # Chinese verbs may be typed without a space: "学基本剑法" -> "学" + "基本剑法".
    for alias in sorted(ALIASES, key=len, reverse=True):
        if not alias.isascii() and head.startswith(alias):
            return ALIASES[alias], [head[len(alias):], *args]
    return None, args


def split_count(args: list[str], limit: int = 50) -> tuple[int, list[str]]:
    """Split a trailing repeat count off the arguments: ["铁剑", "3"] -> (3, ["铁剑"])."""
    if len(args) > 1 and args[-1].isdigit():
        return max(1, min(limit, int(args[-1]))), args[:-1]
    return 1, args
