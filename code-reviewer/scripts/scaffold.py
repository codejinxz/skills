#!/usr/bin/env python3
"""按档位从 templates.md 提取报告模板骨架并写入目标文件（模板零副本，唯一真相在 templates.md）。

用法:
    python scaffold.py <模板名> <输出路径> [--force]
    python scaffold.py --list

模板名由 templates.md 围栏上的 scaffold:<名称> 身份标记决定，见 --list。

行为:
    逐行识别 ```markdown [scaffold:<名称>] / ``` 围栏；块内若开反引号代码围栏
    （如 ```python），其裸 ``` 只闭内层，只有内层深度归零时裸 ``` 才闭外层——
    内嵌代码块不会导致骨架正文被静默截断，内层 ~~~ 也不闭合块。
    按围栏身份标记匹配模板名；无标记的 markdown 块跳过，重复身份报错退出，
    不静默产出残缺骨架。模板名只需在 templates.md 改围栏标记即可新增/改名。
    原样写入输出路径；非 --force 时用 O_EXCL 原子占位（目标已存在即拒绝），
    消除"检查存在"到"原子替换"之间的并发窗口；写临时文件后原子 rename。
    写出的是**骨架**，含 <...> 占位符；用编辑工具逐项填入实际内容。
    模板内容与身份均不在本脚本内维护——改模板只改 templates.md，本脚本自动跟随。

退出码:
    0 = 写出成功
    1 = 模板提取失败（templates.md 结构异常）
    2 = 参数错误 / 输出路径已存在且未 --force / 写入失败
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parent.parent / "references" / "templates.md"
FENCE = "```markdown"
MARKER = "scaffold:"


def usage(names: list[str]) -> str:
    text = ("用法: python scaffold.py <模板名> <输出路径> [--force]\n"
            "      python scaffold.py --list\n")
    if names:
        text += "模板名: " + ", ".join(names) + "（由 templates.md 围栏身份标记决定）\n"
    return text + "退出码: 0=成功 1=模板结构异常 2=参数/路径错误"


def extract_blocks(text: str) -> dict[str, str]:
    """按整行围栏提取 markdown 块，返回 围栏身份 -> 块正文。

    内层反引号围栏用 depth 跟踪：带信息串的 ```xxx 开内层、裸 ``` 先闭内层，
    仅当 depth 归零时裸 ``` 才闭外层。历史缺陷是裸 ``` 无条件闭外层，导致
    模板内嵌反引号代码块的正文被静默吞掉。
    """
    blocks: dict[str, str] = {}
    current: list[str] | None = None
    current_name: str | None = None
    inner_backtick = 0
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        # 外层开栏：CommonMark 允许空格或 tab 作信息串分隔符
        if current is None:
            if raw.startswith(FENCE) and (len(raw) == len(FENCE) or raw[len(FENCE)] in " \t"):
                info = raw[len(FENCE):].lstrip(" \t")
                name = None
                if info:
                    parts = info.split()
                    if len(parts) != 1 or not parts[0].startswith(MARKER):
                        raise ValueError(f"```markdown 围栏身份标记无效: {raw}")
                    name = parts[0][len(MARKER):]
                    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
                        raise ValueError(f"```markdown 围栏身份标记无效（仅许字母数字_-）: {raw}")
                current = []
                current_name = name
                inner_backtick = 0
            continue

        # 块内：识别反引号围栏（裸 ``` 或带信息串 ```xxx）
        left = raw.lstrip(" \t")
        if left.startswith("```"):
            info = left[3:].lstrip(" \t")
            if info:
                # 带信息串 → 开内层反引号围栏；嵌套 scaffold 身份直接拒绝（fail-closed）
                if MARKER in info:
                    raise ValueError("嵌套的 scaffold 模板围栏")
                inner_backtick += 1
                current.append(raw)
                continue
            # 裸 ```（允许尾随空白）→ 先闭内层，内层已空才闭外层
            if raw.rstrip(" \t") == "```":
                if inner_backtick > 0:
                    inner_backtick -= 1
                    current.append(raw)
                    continue
                if current_name is not None:
                    if current_name in blocks:
                        raise ValueError(f"模板块重复: {current_name}")
                    blocks[current_name] = "\n".join(current).strip("\n")
                current = None
                current_name = None
                continue
        current.append(raw)

    if current is not None:
        raise ValueError("```markdown 围栏未闭合")
    return blocks


def load_blocks() -> dict[str, str] | None:
    try:
        text = TEMPLATES.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as e:
        print(f"[错误] 读取 templates.md 失败: {e}")
        return None
    try:
        blocks = extract_blocks(text)
    except ValueError as e:
        print(f"[错误] templates.md 结构异常: {e}")
        return None
    if not blocks:
        print("[错误] templates.md 没有可提取的 scaffold 模板块（围栏需带 scaffold:<名称> 标记）")
        return None
    return blocks


def main(argv: list[str]) -> int:
    # 元命令前置：模板结构异常时也能拿到用法，不被 load_blocks 拦住
    if argv and argv[0] in ("-h", "--help"):
        if len(argv) != 1:
            print("[错误] --help 不接受其他参数")
            print(usage([]))
            return 2
        print(usage([]))
        return 0
    if argv and argv[0] == "--list":
        if len(argv) != 1:
            print("[错误] --list 不接受其他参数")
            print(usage([]))
            return 2
        blocks = load_blocks()
        if blocks is None:
            return 1  # load_blocks 已打印原因
        print("可用模板:", ", ".join(blocks))
        return 0

    blocks = load_blocks()
    if blocks is None:
        return 1
    names = list(blocks)
    if len(argv) < 2:
        print("[错误] 参数不足：需提供 <模板名> <输出路径>")
        print(usage(names))
        return 2
    if argv[0] not in blocks:
        print(f"[错误] 未知模板名: {argv[0]}")
        print(usage(names))
        return 2
    extra = argv[2:]
    unknown = [a for a in extra if a != "--force"]
    if unknown:
        print(f"[错误] 未知参数: {' '.join(unknown)}")
        print(usage(names))
        return 2
    name = argv[0]
    # 显式拦 NUL：不同 Python 版本 resolve() 是否抛异常不一致，写时才崩会漏网
    if "\x00" in argv[1]:
        print("[错误] 输出路径无效: 路径含 NUL 字符")
        return 2
    try:
        out = Path(argv[1]).resolve()
    except (OSError, ValueError) as e:
        print(f"[错误] 输出路径无效: {e}")
        return 2
    force = "--force" in extra

    block = blocks[name]
    tmp = out.with_name(f".{out.name}.{os.getpid()}.tmp")
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        print(f"[错误] 无法创建输出目录: {e}")
        return 2

    # 非 --force：O_EXCL 原子占位，目标已存在即拒绝，消除 exists→replace 并发窗口。
    # 占位文件随后被 tmp 原子替换；任一步失败都清理占位与 tmp，不留半成品。
    claimed = False
    if not force:
        try:
            fd = os.open(out, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            claimed = True
        except FileExistsError:
            print(f"[错误] 输出路径已存在：{out}（加 --force 覆盖）")
            return 2
        except OSError as e:
            print(f"[错误] 无法创建输出路径: {e}")
            return 2

    try:
        # write_bytes 固定 LF 写出，不依赖 Path.write_text 的 newline 参数（3.10+）
        tmp.write_bytes((block + "\n").encode("utf-8"))
        tmp.replace(out)
    except (OSError, ValueError) as e:
        for leftover in (tmp, out if claimed else None):
            if leftover is not None:
                try:
                    if leftover.exists():
                        leftover.unlink()
                except OSError:
                    pass
        print(f"[错误] 写入失败 {out}: {e}")
        return 2

    print(f"[scaffold] 已写出 {name} 模板骨架 → {out}（{len(block)} 字符，"
          f"不含末尾换行；模板来源 templates.md）")
    print("[scaffold] 骨架含 <...> 占位符，请用编辑工具逐项填入实际内容；"
          "改模板只改 templates.md，本脚本自动跟随。")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
