"""Small text helpers shared by the command modules."""


def speech(text: str) -> str:
    """Wrap spoken words in 「」, turning quotes inside them into 『』."""
    return "「" + text.replace("「", "『").replace("」", "』") + "」"


def said(name: str, verb: str, text: str) -> str:
    """"顾远山说道：「……」"; an opening （action） moves out of the quotes:
    "（展信细看）……" -> "顾远山展信细看，说道：「……」"."""
    if text.startswith("（") and "）" in text:
        action, text = text[1:].split("）", 1)
        return f"{name}{action}，{verb}：{speech(text)}"
    return f"{name}{verb}：{speech(text)}"
