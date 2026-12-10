import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App';
import type {
  ConfigView,
  JobDetail,
  JobList,
  Overview,
  PrdDocument,
  SessionCheck,
  SessionStatus,
  WorkflowRun,
} from './types';

const BASE_RUN: WorkflowRun = {
  run_id: 'run001abcdef1234',
  trigger_type: 'manual_demo',
  status: 'degraded',
  city: '全国',
  keyword: 'AI 应用',
  started_at: '2026-12-10 09:00:00',
  finished_at: '2026-12-10 09:00:01',
  duration_ms: 128,
  fetched_count: 10,
  new_count: 3,
  updated_count: 7,
  cleaned_llm_count: 0,
  cleaned_rule_count: 10,
  warning_message: null,
  steps: [
    {
      step_id: 1,
      name: '触发与参数校验',
      status: 'success',
      duration_ms: 4,
      detail: '已校验城市和关键词：全国 · AI 应用。',
    },
    {
      step_id: 2,
      name: '采集或接入演示样本',
      status: 'success',
      duration_ms: 15,
      detail: '已接入 10 条基准演示样本。',
    },
    {
      step_id: 3,
      name: 'AI 结构化清洗与降级',
      status: 'degraded',
      duration_ms: 68,
      detail: 'AI 清洗 0 条，规则清洗 10 条。',
    },
    {
      step_id: 4,
      name: '历史库去重与新增打标',
      status: 'success',
      duration_ms: 18,
      detail: '新增 3 条，已有 7 条。',
    },
    {
      step_id: 5,
      name: '入库与看板刷新',
      status: 'success',
      duration_ms: 23,
      detail: '岗位与运行记录已更新。',
    },
  ],
};

const OLDER_RUN: WorkflowRun = {
  ...BASE_RUN,
  run_id: 'run000older99999',
  trigger_type: 'scheduled',
  status: 'success',
  duration_ms: 245,
  new_count: 1,
  started_at: '2026-12-09 09:00:00',
  steps: BASE_RUN.steps.map((s) => ({
    ...s,
    status: 'success',
    detail: `历史批次步骤 ${s.step_id}`,
  })),
};

const BASE_OVERVIEW: Overview = {
  public_demo_mode: true,
  city: '全国',
  keyword: 'AI 应用',
  total_jobs: 10,
  new_today_count: 3,
  avg_salary_min_k: 13.5,
  avg_salary_max_k: 21.8,
  llm_cleaned_count: 2,
  rule_cleaned_count: 8,
  schedule_enabled: true,
  schedule_time: '09:00',
  next_run_time: '2026-12-11T09:00:00+08:00',
  last_run: BASE_RUN,
  active_warning: null,
};

const BASE_JOBS: JobList = {
  total: 2,
  available_skills: ['Python', 'RAG', 'LangChain', '数据分析'],
  available_cities: ['成都'],
  available_experiences: ['3-5年', '在校生'],
  available_educations: ['本科'],
  available_scales: ['20-99人', '100-499人'],
  available_active_statuses: ['刚刚活跃', '今日活跃'],
  items: [
    {
      job_key: 'job_key_001',
      title: '大模型应用工程师',
      company: '蓉智云图科技',
      city: '成都',
      district: '高新区',
      raw_salary: '15-25K·14薪',
      active_status: '刚刚活跃',
      experience: '3-5年',
      education: '本科',
      company_scale: '100-499人',
      raw_tags: ['Python', 'RAG', 'LangChain'],
      source_url:
        'https://www.zhipin.com/web/geek/job?query=%E5%A4%A7%E6%A8%A1%E5%9E%8B%E5%BA%94%E7%94%A8%E5%B7%A5%E7%A8%8B%E5%B8%88&city=101270100',
      salary_min_k: 17.5,
      salary_max_k: 29.2,
      salary_months: 14,
      salary_note: '含14薪折算',
      ai_skills: ['Python', 'RAG', 'LangChain'],
      ai_summary: '大模型应用工程师，聚焦Python',
      clean_mode: 'rule_fallback',
      source_mode: 'demo',
      first_seen_at: '2026-12-10 09:00:01',
      last_seen_at: '2026-12-10 09:00:01',
      is_new_today: true,
    },
    {
      job_key: 'job_key_002',
      title: 'AI 产品运营实习生',
      company: '锦程数字智能',
      city: '成都',
      district: '锦江区',
      raw_salary: '200-300元/天',
      active_status: '今日活跃',
      experience: '在校生',
      education: '本科',
      company_scale: '20-99人',
      raw_tags: ['用户调研', '内容运营', '数据分析'],
      source_url:
        'https://www.zhipin.com/web/geek/job?query=%E5%A4%A7%E6%A8%A1%E5%9E%8B%E5%BA%94%E7%94%A8%E5%B7%A5%E7%A8%8B%E5%B8%88&city=101270100',
      salary_min_k: 4.4,
      salary_max_k: 6.6,
      salary_months: 12,
      salary_note: '按22天日薪折算',
      ai_skills: ['用户调研', '内容运营', '数据分析'],
      ai_summary: 'AI 产品运营实习生，聚焦数据分析',
      clean_mode: 'llm',
      source_mode: 'demo',
      first_seen_at: '2026-12-09 09:00:01',
      last_seen_at: '2026-12-10 09:00:01',
      is_new_today: false,
    },
  ],
};

