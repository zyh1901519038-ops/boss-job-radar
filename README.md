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
- **合规低频采集与风控容灾（Human-in-the-Loop）**：本地采用可见 Chromium 持久化会话低频读取；遇滑块/登录验证时自动挂起等待人工介入，超时优雅告警并 100% 保留历史岗位数据。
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
