# Skills

面向 AI 编码会话的技能包集合：把资深评审员、测试工程师、接手维护者与规范维护者的判断纪律，固化成 AI 可执行的流程。八个技能覆盖**项目摸底、代码评审、测试工程、需求拆解、提示词工程、代码注释规范、SQL 编写与优化、缺陷诊断与修复**。

每个技能是独立目录，入口是 `SKILL.md`——触发条件、工作流程、产出格式与边界都在那里。**本 README 做索引 + 设计思想概览，细则以各 `SKILL.md` 为准。**

## 为什么需要

AI 编码会话最大的风险不是「不会写代码」，而是「假装写了代码」——永真断言、被注释掉的断言、mock 掉被测逻辑、用 `skip` 掩盖 flaky、门禁被 `|| true` 架空、注释里写着代码里并不存在的机制。这类问题不会让构建变红，只会让「全绿」失去意义，而通用 Prompt 无法系统性地堵住它们。

本仓库把这些判断纪律固化为 AI 必须遵守的执行契约：

- **只审不改** —— 审查阶段禁止修改目标仓库的任何文件，杜绝「边修边自批」；修复是另一个任务，不能并进审查流程。（[`code-reviewer`](code-reviewer/SKILL.md)）
- **按风险分档** —— 默认不做全量：开工先判档（定向 / 升级 / 全量），省略的检查项必须逐条写进「降档与跳过项」，不允许不声不响地少审。（[`code-reviewer`](code-reviewer/SKILL.md)）
- **四态结论** —— 按全维口径评的每一项必须落到四种状态之一：有发现 / 未发现 / 不适用（附依据）/ 证据不可得（写明缺什么才能确认）。不接受「大概没问题」。（[`code-reviewer`](code-reviewer/SKILL.md)、[`test-engineer`](test-engineer/SKILL.md)）
- **证据强制** —— 计入统计的结论必须可追溯到 `文件:行号` 加代码片段，或一条可重跑的命令；无锚陈述一律进「待核实」区，不计入统计。（[`code-reviewer`](code-reviewer/SKILL.md)、[`test-engineer`](test-engineer/SKILL.md)）
- **事实与推断分家** —— 需求分析里读到的事实、推断、假设、待确认项分别登记并标置信度；不把推断写成事实，不拿想象填缺口。（[`requirement-analysis`](requirement-analysis/SKILL.md)）
- **锚点与账本** —— 对代码的理解必须挂在生成时的 `anchor_commit` 上，覆盖状态按 10 维四态闭合（`已覆盖 + 部分覆盖 + 未懂 + 不适用 = 10`）；半张图必须明示半张，禁止包装成全图。（[`project-map`](project-map/SKILL.md)）
- **注释只写是什么/为什么** —— 章节号、`需求：`、作者日期、变更与评审过程不进代码注释；出处写 commit message，改动用 Git 找回。（[`code-comment-standard`](code-comment-standard/SKILL.md)）
- **先复现、再取证** —— 没有复现就没有修复，没有 before/after 不算验证；推断标「推断」不写成根因；默认诊断模式不改目标仓库，修复需用户明确要求。（[`bug-diagnose`](bug-diagnose/SKILL.md)）
- **SQL 先盘事实再写** —— 先确认方言、表结构与数据规模，不臆造表字段、不凭空断言性能；写操作要带参数化、影响面、回滚与执行要点。（[`sql-expert`](sql-expert/SKILL.md)）
- **不编造上下文** —— prompt 里的路径、命令、函数、API、工具名只认三个来源：用户原话、工作区实读、项目规则；拿不到就标「待确认」。（[`write-prompt`](write-prompt/SKILL.md)）

## 技能一览

