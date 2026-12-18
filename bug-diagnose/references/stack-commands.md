# 跨语言 / 跨项目工具链与证据形态

本文件是**适配层**，不是默认命令表。原则：

1. **项目声明优先**：先读项目自己的构建清单、脚本、CI 配置与规则文件（`AGENTS.md`、`CLAUDE.md`、`CONTRIBUTING.md`、README）。项目定义了什么就用什么。
2. **下表只是示例**：项目未声明时按栈选等价手段；探测不到就向用户确认，禁止臆造命令、禁止伪造输出。
3. **只换外壳，不换内核**：换语言/平台只换构建、复现、调试命令与证据形态；铁律、证据链、最小修复、验证标准不变。
4. **安全边界**：复现优先在本地/测试环境；线上默认不改生产状态、不写生产数据；不把密钥、令牌、个人信息写进日志、命令或报告。

## 工具链自动发现顺序

| 顺序 | 看什么 | 用来确定 |
|---|---|---|
| 1 | 项目规则文件与 README | 项目约定的构建/测试/lint/复现命令、禁止事项、环境限制 |
| 2 | 构建清单与脚本 | `Makefile`、`CMakeLists.txt`、`package.json`、`pom.xml`、`build.gradle(.kts)`、`*.csproj`、`*.sln`、`go.mod`、`Cargo.toml`、`pyproject.toml`、`requirements*.txt`、`composer.json`、`Gemfile`、`*.xcodeproj`、`Package.swift`、`*.pro`、`platformio.ini`、Keil/IAR 工程、`Dockerfile`、`docker-compose.yml` |
| 3 | CI 配置 | CI 实际执行的测试、构建、lint、覆盖率与运行环境 |
| 4 | 锁文件与版本声明 | 依赖版本、运行时版本、是否可离线复现 |
| 5 | 入口与日志位置 | 服务启动方式、端口、健康检查、日志/追踪/转储位置 |

## 按栈换算表（示例，按实际项目替换）

