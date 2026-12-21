#!/usr/bin/env python3
"""存量注释机器初筛：只报可判定的过程性信息/空标签，不判断语义。

用法:
    python comment_lint.py <路径> [<路径> ...] [--ignore 规则名 ...]

对目录递归扫描常见源码后缀；对单文件直接扫描。退出码：
    0 = 无命中且所有待扫文件均已扫到
    1 = 有命中（需人工复核，脚本不判语义）
    2 = 路径错误 / 存在跳扫（不得当作 pass）

命中项需人工复核：脚本只做文本匹配，可能误报（如字符串字面量里含匹配词），
也可能漏报（如逐行复述、槽位不贴切等语义问题）。
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

SOURCE_EXT = {
    ".java", ".kt", ".kts", ".scala", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs",
    ".c", ".h", ".cc", ".cpp", ".hpp", ".cs", ".go", ".rs", ".php", ".py", ".rb",
    ".sql", ".sh", ".swift", ".vue", ".dart",
}
SKIP_DIRS = {".git", "node_modules", "dist", "build", "target", "__pycache__", "venv"}
# C/C++ 预处理指令不是注释，排除掉，避免 #define REQ_1 之类被误报
PREPROC_RE = re.compile(r"^\s*#\s*(include|define|undef|if|ifdef|ifndef|elif|else|endif|pragma|line|error|warning)\b")

# (规则名, 正则, 说明)
RULES = [
    ("章节号", re.compile(r"(?:&|§)\s*\d+(?:\.\d+)*|第\s*\d+\s*章"), "注释里禁止引用需求文档章节"),
    ("需求编号", re.compile(r"需求\s*[:：]|REQ[-\s]?\d+|BUG[-\s]?\d+|fix\s*#\d+", re.I), "需求/任务编号归属文档与 issue"),
    # 作者/日期标签：@ 已构成前边界，只需替换尾部 \b（Python Unicode 感知会让 @author张三 漏报，与 JS 不等价）
    ("作者日期", re.compile(r"@author(?![A-Za-z0-9_])|@date(?![A-Za-z0-9_])|(?<!\d)(?:19|20)\d{2}[-/]\d{1,2}[-/]\d{1,2}(?!\d)"), "作者/日期/变更历史归属 Git；裸日期请区分变更历史与业务日期"),
    ("评审过程", re.compile(r"评审补充|评审意见|老李说|张三说|按.{0,6}要求改成"), "过程性记录不属于代码语义"),
    # 边界统一用显式 lookahead：Python 的 \b 是 Unicode 感知、JS 的是 ASCII，
    # 为让三份脚本语义一致，均排除 字母/数字/下划线/汉字，不依赖 \b。
    ("占位未替换", re.compile(r"@param\s+入参(?![A-Za-z0-9_\u4e00-\u9fff])|@return\s+响应(?![A-Za-z0-9_\u4e00-\u9fff])", re.I), "模板占位词必须替换为具体语义"),
    ("空/泛标签", re.compile(r"@(?:param|return|returns)\s*(?:$|\*/|(?:无|结果|数据|参数|见上|同上)(?![A-Za-z0-9_\u4e00-\u9fff]))", re.I), "标签槽位需填具体语义，无值则删行"),
]

# TODO 需带 issue 号：边界统一用显式 lookahead，与 RULES 同款，不依赖 \b
# （Python \b 是 Unicode 感知、JS 仅 ASCII，用 \b 会让"中文TODO"两边结论相反）
TODO_RE = re.compile(r"(?<![A-Za-z0-9_])todo(?![A-Za-z0-9_])", re.I)
TODO_REF_RE = re.compile(r"\s*[(（]?\s*(?:issue\s*)?[#：:\-]?\s*\d+", re.I)

# 行首注释标记
COMMENT_HINT = re.compile(r"^\s*(?://|/\*|\*|#(?!#)|--)")
# 三引号（用于 docstring 状态机），按从左到右逐个 token 处理，避免同混两种引号时状态错乱
TRIPLE_RE = re.compile(r'"""|\'\'\'')


def docstring_transitions(line: str, in_docstring: bool, doc_delim):
    """返回 (本行是否按注释扫描, 新的 in_docstring, 新的 doc_delim)。"""
    was_in = in_docstring
    for m in TRIPLE_RE.finditer(line):
        tok = m.group(0)
        if not in_docstring:
            in_docstring, doc_delim = True, tok
        elif tok == doc_delim:
            in_docstring, doc_delim = False, None
    return (was_in or in_docstring), in_docstring, doc_delim


