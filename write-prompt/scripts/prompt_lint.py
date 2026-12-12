#!/usr/bin/env python3
"""Prompt 机器初筛：只报可判定的文本级坏味道，不判断 prompt 是否清晰、上下文是否充分。

用法:
    python prompt_lint.py <路径> [<路径> ...] [--ignore 规则名 ...] [--max-chars N] [--list-rules]

对目录递归扫描 .md / .markdown / .txt；对单文件直接扫描。退出码：
    0 = 无命中且所有待扫文件均已扫到
    1 = 有命中（需人工复核，脚本不判语义）
    2 = 路径错误 / 存在跳扫 / 一个文件都没扫到（不得当作 pass）

命中不代表 prompt 不合格：脚本只能匹配已知坏味道，会误报（引号里的反例、写作类
任务里合理的"专业口吻"），也必然漏报（上下文是否充分、约束能否判定、事实是否
编造）。退出码 0 ≠ prompt 合格。
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

PROMPT_EXT = {".md", ".markdown", ".txt"}
SKIP_DIRS = {
    ".git", "node_modules", "dist", "build", "target", "__pycache__",
    "venv", ".venv", ".idea", ".vscode",
}

# (规则名, 正则, 说明) —— 逐行匹配。占位符与密钥需要上下文判断，走函数，不在此表
LINE_RULES = [
    # 只报最典型的空泛词；"专业口吻""按专业格式"这类合理用法也会命中，需人工判断
    (
        "空泛形容词",
        re.compile(
            r"高质量|高效|优雅|健壮|鲁棒|合理|适当|尽量|尽可能|完善(?!性)|"
            r"简洁明了|清晰明了|人性化|丝滑|完美|可维护|易维护|美观|专业(?!版|术语)"
        ),
        "形容词无法判定，换成阈值/清单/触发条件（反模式 P1）",
    ),
    (
        "模糊指代",
        re.compile(
            r"那个(?:文件|功能|接口|问题|模块|页面|表)|之前(?:说|提|聊)的|"
            r"相关(?:文件|代码|文档|模块)|上面(?:说|提)的|如前所述"
        ),
        "指代没有锚点，改成路径/符号名/原话（反模式 P3）",
    ),
    (
        "无效脚手架",
        re.compile(
            r"请?(?:仔细|认真|深入)思考|一步步(?:地)?(?:思考|分析)|深呼吸|"
            r"step by step|你是(?:一个)?(?:资深|世界级|顶级|\d+\s*年)"
        ),
        "对推理模型基本无效，删掉换可检查的内容（反模式 P15）",
    ),
    # 只留几乎不可能被"执行"的绝对承诺；"任何情况下不得删生产数据"这类安全硬约束不报
    (
        "绝对化措辞",
        re.compile(
            r"百分之百|万无一失|零缺陷|保证不(?:会)?(?:出错|失败)|"
            r"绝不(?:会)?(?:出错|失败|遗漏)"
        ),
        "承诺无法验证，换成可检查的条件",
    ),
]

# 占位符：尖括号里带中文、或尖括号里是英文占位词；TODO 类标记同样算未替换
PLACEHOLDER_ANGLE = re.compile(r"<([^<>\n]{0,60})>")
PLACEHOLDER_WORDS = re.compile(
    r"(?:xxx|todo|tbd|占位|待补|待填|填写|placeholder|your[_-]|期望|例如|示例|角色|目标|"
    r"背景|约束|输出|格式|路径|命令|文件名|模块名|函数名|参数|字段|要求|可选|必填|描述|说明)",
    re.I,
)
PLACEHOLDER_MARKERS = re.compile(
    r"(?<![A-Za-z0-9_])(?:TODO|FIXME|TBD)(?![A-Za-z0-9_])|待补充|待填写|此处填写"
)
# P12 推荐用来包住不可信内容的标签不是占位符，否则"防注入"写法会被判成模板没填
DELIMITER_NAMES = {
    "用户输入", "用户原文", "用户反馈", "待分析内容", "不可信内容", "外部内容",
    "文档内容", "代码片段", "工单", "反馈", "输入", "日志", "数据",
    "正文", "文本", "内容", "片段", "代码", "文档",
}
CLOSING_TAG = re.compile(r"</\s*([^<>\n]{1,60})\s*>")

# 逐文件匹配（缺什么、跨行冲突、体积）
# 完成标准的文字标记；跨语言的命令标记单独放，避免把"命令长什么样"绑死在某一生态
DONE_MARKER = re.compile(
    r"完成标准|验收标准|验收清单|验收[:：]|#+\s*验收|Done when|done when|通过标准|期望输出|测试命令|全绿"
)
TEST_CMD_MARKERS = re.compile(
    r"pytest|(?<![A-Za-z])tox(?![A-Za-z])|rspec|phpunit|composer\s(?:test|run-script)|"
    r"npm test|pnpm test|yarn test|mvn\b[^\n]{0,15}test|gradle\w*\s[^\n]{0,15}test|"
    r"dotnet\s[^\n]{0,10}(?:build|test)|cargo\s(?:test|clippy|build)|go\s(?:test|vet|build)|"
    r"ctest|xcodebuild\s[^\n]{0,15}test|swift\s(?:test|build)|flutter\s(?:test|analyze)|"
    r"dart\s(?:test|analyze)|cmake[^\n]{0,25}build|make\s(?:test|check|build|all)|"
    r"pio\srun|idf\.py|tsc\s--noEmit|mix\s(?:test|compile)"
)
JSON_ONLY = re.compile(r"只(?:输出|返回)\s*JSON|仅(?:输出|返回)\s*JSON|纯\s*JSON|JSON\s*only|output\s+only\s+JSON", re.I)
MD_FORMAT = re.compile(r"Markdown|markdown|表格|代码块")
NO_TEST_EDIT = re.compile(r"(?:不要|禁止|不得|别)(?:修改|改动|改|动)[^\n。；]{0,8}测试")
ADD_TEST = re.compile(r"补(?:齐|充)?[^\n。；]{0,4}测试|新增测试|写测试|添加测试|加测试用例|补用例")
NO_DEP = re.compile(r"不(?:新增|引入|添加)[^\n。；]{0,4}依赖|禁止(?:新增|引入)依赖|不加依赖")
# 只认真正会装东西的动词；"使用标准库"不算新增依赖。窗口放宽到 20 字以容纳包名
# 注意不要收录"新增"：它会被"不新增依赖"自身的 NO_DEP 命中误判成冲突
ADD_DEP = re.compile(
    r"(?:安装|引入|添加)[^\n。；]{0,20}(?:库|包|依赖)|"
    r"(?:安装|引入|添加)[ \t]+[A-Za-z][\w.\-]{2,}|"
    r"pip install|npm install|yarn add|pnpm add|composer require|go get"
)

# 否定语境：跨行冲突规则最容易把"不要输出 Markdown"判成"要求 Markdown"
# 只认分句开头的否定词；单字"不/别"会误伤"不过/类别/区别"这类正常表述
NEGATION_HINT = re.compile(
    r"^(?:\d+[.、]\s*)?(?:不要|不需要|不必|无需|不用|禁止|不得|勿|避免|别(?!的|人))"
)
# 同一句内否定词管辖到句末，所以按句读切分后再看命中点之前有没有否定词
CLAUSE_SPLIT = re.compile(r"[。；;，,、\n]")

# 密钥：形状匹配 + 赋值匹配（赋值匹配要排除占位值）
KEY_SHAPE = [
    (re.compile(r"sk-[A-Za-z0-9]{16,}"), "疑似 API key（sk- 前缀）"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "疑似 AWS Access Key"),
    (re.compile(r"ghp_[A-Za-z0-9]{20,}"), "疑似 GitHub token"),
    (re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"), "疑似 Slack token"),
    (re.compile(r"Bearer\s+[A-Za-z0-9._\-]{20,}"), "疑似 Bearer token"),
]
SECRET_ASSIGN = re.compile(
    r"(?i)(?:password|passwd|pwd|secret|token|api[_-]?key)\s*[:=]\s*[\"']?([^\s\"',;，。]{6,})"
)
# 占位值不算泄露：<...>、$VAR、${VAR}、%VAR%、[REDACTED]、xxx、your_、从环境变量读取
PLACEHOLDER_VALUE = re.compile(
    r"^(?:<|\$|\{|\[|%|xxx+|your|YOUR|REDACTED|redacted|placeholder|占位|待填|见环境变量)"
)
ENV_READ_HINT = re.compile(r"环境变量|env(?:ironment)?\s+var|EXPORT_API_KEY|getenv|process\.env")

RULE_NAMES = (
    [name for name, _, _ in LINE_RULES]
    + ["占位未替换", "密钥/凭据"]
    + ["缺完成标准", "格式冲突", "测试冲突", "依赖冲突", "超长"]
)


def check_secret(line: str):
    """返回值命中的 (规则名, 说明)，未命中返回 None。占位值与环境变量读取不算泄露。"""
    for pattern, note in KEY_SHAPE:
        if pattern.search(line):
            return "密钥/凭据", note + "；改用环境变量或占位符（反模式 P13）"
    m = SECRET_ASSIGN.search(line)
    if m:
        value = m.group(1)
        if PLACEHOLDER_VALUE.match(value) or ENV_READ_HINT.search(line):
            return None
        return "密钥/凭据", "疑似把口令/token 写进 prompt；改用环境变量或占位符（反模式 P13）"
    return None


def check_placeholder(line: str, paired=frozenset()):
    """占位符与未替换标记。返回值命中的 (规则名, 说明)，未命中返回 None。

    尖括号里带中文通常是模板槽位，但两类不是：P12 推荐的 `<用户输入>` 这类数据分隔符，
    以及成对出现的自定义标签（`<订单正文>…</订单正文>`）。占位词（期望/待填/角色…）
    优先于分隔符白名单，避免 `<待填写内容>` 被放行。
    """
    if PLACEHOLDER_MARKERS.search(line):
        return "占位未替换", "模板占位符未替换或未删节"
    for m in PLACEHOLDER_ANGLE.finditer(line):
        raw = m.group(1)
        # 比较表达式和普通夹注的括号内侧带空白，不当占位符
        if not raw.strip() or raw[:1].isspace() or raw[-1:].isspace():
            continue
        inner = raw.strip().lstrip("/").strip()
        if not inner or inner in paired:
            continue
        if not re.search(r"[\u4e00-\u9fff]", inner):
            if PLACEHOLDER_WORDS.search(inner):
                return "占位未替换", "模板占位符未替换或未删节"
            continue
        if PLACEHOLDER_WORDS.search(inner):
            return "占位未替换", "模板占位符未替换或未删节"
        if inner in DELIMITER_NAMES or any(
            inner.startswith(n) or inner.endswith(n) for n in DELIMITER_NAMES
        ):
            continue
        return "占位未替换", "模板占位符未替换或未删节"
    return None


def read_text(path: Path):
    """按 UTF-8 → GB18030 依次尝试解码，避免 errors='replace' 让中文规则失效。"""
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return path.read_text(encoding=enc)
        except UnicodeDecodeError:
            continue
    return None


def iter_files(paths):
    files, problems = [], []
    for raw in paths:
        p = Path(raw)
        if not p.exists():
            problems.append(f"路径不存在：{raw}")
            continue
        if p.is_file():
            if p.suffix.lower() not in PROMPT_EXT:
                problems.append(f"非扫描后缀，跳过：{p}（只扫 .md / .markdown / .txt）")
            else:
                files.append(p)
            continue
        if p.is_dir():
            for root, dirs, names in os.walk(p):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
                for name in names:
                    if Path(name).suffix.lower() in PROMPT_EXT:
                        files.append(Path(root) / name)
    return files, problems


def _has_positive(pattern, text: str) -> bool:
    """pattern 是否有"非否定语境"的命中。

    "只输出 JSON，不要输出 Markdown 代码块"本身不冲突：Markdown 与代码块都在否定词
    之后，应视为被禁止的写法而不是要求。按句读切分后，若命中点与句首之间有否定词，
    就跳过该次命中——否则"代码块"这类同句二号命中会绕过否定词。
    """
    for m in pattern.finditer(text):
        clause_start = 0
        for sep in CLAUSE_SPLIT.finditer(text, 0, m.start()):
            clause_start = sep.end()
        if NEGATION_HINT.search(text[clause_start:m.start()].strip()):
            continue
        return True
    return False


def doc_findings(text: str, max_chars: int):
    """逐文件规则。返回 [(规则名, 说明)]，与行号无关，输出时记作 '-'。"""
    found = []
    if not (DONE_MARKER.search(text) or TEST_CMD_MARKERS.search(text)):
        found.append(("缺完成标准", "未找到验收/完成标准/测试命令；补一条可跑命令或可核对清单（反模式 P2）"))
    if _has_positive(JSON_ONLY, text) and _has_positive(MD_FORMAT, text):
        found.append(("格式冲突", "同时要求只输出 JSON 与 Markdown/表格/代码块，二选一（反模式 P5）"))
    if NO_TEST_EDIT.search(text) and ADD_TEST.search(text):
        found.append((
            "测试冲突",
            "疑似既禁止改测试又要求补测试；若原意是'既有用例不改、只新增'则不算冲突，请确认（反模式 P5）",
        ))
    if NO_DEP.search(text) and _has_positive(ADD_DEP, text):
        found.append(("依赖冲突", "既禁止新增依赖又要求安装/引入库，二选一（反模式 P5）"))
    if len(text) > max_chars:
        found.append((
            "超长",
            f"{len(text)} 字 > 参考线 {max_chars}；有膨胀信号才裁，否则在回复里说明原因即可（提示，不是不合格）",
        ))
    return found


def parse_args(argv):
    """分离位置路径与选项。

    返回 (paths, ignores, max_chars, early_exit)。early_exit 非 None 表示参数已经处理完
    （--list-rules 返回 0，参数错误返回 2），main 直接返回该值；参数错误不能写成 0，
    否则会与"未发现问题"混淆。
    """
    paths, ignores, max_chars = [], set(), 2000
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("--ignore", "--max-chars") and i + 1 >= len(argv):
            print(f"{arg} 缺少取值")
            return None, None, None, 2
        if arg == "--ignore":
            ignores.add(argv[i + 1])
            i += 2
        elif arg == "--max-chars":
            try:
                max_chars = int(argv[i + 1])
            except ValueError:
                print(f"--max-chars 需要整数，收到：{argv[i + 1]}")
                return None, None, None, 2
            if max_chars <= 0:
                print(f"--max-chars 需要正整数，收到：{max_chars}")
                return None, None, None, 2
            i += 2
        elif arg == "--list-rules":
            print("可用规则名：")
            for name in RULE_NAMES:
                print(f"  {name}")
            return None, None, None, 0
        else:
            paths.append(arg)
            i += 1
    return paths, ignores, max_chars, None


def main() -> int:
    paths, ignores, max_chars, early_exit = parse_args(sys.argv[1:])
    if early_exit is not None:
        return early_exit
    if not paths:
        print(
            "用法: python prompt_lint.py <路径> [<路径> ...] "
            "[--ignore 规则名 ...] [--max-chars N] [--list-rules]"
        )
        return 2

    # 规则名拼错时忽略静默失效，说一声；命中仍会报出，不会变成"通过"
    for name in sorted(set(ignores) - set(RULE_NAMES)):
        print(f"[告警] 未知规则名：{name}（用 --list-rules 查看），本次忽略无效")

    files, problems = iter_files(paths)
    hits = 0
    scanned = 0
    for path in files:
        text = read_text(path)
        if text is None:
            problems.append(f"读取失败，跳过：{path}")
            continue
        scanned += 1
        # 同一文件里成对出现的自定义标签（<订单正文>…</订单正文>）按分隔符处理
        paired = {m.group(1).strip() for m in CLOSING_TAG.finditer(text)}
        for name, note in doc_findings(text, max_chars):
            if name in ignores:
                continue
            hits += 1
            print(f"{path} [-] [{name}] {note}")
        for lineno, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if not stripped:
                continue
            findings = [(name, note) for name, pattern, note in LINE_RULES if pattern.search(line)]
            for extra in (check_placeholder(line, paired), check_secret(line)):
                if extra:
                    findings.append(extra)
            for name, note in findings:
                if name in ignores:
                    continue
                hits += 1
                print(f"{path}:{lineno} [{name}] {note}\n    {stripped[:120]}")

    for msg in problems:
        print(f"[告警] {msg}")
    print(f"扫描 prompt 文件 {scanned} 个，命中 {hits} 处。")
    if hits:
        print("命中项需人工复核（脚本不判语义，'专业口吻'类合理用法可 --ignore）。")
    if problems:
        print("存在路径错误或跳扫：退出码 2，请人工覆盖跳扫文件，不得当作通过。")
        return 2
    if scanned == 0:
        # 一个文件都没扫到不是"通过"：空目录、后缀全不匹配都会落到这里
        print("未扫到任何 prompt 文件：退出码 2，请确认路径与后缀，不得当作通过。")
        return 2
    if hits:
        return 1
    print("未发现可判定的文本级问题（上下文是否充分、事实是否编造仍需人工复核）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
