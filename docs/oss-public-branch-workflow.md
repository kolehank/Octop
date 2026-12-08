# 公开分支工作流（双轨分支策略）

> 本仓库同时面向两套环境：**GitHub 公开仓库**（`origin`，含 fork 自 TencentCloud/Octop 的上游代码 + 白标化 + 公开 demo 大屏）与**内网交付线**（`dstech`，真实业务内容）。
>
> 本文件只描述**公开线一侧可公开**的协作契约：分支职责、同步与发版流程、脱敏红线。业务线的具体细节（业务屏标识、数据目录、敏感词清单、历史踩坑记录）写在**内网线仓库**的 `docs/internal-branch-notes.md`，不进公开树。

---

## 0. 分支契约（先读这一条）

| 分支 | 大屏工程 | 定位 | 能否上 GitHub |
|------|----------|------|---------------|
| `oss` | `bigscreen/src/screens/demo/**` + `bigscreen/public/data/demo/**`；`App.tsx` 只注册 `/screen/demo/*`；标题「运行演示 · 演示助手」 | **专家智能体接入能力示例**：只演示「大屏 → 专家对话 → 专题子智能体路由」这条链路，数据全部是构造样例 | ✅ |
| `develop` | 业务大屏（屏幕标识、数据目录与文案见内网线文档） | **真实业务**：真实指标、真实部门/区块数据 | ❌ 永不公开 |

规则：

1. **oss 侧不得出现任何业务信息**：业务路径、业务数据文件、业务文案与地名/单位名、本机路径。oss 的大屏只是能力演示，不是业务交付物。
2. **develop 是并集**：上游 + 白标 + 真实业务；`oss` 永远是 `develop` 的子集，反之不成立。
3. **两侧大屏代码同构**，差异只在「屏幕标识 + 数据前缀」（公开线固定 `demo/` 前缀）。`oss → develop` 合并时**以业务分支自己的标识为准**，不要把公开线的命名带进业务线。
4. **内置专家库**：暂时跟随上游 #2418 —— 仓库内只保留 `default` 模板，其余模板从远端市场（或私有市场，`OCTOP_MARKET_REMOTE_ORIGIN`）安装。业务线自带的行业专家模板只存在于内网线，不进 `oss`。

---

## 1. 背景与目标

- 上游项目：<https://github.com/TencentCloud/Octop>（`upstream`），我们会持续同步其更新。
- 内网交付线承载**不适合公开**的真实业务内容。
- 目标：
  1. 持续接收上游更新；
  2. 能在 GitHub 上用 Action 编译白标化安装包（公开）；
  3. 业务内容**永不进入任何 GitHub 提交历史**。

## 2. 远程与分支布局

```
upstream (TencentCloud/Octop)          GitHub 公开         内网代码库
        │
        ▼
      oss 分支 ◄────────── 发版 release/x.y.z ──► main ──► v* tag ──► GitHub Release
        │  ▲
        │  │ merge oss（拿上游 + 公开改动）
        ▼  │
     develop 分支 ────────────────► push dstech（内网交付）
```

| 远程 | 地址 | 定位 |
|------|------|------|
| `upstream` | github.com/TencentCloud/Octop | 官方上游，只读 |
| `origin` | github.com/kolehank/Octop（fork） | 公开仓库，白标化 + 公开 demo |
| `dstech` | 内网 git（地址见内网线文档） | 内网代码库，业务内容归处 |

### 分支职责

| 分支 | 流向 | 职责 | 能否上 GitHub |
|------|------|------|---------------|
| `main` | origin + dstech | 发布基线；只收 `release/*` 合并与 `v*` tag | ✅ |
| `oss` | origin（公开开发线） | 上游同步 + 白标化 + 公开 demo 大屏；发版源 | ✅ |
| `develop` | dstech（内网开发线） | `oss` 内容 + 业务大屏 | ❌ |
| `feature/*` | dstech | 业务功能分支 | ❌ |

## 3. 日常开发流（内网业务）

```bash
git switch develop
# …开发业务…
git push dstech develop
```

## 4. 同步上游流（固定 5 步，本地是合并中枢）

