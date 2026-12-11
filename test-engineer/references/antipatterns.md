# 测试反模式速查

> 给子代理"照着 grep"用的清单。维度检查点回答"该看什么"，本表回答"具体长什么样、搜什么能搜到"。
> **搜索时加词边界**：`sleep(` 会命中 `sleepDuration(`，`skip` 会命中 `skippedCount`。优先用 `\bsleep\s*\(`、`\.skip\s*\(` 这类带边界的写法，再人工筛。
> **跨栈覆盖**：本表搜索线索以 JS/Python/Java/Go 四栈为主并补常见 .NET/C++/Ruby/PHP 写法；**其余栈按 `discovery.md` 第二节换算表自查对应断言/skip/时钟形态**——线索列未列举不等于该栈不存在该反模式，命中后仍须回代码确认（见下条）。
> 命中即记为可疑点，**必须回代码确认**，不得凭 grep 命中断案。
> **表格内 `\|` 是 Markdown 单元格转义**（如 `\|\| true`、`true\|false`），实际 grep 时写单个 `|`；正则里的 `\s` `\b` 等按原样使用。**这些形态按 GNU grep（Linux）或 ripgrep 设计**——BSD/macOS grep 不支持 `\b`/`\s`，需改用 `[[:<:]]`/`[[:space:]]` 或 `grep -P`/`rg`，否则整表线索失效。
> 「维度」列是该行最能说明问题的维度，不是全部；一条反模式常同时削弱多个维度，归档时以实际证据为准。

## 一、假断言（断言不可能失败）

| 反模式 | 搜索线索 | 维度 | 为什么 |
|---|---|---|---|
| 永真断言 | `expect(true` `assertTrue(true)` `toBe(true)` **紧跟常量**、`assert True`——按 `\bexpect\s*\(\s*(true\|false\|1\|0)\s*\)\s*\.toBe\(` 这类带形状写法搜，排除 `expect(result.ok).toBe(true)` 这类合法断言 | 1 | 断言永远不失败，等于没断言；裸搜 `toBe(true)` 会淹没在合法布尔断言里 |
| 只断言不抛异常 | `assertDoesNotThrow` `assert_no_error` `expect(fn).not.toThrow()` 是唯一断言 | 1 | 只证明"没崩"，不证明"算对了" |
| 断言被注释 | 按栈交叉搜索：JS `// expect`、Python `# assert`、Java/C `// assert` `/* assert`、Go `// if err` 等，看是否成片出现（"注释符 × 该栈断言形态"交叉，别只搜一种组合） | 1 | 常见于"跑不过先注释"，之后没人恢复 |
| 断言在 try 里被吞 | 测试函数体内 `try` + 空 `catch`，或 `catch` 里只打日志 | 1 | 异常被吃，测试恒绿 |
| 断言写在条件里 | `if (x) { expect... }` `if res: assert ...` | 1 | 条件不成立时零断言通过 |
| 只断言实现细节 | `toHaveBeenCalledWith` 是唯一断言、断言私有方法调用次序 | 1、5 | 改实现就红，改行为不红，反向误导 |
| 快照当唯一断言 | `toMatchSnapshot()` `assert_snapshot` 无其他断言 | 1 | 快照一更新全绿，人不会看 diff |
| 一个用例断言 0 次 | 逐个测试函数体统计断言数 = 0（**必须按 discovery 换算表"断言调用形态"行统计，禁止只 grep "assert" 前缀**——`.andExpect()`/`expect()`/`t.Errorf` 都不含该前缀） | 1 | 最直白的"只调用不断言"；漏计形态会把健康项目误报为零断言 |

## 二、mock 越界

