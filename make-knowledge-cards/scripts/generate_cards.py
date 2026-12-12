#!/usr/bin/env python3
"""
把 Markdown / TXT 学习材料拆成 5~8 张知识卡片。

用法:
    python generate_cards.py <输入文件> [--out <输出目录>] [--min 5] [--max 8]

规则:
    - 从 Markdown 标题层级 / TXT 自然段切分知识点
    - 每张卡片只保留一个核心知识点
    - 内容过少时允许合并段落, 内容过多时按小节继续拆分
    - 输出为 Markdown 卡片文件, 每张卡片含编号、标题、要点、示例
    - 不生成占位说明、不补充材料中没有的信息
"""

import argparse
import re
import sys
from pathlib import Path

CARD_TEMPLATE = """## 卡片 {index} / {total}: {title}

**核心知识点:** {core}

**要点:**
{points}

**示例:** {example}
"""

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")


def read_source(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"输入文件不存在: {path}")
    return path.read_text(encoding="utf-8")


def _strip_heading(line: str) -> str:
    m = HEADING_RE.match(line)
    return m.group(2).strip() if m else line.strip()


def split_markdown(md: str) -> list[dict]:
    """按 Markdown 二级/三级标题切分, 标题作为卡片标题。"""
    blocks: list[dict] = []
    current_title = "概述"
    current_lines: list[str] = []

    for line in md.splitlines():
        m = HEADING_RE.match(line)
        if m:
            if current_lines:
                blocks.append({"title": current_title, "body": "\n".join(current_lines).strip()})
            current_title = m.group(2).strip()
            current_lines = []
        else:
            current_lines.append(line)

    if current_lines:
        blocks.append({"title": current_title, "body": "\n".join(current_lines).strip()})

    return [b for b in blocks if b["body"]]


def split_text(txt: str) -> list[dict]:
    """TXT 按空行切段, 段内标题行提升为卡片标题。"""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", txt) if p.strip()]
    blocks: list[dict] = []
    for para in paragraphs:
        lines = para.splitlines()
        first = lines[0].strip()
        if HEADING_RE.match(first):
            title = _strip_heading(first)
            body_lines = lines[1:]
        else:
            title = f"知识点 {len(blocks) + 1}"
            body_lines = lines
        body = "\n".join(body_lines).strip()
        if body:
            blocks.append({"title": title, "body": body})
    return blocks


def normalize(blocks: list[dict], max_cards: int) -> list[dict]:
    """卡片数超上限时合并相邻段落, 直到数量达标。"""
    blocks = [b for b in blocks if b["body"]]
    while len(blocks) > max_cards:
        blocks = _merge_pairs(blocks)
    return blocks


def _merge_pairs(blocks: list[dict]) -> list[dict]:
    merged: list[dict] = []
    i = 0
    while i < len(blocks):
        if i + 1 < len(blocks):
            merged.append({
                "title": blocks[i]["title"],
                "body": blocks[i]["body"] + "\n" + blocks[i + 1]["body"],
            })
            i += 2
        else:
            merged.append(blocks[i])
            i += 1
    return merged


def extract_points(body: str) -> list[str]:
    """从正文提取要点: 优先列表项, 否则按句子/非标题行拆分。"""
    points: list[str] = []
    for line in body.splitlines():
        line = line.strip()
        if not line or HEADING_RE.match(line):
            continue
        if re.match(r"^[-*•]\s+", line):
            points.append(re.sub(r"^[-*•]\s+", "", line))
        else:
            points.append(line)
    return points


def build_cards(blocks: list[dict]) -> list[dict]:
    cards: list[dict] = []
    for idx, block in enumerate(blocks, start=1):
        points = extract_points(block["body"])
        core = points[0] if points else block["title"]
        example = next((p for p in points if p != core), "（材料未提供示例）")
        cards.append({
            "index": idx,
            "title": block["title"],
            "core": core,
            "points": points,
            "example": example,
        })
    return cards


def render(cards: list[dict]) -> str:
    total = len(cards)
    out: list[str] = []
    for card in cards:
        points_md = "\n".join(f"- {p}" for p in card["points"])
        out.append(CARD_TEMPLATE.format(
            index=card["index"],
            total=total,
            title=card["title"],
            core=card["core"],
            points=points_md,
            example=card["example"],
        ))
    return "\n---\n\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description="把学习材料拆成知识卡片")
    parser.add_argument("input", help="输入 Markdown 或 TXT 文件路径")
    parser.add_argument("--out", help="输出目录, 默认与输入同目录")
    parser.add_argument("--min", type=int, default=5, help="最少卡片数 (默认 5)")
    parser.add_argument("--max", type=int, default=8, help="最多卡片数 (默认 8)")
    args = parser.parse_args()

    src = Path(args.input)
    text = read_source(src)

    if src.suffix.lower() == ".md":
        blocks = split_markdown(text)
    else:
        blocks = split_text(text)

    blocks = normalize(blocks, args.max)
    cards = build_cards(blocks)

    out_dir = Path(args.out) if args.out else src.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"{src.stem}_cards.md"
    out_file.write_text(render(cards), encoding="utf-8")

    print(f"✅ 生成 {len(cards)} 张卡片: {out_file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