> ⚠️ **铁律（2026-11-15 事故教训）**：上游同步**只能在 `oss` 分支上做**。
> 绝不从 `develop`（或基于 develop 的 feature 分支）做上游同步再合回 oss——
> develop 携带业务大屏与业务数据，那条路径会把业务内容带进公开线/公开历史
> （本次事故靠"从未 push"才没有泄漏，靠 `git merge` 是洗不掉已进历史的业务提交的）。
> 同步期间的冲突解法可以参考 develop 侧的同类工作，但**公开线的提交必须以干净
> 基线为起点重建**，业务路径一律不带。

```bash
git switch oss
git fetch upstream
git merge upstream/develop        # ① 在上游基础上合，冲突在此解决（白标化改动 vs 上游）
git push origin oss               # ② GitHub Action 自动编译白标包，产出 artifact
git switch develop
git merge oss                     # ③ 业务线拿平台更新（大屏与上游冲突在此解决）
git push dstech develop           # ④ 内网交付
```

要点：

- 上游更新**只在 oss 分支合并一次**，再经 ③ 一分为二：GitHub 拿公开版，内网拿完整版。
- 冲突只出现在两处：① 白标化 vs 上游（少数）；③ 大屏 session/挂载 vs 上游（较常见，上游也在改 chat/history）。原则：**以上游为基底，各自叠加自己的增量**。
- 若只需稳定版，可改 `git merge upstream/main` 或指定 release tag；日常跟随 `upstream/develop` 最直接。
- **反向回流（develop → oss）只许 cherry-pick，禁止 merge**：develop 侧产生的产品性修复（offline 脚本、Dockerfile、pyproject/uv.lock、desktop 打包等需要进发布物/CI 的改动），在 oss 上 `git cherry-pick -n <commit>` 落地——提交里若含内网线文档（同步评估档等 oss 不持有的文件），cherry-pick 会报 DU 冲突，按"跟随 oss 删除"处理（`git rm`）。**绝不能 `git merge develop` 进 oss**——那会把 develop 独有的业务内容整体带上公开线。发版前自查：develop 相对 oss 的产品性提交（`git log oss..develop --oneline -- pyproject.toml uv.lock scripts/ deploy/ .github/ desktop/ packages/ tests/`）是否已全部 cherry-pick 回流。

## 5. 发版流程

- **对外发版**（GitHub）：从 `oss` 切 `release/x.y.z` → PR merge 到 `origin/main` → 在 main 上打 `v*` tag → GitHub Release。**发版合并到 `main`，不会合并到 `develop`**；`develop` 靠第 4 节第 ③ 步获得更新。
- **内网交付**：走 `dstech`（可 `release/*` → `dstech/main`，或直接交付 `develop`，按内网发布习惯）。
- `main` 不参与日常合并；未发版时保持旧 tag（如 v1.0.13）不动即可。

## 6. 首次补齐上游历史（重要提醒）

oss 分支是基于本地已解决冲突的合并树（`read-tree` 方式）重建的，**历史中不含上游提交祖先**。因此首次执行 `git merge upstream/develop` 时，git 会认为上游 67 个提交全是"新增"，merge-base 退到 v1.0.13，第 4 节中已解决过的冲突（app.py、processor.py、AGENTS.md、whitelabel 相关）**可能重新出现**。这是正常现象，按"以上游为基底、各自叠加"解一次即可；此后每次同步就是干净增量。

## 7. 防呆钩子（.githooks/pre-push）

克隆后执行 `make install-hooks` 会启用该钩子（也直接受 `core.hooksPath=.githooks` 控制）。规则：

| 推送目标 | 分支 | 结果 |
|----------|------|------|
| `origin`（GitHub） | `main` / `oss` / `release/*` | ✅ 放行 |
| `origin`（GitHub） | `develop` / `feature/*` / `bigscreen*` | 🚫 拦截（业务分支不得公开） |
| `origin`（GitHub） | 任意：推送范围内含敏感路径/关键词 | 🚫 拦截 |
| `dstech`（内网） | 任意 | ✅ 放行 |

敏感扫描内容 = 业务数据/屏幕目录 + 业务关键词（业务代号、地名、单位名、专有名称）+ 本机绝对路径。具体清单维护在内网线文档（业务侧需要按实际情况增补），避免在公开树里重复罗列。

