#!/usr/bin/env python3
"""全量档汇总报告的维度映射表与恒等式校验（只做机械判定，不判语义）。

用法:
    python check_summary.py <汇总.md> [<汇总.md> ...]

检查项:
    1. 「维度 → 子报告映射表」存在且为可解析的 Markdown 表格
    2. 维度号 1-32 齐全，无缺号、无越界
    3. 每维主结论按优先级（有发现 > 不适用 > 证据不可得 > 未发现）归并
    4. 恒等式: 32 = 有发现 + 未发现 + 不适用 + 证据不可得

退出码:
    0 = 全部通过
    1 = 校验不通过（详见输出）
    2 = 路径错误、非 UTF-8、表格无法解析

边界:
    只校验编号与四态计数，不判结论真伪、证据质量、触发路径是否成立。
    按模块拆分的维度（如「维度 8 · server」「维度 8 · web」）按维度号合并计一次主结论。
    结论列采用 anywhere 命中 + 优先级归并，这是刻意的 fail-closed：结论格只要含
    「证据不可得」字面量，该维即计为证据不可得（除非同格还有更高优先级的
    有发现/不适用）——四态规则禁止在证据缺失时把主结论写成「未发现」，不得
    把结论格里的证据缺口静默降级成未发现。
    「子项级证据不可得不进恒等式」仅指「覆盖深度与未覆盖说明」叙述段里的
    「维度 N（部分子项：<...>）」标注：它不额外增加维度、脚本不解析该段；
    FZ 副本漂移发现同样不进映射表。二者与结论列四态归位是两回事，勿混同。
    行尾只认 CommonMark 的 CRLF/LF/CR；U+2028 等属单元格内容，不另切行。
    只维护 Python 版，不声称任意输入都正确。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

SECTION = "## 维度 → 子报告映射表"
DIM_COUNT = 32
LINE_SPLIT = re.compile(r"\r\n|\n|\r")
# 结论优先级：索引小者优先，作为该维度的主结论
CONCLUSION_PRIORITY = ("有发现", "不适用", "证据不可得", "未发现")
USAGE = (
    "用法: python check_summary.py <汇总.md> [<汇总.md> ...]\n"
    "退出码: 0=通过 1=校验不通过 2=路径/编码/表格错误"
)


def extract_table(text: str) -> tuple[list[str], list[str]]:
    """取映射表小节的 (表头列名, 数据行)；小节标题精确匹配。

    返回表头列名，让维度号/结论列按列名定位，避免列序漂移时把错误列当结论列。
    """
    lines = LINE_SPLIT.split(text)
    try:
        start = next(i for i, ln in enumerate(lines) if ln.strip() == SECTION)
    except StopIteration:
        raise ValueError(f"缺少小节：{SECTION}")
    rows = []
    for ln in lines[start + 1:]:
        s = ln.strip()
        if s.startswith("## "):
            break
        if s.startswith("|"):
            rows.append(s)
    if len(rows) < 2:
        raise ValueError("映射表为空或不是 Markdown 表格")
    header = [c.strip() for c in rows[0].strip("|").split("|")]
    # 第二行含 --- 才是分隔行，否则只跳表头（兼容缺分隔行的畸形表）
    data = rows[2:] if "---" in rows[1] else rows[1:]
    return header, data


def clip(text: str, limit: int = 20) -> str:
    """超长数字串截断显示并标注原长，避免污染终端与日志。"""
    return text if len(text) <= limit else f"{text[:limit]}…(len={len(text)})"


def main_conclusion(cell: str) -> str | None:
    """按优先级取该行结论的主类；组合态 anywhere 命中，不要求写在首位。"""
    for name in CONCLUSION_PRIORITY:
        if name in cell:
            return name
    return None


def evaluate(text: str) -> tuple[list[str], dict[str, int], int, int]:
    """纯解析：返回 (problems, counts, 表格行数, 覆盖维度数)。"""
    header, rows = extract_table(text)
    # 列位按表头列名定位：列名漂移时不至于把错误列当维度号/结论列。
    # 缺席时回退到模板默认位（维度=1、结论=3）并报问题，不静默放行。
    DIM_COL, CONCL_COL = "维度", "结论"
    dim_idx = header.index(DIM_COL) if DIM_COL in header else 1
    concl_idx = header.index(CONCL_COL) if CONCL_COL in header else 3
    if DIM_COL not in header or CONCL_COL not in header:
        bad_header = f"表头缺列 {DIM_COL if DIM_COL not in header else CONCL_COL}（已回退默认列位）"
    else:
        bad_header = ""
    expected_cols = len(header)  # 表头列数即期望列数，列位须落在其中
    # 维度号 -> 该维度下所有行的主结论集合
    by_dim: dict[int, set[str]] = {}
    bad_rows = []
    if bad_header:
        bad_rows.append(bad_header)
    out_of_range: set[str] = set()
    for row in rows:
        cols = [c.strip() for c in row.strip("|").split("|")]
        if len(cols) < expected_cols:
            bad_rows.append(f"列数不足: {row[:60]}")
            continue
        if len(cols) > expected_cols:
            bad_rows.append(f"列数过多（表头 {expected_cols} 列，本行 {len(cols)} 列）: {row[:60]}")
            continue
        # 维度号列形如「1 缺陷」「9 供应链」「维度 8」或纯数字：取开头 ASCII 数字串。
        # 仅认 ASCII 0-9（全角数字不接受）；数字后须是空白或行尾，避免误吞名称里的数字。
        cell = cols[dim_idx]
        m = re.match(r"^(?:维度\s*)?([0-9]+)(?=\s|$)", cell)
        if not m:
            bad_rows.append(f"维度号无法识别: {cell[:40]}")
            continue
        raw = m.group(1)
        # 前导零先归一化（0008 → 8），长度上限仍拦超大数
        norm = raw.lstrip("0") or "0"
        # 阈值随维度数位数自适应，不让 int 的位数上限参与控制流
        if len(norm) > len(str(DIM_COUNT)):
            out_of_range.add(clip(raw))
            continue
        n = int(norm)
        if not (1 <= n <= DIM_COUNT):
            out_of_range.add(clip(raw))
            continue
        concl = main_conclusion(cols[concl_idx])
        if concl is None:
            bad_rows.append(f"结论无法识别: {cols[concl_idx][:40]}")
            continue
        by_dim.setdefault(n, set()).add(concl)

    problems = []
    if bad_rows:
        problems.extend(f"表格行问题: {b}" for b in bad_rows)

    missing = [n for n in range(1, DIM_COUNT + 1) if n not in by_dim]
    if missing:
        problems.append(f"维度缺号: {missing}")
    if out_of_range:
        problems.append(f"维度越界: [{', '.join(sorted(out_of_range))}]")

    # 每维取优先级最高的主结论，按类计数
    counts = {name: 0 for name in CONCLUSION_PRIORITY}
    for n, conclusions in by_dim.items():
        primary = next((name for name in CONCLUSION_PRIORITY if name in conclusions), None)
        if primary:
            counts[primary] += 1

    total = sum(counts.values())
    if total != DIM_COUNT:
        problems.append(f"恒等式不成立: 合计 {total} != {DIM_COUNT}")
    return problems, counts, len(rows), len(by_dim)


def check(path: Path) -> int:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeError as e:
        print(f"[错误] 读取失败 {path}: {e}；请另存为 UTF-8")
        return 2
    except OSError as e:
        print(f"[错误] 读取失败 {path}: {e}；请检查文件路径或读取权限")
        return 2
    try:
        problems, counts, row_count, dim_count = evaluate(text)
    except ValueError as e:
        print(f"[错误] {path}: {e}；请核对小节标题与表格格式")
        return 2

    print(f"[{path}] 表格行 {row_count}，维度 {dim_count}/{DIM_COUNT}，"
          f"有发现 {counts['有发现']} / 未发现 {counts['未发现']} / "
          f"不适用 {counts['不适用']} / 证据不可得 {counts['证据不可得']}")
    if problems:
        for p in problems:
            print(f"  [FAIL] {p}")
        return 1
    print("  [OK] 恒等式闭合，维度齐全")
    return 0


def main(argv: list[str]) -> int:
    if argv and argv[0] in ("-h", "--help"):
        print(USAGE)
        return 0
    if not argv:
        print("用法: python check_summary.py <汇总.md> [<汇总.md> ...]")
        print("退出码: 0=通过 1=校验不通过 2=路径/编码/表格错误")
        return 2
    results = [check(Path(p)) for p in argv]
    # 多文件聚合优先级固定为 2（输入/编码/表格错误）> 1（校验不通过）> 0（通过）：
    # 输入本身不可信时，不能让其他文件的"通过"掩盖结构错误；明细已逐文件打印。
    if 2 in results:
        return 2
    if 1 in results:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
