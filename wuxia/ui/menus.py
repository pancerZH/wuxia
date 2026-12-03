"""Click menus built from game state. Every choice ends up as an ordinary command string."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from rich.cells import cell_len
from textual.markup import escape

from ..engine import Game
from ..engine.combat import usable_performs
from ..engine.game import item_brief, stock_left
from ..engine.save import SAVE_SLOTS, played_label, slot_path, slot_summary
from ..engine.loader import TRAITS
from ..engine.model import Apply, Effect, Perform, World
from ..engine.skills import eff, need_for, training_speed


@dataclass
class Option:
    label: str
    command: str = ""
    submenu: Callable[[], "Menu | None"] | None = None
    stay: bool = False          # keep the menu open and redraw it after running
    variant: str = "default"


@dataclass
class Menu:
    title: str
    body: str = ""              # markup; may contain [@click=screen.run('...')] links
    options: list[Option] = field(default_factory=list)


def link(action: str, label: str) -> str:
    return f"[@click={action}]{escape(label)}[/]"


def run(command: str, label: str) -> str:
    """A link that runs a command and keeps the menu open."""
    return f"[@click=screen.run('{command}')][b] {escape(label)} [/b][/]"


def pad(text: str, width: int) -> str:
    return text + " " * max(0, width - cell_len(text))


def traits_text(traits: dict[str, float]) -> str:
    return "；".join(TRAITS[k](v) for k, v in traits.items())


def grade_label(w: World, grade: int) -> str:
    g = w.grades[grade]
    return f"[{g.color}]{escape(g.name)}[/]" if g.color else escape(g.name)


def apply_text(w: World, applies: list[Apply], when: str) -> str:
    """e.g. 命中时 35% 几率令对手「破绽」+1 层"""
    return "；".join(f"{when}{f' {x.chance:.0%} 几率' if x.chance < 1 else ''}令{'自身' if x.on_self else '对手'}"
                    f"「{w.effects[x.effect].name}」+{x.stacks} 层" for x in applies)


def effect_text(e: Effect) -> str:
    per = ([f"每回合气血 -{e.dot}"] if e.dot else []) + [traits_text({k: v}) for k, v in e.traits.items()]
    return f"「{e.name}」每层{'，'.join(per)}；最多 {e.max} 层，叠上后持续 {e.rounds} 回合"


def perform_text(w: World, pf: Perform) -> str:
    parts = [f"内力 {pf.cost}" if pf.cost else "不耗内力", f"冷却 {pf.cooldown} 回合"]
    if pf.self_only:
        effects = [e for e in (
            f"气血 +{pf.heal_pct}%" if pf.heal_pct else "",
            f"内力 +{pf.neili_pct}%" if pf.neili_pct else "",
            "疗伤" if pf.heal else "",
            "解除晕眩和一切负面状态" if pf.cleanse else "",
        ) if e]
        if effects:
            parts.append("对自己使用：" + "、".join(effects))
    else:
        parts.append(f"连击 {pf.hits} 次（每次 {pf.mult:g} 倍）" if pf.hits > 1 else f"威力 {pf.mult:g} 倍")
        if pf.scale_effect and pf.scale_mult:
            ef_name = w.effects[pf.scale_effect].name
            verb = "消耗" if pf.consume_effect else "每层"
            parts.append(f"{verb}「{ef_name}」每层威力 +{pf.scale_mult:g} 倍" if pf.consume_effect
                         else f"每层「{ef_name}」威力 +{pf.scale_mult:g} 倍")
        if pf.stun:
            parts.append(f"令对手晕眩 {pf.stun} 回合")
    if pf.apply:
        parts.append(apply_text(w, pf.apply, "施展后"))
    return "，".join(parts)


def _here(g: Game, iid: str):
    """The NPC behind a menu, while it is still here to talk to (it may have left)."""
    m = g.mobs.get(iid)
    return m if m is not None and m.room == g.player.room and g.present(m) else None


def npc_menu(g: Game, iid: str) -> Menu | None:
    if (m := _here(g, iid)) is None:
        return None
    n = m.npc
    opts = []
    if n.talk:
        opts.append(Option("交谈", f"talk {iid}", stay=True))
    if g.topics(m):
        opts.append(Option("打听…", submenu=lambda: ask_menu(g, iid)))
    if n.sells:
        opts.append(Option("买卖…", submenu=lambda: shop_menu(g, iid)))
    if n.teaches and g.check(n.teach_need):
        opts.append(Option("学艺…", submenu=lambda: learn_menu(g, iid)))
    if n.master and g.player.sect != n.sect:
        opts.append(Option("拜师", f"apprentice {iid}", variant="primary"))
    if n.can_fight:
        opts.append(Option("动手", f"kill {iid}", variant="error"))
    return Menu(m.name, escape(g.describe_mob(m)), opts)


def ask_menu(g: Game, iid: str) -> Menu | None:
    if (m := _here(g, iid)) is None:
        return None
    replies = g.replies() if g.choice and g.choice[0] == "mob" and g.choice[1] == iid else []
    opts = [Option(f"答「{r.label}」", f"reply {i}", stay=True, variant="warning")
            for i, r in enumerate(replies, 1)]
    opts += [Option(f"问「{topic}」", f"ask {iid} {topic}", stay=True) for topic in g.topics(m)]
    if m.npc.teaches and g.check(m.npc.teach_need):
        opts.append(Option("学艺…", submenu=lambda: learn_menu(g, iid), variant="primary"))
    body = f"{m.name}在等你回答。" if replies else "想打听些什么？回答会显示在下面。"
    return Menu(f"向{m.name}打听", body, opts)


def shop_menu(g: Game, iid: str) -> Menu | None:
    if (m := _here(g, iid)) is None:
        return None
    w, p = g.world, g.player
    lines = [f"你身上有 [b]{p.money}[/b] 两银子。", "", "[b]买[/b]"]
    for item_id in m.npc.sells:
        it = w.items[item_id]
        left = stock_left(p, m.npc, item_id)
        if left == 0:
            actions = "[dim]（已售罄）[/]"
        elif it.kind == "book" and item_id in p.inventory:
            actions = "[dim]（已有）[/]"
        elif left is not None:
            actions = f"{run(f'buy {iid} {item_id}', '买')} [dim]（余 {left}）[/]"
        elif it.kind in ("weapon", "armor", "book"):
            actions = run(f"buy {iid} {item_id}", "买")
        else:
            actions = f"{run(f'buy {iid} {item_id}', '买 1')} {run(f'buy {iid} {item_id} 5', '买 5')}"
        lines.append(f"  {pad(escape(it.name), 12)}{it.value:>4} 两  {actions}")
        if (brief := item_brief(w, it)):
            lock = " · 眼下火候未到" if it.kind == "book" and it.need and not g.check(it.need) else ""
            lines.append(f"    [dim]{escape(brief + lock)}[/]")
    sellable = [(w.items[i], n) for i, n in p.inventory.items() if w.items[i].value and not w.items[i].unique]
    lines += ["", "[b]卖[/b]"] + (
        [f"  {pad(escape(it.name) + f' ×{n}', 12)}{max(1, it.value // 2):>4} 两  "
         f"{run(f'sell {iid} {it.id}', '卖 1')} {run(f'sell {iid} {it.id} {n}', '全卖')}"
         for it, n in sellable] or ["  （没有能卖的东西）"])
    return Menu(f"{m.name}的买卖", "\n".join(lines))


def learn_menu(g: Game, iid: str) -> Menu | None:
    if (m := _here(g, iid)) is None:
        return None
    w, p = g.world, g.player
    head = f"潜能 [b]{p.pot}[/b]　精神 [b]{p.jing}/{p.max_jing}[/b]　银两 [b]{p.money}[/b]"
    if m.npc.price:
        head += f"　学费每次 {m.npc.price} 两"
    lines = [head, ""]
    for sid in m.npc.teaches:
        s = w.skills[sid]
        mine, theirs = p.skills.get(sid, 0), m.skills.get(sid, 0)
        if g.check(m.npc.teach_needs.get(sid, [])):
            learning_here = g.training == ("learn", sid) and (not g.train_teacher or g.train_teacher == iid)
            auto = run("stop", "停止挂机") if learning_here else run(f"learn {iid} {sid} auto", "挂机学")
            speed = f" [dim]（时间加速 {training_speed(g)}倍速）[/]" if learning_here else ""
            actions = f"{run(f'learn {iid} {sid} 1', '学 1 次')} {run(f'learn {iid} {sid} 10', '学 10 次')} {auto}{speed}"
        else:
            actions = f"[dim]（未达传授条件）[/] {run(f'learn {iid} {sid} 1', '请教')}"
        lines.append(f"{pad(escape(s.name), 10)} {mine:>3} / {theirs:<3} 级  {actions}")
    return Menu(f"向{m.name}学艺", "\n".join(lines))


def ground_menu(g: Game, item_id: str) -> Menu | None:
    if not g.ground_here().get(item_id):
        return None
    it = g.world.items[item_id]
    return Menu(it.name, escape(g.describe_item(it)), [Option("捡起来", f"get {item_id}", variant="primary")])


def prop_menu(g: Game, prop_id: str) -> Menu | None:
    pr = next((x for x in g.props_here() if x.id == prop_id), None)
    if pr is None:
        return None
    ref = f"{g.player.room}:{pr.id}"
    replies = g.replies() if g.choice and g.choice[0] == "prop" and g.choice[1] == ref else []
    opts = [Option(f"答「{r.label}」", f"reply {i}", stay=True, variant="warning")
            for i, r in enumerate(replies, 1)]
    opts += [Option(verb, f"inspect {pr.id} {verb}", stay=True) for verb in g.prop_verbs(pr)]
    return Menu(pr.name, escape(pr.desc), opts)


def item_menu(g: Game, item_id: str) -> Menu | None:
    p = g.player
    if not p.inventory.get(item_id):
        return None
    it = g.world.items[item_id]
    opts = []
    if it.kind in ("weapon", "armor"):
        worn = item_id in (p.weapon, p.armor)
        opts.append(Option("卸下" if worn else "装备", f"{'unwield' if worn else 'wield'} {item_id}", stay=True))
    if it.kind == "drug":
        opts.append(Option("服用", f"eat {item_id}", stay=True, variant="success"))
    if it.money:
        opts.append(Option("打开", f"open {item_id}", stay=True, variant="success"))
        if p.inventory[item_id] > 1:
            opts.append(Option("全部打开", f"open {item_id} {p.inventory[item_id]}", stay=True))
    if it.kind == "book":
        if it.need and not g.check(it.need):
            opts.append(Option("翻阅（火候未到）", f"read {item_id} 1", stay=True))
        else:
            opts += [Option("研读 1 遍", f"read {item_id} 1", stay=True),
                     Option("研读 10 遍", f"read {item_id} 10", stay=True)]
            if g.training == ("read", item_id):
                opts.append(Option("停止挂机", "stop", stay=True, variant="warning"))
            else:
                opts.append(Option("挂机研读", f"read {item_id} auto", stay=True, variant="primary"))
    if not it.unique:
        opts.append(Option("丢掉", f"drop {item_id}", variant="error"))
    body = escape(g.describe_item(it)) + f"\n\n你有 {p.inventory[item_id]} 件。"
    if it.kind == "book" and g.training == ("read", item_id):
        body += f"\n[dim]（正在挂机研读 · 时间加速 {training_speed(g)}倍速）[/]"
    return Menu(it.name, body, opts)


def skill_menu(g: Game, skill_id: str) -> Menu | None:
    w, p = g.world, g.player
    if skill_id not in p.skills:
        return None
    s = w.skills[skill_id]
    lv = p.skills[skill_id]
    lines = [f"[b]{grade_label(w, s.grade)}[/b]　{lv} 级　进度 {p.points.get(skill_id, 0)}/{need_for(w, s, lv)}　"
             f"类型：{'、'.join(w.skill_types[t] for t in s.types)}", escape(s.desc)]
    if "force" in s.types and not s.basic:
        lines.append(f"每级气血上限 +{s.growth.get('hp', 6)}、内力上限 +{s.growth.get('neili', 10)}，"
                     f"不激发时只算一半；激发后打坐回复内力是基本内功的 {1 + s.grade} 倍")
    if s.traits or s.on_hit or s.on_hurt:
        lines.append("特效：" + "；".join(x for x in [
            traits_text(s.traits), apply_text(w, s.on_hit, "命中时"), apply_text(w, s.on_hurt, "受击时")
        ] if x) + "。")
    if s.moves:
        lines += ["", "招式：" + "、".join(f"「{escape(mv.name)}」" for mv in s.moves)]
    if s.perform:
        lines.append(f"绝招：「{escape(s.perform.name)}」 {perform_text(w, s.perform)}")
    if s.stages:
        lines.append("")
        for st in s.stages:
            got = lv >= st.level
            head = f"{st.level} 级「{escape(st.name)}」{'（已领悟）' if got else ''}"
            extra = "；".join(x for x in [
                traits_text(st.traits), apply_text(w, st.on_hit, "命中时"), apply_text(w, st.on_hurt, "受击时")
            ] if x)
            body = escape(st.desc) + (f"（{extra}）" if extra else "")
            lines.append(f"[b]{head}[/b]　{body}" if got else f"[dim]{head}　{body}[/]")
    applies = [*s.on_hit, *s.on_hurt, *(x for st in s.stages for x in (*st.on_hit, *st.on_hurt)),
               *(s.perform.apply if s.perform else [])]
    extra_effs = [s.perform.scale_effect] if s.perform and s.perform.scale_effect else []
    if (effects := dict.fromkeys([*(x.effect for x in applies), *extra_effs])):
        lines += ["", *(f"[dim]{escape(effect_text(w.effects[e]))}[/]" for e in effects)]
    opts = []
    if not s.basic:
        for t in s.types:
            if p.enabled.get(t) == skill_id:
                opts.append(Option(f"取消激发为{w.skill_types[t]}", f"enable {t} none", stay=True))
            else:
                opts.append(Option(f"激发为{w.skill_types[t]}", f"enable {t} {skill_id}", stay=True, variant="primary"))
        if skill_id in p.enabled.values():
            opts += [Option("练习 1 遍", f"practice {skill_id} 1", stay=True),
                     Option("练习 10 遍", f"practice {skill_id} 10", stay=True)]
            if g.training == ("practice", skill_id):
                opts.append(Option("停止挂机", "stop", stay=True, variant="warning"))
            else:
                opts.append(Option("挂机练习", f"practice {skill_id} auto", stay=True, variant="primary"))
        if s.perform and s.perform.self_only and skill_id in p.enabled.values():
            opts.append(Option(f"施展「{s.perform.name}」", f"perform {skill_id}", stay=True, variant="success"))
    if g.training == ("practice", skill_id):
        lines += ["", f"[dim]（正在挂机练习 · 时间加速 {training_speed(g)}倍速）[/]"]
    return Menu(s.name, "\n".join(lines), opts)


def perform_menu(g: Game) -> Menu:
    p = g.player
    opts = []
    for s in usable_performs(g):
        pf = s.perform
        cd = p.cooldowns.get(s.id)
        state = f"冷却 {cd} 回合" if cd else f"内力 {pf.cost}"
        opts.append(Option(f"{pf.name}（{state}）", f"perform {s.id}", variant="warning"))
    return Menu("施展绝招", "" if opts else "你现在没有可以施展的绝招。", opts)


def travel_menu(g: Game) -> Menu:
    """The places already visited, by area; clicking one walks there."""
    w, p = g.world, g.player
    areas: dict[str, list[str]] = {}
    for r in w.rooms.values():                 # in the order the world lists them
        if r.id in p.visited:
            here = r.id == p.room
            areas.setdefault(r.area or "别处", []).append(
                f"[reverse] {escape(r.name)} [/]" if here
                else f"[@click=screen.leave('goto {r.id}')][b] {escape(r.name)} [/b][/]")
    lines = ["点一个去过的地方，一路走过去；路上有人动手就停下。", ""]
    lines += [f"[dim]{escape(area)}[/]\n" + " ".join(names) for area, names in areas.items()]
    return Menu("去往", "\n".join(lines))


def drug_menu(g: Game) -> Menu:
    w, p = g.world, g.player
    drugs = [(w.items[i], n) for i, n in p.inventory.items() if w.items[i].kind == "drug"]
    return Menu("服药", "" if drugs else "你身上没有药。",
                [Option(f"{it.name} ×{n}", f"eat {it.id}", variant="success") for it, n in drugs])


def save_menu(g: Game) -> Menu:
    """Manual save/load slots (1..SAVE_SLOTS) alongside automatic saving."""
    if g.save_path is None:
        return Menu("存/读档", "没有设置存档位置。")
    lines = [
        f"当前：[b]{escape(g.player.name)}[/b] · {escape(g.room.name)} · {played_label(g.player.played)}  "
        f"{run('save', '快速存档')}",
        "[dim]重要抉择前可先存入手动存档位，随时读取体验不同路线与结局。[/]",
        "",
    ]
    for slot in range(1, SAVE_SLOTS + 1):
        info = slot_summary(slot_path(g.save_path, slot), g.world)
        save_btn = run(f"save {slot}", "存入")
        if info:
            load_btn = f"[@click=screen.leave('load {slot}')][b]读取[/b][/]"
            del_btn = f"[@click=app.delete_slot({slot})][b] 删除 [/b][/]"
            lines.append(f"[b]存档位 {slot}[/b]  {escape(info)}  {save_btn} {load_btn} {del_btn}")
        else:
            lines.append(f"[b]存档位 {slot}[/b]  [dim]（空）[/]  {save_btn}")
    return Menu("存/读档", "\n".join(lines))


def type_summary(g: Game) -> str:
    w, p = g.world, g.player
    return "　".join(f"{label}{eff(w, p, t)}" for t, label in w.skill_types.items())