> 已知盲点：钩子只扫**变更路径名 + 提交信息**，不扫文件内容。改动文件正文时请自行确认没有带入业务信息。

紧急绕过（仅当你清楚后果）：`SKIP_PUSHCOVER=1 git push …`。

## 8. 敏感内容红线（绝对不上 GitHub）

- 业务数据目录与业务屏幕目录（清单见内网线文档）。
- 任何业务地名/单位名/专有名称的文档或文案（README、ADR、页面标题、SVG 徽标文字）。
- 本机绝对路径出现在文档/代码中。
- 构建产物 `src/octop/bigscreen/` 已被 `.gitignore` 排除，**不要 `git add -f` 强制加入**。

## 9. 注意事项

- 公开版大屏与业务版大屏同构但数据不同：公开线用 `bigscreen/public/data/demo/` + `demo/` 前缀，业务线用各自的业务前缀 + 业务数据。两侧代码合并时以「上游为基底、各自叠加」处理。
- 每次推 GitHub 前跑一次敏感自检（命令见内网线文档），输出应为空。

## 10. 上游同步实操手册（2026-11 首次补齐实战记录）

> §6 的首次补齐已于 2026-11 完成（`oss` ← `upstream/develop`，上游 78 个提交）。
> 本节记录执行策略与踩坑清单，供后续每次 sync 与发版参照。

### 10.1 合并执行策略

```bash
git switch oss
git fetch upstream
git merge upstream/develop -X theirs   # 内容冲突一律取上游（“以上游为基底”）
```

- `-X theirs` 只解决**内容冲突**（UU/AA）。树级冲突（modify/delete、rename）git 不自动解，必须手动：
  - **UD（上游删、oss 只做白标小改）** → 跟随上游删除（`git rm`）。典型：上游删除的内置专家/插件/tests。
  - **DU（oss 删、上游改）** → 跟随 oss 删除。典型：`fnos/*`、`AppVersionBadge/CurrentVersionBadge/UpdateConfig`（`ff1c3420` 白标决策）。
  - 判断依据：`git log --oneline --all --diff-filter=D -- <路径>` 查 oss 是否**有意**删除；有 `chore(brand)` / `whitelabel` 字样的提交即白标决策。
- 全部 unmerged 清空后再 commit：`git status --porcelain | awk '$1 ~ /UU|AA|UD|DU|UA|DD|AU/'` 应为空。

### 10.2 结构性陷阱清单（sync 后逐一自查）