| 技能 | 定位 | 典型触发 | 产出物 |
|---|---|---|---|
| [`code-reviewer`](code-reviewer/SKILL.md) | 按风险分档的评审编排器：默认档只审变更 diff + 验证闭环，升级档才加测试轨，显式全量档才做 32 维系统评审，只审不改 | 「审这次改动」「diff 评审」「上线前审查」「全量代码体检」 | 默认/升级档：定向评审报告（diff 覆盖闭环、验证命令与结果、降档与跳过项）；全量档：`00-评审汇总.md`（32 维映射表、恒等式校验、Top 10、整改路线）+ 子报告，P0–P3 分级且每条附 `文件:行号` |
| [`test-engineer`](test-engineer/SKILL.md) | 测试工程师双模式：审计现有测试是否可信 / 主动设计并执行测试 | 「测试质量怎么样」「帮我测测这些接口」「压测一下」 | 审计：体检报告 + 假绿清单 + 就绪度判定；主动测试：用例矩阵 + 执行证据 + 缺陷清单 + RPS/P95 基线 |
| [`write-prompt`](write-prompt/SKILL.md) | Prompt 工程师工作流：三种模式 × 两档流程深度——生成 / 优化 / 体检，轻量档只过三条硬检查，标准档才走完整自检；跨语言跨领域通用，硬约束是不编造路径、命令、工具名 | 「帮我写个 prompt」「优化这段 prompt」「看看这个 prompt 有什么问题」「把需求变成给 AI 的指令」 | 生成：完整 prompt；优化：诊断表 + 改后 prompt + 改动说明；体检：阻塞 / 建议 / 可忽略三段清单 |
| [`project-map`](project-map/SKILL.md) | 项目摸底：对任意代码库做结构化只读探索，产出带版本锚点与覆盖账本的项目地图，只画地图不改业务代码 | 「帮我了解这个项目」「接手这个项目」「更新项目地图」 | `docs/项目地图.md`（摸底画像、模块地图、主链路数据流、风险区清单、阅读清单、未懂清单、10 维覆盖账本）+ 更新记录 |
| [`code-comment-standard`](code-comment-standard/SKILL.md) | 代码注释规范执行器：注释只写「是什么/为什么」，骨架固定；项目注释规则文件优先（`comment-style.md` / `AGENTS.md` 注释节），未命中才用通用默认；附三份等价初筛脚本 | 「按注释规范写代码」「清理存量注释」「注释里怎么有需求号」「Javadoc 太啰嗦」 | 规范注释（`/** @param @return */` + 具体语义）+ 仅含注释改动的 diff；`comment_lint` 初筛报告（需人工复核） |
| [`requirement-analysis`](requirement-analysis/SKILL.md) | 需求分析与拆解：把需求卡 / 一句话结合项目代码与历史文档，拆成可验收的需求条目与开发任务 | 「拆需求」「需求分析」「评审需求卡」「把需求变成任务」 | 需求拆解文档（结论先行、落地位置、拆句、事实/推断分家、REQ 表、口径对比、确认清单、WBS、测试矩阵、DoD），按核心 / 中等 / 大三档深度 |
| [`sql-expert`](sql-expert/SKILL.md) | SQL 编写与优化：先确认方言、表结构与数据规模，再写 / 改 / 审 SQL、DDL、DML、索引与迁移脚本，写操作经「交付前检查」（合规红线 + 执行前风险提示）；**执行权归调用方**（默认不主动执行）。仅当任务由 bug-diagnose 主导（故障止血）时，SQL 走 bug-diagnose 的更严硬门（生产禁写） | 「写个 SQL」「改这段 SQL」「建表 / 加索引」「排查慢 SQL」「写迁移脚本」 | SQL 文本 + 依据 + 使用要点（参数化、影响行数、事务、空结果口径、执行计划验证）+ 风险与回退标注，附自检表 |
| [`bug-diagnose`](bug-diagnose/SKILL.md) | 缺陷诊断与修复：先复现、再取证，给出根因证据链、最小修复与可复验的回归保护；默认诊断模式不改仓库，修复需用户明确要求 | 「这个报错为什么」「帮我排查这个 bug」「定位根因」「偶现 / flaky」「性能退化」「线上故障」「帮我修好并加测试」 | 诊断 / 修复报告：最小复现、失败签名、假设与排除记录、根因证据链、最小 diff（修复模式）、before/after 验证与回归测试 |