const JOB_DETAIL: JobDetail = {
  ...BASE_JOBS.items[0],
  raw_payload: {
    title: '大模型应用工程师',
    company: '蓉智云图科技',
    raw_salary: '15-25K·14薪',
    description: '负责企业知识库问答、向量检索和模型评估。',
  },
};

const BASE_CONFIG: ConfigView = {
  city: '全国',
  city_code: '100010000',
  keyword: 'AI 应用',
  schedule_time: '09:00',
  schedule_enabled: true,
  llm_base_url: 'https://api.openai.com/v1',
  llm_api_key_masked: 'sk-****9876',
  has_api_key: true,
  llm_model: 'gpt-4o-mini',
  max_items: 20,
  supported_cities: ['全国', '北京', '上海', '深圳', '广州', '杭州', '成都', '武汉', '宜宾'],
};

const PRD_DOC: PrdDocument = {
  title: '产品需求文档',
  content:
    '# BOSS 直聘岗位智能监控工作流（支持全国多城与 100+ 地级市） PRD\n\n## 第一章 项目背景\n\n支持全国及 100+ 地级市一键切换的招聘情报监控。\n\n| 字段 | 说明 |\n| --- | --- |\n| `job_key` | 去重唯一键 |\n',
};

function mockJson(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function createFetchMock(overrides?: {
  overview?: Overview;
  runs?: WorkflowRun[];
  jobs?: JobList;
  config?: ConfigView;
  sessionStatus?: SessionStatus;
  onSessionCheck?: () => Promise<SessionCheck> | SessionCheck;
}) {
  const overview = overrides?.overview ?? BASE_OVERVIEW;
  const runs = overrides?.runs ?? [BASE_RUN, OLDER_RUN];
  const jobs = overrides?.jobs ?? BASE_JOBS;
  const config = overrides?.config ?? BASE_CONFIG;
  const sessionStatus: SessionStatus =
    overrides?.sessionStatus ??
    (overview.public_demo_mode
      ? {
          last_check: null,
          next_check: null,
          auto_check_enabled: false,
        }
      : {
          last_check: {
            checked_at: '2026-12-11 09:00:00',
            ok: true,
            stage: 'cached',
            code: 0,
            message: '登录态有效',
          },
          next_check: '2026-12-14T09:00:00+08:00',
          auto_check_enabled: true,
        });

  return vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === 'string' ? input : input.toString();
    const method = (init?.method ?? 'GET').toUpperCase();

    if (url === '/api/overview') return mockJson(overview);
    if (url === '/api/runs') return mockJson(runs);
    if (url === '/api/session/status' && method === 'GET') return mockJson(sessionStatus);
    if (url === '/api/session/check' && method === 'POST') {
      if (!sessionStatus.auto_check_enabled) {
        return mockJson({ detail: '公网演示模式不支持登录态自检。' }, 409);
      }
      const result: SessionCheck = overrides?.onSessionCheck
        ? await overrides.onSessionCheck()
        : {
            checked_at: '2026-12-11 09:30:00',
            ok: true,
            stage: 'refreshed',
            code: 0,
            message: '登录态已刷新且有效',
          };
      return mockJson(result);
    }
    if (url.startsWith('/api/jobs/job_key_')) return mockJson(JOB_DETAIL);
    if (url.startsWith('/api/jobs')) return mockJson(jobs);
    if (url === '/api/config' && method === 'GET') return mockJson(config);
    if (url === '/api/config' && method === 'PUT') {
      const body = JSON.parse(String(init?.body ?? '{}'));
      return mockJson({
        ...config,
        ...body,
        has_api_key: body.clear_api_key ? false : config.has_api_key,
        llm_api_key_masked: body.clear_api_key ? '' : config.llm_api_key_masked,
      });
    }
    if (url === '/api/docs/prd') return mockJson(PRD_DOC);
    if (url === '/api/runs/demo' && method === 'POST') {
      const body = JSON.parse(String(init?.body ?? '{}'));
      if (body.simulate_captcha) {
        return mockJson({
          ...BASE_RUN,
          run_id: 'run_captcha_999',
          status: 'warning_captcha',
          warning_message: '检测到 BOSS 直聘安全验证，已停止本次采集并保留历史岗位。',
        });
      }
      return mockJson({
        ...BASE_RUN,
        run_id: 'run_demo_new_888',
        fetched_count: body.simulate_new_batch ? 13 : 10,
        new_count: body.simulate_new_batch ? 3 : 0,
      });
    }
    if (url === '/api/runs/live' && method === 'POST') {
      return mockJson({
        mode: 'cloud_demo_notice',
        message: '当前为公网云端演示环境，请点击【运行演示工作流】体验完整链路。',
      });
    }
    return mockJson({ detail: 'Not found' }, 404);
  });
}