| # | 陷阱 | 症状 | 处置 |
|---|------|------|------|
| 1 | **上游 `uv.lock` 无法解析** | `uv lock` / `uv run` 报 `Dependency X has missing source field` | 删除坏 lock 后 `uv lock` 重生成。会丢掉 oss 在 lock 层的 pin（如 webauthn/cbor2 legacy），发版前按需重 pin |
| 2 | **tqdm 只在可选 extras** | CI（`uv sync` 无 extras）下 tqdm 缺失，`_progress_tqdm` 返回 None 挂测试 | 测试内注入 fake `tqdm.auto`（参考 `tests/unit/agents/test_onnx_download.py` 的模式） |
| 3 | **fnos 残留** | 读 `fnos/..` 文件失败；release 脚本/README/测试含 fnos | `grep -rn 'fnos\|FnOS' tests/ src/ scripts/ docs/` 清掉；`release_download_links.py` 删 `fnos_assets/fnos_section`、镜像地址用 `ghcr.io/kolehank/octop` |
| 4 | **自动合并的重复定义** | mypy `no-redef`、tsc `TS2393`、同名测试函数、重复 property | 对照 `66ecf830`（白标版权）与 `upstream/develop` 双版本，删 oss 旧版保留上游新版（或反之，按调用点定） |
| 5 | **前端深度分叉文件混合产物** | tsc 报未定义变量（`committed`/`searchQuery`/`role`/`inputProps`）、丢 JSX 闭合 | 这些文件 oss 与上游差异大（IME 补丁 vs 上游），手动合并时以 **oss IME 语义（`useImeSearchInput`）+ 上游新功能** 为准，参考 66ecf830 同名文件 |
| 6 | **协议/标识符级白标** | 前后端 header/localStorage/日志名不一致 | 逐一核对：`X-Agentbuddy-Access-Token`、`agentbuddy.log` 轮转正则、`agentbuddy:*` localStorage 前缀、`AGENTBUDDY_HOME`/`AGENTBUDDY_*` 环境变量、`/data/.agentbuddy` 挂载、`agentbuddy-desktop-*` 发行物名 |
| 7 | **i18n parity** | `tests/unit/i18n` 挂 | dashboard↔backend 的 `tools` 等命名空间 key 必须同步增删（en/zh × 2 份） |
| 8 | **搜索提供商被上游带回** | `BRAVE_API_KEY`/`brave_search`/`google_search` 又出现 | **brave/google 因国内/私有化内网不可达已移除（2026-11-15 起含 harness registry）**（替换为 doubao/exa，见 `docs/search-engine-extension-plan.md`），同步后 grep 清理：`search_probe`、`env_file.SEARCH_ENV_KEYS`、`tool_catalog`、`SearchConfig`、i18n 词条、`builtinToolIcons`、**harness `_registry.py` 的 Literal/WEB_SEARCH_PROVIDERS/loader、`middleware/conversation_mode.py`+`decision.py` 的搜索工具清单、`brave.py`/`google.py` 文件、vendored `test_web_search_tools.py` 两组期望集合（file 不在根套件收集范围，需手动跑）** |
| 9 | **白标补齐被上游回退** | 移除 brave/google 时连带删掉 doubao/exa 探针用例；`openapi_meta.py` tag 描述写回上游 provider 列表 | 同步后 `git diff <上游>:<file> :<file>` 抽查白标文件；`tests/unit/utils/test_search_probe.py` 必须保留 doubao/exa 用例 |
| 10 | **本地增量函数被上游合并删掉** | mypy F821 `Undefined name`（如 `history.py` 的 `is_valid_screen_key`；repo 的 `list_by_agent_user_filtered`） | 这些是本地 ADR004 大屏会话增量，上游 merge 会改回上游形态。用 `git show develop:<file>` 找回本地版，手工补回（import 加回 / 方法重插） |
| 11 | **白标路径/协议名被上游带回** | 上游新测试写死 `.octop`/`octop.db`/`OCTOP_IN_CONTAINER`（本地是 `.agentbuddy`/`agentbuddy.db`/`AGENTBUDDY_IN_CONTAINER`） | 上游新增测试沿用官方命名。merge 后 grep 新测试，路径/协议名换白标：`.octop`→`.agentbuddy`、`octop.db`→`agentbuddy.db`、`OCTOP_IN_CONTAINER`→`AGENTBUDDY_IN_CONTAINER`、`/.octop/workspaces`→`/.agentbuddy/workspaces` |
| 12 | **TokenHub / Tencent 供应商模板带回** | 设置页出现 `Tencent Cloud TokenHub`；`provider_template.json` 含 `tencent-tokenhub` | 白标去腾讯系：删 harness `provider_template.json` 的 `tencent-tokenhub` 条目（保留其余 tencent 模板，口径需与用户确认）。`presets.py` 里的 `tencent-tokenhub` 只是能力探测（非预设入口），保留无害 |
| 13 | **release_download_links.py 被上游覆写** | 下载页出现 `TencentCloud`/`Octop-*`/fnos 链接；测试断言 fnos_assets | merge 后重写为白标版：`kolehank/Octop` + `agentbuddy-desktop-*` + 无 fnos + 保留上游 lite/full 感知（`docker_image_section(lite, full)`）。与本地 Docker 发布语义对齐：`:{version}`=lite、`-full`=full |
| 14 | **CI Windows 偶发时序失败** | `test_reload_agent_does_not_block_event_loop` 等 1s 硬超时在 Windows runner 偶发 Timeout | 本地既有 flaky（非本次引入）：本地过 + Linux 绿 + Windows 偶红 → 先 rerun 确认；确系时序偶发则接受（不擅改超时）。一轮 CI 约 20-30 分钟，用后台 worker 监控而非主线轮询 |
| 15 | **白标回归（新增代码带回 Octop 命名 / 已删能力被整链同步回来）** | UI 文案/locales 出现 “Octop”；`X-Octop-*` 头（如 MFA 的 `X-Octop-Reauth`）；localStorage `octop:*`；持久化错误码前缀 `octop:stream_errors`/`octop:apiErrors`；`octop.log`；`index.html` `<title>Octop</title>` | 上游每次发版会**新增**带 Octop 命名的代码，不只是改旧文件。同步后必跑 `docs/rebrand-phase2-filesystem-env.md` §9.1 回归扫描（8 组 grep）；判据：用户可见文案改「政务伙伴/agentbuddy」、协议标识改 `X-Agentbuddy-*`/`agentbuddy:*`、持久化错误码改生成端但**保留 legacy 解析**（参照 `i18n/domains/agents.py`）、i18n 键名与 CLI 命令名 `octop` 不改。**另按 `docs/rebrand-phase2-filesystem-env.md` §10 对 `WHITELABEL.md` §P0/P1 逐项复验**——「文件已删」类遗漏（如 CVM 控制台整链、专家模板）grep 名字查不出；默认打开的外部站点（工作台/浏览器起始页）不得指向厂商官网 |
| 16 | **上游重写 Dockerfile 丢失 `COPY packages/`** | Docker Publish 挂：`uv sync` 报 `Distribution not found at file:///app/packages/<member>`（uv workspace `--frozen` 必需） | 恢复 `COPY packages/ ./packages/`（2026-11-15 上游把 `docker/` 改名 `deploy/docker/` 并整文件重写，该行丢失；docker-publish.yml sandbox job 的 context/file 路径也要跟改名） | merge 后 grep Dockerfile：`COPY packages/` 必须仍在 uv sync 之前 |
| 17 | **pyproject 出现两个 `[tool.uv.sources]`** | `uv lock` / `uv sync` 全体解析失败 | 删除上游混入的重复 sources 段（含其 git pin） | merge 后 `grep -c 'tool.uv.sources' pyproject.toml` 应为 1 |
| 18 | **python/脚本批量替换静默失败** | 白标产物名仍是官方命名（如 electron-builder artifactName 输出 `Octop-desktop-*`），CI 冒烟才暴露 | 修回并落 commit；教训：**任何批量替换必须 assert**（replace 后断言旧字符串不存在），禁止裸 replace | 同步脚本 / 一次性替换命令都要带 assert |
| 19 | **上游新增 skills/脚本在 Windows 控制台打中文 JSON 崩溃** | Windows runner cp1252 `UnicodeEncodeError`（office-docs 类脚本 print 中文） | 脚本改 `sys.stdout.buffer.write((json.dumps(..., ensure_ascii=False)+"\n").encode("utf-8"))` + flush；对应测试 `subprocess.run` 加 `encoding="utf-8"` | 上游凡新增 print 中文 JSON 的脚本，同步时统一改字节写入 |
| 20 | **offline bundle 脚本边界条件** | 零剔除时 `.dropped.txt` 不存在 FileNotFoundError；无 `*.tar.gz` 时 `ls` glob 撞 pipefail；sha256sum 兜底扫进子目录 | 已固化修复（`scripts/offline_bundle.sh`：touch 防护、`ls … \|\| true`、`find -type f \| xargs sha256sum`、FILTER EXCLUDE 云链/键鼠链包）；**✅ legacy 根治已实施（2026-11-16 extras 白名单改造）**：根包 pyproject 拆 deploy-legacy/deploy-full 两层 extras，legacy 走 `uv export --no-all-extras --extra deploy-legacy` 解析期整链排除，守卫测试 `tests/unit/test_offline_extras_whitelist.py` 防上游回归（详见 `docs/kylin-legacy-deploy.md` §6） | 新依赖进 lock 时先查 manylinux2014 轮子可得性，再决定 legacy 档取舍 |
| 21 | **revert 上游特性时误伤搭车修复** | revert 某 PR 会连带拆掉同分支上搭车的共享模块改动（如 telegram revert 丢 `stream_close` 等共享能力） | revert 前先 `git log --oneline <该特性分支>` 列搭车提交，逐个确认经别的路径仍在；与本地纠缠的特性默认「代码保留不启用」而非 revert | skip 决策表记一笔"搭车提交清单" |

