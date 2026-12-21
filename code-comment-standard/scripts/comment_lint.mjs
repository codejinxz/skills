#!/usr/bin/env node
/**
 * 存量注释机器初筛 —— Node.js / ESM 版（对应 comment_lint.py）
 *
 * 用法:
 *   node comment_lint.mjs <路径> [<路径> ...] [--ignore 规则名 ...]
 * 规则名: 章节号 | 需求编号 | 作者日期 | 评审过程 | 占位未替换 | 空/泛标签 | 模糊TODO
 *
 * 适用：项目 package.json 为 "type": "module" 或偏好 ESM 的环境；
 *       CommonJS 环境请用 comment_lint.js；有 Python 时两者等价。
 * 退出码: 0=无命中且无跳扫, 1=有命中, 2=路径错误/跳扫（不得当作 pass）。
 *
 * 维护提醒：本文件逻辑与 comment_lint.py / comment_lint.js 保持一致，
 * 修改规则时三处同步。脚本只做文本匹配，不判语义，结论需人工复核。
 */
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const SOURCE_EXT = new Set([
  '.java', '.kt', '.kts', '.scala', '.js', '.jsx', '.ts', '.tsx', '.mjs', '.cjs',
  '.c', '.h', '.cc', '.cpp', '.hpp', '.cs', '.go', '.rs', '.php', '.py', '.rb',
  '.sql', '.sh', '.swift', '.vue', '.dart',
]);
const SKIP_DIRS = new Set(['.git', 'node_modules', 'dist', 'build', 'target', '__pycache__', 'venv']);

// C/C++ 预处理指令不是注释，排除掉，避免 #define REQ_1 之类被误报
const PREPROC_RE = /^\s*#\s*(include|define|undef|if|ifdef|ifndef|elif|else|endif|pragma|line|error|warning)\b/;