## 按场景选技能

| 你要做的事 | 用哪个 | 要点 |
|---|---|---|
| 刚接手陌生仓库，先看清结构 | [`project-map`](project-map/SKILL.md) | 产出带 `anchor_commit` 的地图，可增量回访，不必重画 |
| 手上有改动 / PR，只审这次 diff | [`code-reviewer`](code-reviewer/SKILL.md)（默认档） | 变更定向 + 四类验证闭环，不写 32 维映射 |
| 上线前系统体检，或明确要 32 维 | [`code-reviewer`](code-reviewer/SKILL.md)（全量档） | 需显式要求才进入；产出汇总 + 子报告 + Top 10 |
| 不确定现有测试能不能信 | [`test-engineer`](test-engineer/SKILL.md)（审计） | 34 维体检 + 假绿清单 + 就绪度判定 |
| 想主动验证接口、越权、性能 | [`test-engineer`](test-engineer/SKILL.md)（主动测试） | 自己出用例并实际执行，给 RPS/P95 基线 |
| 需求卡模糊，要拆成可验收任务 | [`requirement-analysis`](requirement-analysis/SKILL.md) | 三档深度；事实 / 推断 / 假设分家 |
| 要规范注释或清理存量注释 | [`code-comment-standard`](code-comment-standard/SKILL.md) | 固定骨架；项目注释规则文件优先（`comment-style.md` / `AGENTS.md` 注释节），再回落通用默认；三份等价初筛脚本 |
| 要写 / 优化 / 体检一段 prompt | [`write-prompt`](write-prompt/SKILL.md) | 三模式两档；不编造路径、命令、工具名 |
| 要写 / 改 / 审 SQL，或排查慢 SQL | [`sql-expert`](sql-expert/SKILL.md) | 先确认方言、表结构与数据规模；写操作过交付前检查：合规红线（禁区 / 脱敏）+ 执行前风险提示（确认 / 回滚 / 影响面） |
| 这个报错为什么 / 排查 bug / 偶现 flaky / 性能退化 / 线上故障 | [`bug-diagnose`](bug-diagnose/SKILL.md) | 先复现、先取证；默认诊断模式不改仓库，修复需明确要求；没验证不写「已修复」 |

## 组合用法

前一步的产出常是后一步的输入，可以按这条链路串起来：

```text
接手陌生项目   project-map  →  code-reviewer（默认档）  →  test-engineer（审计）
需求落地       requirement-analysis  →  实现  →  code-reviewer（升级档）  →  test-engineer（补测）
上线前把关     code-reviewer（全量档）  →  test-engineer（主动测试）  →  project-map（回访更新）
代码交付阶段   write-prompt  →  code-comment-standard（写代码时同步注释）
故障排查       bug-diagnose（先诊断，修复需明确要求）  →  test-engineer（补回归测试）
SQL 变更       sql-expert（写 / 改 / 审 SQL；写操作先过交付前检查）
```

两条跨技能的分工约定（skill 目录必须能独立安装，这类跨技能说明由 README 承接）：

- **project-map 的地图 → 评审基准**：成文契约要点 → 评审基准，风险区清单 → 高风险区，未懂清单 → 待核实区。这个映射只对「证据不可得（缺外部数据或工具）」一类严格成立——「未覆盖（预算）」补看即可、「看不懂」找人即可，均进不了评审的待核实区。地图是 10 维覆盖账本，不是 32 维评审，不可声称已覆盖评审。
- **code-reviewer 的测试浅扫 → 深度测试审计**：`code-reviewer` 的维度 28（测试有效性与验证证据）只做浅扫——测试资产的存在性、断言形态、执行痕迹与覆盖矩阵映射；发现需要按测试维度系统深审的迹象（假绿清单全量记账、覆盖率口径与门禁判定、主动测试实测验证）时，在报告结尾建议主会话 / 用户另行安排深度测试审计——即 [`test-engineer`](test-engineer/SKILL.md)（审计 + 按需主动测试）。