### 10.3 运行时库（packages/）升级法（2026-11-07 首次，1.0.3b3/b4 同步验证）

上游发版常要求提升 `octop-harness` / `octop-memory` 等 pin（如 b3 要求 harness≥1.0.7、memory≥1.0.3，b4 要求 harness≥1.0.8）。本地 `packages/` 是 **vendored 快照**（无自建 git），且不是纯官方拷贝——带了白标（`~/.agentbuddy` 路径兼容、doubao/exa provider 等）。所以**不能整树替换**，要三方合并：

```bash
# 1) 官方 tag 快照 /tmp/pkg-up/<lib>
git -C ~/source2026/octop-harness archive v1.0.8 | tar -x -C /tmp/pkg-up/harness
# 2) 对每个白标文件三方合并：base=官方旧版 ours=本地 theirs=官方新版
git merge-file -p <theirs> <base> <ours> > <dest>
# 3) 官方独有新增文件直接带入；本地独有（doubao/exa）拷贝回
```

实战要点（harness 1.0.6→1.0.8、memory 1.0.2→1.0.3）：
- harness 白标面 = 9 个文件（`agent.py`、`backends/workspace.py`、`backends/docker_sandbox.py`、`cli/__init__.py`、`cli/config/paths.py`、`init.py`、`providers/__init__.py`、`runtime_env.py`、`builtin/tools/web_search/_registry.py`）+ 独有 `doubao.py`/`exa.py`。官方 1.0.6→1.0.8 只改了其中 2 个（`agent.py`、`docker_sandbox.py`），三方合并全部零冲突
- memory 白标面 = 13 个文件；官方 1.0.2→1.0.3 只改了 `core.py`/`sqlite.py`，其余直接保留本地版
- 判断本地是否有白标差异：`diff -rq packages/<lib>/src /tmp/pkg-up/<lib>/src | grep -v __pycache__`
- 升级后 `pyproject.toml` 的 `>=` pin 随 merge 自动带入（上游 merge 已含），版本号以官方 tag 为准

