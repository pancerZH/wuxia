// Small text helpers shared by the command modules (port of wuxia/engine/text.py).

/** Wrap spoken words in 「」, turning quotes inside them into 『』. */
export function speech(text) {
  return "「" + text.replaceAll("「", "『").replaceAll("」", "』") + "」";
}

/** "顾远山说道：「……」"; an opening （action） moves out of the quotes. */
export function said(name, verb, text) {
  if (text.startsWith("（") && text.includes("）")) {
    const i = text.indexOf("）");
    const action = text.slice(1, i);
    text = text.slice(i + 1);
    if (!text) return action;
    return `${action.startsWith(name) ? "" : name}${action}，${verb}：${speech(text)}`;
  }
  return `${name}${verb}：${speech(text)}`;
}
