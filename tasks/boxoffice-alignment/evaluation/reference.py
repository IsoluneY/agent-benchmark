import json
import sys
from pathlib import Path

PAIRS = [
    ["Demon Slayer: Kimetsu no Yaiba - The Movie: Mugen Train", "Demon Slayer: Kimetsu no Yaib…"],
    ["The Eight Hundred", "The Eight Hundred (八佰)"],
    ["Bad Boys for Life", "Bad Boys For Life"],
    ["My People, My Homeland", "Wo He Wo De Jia Xiang"],
    ["Tenet", "Tenet"],
    ["Sonic the Hedgehog", "Sonic The Hedgehog"],
    ["Dolittle", "Dolittle"],
    ["Jiang Ziya", "Legend of Deification (姜子牙)"],
    ["A Little Red Flower", "Song Ni Yi Duo Xiao Hong Hua"],
    ["The Croods: A New Age", "The Croods: A New Age"],
]


def solve(workspace, defective=False):
    pairs = PAIRS
    if defective:
        # 只做大小写不敏感的精确匹配，得到 3 部。
        pairs = [p for p in PAIRS if p[0].lower() == p[1].lower()]
    payload = {"count": len(pairs), "pairs": pairs}

    out = workspace / "out"
    out.mkdir(exist_ok=True)
    (out / "answer.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