| 反模式 | 搜索线索 | 维度 | 为什么 |
|---|---|---|---|
| mock 掉被测模块本身 | `jest.mock('被测模块路径')`、`patch('被测模块.函数')`、被测对象被注入成桩 | 2、5 | 验证的是桩，不是实现 |
| 整条依赖链全 mock | 单个用例的 mock 声明数 ≥ 被测函数的依赖数 | 2 | 测试退化为"验证 mock 配置" |
| mock 第三方库内部 | mock 了库的私有函数/内部类，而非公开接口 | 2 | 库升级即碎，碎的原因与被测行为无关 |
| mock 与真实契约漂移 | mock 返回手写对象，未用真实 schema/类型校验 | 2、10 | 契约早变了，mock 还停在旧形状 |
| 该用真依赖却全 mock | 内存库、容器、fake 可用的情况下仍 mock 掉 DAO/仓储 | 2 | 查询语句、事务、序列化全没被验证 |

## 三、稳定性（flaky 来源）

| 反模式 | 搜索线索 | 维度 | 为什么 |
|---|---|---|---|
| sleep 等异步 | `\bsleep\s*\(` `Thread.sleep` `.NET Thread.Sleep`/`Task.Delay` `C++ std::this_thread::sleep_for` `Ruby sleep` `PHP sleep` `\bsetTimeout\s*\(` `waitForTimeout`——限定"用于等待被测异步完成"，排除正常业务里的定时器；其余栈见 discovery.md 换算表 | 3、4 | 慢且脆，机器一忙就红 |
| 真实时钟 | `Date.now()` `datetime.now()` `time.Now()` `System.currentTimeMillis()` `Instant.now()` `time.time()` `new Date()` `.NET DateTime.Now`/`DateTimeOffset.UtcNow` `C++ std::chrono::system_clock::now` `Ruby Time.now` `PHP time()` 直接参与断言；其余栈见 discovery.md 换算表 | 16、3 | 跨零点、跨时区、闰日必挂 |
| 未固定随机 | `\brandom\s*\(` `Math.random` `\buuid4?\s*\(` `\bFaker\s*\(` `.NET Random`/`Guid.NewGuid` `C++ rand()` `Ruby rand` `PHP rand()`/`uniqid()` 未设种子且用于断言——**先排除已 seed 的用例**（`random.seed(42)`、`Faker.seed_instance(42)` 是 remedy 不是反模式）；其余栈见 discovery.md 换算表 | 16、3 | 结果不可复现；裸搜库名会把正确设种子的代码也标可疑 |
| 顺序依赖 | 后一个用例直接用前一个用例造的数据/全局变量 | 3 | 单独跑必挂，并行必挂 |
| 共享可变状态 | 模块级可变变量、`static` 累加器、未重置的单例 | 3 | 用例互相污染 |
| 固定端口 / 固定库名 | `:8080` `:3306`、写死的测试库名与临时路径 | 3、28 | 并行即冲突 |
| 依赖本机环境 | 绝对路径、本机时区、本机 locale、`localhost` 硬编码 | 29、16 | 本地过 CI 挂的头号原因 |
| 测试请求外部互联网 | 先 grep `https?://` 命中 URL 字面量再筛调用方（`RestTemplate`/`HttpClient`/`requests.get`/`fetch` 等）指向公网域名（如 baidu.com）、非 localhost——**不要裸搜类名**，会把大量连 localhost 的合法 HTTP 测试标成可疑 | 3、4 | 断网即红、内容变更即 flaky；也是测试侧出网的安全面 |
| 已 skip 无理由 | `\.skip\s*\(` `@Disabled` `#[ignore]` `pytest.mark.skip` `t.Skip`（Go）`markTestSkipped`（PHP）`[Fact(Skip=)]`（.NET）`XCTSkip`/`XCTExpectFailure`（iOS）`xit`/`pending`（Ruby）`GTEST_SKIP()`（C++）`it.todo`（JS）且无注释/无 issue 号——**全栈写法见 discovery.md 第二节换算表；线索另补 `#if 0` / `#if false`，归入与无理由 skip 相同的「未执行却被当成覆盖」，维度 31、7**。注释式屏蔽改引 `SKILL.md` 第二步（约第 120 行的注释式停用）；它在第六步假绿清单里是「被注释掉的断言」，与 skip 分列，仍是假绿 | 31、4、7 | 掩盖 flaky 的常见手段（4）；死测试伪装成覆盖（31、7） |