| 栈 / 工作类型 | 构建 / 静态检查（示例） | 复现 / 测试（示例） | 调试 / 取证（示例） | 常见证据形态 |
|---|---|---|---|---|
| C / C++（桌面、服务、库） | `cmake --build build`、`make`、`clang-tidy`、`cppcheck` | 项目单测（GoogleTest/Catch2/CTest）、ASan/UBSan/TSan 构建 | `gdb` / `lldb`、core dump、`valgrind`、`perf`、断点/条件断点 | 崩溃信号与堆栈、core、sanitizer 报告、valgrind 日志 |
| 嵌入式（裸机 / RTOS / MCU） | 交叉编译工具链、Keil/IAR/PlatformIO/CMake、`-Werror` 等 | 目标板/HIL 回归清单、仿真器/主机侧单测、串口回放 | SWD/JTAG 调试器（OpenOCD/J-Link/ST-Link）、串口日志、逻辑分析仪、示波器、watchdog/复位原因 | 串口/UART 日志、寄存器/内存快照、复位原因、时序波形、目标板版本与接线 |
| C# / .NET | `dotnet build`、Roslyn analyzers | `dotnet test`、`dotnet test --filter` | `dotnet-dump`、`dotnet-trace`、`dotnet-counters`、IDE 调试器、事件日志 | 异常堆栈（含 InnerException）、EventLog、dump、trace、指标 |
| Java / Kotlin（后端） | `mvn -q compile` / `gradle build`、lint | `mvn test` / `gradle test`（JUnit） | `jdb`、`jstack`、`jmap`、`jcmd`、JFR、async-profiler、IDE 远程调试 | 异常堆栈（含 Caused by）、GC/线程 dump、JFR、日志时间线 |
| Android（Kotlin/Java） | Gradle 构建、lint | 单元测试、`connectedAndroidTest`（模拟器/真机） | `adb logcat`、`adb shell dumpsys`、崩溃日志、ANR traces、Layout Inspector、Profiler | logcat（带 PID/TID/时间）、ANR、崩溃堆栈、设备型号/系统版本 |
| iOS / macOS | `xcodebuild build`、SwiftLint | `xcodebuild test`（模拟器/真机） | Xcode 调试器、LLDB、Instruments、`simctl`、设备控制台、崩溃日志（`.ips`） | 崩溃日志、os_log、Instruments trace、设备/系统版本 |
| Qt（C++/QML） | `cmake --build` / `qmake` + `make`、moc | QtTest / QTest、`ctest` | Qt Creator 调试器、`QSignalSpy`、`QT_LOGGING_RULES`、`-platform offscreen`、gdb/lldb、GammaRay（若项目使用） | 信号/槽连接与触发顺序、Qt 日志、GUI 线程/事件循环堆栈、offscreen 复现结果 |
| JS / TS 前端（Web） | `npm run build`、`tsc --noEmit`、`eslint`/`biome` | 项目测试（Vitest/Jest/Playwright/Cypress）、浏览器手测 | 浏览器 DevTools（Console、Network/HAR、Sources 断点、Performance、React/Vue DevTools）、source map | 控制台报错与堆栈、HAR/请求响应、组件状态、性能面板/火焰图、浏览器与版本 |
| Node.js 后端 / CLI | `npm run build`、lint | `node --test` / Vitest / Jest / Mocha | `node --inspect`、`--trace-warnings`、heap snapshot、profiler、`async_hooks` 日志 | 异常堆栈、请求日志（含 request ID）、heap/CPU profile、事件循环延迟 |
| Python | `python -m compileall`、`ruff`/`mypy` | `pytest` / `unittest`、`pytest -x`、固定随机种子 | `python -m pdb`、`breakpoint()`、`faulthandler`、`cProfile`、`py-spy`、`tracemalloc`、`logging` | 完整 traceback（含 chained exceptions）、日志、profile、内存快照、依赖版本 |
| Go | `go build ./...`、`go vet ./...` | `go test ./...`、`go test -run ... -count=...`、`go test -race` | `dlv`、`pprof`（CPU/heap/goroutine/block/mutex）、`GODEBUG`、goroutine dump、`-gcflags` | 完整报错与 goroutine 栈、pprof、race detector 报告、日志（带请求 ID） |
| Rust | `cargo check`、`cargo clippy` | `cargo test`、`cargo test <name> -- --nocapture` | `RUST_BACKTRACE=1`、`gdb`/`lldb`、`cargo miri`（unsafe 相关，需 nightly 且项目采用时）、`loom`（并发模型，若项目采用）、`perf`/火焰图 | panic 消息与 backtrace、Miri/loom 报告、日志、性能剖析 |
| PHP | `composer install`、`php -l`、PHPStan/Psalm（若配置） | `phpunit` / `php artisan test`（Laravel） | `xdebug`、`error_log`、框架日志（Laravel `storage/logs`）、`php -d display_errors=1` | 完整异常堆栈、框架日志、请求上下文、配置/环境版本 |
| 数据库 / SQL | schema/migration、只读元数据查询 | 等价 SELECT 验证影响面、执行计划 | `EXPLAIN`、慢查询日志、锁等待/事务日志 | 执行计划、慢日志、表结构/索引、样本数据（脱敏） |
| Shell / 运维 / CI | 脚本语法检查、CI 配置校验 | 本地重放、最小命令复现 | `bash -x`、`set -x`、`curl -v`、`strace`/`ltrace`、`tcpdump`、`journalctl`、`dmesg` | 命令与退出码、系统日志、抓包、环境变量（脱敏） |

## 并发 / flaky 的跨栈手段（按需）

- **Go**：`go test -race -count=100 ./pkg/...`（部分平台/安装下 `-race` 需要 cgo 与 C 编译器；不可用时写明限制，改用重复并发压测与 goroutine dump 复现/验证，并静态核查共享状态/同步点、在报告标「未验证」）；`pprof` 的 goroutine/block/mutex。
- **Java/Kotlin**：重复跑单测、并发压力脚本、JCStress（若项目采用）、线程 dump 对比；避免只靠 `Thread.sleep`。
- **C/C++**：TSan/ASan 构建、Valgrind Helgrind/DRD（可用时）、压力循环、确定性调度工具（若项目已有）。
- **Rust**：`cargo test` 循环/多线程压测、Miri（未定义行为）、`loom`（并发模型，若项目采用）。
- **Python**：`pytest-repeat`（需额外安装）/ 循环脚本、固定随机种子、`faulthandler`、线程/协程日志；注意 GIL 与共享状态。
- **JS/TS**：固定种子与假时钟、隔离测试状态、并发请求压测；浏览器端用 Performance/Network 记录时序。
- **C#/.NET**：重复测试、`dotnet test --blame-hang`（可用时）、并发压力与 dump 分析。
- **通用**：日志带请求/线程/协程 ID 与时间戳；先提高复现率再取证；修复后用相同压力与次数复验，不能只凭“重跑绿了”。

## 没有工具链 / 无法执行时

- 明确写「未复现」或「仅静态分析」，列出缺的工具链、硬件、设备、日志或权限，以及下一步需要谁提供什么。
- 可以基于源码与用户提供的堆栈/日志给出**推断根因**，但必须标注「推断」与未复现，不得伪造命令输出、不得声称已修复。
- 涉及目标板、真机、生产环境的验证，给出可执行的验证清单与通过标准，由具备环境的一方回填结果。