### 10.4 白标搜索提供商（决策记录）

- brave / google（Google CSE）：国内与私有化内网不可达 → **白标时移除**，以 **豆包（doubao）与 Exa** 替代。
- 移除范围仅限 **Octop 侧**（探测/目录/设置页/词条）；`packages/octop-harness`（上游库）保留全部 provider，避免与上游未来 merge 冲突。
- 既有 `tests/unit/utils/test_search_probe.py` 与 `tests/integration/test_search_api.py` 已断言 brave/google `invalid_config`，是保护性用例。

### 10.4b 白标边界：哪些保留 `octop`、哪些改 `agentbuddy`（2026-12-05 前端测试教训）

**必须保留 `octop`（跨包协议契约，前端/后端/harness 共享，改名会断链）：**

- Skill 前置元数据命名空间：`metadata.octop`（harness 读取；`dashboard/src/pages/Agent/Skills/skillMarkdown.ts` 只解析 `octop:`）。
  **不要**把 SKILL.md 的 frontmatter 改成 `metadata.agentbuddy`。
- 协议响应头 `X-Octop-*`：MCP 空间头（`memory_shared_access.py`）、usage 导出分页头等，属对外/跨包契约。
- 内部握手 env（`OCTOP_HISTORY_V2_ENABLED` 等）与特定 internal 通道名。
- 参考注释：`docs/oss-public-branch-workflow.md` §10.4b 是唯一权威清单，改名前先查这里。

**必须改为 `agentbuddy`（产品面，改错会影响白标与前后端一致）：**

- **认证相关响应头必须前后端同改**：`X-Agentbuddy-Access-Token`（`src/octop/api/deps.py` 与 `dashboard/src/api/request.ts` 的 `ACCESS_TOKEN_RESPONSE_HEADER`）。
  只改一端会让 token 续期失效（v1.2.1 实测 bug：后端已改、前端未改 → renew 后拿不到新 token）。
- 错误码前缀 `agentbuddy:agent_errors.*`（后端 `i18n/domains/agents.py` `_START_ERROR_PREFIX`，前端 `utils/agentError.ts` `MODEL_CONFIG_KEYS` 同前缀）。
- localStorage 键、事件名、CSS class 前缀（如 `agentbuddy-linux-controls`）。