def looks_like_comment(line: str) -> bool:
    """粗判注释行：覆盖行首块注释、行首 // / # / --，以及行内 // 注释。"""
    stripped = line.lstrip()
    if PREPROC_RE.match(line):
        return False  # C/C++ 预处理指令，不是注释
    if COMMENT_HINT.match(line):
        return True
    # 行内注释：// 之后若有命中词也算；排除 URL 中的 http://
    for m in re.finditer(r"//", line):
        before = line[:m.start()]
        if not before.endswith(":"):
            return True
    return stripped.startswith("*")


def check_todo(line: str):
    for m in TODO_RE.finditer(line):
        if not TODO_REF_RE.match(line, m.end()):
            return "模糊TODO", "TODO 需带 issue 号与验收标准"
    return None


def read_text(path: Path):
    """按 UTF-8 → GB18030 依次尝试解码，避免 errors='replace' 让中文规则失效。"""
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return path.read_text(encoding=enc), enc
        except UnicodeDecodeError:
            continue
    return None, None


def iter_files(paths):
    files, problems = [], []
    for raw in paths:
        p = Path(raw)
        if not p.exists():
            problems.append(f"路径不存在：{raw}")
            continue
        if p.is_file():
            if p.suffix.lower() not in SOURCE_EXT:
                problems.append(f"非支持源码后缀，跳过：{p}（.md 不在扫描范围）")
            else:
                files.append(p)
            continue
        if p.is_dir():
            for root, dirs, names in os.walk(p):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
                for name in names:
                    if Path(name).suffix.lower() in SOURCE_EXT:
                        files.append(Path(root) / name)
    return files, problems


def parse_args(argv):
    """分离位置路径与 --ignore 规则名（可多次）。豁免只影响本次运行，不改变规则定义。
    返回 (paths, ignores, error)；--ignore 后无规则名时 error 非空，绝不把 --ignore 当路径。"""
    paths, ignores = [], set()
    i = 0
    while i < len(argv):
        if argv[i] == "--ignore":
            if i + 1 < len(argv):
                nxt = argv[i + 1]
                if nxt.startswith("--"):
                    return paths, ignores, "--ignore 后缺少规则名（规则名不能以 -- 开头）"
                ignores.add(nxt)
                i += 2
            else:
                return paths, ignores, "--ignore 后缺少规则名"
        else:
            paths.append(argv[i])
            i += 1
    return paths, ignores, None


def main() -> int:
    paths, ignores, err = parse_args(sys.argv[1:])
    usage = ("用法: python comment_lint.py <路径> [<路径> ...] [--ignore 规则名 ...]\n"
             "规则名: 章节号 | 需求编号 | 作者日期 | 评审过程 | 占位未替换 | 空/泛标签 | 模糊TODO")
    if err:
        print(f"参数错误：{err}")
        print(usage)
        return 2
    if not paths:
        print(usage)
        return 2

    files, problems = iter_files(paths)
    hits = 0
    scanned = 0
    for path in files:
        text, _ = read_text(path)
        if text is None:
            problems.append(f"读取失败，跳过：{path}")
            continue
        scanned += 1
        in_docstring = False
        doc_delim = None
        for lineno, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            # Python 三引号 docstring / 多行字符串：按词法顺序逐 token 切换状态
            is_doc_line, in_docstring, doc_delim = docstring_transitions(line, in_docstring, doc_delim)
            if not (is_doc_line or looks_like_comment(line)):
                continue
            findings = []
            for name, pattern, note in RULES:
                if pattern.search(line):
                    findings.append((name, note))
            todo = check_todo(line)
            if todo:
                findings.append(todo)
            for name, note in findings:
                if name in ignores:
                    continue
                hits += 1
                print(f"{path}:{lineno} [{name}] {note}\n    {stripped[:120]}")

    for msg in problems:
        print(f"[告警] {msg}")
    print(f"扫描源码文件 {scanned} 个，命中 {hits} 处。")
    if hits:
        print("命中项需人工复核（脚本不判语义）。")
    if problems:
        print("存在路径错误或跳扫：退出码 2，请人工覆盖跳扫文件，不得当作通过。")
        return 2
    if hits:
        return 1
    print("未发现可判定的过程性/空标签问题（语义仍需人工复核）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