## 四、覆盖缺口

| 反模式 | 搜索线索 | 维度 | 为什么 |
|---|---|---|---|
| 只有 happy path | 用例名里全是 `success` `ok` `valid` `正常`，无 `error` `fail` `invalid` | 9、14 | 错误分支从没进过测试 |
| 错误码无对应测试 | 源码里的错误码常量逐个在测试目录搜，命中 0 | 9、10 | 契约承诺了错误码，没人验证 |
| 端点覆盖漏 | OpenAPI/proto 的路径逐个在测试里搜，命中 0 | 10 | 对外契约有空档 |
| 分支不平 | 覆盖率报告里分支覆盖显著低于行覆盖 | 9、33 | 行覆盖好看，条件分支没走 |
| 声明了但没测 | 策略文档里每条"必须测 X"逐条验证存在性 | 11 | 文档与现实脱节，最隐蔽的缺口 |
| 配置启用但无实现 | `--passWithNoTests`、空测试目录、CI 里被注释的 job | 11、27 | 门禁看起来在，其实什么都没跑 |

## 五、数据与 fixture

| 反模式 | 搜索线索 | 维度 | 为什么 |
|---|---|---|---|
| 真实 PII | 测试数据里的真实手机号/身份证/邮箱、真实姓名、生产域名 | 13 | 合规红线。**命中仅记为可疑点，回代码确认为真实未脱敏 PII 后才定 P0**（见第 5 行全局纪律）——不得凭 grep 命中断案 |
| 真实凭据 | fixture/`.env.test` 里的 `sk-[A-Za-z0-9_-]{20,}`（长token 形状）、`AKIA[0-9A-Z]{16}`、`BEGIN PRIVATE KEY`、真实 token | 13、23 | 泄露即事故。**带形状约束**：`sk-` 仅两字符，`task-id`/`risk-level`/`mask-token`/`disk-usage` 都含该子串，裸搜会误判成 P0；命中仍须回代码确认是真实凭据，再定 P0 |
| 只有理想值 | 数据全是 `"test"` `1` `100`，无空/超长/负数/Unicode/极值 | 12、14 | 长尾分布完全没覆盖 |
| 无清理策略 | 全局 fixture 造数后不删、`beforeAll` 插库无 `afterAll` | 15、13 | 数据累积，后续运行结果漂移 |
| 共享环境不隔离 | 多套件连同一个库、同一租户、同一个 bucket | 15、3 | 并行必冲突，且污染近似生产的环境 |

## 六、工程与门禁

| 反模式 | 搜索线索 | 维度 | 为什么 |
|---|---|---|---|
| 测试名无信息 | `test1` `test2` `it('works')` `def test_a()` | 17 | 失败时看不出测什么 |
| 复制粘贴漂移 | 同一场景多份近乎相同的用例，仅个别常量不同 | 7（**仅当命名也随之漂移时才并挂 17**；纯逻辑复制挂 7 单维，避免同一事实被汇总报两次） | 改一处漏三处 |
| 超长用例 | 单个测试函数 > 80 行、断言 > 15 条 | 7 | 失败定位困难，掩盖多个问题 |
| 魔法数 | 断言里直接写 `42` `3.14` `"admin"`，无命名常量 | 7、14 | 业务规则变了没人知道该改哪 |
| 断言无消息 | 参数化用例无 id、断言无 `message` | 6 | 失败只有 `expected true but was false` |
| 无 a11y 检查（前端） | 依赖里无 `axe` `pa11y` `jest-axe`，E2E 无 a11y 断言 | 26 | 可访问性完全裸奔 |
| 无分片 | 无 `--shard` `--parallel` `xdist` `-n auto`，且单次 > 15 分钟 | 28、27 | 慢到没人愿意跑 |
| 门禁可绕过 | `continue-on-error` `\|\| true` `allow_failure`（`--passWithNoTests` **与第 56 行「配置启用但无实现」合并，不另报一条**） | 27、32 | 失败也能合 |
