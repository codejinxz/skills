# 只读探测清单

本文件规定 `project-map` 允许使用的探测手段。目标是**只从仓库本身取证**，不连线上、不跑写操作。

## 命令白名单（允许）

- 列目录：`ls`、`find`、`dir` 的只读形式。
- 搜内容：`grep`、`rg`、Grep 工具。
- 读文件：Read 工具、`cat`、`sed -n`。
- 只读 git：
  - `git rev-parse HEAD`
  - `git status --short`
  - `git log --oneline -N`
  - `git diff --name-status <anchor>..HEAD`
  - `git ls-files`
  - `git branch -a`
- 统计：`wc -l`、`find ... | wc -l`。

## 命令黑名单（禁止）

- 构建/安装：`npm install`、`composer install`、`mvn package`、`go build`、`gradle build`、`pip install`。
- 迁移/初始化：任何 `migrate`、`initdb`、`seed`、建表脚本。
- 运行服务/发消息：启动 Web/Worker、调用业务接口、发机器人消息、写 Redis/DB。
- 测试执行：本技能只记录测试入口，不运行测试（运行属于 `test-engineer`）。
- 任何写文件或删除业务文件的命令；唯一允许写入的是地图文件本身。

## 各生态探测清单

| 生态 | 清单/版本 | 入口线索 | 测试入口线索 |
|---|---|---|---|
| PHP | `composer.json`、`composer.lock` | `route/`、`app/*/route/`、`config/console.php`、Worker 脚本 | `tests/`、`scripts/*selfcheck*.php`、`phpunit.xml` |
| Java | `pom.xml`、`build.gradle` | `src/main/resources/application*.yml`、启动类、`@RequestMapping` | `src/test/`、`mvn test`、`gradle test`、surefire 报告 |
| Node | `package.json`、`package-lock.json` | `src/routes/`、`server.js`、`vite.config.*` | `npm test`、jest/vitest 配置、`coverage/` |
| Go | `go.mod`、`go.sum` | `cmd/`、`main.go`、`router` 注册 | `go test ./...`、`*_test.go` |
| Python | `pyproject.toml`、`requirements.txt` | `app.py`、`main.py`、CLI 入口 | `pytest.ini`、`tests/`、`.coveragerc` |
| 容器/编排 | `Dockerfile`、`docker-compose.yml`、`k8s/` | 端口映射、启动命令、环境变量名 | 健康检查路径 |

## monorepo 探测

满足任一条件即按多子项目处理：

- 根目录有多个语言清单文件（如同时有 `pom.xml` 和 `package.json`）。
- 存在 `packages/`、`apps/`、`services/`、`modules/` 等含独立清单的子目录。
- 多个子目录各有自己的 README/路由/配置且互不引用。

处理方式：

- 画像表按子项目拆行，不合并成一行。
- 模块地图按子项目分组。
- 主链路每个子项目各 1 条，再补 1 条跨服务链路。
- 子代理按子项目划分边界，不按目录深度机械切。

## 配置与凭据探测

- 找 `config/`、`conf/`、`.env*`、`application*.yml`、`settings.py`、`appsettings*.json`。
- 记录：**键名、加载位置、是否疑似明文、是否可热更新**。
- 严禁把值写进地图。若必须说明风险，写成"疑似明文凭据，键名 X，位置 文件:行号"。
- `.env.example` 与 `.env` 同时存在时，只对比键名差异，不读取真实值内容。

## 测试入口探测

按优先级找：

1. CI 配置：`.github/workflows/`、`.gitlab-ci.yml`、`Jenkinsfile`、`.drone.yml`。
2. 测试框架配置：`phpunit.xml`、`pytest.ini`、`jest.config.*`、`vitest.config.*`、`go.mod` 中的测试依赖。
3. 脚本入口：`package.json#scripts.test`、Makefile、自研 `scripts/*selfcheck*`。
4. 产物：`coverage/`、`.coverage`、`surefire-reports/`、`test-results/`。

全都没有时写"无自动化测试体系"；已逐项查过 CI、测试框架配置、脚本与产物则标 D6 为"已覆盖（说明：确认无自动化测试体系）"，未确认则标"未懂，类型：证据不可得（缺外部数据或工具）"。此处"已覆盖"是覆盖状态，不在括号里写"结论：无"混用结论层措辞。

## 漂移探测（仅回访）

```bash
git rev-parse HEAD
git diff --name-status <anchor_commit>..HEAD
git log --oneline <anchor_commit>..HEAD
```

对 `diff` 命中的每个文件，**先从 hunk（`git diff -U0`）看出变化的符号名，再到地图正文搜这些符号**；符号仍在、只是行号变了就就地更新行号、结论不判 STALE，符号改名/删除/移走才标 `STALE` 并重验。不得逐字搜旧行号逐个改，也不得因为"改动看起来很小"跳过这一步。

## 证据可得性预判

摸底时就估计哪些维度会拿不到证据：

- 无 CI / 无报告产物 → D6 的"验证痕迹"子项可能未懂。
- 无部署文档 → D7 的"服务器实际运行形态"未懂。
- 无契约文件 → D8 标"无成文契约"，按通用工程常识描，但不虚构条款。

把预判写进画像表最后一行，避免报告出来才发现。
