#!/usr/bin/env python3
"""按深度档位从 references/template.md 生成需求文档骨架。

模板内容与档位名单的唯一权威是 references/template.md，本脚本只做裁剪与落盘：
从其中的 <!-- scaffold-tiers: ... --> 注释读档位节号，从 ```markdown 围栏读骨架。
改版式或档位只改 template.md，不要往本脚本里硬编码模板正文。
脚本按相对路径读 ../references/template.md，需与 references/ 目录保持相邻位置。

用法：
  python scripts/scaffold.py --tier core --out <目标文件>
  python scripts/scaffold.py --tier mid  --out <目标文件>
  python scripts/scaffold.py --tier full --out <目标文件>
  python scripts/scaffold.py --list              # 列出可用档位与节号
  python scripts/scaffold.py --help

无 Python 环境时兜底：直接读 references/template.md，按顶部档位名单手工删掉不写的节。
"""

import argparse
import os
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
TEMPLATE = SCRIPT_DIR.parent / "references" / "template.md"
TIER_RE = re.compile(r"<!--\s*scaffold-tiers:\s*(.*?)\s*-->")
FENCE_RE = re.compile(r"```markdown\s*\n(.*?)\n```", re.S)
HEAD_RE = re.compile(r"^## (\d+)\.\s|^## 附录 ([AB])[：:]")


def parse_tiers(text):
    m = TIER_RE.search(text)
    if not m:
        sys.exit("错误：template.md 缺少 <!-- scaffold-tiers: ... --> 标记")
    tiers = {}
    for part in m.group(1).split():
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        tiers[k.strip()] = "all" if v.strip() == "all" else [
            x.strip() for x in v.split(",") if x.strip()
        ]
    for need in ("core", "mid", "full"):
        if need not in tiers:
            sys.exit(f"错误：档位标记缺少 {need}")
    return tiers


def split_sections(body):
    """返回 (文档头, [(key, 整节文本), ...])。key 为 '0'..'18' 或 'A'/'B'。"""
    lines = body.splitlines()
    header, sections, cur_key, cur = [], [], None, []
    for line in lines:
        m = HEAD_RE.match(line)
        if m:
            if cur_key is not None:
                sections.append((cur_key, "\n".join(cur).rstrip()))
            cur_key = m.group(1) if m.group(1) is not None else m.group(2)
            cur = [line]
        elif cur_key is None:
            header.append(line)
        else:
            cur.append(line)
    if cur_key is not None:
        sections.append((cur_key, "\n".join(cur).rstrip()))
    return "\n".join(header).rstrip(), sections


def main():
    ap = argparse.ArgumentParser(
        description="按档位从 template.md 生成需求文档骨架（模板唯一权威，脚本只裁剪）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--tier", choices=["core", "mid", "full"], help="输出档位")
    ap.add_argument("--out", help="目标文件路径（已存在则拒绝覆盖）")
    ap.add_argument("--list", action="store_true", help="列出档位与节号后退出")
    args = ap.parse_args()

    if not TEMPLATE.exists():
        sys.exit(f"错误：找不到模板 {TEMPLATE}")

    text = TEMPLATE.read_text(encoding="utf-8")
    tiers = parse_tiers(text)

    if args.list:
        for k in ("core", "mid", "full"):
            v = tiers[k]
            print(f"{k}: {'全部节 + 附录 A/B' if v == 'all' else ', '.join(v)}")
        return

    if not args.tier or not args.out:
        ap.error("必须同时给出 --tier 与 --out（或用 --list / --help）")
    if "\x00" in args.out:
        sys.exit("错误：输出路径含非法字符")
    out = Path(args.out)
    if out.exists():
        sys.exit(f"错误：目标文件已存在，拒绝覆盖：{out}")

    fm = FENCE_RE.search(text)
    if not fm:
        sys.exit("错误：template.md 缺少 ```markdown 骨架围栏")
    header, sections = split_sections(fm.group(1))

    keep = None if tiers[args.tier] == "all" else set(tiers[args.tier])
    picked = [sec for key, sec in sections if keep is None or key in keep]
    missing = (keep or set()) - {k for k, _ in sections}
    if missing:
        sys.exit(f"错误：档位 {args.tier} 引用了模板里不存在的节：{sorted(missing)}")

    out.parent.mkdir(parents=True, exist_ok=True)
    result = header + "\n\n" + "\n\n".join(picked) + "\n"
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(result)
    print(f"已生成 {args.tier} 档骨架：{out}（{len(picked)} 节）")


if __name__ == "__main__":
    main()