// (规则名, 正则, 说明)
// 规则边界统一用显式 lookahead，不依赖 \b：
// Python 的 \b 是 Unicode 感知（汉字也算 word），JS 的 \b 仅 ASCII；
// 为三份等价，占位词/泛词后统一用 (?![A-Za-z0-9_\u4e00-\u9fff])。
const RULES = [
  ['章节号', /(?:&|§)\s*\d+(?:\.\d+)*|第\s*\d+\s*章/, '注释里禁止引用需求文档章节'],
  ['需求编号', /需求\s*[:：]|REQ[-\s]?\d+|BUG[-\s]?\d+|fix\s*#\d+/i, '需求/任务编号归属文档与 issue'],
  // 作者/日期标签：@ 已构成前边界，只需替换尾部 \b（Python Unicode 感知会让 @author张三 漏报，与 JS 不等价）
  ['作者日期', /@author(?![A-Za-z0-9_])|@date(?![A-Za-z0-9_])|(?<!\d)(?:19|20)\d{2}[-/]\d{1,2}[-/]\d{1,2}(?!\d)/, '作者/日期/变更历史归属 Git；裸日期请区分变更历史与业务日期'],
  ['评审过程', /评审补充|评审意见|老李说|张三说|按.{0,6}要求改成/, '过程性记录不属于代码语义'],
  ['占位未替换', /@param\s+入参(?![A-Za-z0-9_\u4e00-\u9fff])|@return\s+响应(?![A-Za-z0-9_\u4e00-\u9fff])/i, '模板占位词必须替换为具体语义'],
  ['空/泛标签', /@(?:param|return|returns)\s*(?:$|\*\/|(?:无|结果|数据|参数|见上|同上)(?![A-Za-z0-9_\u4e00-\u9fff]))/i, '标签槽位需填具体语义，无值则删行'],
];

// TODO 边界与 RULES 同款用显式 lookahead，不依赖 \b
// （Python \b 是 Unicode 感知、JS 仅 ASCII，用 \b 会让"中文TODO"两边结论相反）
const TODO_RE = /(?<![A-Za-z0-9_])todo(?![A-Za-z0-9_])/gi;
const TODO_REF_RE_STICKY = /\s*[(（]?\s*(?:issue\s*)?[#：:\-]?\s*\d+/iy;
const COMMENT_HINT = /^\s*(?:\/\/|\/\*|\*|#(?!#)|--)/;
const INLINE_SLASH = /\/\//g;
const TRIPLE_RE = /"""|'''/g;

/** 返回 [本行是否按注释扫描, 新的 inDocstring, 新的 docDelim] */
function docstringTransitions(line, inDocstring, docDelim) {
  const wasIn = inDocstring;
  TRIPLE_RE.lastIndex = 0;
  let m;
  while ((m = TRIPLE_RE.exec(line)) !== null) {
    const tok = m[0];
    if (!inDocstring) {
      inDocstring = true;
      docDelim = tok;
    } else if (tok === docDelim) {
      inDocstring = false;
      docDelim = null;
    }
  }
  return [wasIn || inDocstring, inDocstring, docDelim];
}

function looksLikeComment(line) {
  if (PREPROC_RE.test(line)) return false;
  if (COMMENT_HINT.test(line)) return true;
  INLINE_SLASH.lastIndex = 0;
  let m;
  while ((m = INLINE_SLASH.exec(line)) !== null) {
    if (!line.slice(0, m.index).endsWith(':')) return true;
  }
  return line.trimStart().startsWith('*');
}

function checkTodo(line) {
  TODO_RE.lastIndex = 0;
  let m;
  while ((m = TODO_RE.exec(line)) !== null) {
    TODO_REF_RE_STICKY.lastIndex = m.index + m[0].length;
    if (TODO_REF_RE_STICKY.exec(line) === null) {
      return ['模糊TODO', 'TODO 需带 issue 号与验收标准'];
    }
  }
  return null;
}

function readText(file) {
  const buf = fs.readFileSync(file);
  try {
    const text = new TextDecoder('utf-8', { fatal: true }).decode(buf);
    return text.replace(/^\uFEFF/, '');
  } catch {
    try {
      // 回退编码与 Python 版一致，统一用 gb18030（Node 内置支持）
      const text = new TextDecoder('gb18030').decode(buf);
      return text.replace(/^\uFEFF/, '');
    } catch {
      return null;
    }
  }
}

function iterFiles(paths) {
  const files = [];
  const problems = [];
  const walk = (dir) => {
    let entries;
    try {
      entries = fs.readdirSync(dir, { withFileTypes: true });
    } catch (e) {
      problems.push(`目录读取失败，跳过：${dir}（${e.message}）`);
      return;
    }
    for (const ent of entries) {
      const full = path.join(dir, ent.name);
      if (ent.isDirectory()) {
        if (!SKIP_DIRS.has(ent.name) && !ent.name.startsWith('.')) walk(full);
      } else if (ent.isFile() && SOURCE_EXT.has(path.extname(ent.name).toLowerCase())) {
        files.push(full);
      }
    }
  };
  for (const raw of paths) {
    if (!fs.existsSync(raw)) {
      problems.push(`路径不存在：${raw}`);
      continue;
    }
    const st = fs.statSync(raw);
    if (st.isFile()) {
      if (!SOURCE_EXT.has(path.extname(raw).toLowerCase())) {
        problems.push(`非支持源码后缀，跳过：${raw}（.md 不在扫描范围）`);
      } else {
        files.push(raw);
      }
    } else if (st.isDirectory()) {
      walk(raw);
    }
  }
  return [files, problems];
}

function parseArgs(argv) {
  // 分离位置路径与 --ignore 规则名（可多次）。豁免只影响本次运行，不改变规则定义。
  // 返回 [paths, ignores, error]；--ignore 后无规则名时 error 非空，绝不把 --ignore 当路径。
  const paths = [];
  const ignores = new Set();
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--ignore') {
      if (i + 1 < argv.length) {
        const nxt = argv[i + 1];
        if (nxt.startsWith('--')) {
          return [paths, ignores, '--ignore 后缺少规则名（规则名不能以 -- 开头）'];
        }
        ignores.add(nxt);
        i += 1;
      } else {
        return [paths, ignores, '--ignore 后缺少规则名'];
      }
    } else {
      paths.push(argv[i]);
    }
  }
  return [paths, ignores, null];
}

export function main(argv) {
  if (!argv || argv.length < 1) {
    console.log('用法: node comment_lint.mjs <路径> [<路径> ...] [--ignore 规则名 ...]');
    return 2;
  }
  const [paths, ignores, err] = parseArgs(argv);
  const usage = '用法: node comment_lint.mjs <路径> [<路径> ...] [--ignore 规则名 ...]\n规则名: 章节号 | 需求编号 | 作者日期 | 评审过程 | 占位未替换 | 空/泛标签 | 模糊TODO';
  if (err) {
    console.log(`参数错误：${err}`);
    console.log(usage);
    return 2;
  }
  if (!paths.length) {
    console.log(usage);
    return 2;
  }

  const [files, problems] = iterFiles(paths);
  let hits = 0;
  let scanned = 0;
  for (const file of files) {
    const text = readText(file);
    if (text === null) {
      problems.push(`读取失败，跳过：${file}`);
      continue;
    }
    scanned += 1;
    let inDocstring = false;
    let docDelim = null;
    for (const [idx, line] of text.split(/\r?\n/).entries()) {
      const lineno = idx + 1;
      const stripped = line.trim();
      const [isDocLine, nextIn, nextDelim] = docstringTransitions(line, inDocstring, docDelim);
      inDocstring = nextIn;
      docDelim = nextDelim;
      if (!(isDocLine || looksLikeComment(line))) continue;
      const findings = [];
      for (const [name, pattern, note] of RULES) {
        pattern.lastIndex = 0;
        if (pattern.test(line)) findings.push([name, note]);
      }
      const todo = checkTodo(line);
      if (todo) findings.push(todo);
      for (const [name, note] of findings) {
        if (ignores.has(name)) continue;
        hits += 1;
        console.log(`${file}:${lineno} [${name}] ${note}\n    ${stripped.slice(0, 120)}`);
      }
    }
  }

  for (const msg of problems) console.log(`[告警] ${msg}`);
  console.log(`扫描源码文件 ${scanned} 个，命中 ${hits} 处。`);
  if (hits) console.log('命中项需人工复核（脚本不判语义）。');
  if (problems.length) {
    console.log('存在路径错误或跳扫：退出码 2，请人工覆盖跳扫文件，不得当作通过。');
    return 2;
  }
  if (hits) return 1;
  console.log('未发现可判定的过程性/空标签问题（语义仍需人工复核）。');
  return 0;
}

// 直接执行时运行；被 import 时不自动运行
if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  process.exitCode = main(process.argv.slice(2));
}