describe('BOSS 岗位智能监控雷达前端控制台', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('1. 渲染顶部品牌、公网演示模式徽章、监控目标与 4 格 KPI 指标', async () => {
    const fetchMock = createFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);

    expect(await screen.findByText('BOSS 岗位智能监控雷达')).toBeInTheDocument();
    expect(screen.getByText('公网演示模式')).toBeInTheDocument();
    expect(screen.getByText('监控目标：全国 · AI 应用')).toBeInTheDocument();
    expect(screen.getByText('监控岗位清单（全国）')).toBeInTheDocument();
    expect(screen.getByText('13.5K – 21.8K')).toBeInTheDocument();
    expect(screen.getByText('+3 增量')).toBeInTheDocument();
    expect(screen.getByText('每日 09:00')).toBeInTheDocument();
  });

  it('2. 在本地采集模式下渲染本地采集徽章', async () => {
    const fetchMock = createFetchMock({
      overview: { ...BASE_OVERVIEW, public_demo_mode: false },
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    expect(await screen.findByText('本地采集模式')).toBeInTheDocument();
  });

  it('3. 正确渲染 5 步 AI 自动化工作流节点与耗时', async () => {
    const fetchMock = createFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    expect(await screen.findByText('触发与参数校验')).toBeInTheDocument();
    expect(screen.getByText('采集或接入演示样本')).toBeInTheDocument();
    expect(screen.getByText('AI 结构化清洗与降级')).toBeInTheDocument();
    expect(screen.getByText('历史库去重与新增打标')).toBeInTheDocument();
    expect(screen.getByText('入库与看板刷新')).toBeInTheDocument();
    expect(screen.getByText('68 ms')).toBeInTheDocument();
  });

  it('4. 展开执行历史面板并切换查看历史批次轨迹', async () => {
    const user = userEvent.setup();
    const fetchMock = createFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    await screen.findByText('触发与参数校验');

    await user.click(screen.getByRole('button', { name: /执行历史/ }));
    expect(screen.getByText('#run000ol')).toBeInTheDocument();

    await user.click(screen.getByText('#run000ol'));
    expect(await screen.findByText('历史批次步骤 1')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /返回最新批次/ })).toBeInTheDocument();
  });

  it('5. 展示岗位表格中的今日新增徽章、薪资折算说明与 3 个 AI 技能标签', async () => {
    const fetchMock = createFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    expect(await screen.findByText('大模型应用工程师')).toBeInTheDocument();
    expect(screen.getByText('今日新增')).toBeInTheDocument();
    expect(screen.getByText('15-25K·14薪')).toBeInTheDocument();
    expect(screen.getByText('17.5–29.2K')).toBeInTheDocument();
    expect(screen.getByText('含14薪折算')).toBeInTheDocument();
    expect(screen.getByText('按22天日薪折算')).toBeInTheDocument();
    const goLinks = screen.getAllByRole('link', { name: /搜同款岗位|直达详情/ });
    expect(goLinks[0]).toHaveAttribute(
      'href',
      'https://www.zhipin.com/web/geek/job?query=%E5%A4%A7%E6%A8%A1%E5%9E%8B%E5%BA%94%E7%94%A8%E5%B7%A5%E7%A8%8B%E5%B8%88&city=101270100'
    );
    expect(goLinks[0]).toHaveAttribute('target', '_blank');
    expect(goLinks[0]).toHaveAttribute('rel', 'noopener noreferrer');
  });

  it('6. 关键词搜索与仅看今日新增开关透传正确查询参数', async () => {
    const user = userEvent.setup();
    const fetchMock = createFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    await screen.findByText('大模型应用工程师');

    const searchInput = screen.getByLabelText('搜索岗位');
    await user.type(searchInput, 'RAG');

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining('/api/jobs?q=RAG'),
        expect.any(Object)
      );
    });

    await user.click(screen.getByRole('switch', { name: /仅看今日新增/ }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining('new_only=true'),
        expect.any(Object)
      );
    });
  });

  it('7. 最低月薪筛选与导出 CSV/JSON 链接自动透传当前筛选条件', async () => {
    const user = userEvent.setup();
    const fetchMock = createFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    await screen.findByText('大模型应用工程师');

    await user.selectOptions(screen.getByLabelText('最低月薪筛选'), '15');

    await waitFor(() => {
      const csvLink = screen.getByRole('link', { name: /导出 CSV/ });
      const jsonLink = screen.getByRole('link', { name: /导出 JSON/ });
      expect(csvLink).toHaveAttribute('href', expect.stringContaining('min_salary=15'));
      expect(csvLink).toHaveAttribute('href', expect.stringContaining('format=csv'));
      expect(jsonLink).toHaveAttribute('href', expect.stringContaining('format=json'));
    });
  });

  it('8. 点击清洗对比打开抽屉并展示 Raw Payload 与结构化清洗结果', async () => {
    const user = userEvent.setup();
    const fetchMock = createFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    await screen.findByText('大模型应用工程师');

    const buttons = screen.getAllByRole('button', { name: /清洗对比/ });
    await user.click(buttons[0]);

    const dialog = await screen.findByRole('dialog', { name: '清洗前后对比抽屉' });
    expect(within(dialog).getByText('原始采集字段（Raw Payload）')).toBeInTheDocument();
    expect(within(dialog).getByText('AI 结构化清洗结果')).toBeInTheDocument();
    expect(
      within(dialog).getByText('负责企业知识库问答、向量检索和模型评估。')
    ).toBeInTheDocument();
    expect(within(dialog).getByText('job_key_001')).toBeInTheDocument();
    const bossLink = within(dialog).getByRole('link', { name: /前往 BOSS 搜同款岗位|前往 BOSS 真实详情页/ });
    expect(bossLink).toHaveAttribute(
      'href',
      'https://www.zhipin.com/web/geek/job?query=%E5%A4%A7%E6%A8%A1%E5%9E%8B%E5%BA%94%E7%94%A8%E5%B7%A5%E7%A8%8B%E5%B8%88&city=101270100'
    );
    expect(bossLink).toHaveAttribute('target', '_blank');
    expect(bossLink).toHaveAttribute('rel', 'noopener noreferrer');
  });

  it('9. 任务配置抽屉展示脱敏 API Key 并支持清空 Key 提交', async () => {
    const user = userEvent.setup();
    const fetchMock = createFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    await screen.findByText('BOSS 岗位智能监控雷达');

    await user.click(screen.getByRole('button', { name: /任务配置/ }));
    const dialog = await screen.findByRole('dialog', { name: '任务配置抽屉' });

    expect(
      within(dialog).getByText(/支持全国及 9 个主要城市\/地级市一键搜索选择/)
    ).toBeInTheDocument();
    expect(within(dialog).getByText('✓ 已匹配内置城市：全国')).toBeInTheDocument();
    expect(within(dialog).getByText(/sk-\*\*\*\*9876/)).toBeInTheDocument();
    const clearCheckbox = within(dialog).getByLabelText(/清空已保存的 API Key/);
    await user.click(clearCheckbox);

    await user.click(within(dialog).getByRole('button', { name: /保存配置/ }));

    await waitFor(() => {
      const putCall = fetchMock.mock.calls.find(
        ([url, init]) => url === '/api/config' && init?.method === 'PUT'
      );
      expect(putCall).toBeTruthy();
      const sentBody = JSON.parse(String(putCall?.[1]?.body));
      expect(sentBody.clear_api_key).toBe(true);
      expect(sentBody.llm_api_key).toBeUndefined();
    });
  });

  it('10. 点击需求文档与复盘打开 PRD 弹窗并渲染 Markdown 内容', async () => {
    const user = userEvent.setup();
    const fetchMock = createFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    await screen.findByText('BOSS 岗位智能监控雷达');

    await user.click(screen.getByRole('button', { name: /需求文档与复盘/ }));
    const dialog = await screen.findByRole('dialog', { name: '需求文档与技术复盘' });
    expect(
      within(dialog).getByText('BOSS 直聘岗位智能监控工作流（支持全国多城与 100+ 地级市） PRD')
    ).toBeInTheDocument();
    expect(within(dialog).getByText('第一章 项目背景')).toBeInTheDocument();
    expect(within(dialog).getByText('去重唯一键')).toBeInTheDocument();
  });

  it('11. 当存在 active_warning 时渲染琥珀黄风控告警条且保留历史岗位', async () => {
    const fetchMock = createFetchMock({
      overview: {
        ...BASE_OVERVIEW,
        active_warning: {
          level: 'warning',
          code: 'captcha_required',
          message: '检测到 BOSS 直聘安全验证，已停止本次采集并保留历史岗位。',
        },
      },
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    const banner = await screen.findByTestId('captcha-warning-banner');
    expect(banner).toHaveTextContent('风控安全验证告警');
    expect(banner).toHaveTextContent('检测到 BOSS 直聘安全验证');
    expect(screen.getByText('大模型应用工程师')).toBeInTheDocument();
  });

  it('12. 公网演示模式点击立即抓取展示优雅云端提示条', async () => {
    const user = userEvent.setup();
    const fetchMock = createFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    await screen.findByText('BOSS 岗位智能监控雷达');

    await user.click(screen.getByRole('button', { name: /立即抓取/ }));
    const notice = await screen.findByTestId('cloud-notice-banner');
    expect(notice).toHaveTextContent('当前为公网云端演示环境');
  });

  it('13. 运行演示工作流下拉菜单支持触发模拟增量新批次', async () => {
    const user = userEvent.setup();
    const fetchMock = createFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    await screen.findByText('BOSS 岗位智能监控雷达');

    await user.click(screen.getByRole('button', { name: /运行演示工作流/ }));
    await user.click(screen.getByRole('menuitem', { name: /模拟增量新批次/ }));

    await waitFor(() => {
      const demoCall = fetchMock.mock.calls.find(
        ([url, init]) => url === '/api/runs/demo' && init?.method === 'POST'
      );
      expect(demoCall).toBeTruthy();
      expect(JSON.parse(String(demoCall?.[1]?.body))).toEqual({
        simulate_new_batch: true,
      });
    });
  });

  it('14. 运行演示工作流下拉菜单支持触发模拟滑块风控容灾', async () => {
    const user = userEvent.setup();
    const fetchMock = createFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    await screen.findByText('BOSS 岗位智能监控雷达');

    await user.click(screen.getByRole('button', { name: /运行演示工作流/ }));
    await user.click(screen.getByRole('menuitem', { name: /模拟滑块风控容灾/ }));

    await waitFor(() => {
      const demoCall = fetchMock.mock.calls.find(
        ([url, init]) => url === '/api/runs/demo' && init?.method === 'POST'
      );
      expect(demoCall).toBeTruthy();
      expect(JSON.parse(String(demoCall?.[1]?.body))).toEqual({
        simulate_captcha: true,
      });
    });
  });

  it('15. 支持内置地级市（如宜宾）与自定义区县实时提示并提交保存', async () => {
    const user = userEvent.setup();
    const fetchMock = createFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    expect(await screen.findByText('监控目标：全国 · AI 应用')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /任务配置/ }));
    const dialog = await screen.findByRole('dialog', { name: '任务配置抽屉' });
    const cityInput = within(dialog).getByLabelText('目标城市');

    await user.clear(cityInput);
    await user.type(cityInput, '宜宾');
    expect(within(dialog).getByText('✓ 已匹配内置城市：宜宾')).toBeInTheDocument();

    await user.clear(cityInput);
    await user.type(cityInput, '长宁县');
    expect(
      within(dialog).getByText('✓ 支持自定义地区「长宁县」：保存后将自动采用全国编码联合检索')
    ).toBeInTheDocument();

    await user.click(within(dialog).getByRole('button', { name: /保存配置/ }));

    await waitFor(() => {
      const putCall = fetchMock.mock.calls.find(
        ([url, init]) => url === '/api/config' && init?.method === 'PUT'
      );
      expect(putCall).toBeTruthy();
      expect(JSON.parse(String(putCall?.[1]?.body)).city).toBe('长宁县');
    });
  });

  it('16. 支持选择自定义月薪区间筛选并透传至查询接口与 CSV/JSON 导出链接', async () => {
    const user = userEvent.setup();
    const fetchMock = createFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    await screen.findByText('大模型应用工程师');

    await user.selectOptions(screen.getByLabelText('最低月薪筛选'), '__custom__');

    const minInput = screen.getByLabelText('自定义最低月薪');
    const maxInput = screen.getByLabelText('自定义最高月薪');
    await user.type(minInput, '6');
    await user.type(maxInput, '15');

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining('min_salary=6'),
        expect.any(Object)
      );
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining('max_salary=15'),
        expect.any(Object)
      );
      const csvLink = screen.getByRole('link', { name: /导出 CSV/ });
      const jsonLink = screen.getByRole('link', { name: /导出 JSON/ });
      expect(csvLink).toHaveAttribute('href', expect.stringContaining('min_salary=6'));
      expect(csvLink).toHaveAttribute('href', expect.stringContaining('max_salary=15'));
      expect(jsonLink).toHaveAttribute('href', expect.stringContaining('min_salary=6'));
      expect(jsonLink).toHaveAttribute('href', expect.stringContaining('max_salary=15'));
    });

    await user.click(screen.getByLabelText('清除自定义月薪'));
    expect(screen.queryByLabelText('自定义最低月薪')).not.toBeInTheDocument();
  });

  it('17. 支持 BOSS 风格多维筛选（求职类型/经验/学历/规模/活跃度/自定义技能）与一键清空筛选', async () => {
    const user = userEvent.setup();
    const fetchMock = createFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    await screen.findByText('大模型应用工程师');

    await user.selectOptions(screen.getByLabelText('求职类型筛选'), '全职');
    await user.selectOptions(screen.getByLabelText('工作经验筛选'), '3-5年');
    await user.selectOptions(screen.getByLabelText('学历要求筛选'), '本科');
    await user.selectOptions(screen.getByLabelText('公司规模筛选'), '100-499人');
    await user.selectOptions(screen.getByLabelText('HR 活跃度筛选'), '刚刚活跃');
    await user.selectOptions(screen.getByLabelText('技能标签筛选'), '__custom__');

    const customSkillInput = screen.getByLabelText('自定义技能输入');
    await user.type(customSkillInput, 'FastAPI');

    await waitFor(() => {
      const csvLink = screen.getByRole('link', { name: /导出 CSV/ });
      const href = csvLink.getAttribute('href') ?? '';
      expect(href).toContain('job_type=%E5%85%A8%E8%81%8C');
      expect(href).toContain('experience=3-5%E5%B9%B4');
      expect(href).toContain('education=%E6%9C%AC%E7%A7%91');
      expect(href).toContain('company_scale=100-499%E4%BA%BA');
      expect(href).toContain('active_status=%E5%88%9A%E5%88%9A%E6%B4%BB%E8%B7%83');
      expect(href).toContain('skill=FastAPI');
    });

    await user.click(screen.getByRole('button', { name: /清空筛选/ }));

    await waitFor(() => {
      expect(screen.queryByLabelText('自定义技能输入')).not.toBeInTheDocument();
      const csvLink = screen.getByRole('link', { name: /导出 CSV/ });
      const href = csvLink.getAttribute('href') ?? '';
      expect(href).not.toContain('job_type=');
      expect(href).not.toContain('education=');
      expect(href).not.toContain('skill=');
    });
  });

  it('18. 每周自检发现登录态失效时渲染 SESSION_EXPIRED 告警并给出修复命令', async () => {
    const fetchMock = createFetchMock({
      overview: {
        ...BASE_OVERVIEW,
        active_warning: {
          level: 'warning',
          code: 'session_expired',
          message: 'BOSS 登录态已失效（业务码 37），定时采集会持续失败。',
        },
      },
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    const banner = await screen.findByTestId('captcha-warning-banner');
    expect(banner).toHaveTextContent('登录态已失效');
    expect(banner).toHaveTextContent('SESSION_EXPIRED');
    expect(banner).toHaveTextContent('login_once.py');
    expect(banner).not.toHaveTextContent('重新运行演练');
    expect(screen.getByText('大模型应用工程师')).toBeInTheDocument();
  });

  it('19. 公网演示模式下登录态模块展示免登录说明且不展示自检按钮', async () => {
    const fetchMock = createFetchMock();
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    const card = await screen.findByTestId('session-status-card');
    expect(card).toHaveTextContent('公网演示模式 · 免登录');
    expect(within(card).queryByRole('button', { name: /立即自检/ })).not.toBeInTheDocument();
    expect(
      fetchMock.mock.calls.some(([url]) => url === '/api/session/check')
    ).toBe(false);
  });

  it('20. 本地采集模式下展示登录态有效状态、上次检查与下次周检时间', async () => {
    const fetchMock = createFetchMock({
      overview: { ...BASE_OVERVIEW, public_demo_mode: false },
      sessionStatus: {
        last_check: {
          checked_at: '2026-12-11 09:00:00',
          ok: true,
          stage: 'cached',
          code: 0,
          message: '登录态有效',
        },
        next_check: '2026-12-14T09:00:00+08:00',
        auto_check_enabled: true,
      },
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    const card = await screen.findByTestId('session-status-card');
    expect(card).toHaveTextContent('有效');
    expect(card).toHaveTextContent('2026-12-11 09:00');
    expect(card).toHaveTextContent('2026-12-14 09:00');
    expect(within(card).getByRole('button', { name: /立即自检/ })).toBeEnabled();
  });

  it('21. 本地采集模式下展示登录态已过期状态与过期原因', async () => {
    const fetchMock = createFetchMock({
      overview: { ...BASE_OVERVIEW, public_demo_mode: false },
      sessionStatus: {
        last_check: {
          checked_at: '2026-12-11 08:45:00',
          ok: false,
          stage: 'expired',
          code: 37,
          message: 'BOSS 登录态已失效，请重新扫码登录',
        },
        next_check: '2026-12-14T09:00:00+08:00',
        auto_check_enabled: true,
      },
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    const card = await screen.findByTestId('session-status-card');
    expect(card).toHaveTextContent('已过期');
    expect(card).toHaveTextContent('2026-12-11 08:45');
    expect(card).toHaveTextContent('BOSS 登录态已失效，请重新扫码登录');
  });

  it('22. 本地采集模式点击立即自检触发 POST /api/session/check 并刷新状态', async () => {
    const user = userEvent.setup();
    let resolveCheck: ((value: SessionCheck) => void) | null = null;
    const fetchMock = createFetchMock({
      overview: { ...BASE_OVERVIEW, public_demo_mode: false },
      sessionStatus: {
        last_check: null,
        next_check: '2026-12-14T09:00:00+08:00',
        auto_check_enabled: true,
      },
      onSessionCheck: () =>
        new Promise<SessionCheck>((resolve) => {
          resolveCheck = resolve;
        }),
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);
    const card = await screen.findByTestId('session-status-card');
    expect(card).toHaveTextContent('尚未检测');

    const checkBtn = within(card).getByRole('button', { name: /立即自检/ });
    await user.click(checkBtn);

    expect(within(card).getByRole('button', { name: /自检中/ })).toBeDisabled();

    resolveCheck!({
      checked_at: '2026-12-11 10:15:00',
      ok: true,
      stage: 'refreshed',
      code: 0,
      message: '登录态已刷新',
    });

    await waitFor(() => {
      expect(card).toHaveTextContent('有效');
      expect(card).toHaveTextContent('2026-12-11 10:15');
    });
    expect(
      fetchMock.mock.calls.some(
        ([url, init]) => url === '/api/session/check' && init?.method === 'POST'
      )
    ).toBe(true);
  });
});
