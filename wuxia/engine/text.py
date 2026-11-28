"""Small text helpers shared by the command modules."""


def speech(text: str) -> str:
    """Wrap spoken words in 「」, turning quotes inside them into 『』."""
    return "「" + text.replace("「", "『").replace("」", "』") + "」"


def said(name: str, verb: str, text: str) -> str:
    """"顾远山说道：「……」"; an opening （action） moves out of the quotes:
    "（展信细看）……" -> "顾远山展信细看，说道：「……」". An action that names the speaker
    itself keeps its own wording, and a line that is only an action is told as it is:
    "（寂默首座看了你一眼，一言不发。）" -> "寂默首座看了你一眼，一言不发。"."""
    if text.startswith("（") and "）" in text:
        action, text = text[1:].split("）", 1)
        if not text:
            return action
        return f"{'' if action.startswith(name) else name}{action}，{verb}：{speech(text)}"
    return f"{name}{verb}：{speech(text)}"