## 安装

技能以目录形式分发，放进所用 Agent 客户端的技能目录即可被识别。

**方式一：从 Release 下载**（推荐）——每次发行附各技能的可解压包，包内为 `<技能名>/` 顶层目录，可并排解压：

```bash
unzip code-reviewer.zip -d ~/.agents/skills/
```

**方式二：从源码复制**：

```bash
git clone https://github.com/codejinxz/skills.git
cp -r skills/code-reviewer skills/test-engineer skills/write-prompt \
      skills/project-map skills/code-comment-standard skills/requirement-analysis \
      skills/sql-expert skills/bug-diagnose \
      ~/.agents/skills/
```

部分客户端同时支持项目级安装：把技能目录放到项目内的 `.agents/skills/`，仅对当前项目生效。具体路径以所使用客户端的文档为准。

## 目录结构

```
skills/
├─ code-reviewer/
│  ├─ SKILL.md
│  ├─ references/
│  └─ scripts/
├─ test-engineer/
│  ├─ SKILL.md
│  └─ references/
├─ project-map/
│  ├─ SKILL.md
│  └─ references/
├─ code-comment-standard/
│  ├─ SKILL.md
│  ├─ references/
│  └─ scripts/
├─ requirement-analysis/
│  ├─ SKILL.md
│  ├─ references/
│  └─ scripts/
├─ sql-expert/
│  ├─ SKILL.md
│  └─ references/
├─ bug-diagnose/
│  ├─ SKILL.md
│  └─ references/
└─ write-prompt/
   ├─ SKILL.md
   ├─ references/
   └─ scripts/
```

`SKILL.md` 是入口与唯一真相（YAML frontmatter 提供 `name` 与 `description` 供检索与触发）；`references/` 是可按需加载的细则，避免主文件膨胀；`scripts/` 是可直接运行的辅助脚本——评审骨架与汇总校验、注释初筛、需求文档骨架、prompt 初筛。

## 设计约定

这套 skill 共同的设计哲学是三句话：**skill 是判断规则，不是知识库**——只保留会改变判断的最小充分条件；**增量只做「防误伤」的边界澄清**——靠反例变准确，不靠穷举场景变全面；**知识放知识层**——细则下沉 `references/` 按需读，命令 / 领域知识按项目现场发现，不塞进主文件。

- **单一入口**：`SKILL.md` 只写流程与判定，细则下沉到 `references/` 按需读取；需要落盘的骨架与机械校验放 `scripts/`。**同一 skill 内**不留第二份副本；跨 skill 不靠引用换去重，共享规则按需在各 skill 内用最小必要文字内联。
- **独立安装单元**：每个 skill 目录自带执行所需的全部规则，不出现其他 skill 名、不指向其他技能的文件；跨 skill 的组合与推荐只写在 README / DESIGN-PHILOSOPHY.md。
- **边界显式**：每个技能都写明「不做什么」。评审不改代码，摸底不改业务文件，诊断默认不改仓库，审计不跑测试，测试不碰业务代码，注释规范只动注释。
- **降档可见**：子代理失败、覆盖从深审降为快扫，都必须写进报告；降档允许，静默打折不允许。
- **产出落盘**：报告写入指定目录而非仅停留在对话中。
- **可回访**：落盘文档必须带版本锚点与覆盖账本，回访按漂移检测增量更新，不整篇重画。

完整版见 [DESIGN-PHILOSOPHY.md](DESIGN-PHILOSOPHY.md)：三条铁律、内容分层、脚本三原则、执行权归调用方、规则演化与常见反例。

## 版本与发行

当前 **v1.6.3**，八个技能各附一个可解压包。

- [最新发行](https://github.com/codejinxz/skills/releases/latest)
- [全部版本与变更](https://github.com/codejinxz/skills/releases)

版本号遵循语义化：新增技能或技能内新增能力 → minor；规则修正与口径对齐 → patch。

## 许可

[MIT](LICENSE)。可自由使用、修改与再分发，保留版权声明即可。
