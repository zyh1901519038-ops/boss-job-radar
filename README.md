# BOSS 直聘岗位智能监控工作流（Boss Job Radar）

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Render%20%E5%85%AC%E7%BD%91%E5%9C%A8%E7%BA%BF%E4%BD%93%E9%AA%8C-4F46E5?style=flat-square)](https://boss-job-radar.onrender.com)
[![CI](https://github.com/zyh1901519038-ops/boss-job-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/zyh1901519038-ops/boss-job-radar/actions/workflows/ci.yml)

面向非技术求职者、招聘运营与 AI 产品研发团队的 **BOSS 直聘岗位智能监控与 AI 自动化清洗工作台**。默认目标范围为**全国**（`100010000`），内置 **100+ 全国省会与地级市真实编码**（含宜宾、绵阳、温州、珠海等），并支持输入任意区县自动回退全国联合检索。

通过「**公网在线演示 + 本地双击低频采集**」双形态架构，将非标招聘卡片一键转化为统一 12 薪标准月薪、3 项核心技能标签与 25 字亮点摘要，并提供 5 步可视化流水线、历史库增量去重与人机协同风控容灾。

---

## 在线体验与文档

- **公网在线演示入口**：https://boss-job-radar.onrender.com （部署于 Render 免费容器，免登录即刻体验 5 步 AI 自动化工作流、清洗前后对比、增量打标与滑块风控容灾）
- **完整中文 PRD 与技术复盘**：查看 [README_PRD.md](README_PRD.md)（亦内置于控制台右上角「需求文档与复盘」弹窗中）

---

## 核心亮点

- **全国多城一键切换 + 任意区县兜底**：默认目标范围为「全国」（`100010000`），内置 100+ 全国省会与地级市真实 BOSS 直聘城市编码（含北京、上海、深圳、广州、杭州、成都、宜宾、绵阳、温州、珠海等）；支持输入任意未收录区县自动回退全国编码并拼接搜索关键词联合检索。
- **5 步可视化 AI 自动化流水线**：`触发与参数校验 → 采集/样本接入 → AI 结构化清洗与降级 → 历史库去重与新增打标 → 入库与看板刷新`，每步记录状态、耗时（ms）与摘要，支持回放最近 30 批次执行历史。
- **5 类杂乱薪资统一折算 12 薪**：自动将 `15-25K·14薪`、`200-300元/天`、`24-36万/年`、`8-12K`、`面议` 精准折算为 12 薪标准月薪（K）并标注折算说明。
- **大模型清洗 + 确定性规则零故障降级**：兼容 OpenAI 接口提取 3 个互异技能标签与 25 字亮点摘要；无 API Key 或接口异常时无缝降级至确定性规则引擎，支持 Raw → Structured 清洗对比抽屉。
- **接口直连采集 + 浏览器兜底**：优先用登录态直接调用 BOSS joblist 接口（20 条约 5 秒，不加载列表页）；接口失效时回退到可见 Chrome 持久化会话，遇滑块/登录验证自动挂起等待人工介入，超时优雅告警并 100% 保留历史岗位数据。
- **多维筛选与安全导出**：支持关键词、仅看「今日新增」、最低月薪、技能快筛与薪资排序，一键导出防公式注入的 UTF-8 BOM CSV 或 JSON。

---

## 界面预览（1440×900）

### 1. 主控制台与 5 步 AI 自动化工作流
![主控制台与岗位清单](docs/screenshots/01-dashboard.png)

### 2. 数据清洗前后对比抽屉（Raw → Structured）
![清洗前后对比抽屉](docs/screenshots/02-diff-drawer.png)

### 3. 内置中文 PRD 需求文档与技术复盘弹窗
![内置 PRD 需求文档弹窗](docs/screenshots/03-prd-modal.png)

---

## 采集链路：接口直连优先，浏览器兜底

BOSS 已对 `/web/geek/jobs` 加了页面级门槛：未完成简历引导时无条件重定向到 `/web/geek/guide`，
再叠加反自动化检测（`README_PRD.md` 里记的 `code=37` / `_security_check=1~5`）。
但数据接口 `/wapi/zpgeek/search/joblist.json` 在登录态下仍然直接可用。

因此采集分两条路：

| 路径 | 触发条件 | 特点 |
|---|---|---|
| **接口直连**（默认） | 本地 profile 有有效登录 cookie | 不加载列表页、不启动页面脚本，20 条约 5 秒 |
| **浏览器兜底** | 接口返回非 0 业务码 | patchright + 真 Chrome 持久化 profile，人工验证可介入 |

浏览器兜底的两处坑（都已处理）：

- **卡片选择器随版本变化**：2026 版列表用 `.job-card-box` + `a.job-name` + `.boss-name` + `.job-salary`，
  旧版的 `.company-name` / `.job-area` / `.salary` 已移除，代码里两套都试。
- **薪资数字是图标字体**：`span.job-salary` 里的数字实际是 Unicode 私有区字符（`U+E031` 起连续 10 个对应 0-9），
  `decode_salary()` 负责还原，认不出的私有区字符直接丢弃，避免把乱码写进库。

实现位置：

- `backend/boss_api.py` — 会话刷新（首页取 UA + cookie，15 分钟内复用）、分页调用 joblist、字段映射
- `backend/stealth.py` — 反自动化加固：patchright 关掉 CDP `Runtime.enable` 侧信道、真 Chrome 启动参数、`--no-proxy-server`、首页预热、贝塞尔轨迹、风控冷却、指纹自检
- `backend/collector.py` — `collect_live` 先走接口，失败自动回退浏览器

### 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `BOSS_SOURCE` | `auto` | `auto` 接口优先可回退；`api` 只用接口；`browser` 只用浏览器 |
| `BOSS_DIRECT` | `1` | 禁用系统代理直连，避开 `127.0.0.1:7890` 这类共享出口 |
| `BOSS_PROXY` | 空 | 住宅/粘性代理，`http://user:pass@host:port`；支持 `{session}` 占位 |
| `BOSS_PROXY_SESSION` | 空 | 替换 `BOSS_PROXY` 里的 `{session}`，用于固定同一出口 |
| `BOSS_SESSION_TTL` | `900` | 会话缓存秒数 |
| `BOSS_WARMUP` | `1` | 浏览器路径是否先走首页预热 |
| `BOSS_HEADLESS` | `0` | 浏览器路径是否无头（风控下不建议开） |
| `BOSS_VERIFY_WAIT` | `120` | 命中验证时等待人工处理秒数 |
| `BOSS_COOLDOWN_SECONDS` | `1800` | 命中验证后的冷却期，期间拒绝重复采集 |
| `BOSS_SESSION_CHECK_WEEKDAY` | `mon` | 登录态周检的星期（APScheduler 的 day_of_week） |
| `BOSS_SESSION_CHECK_TIME` | `09:00` | 登录态周检时刻，本地时区 |

### 登录态周检与告警

`zp_at` 会自然过期，过期后接口返回非 0 业务码，定时采集会**静默连续失败**。所以加了一条独立巡检：

1. **每周一 09:00** 自动执行（`backend/scheduler.py` 的 `weekly_session_check`），**不受采集开关影响**；
2. 探测先复用磁盘会话缓存打一次 `pageSize=1` 的轻量请求，**不开浏览器**；失败才刷新会话复探一次；
3. 判定失效后写入 `session_checks` 表，`/api/overview` 的 `active_warning` 变成
   `code: "session_expired"`，前端渲染琥珀色 `SESSION_EXPIRED` 告警条并给出修复命令；
4. 服务**启动时只读缓存**探测（`allow_refresh=False`），结论不明就返回 `skipped`——既不弹窗也不误报；
5. 重新扫码登录后，下一次探测通过即自动清除告警。

告警优先级：`waiting_human_verify`（正在等人验证）> `session_expired` > `captcha_required`（上次采集被风控）。

接口与脚本：

```bash
GET  /api/session/status     # 最近一次结论 + 下次检查时间（公网演示模式下 auto_check_enabled=false）
POST /api/session/check      # 立即自检（公网演示模式返回 409）
.venv\Scripts\python tools\check_session.py   # 命令行自检，退出码 0 有效 / 1 失效 / 2 结论未知
```

### 运维脚本

```bash
# 1. 环境自检：9 项指纹逐条 PASS/FAIL，并截 sannysoft 全页图
.venv\Scripts\python tools\check_env.py

# 2. 登录一次，登录态写入 data/browser_profile
.venv\Scripts\python tools\login_once.py

# 3. 单次采集验证（默认 全国 / AI 应用）
.venv\Scripts\python tools\try_collect.py 成都 Python

# 4. 页面落点诊断：区分「风控」与「登录墙/简历引导」
.venv\Scripts\python tools\inspect_page.py --pilot

# 5. 登录态自检（周检同款逻辑，可随时手动跑）
.venv\Scripts\python tools\check_session.py
```

---

## 快速启动

### 方式一：本地双击一键启动（推荐非技术用户）
- **Windows**：双击根目录 `启动工具_Windows.bat`
- **macOS**：双击根目录 `启动工具_Mac.command`（首次需 `chmod +x "启动工具_Mac.command"`）

### 方式二：开发者命令行启动

```bash
# 1. 安装后端依赖
pip install -r requirements.txt

# 2. 构建前端静态资源
cd frontend && npm ci && npm run build && cd ..

# 3. 启动服务（公网演示模式）
PUBLIC_DEMO_MODE=true uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

### 方式三：Docker 容器运行

```bash
docker build -t boss-job-radar .
docker run -p 8000:8000 -e PUBLIC_DEMO_MODE=true boss-job-radar
```

---

## 测试与质量保障

```bash
# 后端代码检查与 63 项单元测试
ruff check backend tests
pytest -v

# 前端类型检查、15 项 Vitest 单元测试与生产构建
cd frontend
npx tsc --noEmit
npm test
npm run build
```