**统一规则**：涉及**跨仓库/跨包解析的格式**（frontmatter、MCP 头、协议头）保留 `octop`；
**单仓库内自用命名**（存储键、class、错误前缀、响应头）改 `agentbuddy`。
改动后跑 `grep -rn "X-Octop-\|metadata:.*agentbuddy\|agentbuddy:\|octop:"` 自查，并跑前端 vitest 确认没有断言与实现错位。

### 10.5 CI 验证流程

- 推 `origin/oss` **不会**触发 CI（`ci.yml` 只监听 `pull_request`；`release.yml` 只监听 `v*` tag）。
- 要跑 make all 验证：`gh pr create --base main --head oss ...`（**只验证、不 merge**），然后 `gh pr checks` 观察：
  `Analyze` / `Build frontends` / `Python 3.12`（lint+typecheck+test）/ `Windows / Python 3.12`。
- 修完一版就 push 一次，PR 自动重跑；后台轮询注意 `make test` 需 ~10–15 分钟。
- 验证通过后 PR 可关闭（不合并 main）。

### 10.6 收尾检查（ship 前）

```bash
uv run ruff check src tests scripts && uv run ruff format --check src tests
uv run mypy src/octop
uv run pytest tests/unit -q            # 关键子集，全量留给 CI
cd dashboard && npx tsc -b && cd ../bigscreen && npx tsc -b
# 敏感内容自检：命令见内网线文档（业务路径 + 业务关键词），输出应为空
```

- 版本号 sync 后跟上游（发版时单独 bump）；oss 的 CHANGELOG 历史未随 merge 并入，发版时整理。

### 10.7 正式发版与修复回流（2026-12-05 v1.2.1 实测）

**发版链路（已核实的固定流程）**：`oss → release/x.y.z → PR → main(merge commit) → main 打 v* tag → 4 个 workflow → sync main→develop`。

1. 从 `oss` 切 release 分支；**先 `git merge origin/main` 对齐 main 未回流的发布修复**（如 office UTF-8 修复），
   版本号类冲突取 ours（新版本），CHANGELOG 两边都保留 —— 不先对齐会让 PR 冲突或丢修复。
2. 补 CHANGELOG 条目 → 开 PR（`--base main`）→ 等 CI 全绿（ci.yml 只认 pull_request）。
3. **merge commit 合并**（不能 squash，main 要能 reconcile）。
4. **手动在 main tip 打 tag**：auto-tag-on-release.yml 监听 `pull_request_target`，在本 fork 上
   （受限环境）会 `startup_failure`，**不要等它**；`git tag -a v$VER origin/main && git push origin v$VER`。
5. tag 触发 Release / Docker Publish / Offline Wheel Bundle / Octop Desktop Package；
   Release 完成后自动 dispatch sync-main-to-develop（main → kolehank develop）。
6. **修复回流（务必做）**：合并回 main 后，release 分支相对 oss 的增量（产品性修复如 request.ts、
   测试白标修正、codeql 豁免等）要 merge 回 oss（release 基于 oss，merge 干净），oss 再走 §4 第 ③ 步进 develop。
   不做回流，下次同步会把修复丢掉。

**本次发版教训（别再踩）**：

- **不要在 oss 上打验证 tag**：曾为“跑一下 CI”在 oss 打 v1.2.1，生成了指向非 main 的 Release，
  后续必须删 tag + 删 Release 重走正式流程。验证 CI 用 PR（`--base main --head oss`，只验证不合并）。
- **fork 的 GitHub Actions 默认禁用**：Settings → Actions → General → Allow 开启，否则 push tag 不触发任何 workflow
  （workflow_dispatch 返回 422 "Actions has been disabled"）。开启前所有 CI 验证只能本地跑。
- 打 tag 前确认 `v$VER` 不存在（`git ls-remote origin refs/tags/v$VER`）——auto-tag 遇已存在 tag 会 skip。

## 11. 本地提交门禁（.githooks/pre-commit）

`make install-hooks` 同时启用 pre-commit：对代码提交跑 `make precommit`（format + lint + typecheck + testmon 增量测试 + bigscreen 检查）+ dashboard build。

- **只改文档（`README*.md`、`docs/**`）的提交直接跳过**——散文改动不会弄坏 lint/typecheck/测试，而整套门禁要数分钟。
- 应急绕过：`SKIP_PRECOMMIT=1 git commit …`（仅当你已经手工跑过等价检查）。
