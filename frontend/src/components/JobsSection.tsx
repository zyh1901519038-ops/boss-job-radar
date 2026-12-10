import { useState } from 'react';
import {
  ArrowDownToLine,
  ArrowRight,
  Columns2,
  ExternalLink,
  Filter,
  Search,
  Sparkles,
  X,
} from 'lucide-react';
import { getExportUrl } from '../api';
import type { JobFilters, JobItem, JobList, JobSort } from '../types';

interface JobsSectionProps {
  jobList: JobList | null;
  filters: JobFilters;
  loading: boolean;
  targetCity?: string;
  onChangeFilters: (next: JobFilters) => void;
  onSelectJob: (job: JobItem) => void;
}

const CUSTOM_OPTION = '__custom__';

const JOB_TYPE_OPTIONS = ['全职', '实习'];

const MIN_SALARY_OPTIONS: { label: string; value: number | undefined }[] = [
  { label: '月薪不限', value: undefined },
  { label: '≥ 3K（实习/入门）', value: 3 },
  { label: '≥ 5K', value: 5 },
  { label: '≥ 8K', value: 8 },
  { label: '≥ 10K', value: 10 },
  { label: '≥ 12K', value: 12 },
  { label: '≥ 15K', value: 15 },
  { label: '≥ 18K', value: 18 },
  { label: '≥ 20K', value: 20 },
  { label: '≥ 25K', value: 25 },
  { label: '≥ 30K', value: 30 },
  { label: '≥ 40K', value: 40 },
];

const PRESET_SALARY_VALUES = new Set(
  MIN_SALARY_OPTIONS.map((opt) => opt.value).filter((v): v is number => v !== undefined)
);

const DEFAULT_EXPERIENCES = ['在校·应届', '1年以内', '1-3年', '3-5年', '5-10年', '经验不限'];
const DEFAULT_EDUCATIONS = ['大专', '本科', '硕士', '博士', '学历不限'];
const DEFAULT_SCALES = [
  '0-20人',
  '20-99人',
  '100-499人',
  '500-999人',
  '1000-9999人',
  '10000人以上',
];
const DEFAULT_ACTIVE_STATUSES = ['刚刚活跃', '今日活跃', '3日内活跃', '本周活跃'];

const SORT_OPTIONS: { label: string; value: JobSort }[] = [
  { label: '最新发现', value: 'newest' },
  { label: '薪资降序', value: 'salary_desc' },
  { label: '薪资升序', value: 'salary_asc' },
];

function mergeOptions(defaults: string[], extras?: string[]): string[] {
  const seen = new Set(defaults);
  const merged = [...defaults];
  for (const item of extras ?? []) {
    if (item && !seen.has(item)) {
      seen.add(item);
      merged.push(item);
    }
  }
  return merged;
}

function parseSalaryInput(raw: string): number | undefined {
  const trimmed = raw.trim();
  if (!trimmed) return undefined;
  const num = Number(trimmed);
  if (!Number.isFinite(num) || num < 0) return undefined;
  return num;
}

function formatStandardSalary(job: JobItem): string {
  if (job.salary_min_k === null || job.salary_max_k === null) {
    return '面议 / 待议';
  }
  if (job.salary_min_k === job.salary_max_k) {
    return `${job.salary_min_k.toFixed(1)}K/月`;
  }
  return `${job.salary_min_k.toFixed(1)}–${job.salary_max_k.toFixed(1)}K`;
}

const SELECT_CLS =
  'whitespace-nowrap rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-700 transition focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/15';

export function JobsSection({
  jobList,
  filters,
  loading,
  targetCity,
  onChangeFilters,
  onSelectJob,
}: JobsSectionProps) {
  const [customSalaryMode, setCustomSalaryMode] = useState(false);
  const [customSkillMode, setCustomSkillMode] = useState(false);

  const items = jobList?.items ?? [];
  const total = jobList?.total ?? 0;
  const availableSkills = jobList?.available_skills ?? [];
  const experienceOptions = mergeOptions(DEFAULT_EXPERIENCES, jobList?.available_experiences);
  const educationOptions = mergeOptions(DEFAULT_EDUCATIONS, jobList?.available_educations);
  const scaleOptions = mergeOptions(DEFAULT_SCALES, jobList?.available_scales);
  const activeStatusOptions = mergeOptions(
    DEFAULT_ACTIVE_STATUSES,
    jobList?.available_active_statuses
  );
  const displayCity = filters.city || targetCity || '全国';

  const isCustomSalaryActive =
    customSalaryMode ||
    filters.max_salary !== undefined ||
    (filters.min_salary !== undefined && !PRESET_SALARY_VALUES.has(filters.min_salary));

  const isCustomSkillActive =
    customSkillMode || Boolean(filters.skill && !availableSkills.includes(filters.skill));

  const salarySelectValue = isCustomSalaryActive
    ? CUSTOM_OPTION
    : filters.min_salary !== undefined
      ? String(filters.min_salary)
      : '';

  const skillSelectValue = isCustomSkillActive ? CUSTOM_OPTION : (filters.skill ?? '');

  const hasActiveFilters = Boolean(
    filters.q ||
      filters.new_only ||
      filters.min_salary !== undefined ||
      filters.max_salary !== undefined ||
      filters.job_type ||
      filters.experience ||
      filters.education ||
      filters.company_scale ||
      filters.active_status ||
      filters.skill ||
      filters.clean_mode ||
      customSalaryMode ||
      customSkillMode
  );

  const resetFilters = () => {
    setCustomSalaryMode(false);
    setCustomSkillMode(false);
    onChangeFilters({ sort: filters.sort ?? 'newest' });
  };

  return (
    <section
      aria-label="岗位清单与多维筛选"
      className="rounded-xl border border-slate-200 bg-white shadow-sm"
    >
      {/* Filter Toolbar */}
      <div className="border-b border-slate-200 p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <h2 className="whitespace-nowrap text-sm font-semibold text-slate-900">
              监控岗位清单（{displayCity}）
            </h2>
            <span className="whitespace-nowrap rounded-full bg-slate-100 px-2.5 py-0.5 font-mono text-xs font-medium text-slate-700 tabular-nums">
              共 {total} 条
            </span>
          </div>
        </div>

        {/* Row 1: Primary Search & Actions */}
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2.5">
          <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2.5">
            {/* Keyword Search */}
            <div className="relative min-w-[220px] flex-1 sm:max-w-xs">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={filters.q ?? ''}
                onChange={(e) =>
                  onChangeFilters({ ...filters, q: e.target.value || undefined })
                }
                placeholder="搜索岗位、公司、区域或技能…"
                aria-label="搜索岗位"
                className="w-full rounded-lg border border-slate-200 bg-slate-50/50 py-1.5 pl-8 pr-3 text-xs text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/15"
              />
            </div>

            {/* New Today Toggle */}
            <button
              type="button"
              role="switch"
              aria-checked={Boolean(filters.new_only)}
              onClick={() =>
                onChangeFilters({ ...filters, new_only: !filters.new_only })
              }
              className={`inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                filters.new_only
                  ? 'border-emerald-300 bg-emerald-50 text-emerald-800'
                  : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
              }`}
            >
              <Sparkles
                className={`h-3.5 w-3.5 shrink-0 ${
                  filters.new_only ? 'text-emerald-600' : 'text-slate-400'
                }`}
              />
              仅看今日新增
            </button>

            {/* Sort Select */}
            <select
              aria-label="排序方式"
              value={filters.sort ?? 'newest'}
              onChange={(e) =>
                onChangeFilters({
                  ...filters,
                  sort: e.target.value as JobSort,
                })
              }
              className={SELECT_CLS}
            >
              {SORT_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  排序：{opt.label}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {hasActiveFilters && (
              <button
                type="button"
                onClick={resetFilters}
                className="inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-600 transition hover:border-slate-300 hover:bg-slate-100 hover:text-slate-900"
              >
                <X className="h-3.5 w-3.5 shrink-0" />
                清空筛选
              </button>
            )}
            <a
              href={getExportUrl(filters, 'csv')}
              download="jobs.csv"
              className="inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:border-slate-300 hover:bg-slate-50"
            >
              <ArrowDownToLine className="h-3.5 w-3.5 shrink-0 text-slate-500" />
              导出 CSV
            </a>
            <a
              href={getExportUrl(filters, 'json')}
              download="jobs.json"
              className="inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:border-slate-300 hover:bg-slate-50"
            >
              <ArrowDownToLine className="h-3.5 w-3.5 shrink-0 text-slate-500" />
              导出 JSON
            </a>
          </div>
        </div>

        {/* Row 2: BOSS-style Multi-dimensional Filter Bar */}
        <div className="mt-2.5 flex flex-wrap items-center gap-2 rounded-lg border border-slate-100 bg-slate-50/70 p-2">
          <span className="inline-flex shrink-0 items-center gap-1 whitespace-nowrap px-1 text-[11px] font-medium text-slate-500">
            <Filter className="h-3.5 w-3.5 text-slate-400" />
            多维筛选
          </span>

          {/* Job Type */}
          <select
            aria-label="求职类型筛选"
            value={filters.job_type ?? ''}
            onChange={(e) =>
              onChangeFilters({
                ...filters,
                job_type: e.target.value || undefined,
              })
            }
            className={SELECT_CLS}
          >
            <option value="">求职类型：不限</option>
            {JOB_TYPE_OPTIONS.map((opt) => (
              <option key={opt} value={opt}>
                {opt}
              </option>
            ))}
          </select>

          {/* Salary Select + Custom Range */}
          <div className="inline-flex flex-wrap items-center gap-1.5">
            <select
              aria-label="最低月薪筛选"
              value={salarySelectValue}
              onChange={(e) => {
                const val = e.target.value;
                if (val === CUSTOM_OPTION) {
                  setCustomSalaryMode(true);
                  return;
                }
                setCustomSalaryMode(false);
                onChangeFilters({
                  ...filters,
                  min_salary: val ? Number(val) : undefined,
                  max_salary: undefined,
                });
              }}
              className={SELECT_CLS}
            >
              {MIN_SALARY_OPTIONS.map((opt) => (
                <option key={opt.label} value={opt.value ?? ''}>
                  {opt.label}
                </option>
              ))}
              <option value={CUSTOM_OPTION}>自定义区间…</option>
            </select>

            {isCustomSalaryActive && (
              <div className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-white px-2 py-1 text-xs">
                <input
                  type="number"
                  min={0}
                  step="1"
                  aria-label="自定义最低月薪"
                  placeholder="最低"
                  value={filters.min_salary ?? ''}
                  onChange={(e) =>
                    onChangeFilters({
                      ...filters,
                      min_salary: parseSalaryInput(e.target.value),
                    })
                  }
                  className="w-14 bg-transparent text-center font-mono text-xs text-slate-800 tabular-nums placeholder:text-slate-400 focus:outline-none"
                />
                <span className="text-slate-400">–</span>
                <input
                  type="number"
                  min={0}
                  step="1"
                  aria-label="自定义最高月薪"
                  placeholder="最高"
                  value={filters.max_salary ?? ''}
                  onChange={(e) =>
                    onChangeFilters({
                      ...filters,
                      max_salary: parseSalaryInput(e.target.value),
                    })
                  }
                  className="w-14 bg-transparent text-center font-mono text-xs text-slate-800 tabular-nums placeholder:text-slate-400 focus:outline-none"
                />
                <span className="whitespace-nowrap font-mono text-[11px] text-slate-500">K</span>
                <button
                  type="button"
                  aria-label="清除自定义月薪"
                  onClick={() => {
                    setCustomSalaryMode(false);
                    onChangeFilters({
                      ...filters,
                      min_salary: undefined,
                      max_salary: undefined,
                    });
                  }}
                  className="ml-0.5 inline-flex items-center justify-center rounded p-0.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
                >
                  <X className="h-3 w-3" />
                </button>
              </div>
            )}
          </div>

          {/* Experience */}
          <select
            aria-label="工作经验筛选"
            value={filters.experience ?? ''}
            onChange={(e) =>
              onChangeFilters({
                ...filters,
                experience: e.target.value || undefined,
              })
            }
            className={SELECT_CLS}
          >
            <option value="">工作经验：不限</option>
            {experienceOptions.map((opt) => (
              <option key={opt} value={opt}>
                {opt}
              </option>
            ))}
          </select>

          {/* Education */}
          <select
            aria-label="学历要求筛选"
            value={filters.education ?? ''}
            onChange={(e) =>
              onChangeFilters({
                ...filters,
                education: e.target.value || undefined,
              })
            }
            className={SELECT_CLS}
          >
            <option value="">学历要求：不限</option>
            {educationOptions.map((opt) => (
              <option key={opt} value={opt}>
                {opt}
              </option>
            ))}
          </select>

          {/* Company Scale */}
          <select
            aria-label="公司规模筛选"
            value={filters.company_scale ?? ''}
            onChange={(e) =>
              onChangeFilters({
                ...filters,
                company_scale: e.target.value || undefined,
              })
            }
            className={SELECT_CLS}
          >
            <option value="">公司规模：不限</option>
            {scaleOptions.map((opt) => (
              <option key={opt} value={opt}>
                {opt}
              </option>
            ))}
          </select>

          {/* HR Active Status */}
          <select
            aria-label="HR 活跃度筛选"
            value={filters.active_status ?? ''}
            onChange={(e) =>
              onChangeFilters({
                ...filters,
                active_status: e.target.value || undefined,
              })
            }
            className={SELECT_CLS}
          >
            <option value="">HR 活跃度：不限</option>
            {activeStatusOptions.map((opt) => (
              <option key={opt} value={opt}>
                {opt}
              </option>
            ))}
          </select>

          {/* Skill Tag Select + Custom Skill Input */}
          <div className="inline-flex flex-wrap items-center gap-1.5">
            <select
              aria-label="技能标签筛选"
              value={skillSelectValue}
              onChange={(e) => {
                const val = e.target.value;
                if (val === CUSTOM_OPTION) {
                  setCustomSkillMode(true);
                  if (filters.skill && availableSkills.includes(filters.skill)) {
                    onChangeFilters({ ...filters, skill: undefined });
                  }
                  return;
                }
                setCustomSkillMode(false);
                onChangeFilters({
                  ...filters,
                  skill: val || undefined,
                });
              }}
              className={SELECT_CLS}
            >
              <option value="">全部技能标签</option>
              {availableSkills.map((skill) => (
                <option key={skill} value={skill}>
                  {skill}
                </option>
              ))}
              <option value={CUSTOM_OPTION}>自定义技能…</option>
            </select>

            {isCustomSkillActive && (
              <div className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-white px-2 py-1 text-xs">
                <input
                  type="text"
                  aria-label="自定义技能输入"
                  placeholder="如 FastAPI、C++…"
                  value={filters.skill ?? ''}
                  onChange={(e) =>
                    onChangeFilters({
                      ...filters,
                      skill: e.target.value || undefined,
                    })
                  }
                  className="w-28 bg-transparent text-xs text-slate-800 placeholder:text-slate-400 focus:outline-none"
                />
                <button
                  type="button"
                  aria-label="清除自定义技能"
                  onClick={() => {
                    setCustomSkillMode(false);
                    onChangeFilters({ ...filters, skill: undefined });
                  }}
                  className="inline-flex items-center justify-center rounded p-0.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
                >
                  <X className="h-3 w-3" />
                </button>
              </div>
            )}
          </div>
        </div>

        {/* Row 3: Quick Skill Pills */}
        {availableSkills.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center gap-1.5">
            <span className="whitespace-nowrap text-[11px] text-slate-400">热门技能快筛：</span>
            {availableSkills.slice(0, 10).map((skill) => {
              const active = !isCustomSkillActive && filters.skill === skill;
              return (
                <button
                  key={skill}
                  type="button"
                  onClick={() => {
                    setCustomSkillMode(false);
                    onChangeFilters({
                      ...filters,
                      skill: active ? undefined : skill,
                    });
                  }}
                  className={`whitespace-nowrap rounded-md border px-2 py-0.5 text-[11px] font-medium transition ${
                    active
                      ? 'border-indigo-300 bg-indigo-50 text-indigo-700'
                      : 'border-slate-200 bg-slate-50 text-slate-600 hover:border-slate-300 hover:bg-white'
                  }`}
                >
                  {skill}
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Table */}
      <div className="overflow-x-auto">
        <table className="w-full min-w-[1040px] border-collapse text-left">
          <thead>
            <tr className="border-b border-slate-200 bg-slate-50/70 text-[11px] font-medium uppercase tracking-wider text-slate-500">
              <th className="px-4 py-3">岗位名称</th>
              <th className="px-4 py-3">公司与区域</th>
              <th className="px-4 py-3">原始薪资 → 标准月薪（12薪）</th>
              <th className="px-4 py-3">AI 技能标签（3项）</th>
              <th className="px-4 py-3">25 字亮点摘要</th>
              <th className="px-4 py-3">HR 活跃 / 首次发现</th>
              <th className="px-4 py-3 text-right">操作</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 text-xs">
            {loading && items.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-12 text-center text-slate-400">
                  正在加载监控岗位数据…
                </td>
              </tr>
            ) : items.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-12 text-center">
                  <p className="text-sm font-medium text-slate-700">未匹配到符合条件的岗位</p>
                  <p className="mt-1 text-xs text-slate-500">
                    请尝试放宽薪资阈值、清空关键词，或点击顶部「运行演示工作流」补充数据。
                  </p>
                </td>
              </tr>
            ) : (
              items.map((job) => (
                <tr
                  key={job.job_key}
                  onClick={() => onSelectJob(job)}
                  className="group cursor-pointer transition hover:bg-slate-50/90"
                >
                  {/* Title & New Badge */}
                  <td className="px-4 py-3.5 align-top">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-medium text-slate-900 group-hover:text-indigo-700">
                        {job.title}
                      </span>
                      {job.is_new_today && (
                        <span className="inline-flex items-center rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-medium text-emerald-700 ring-1 ring-inset ring-emerald-200">
                          今日新增
                        </span>
                      )}
                    </div>
                    <div className="mt-1 flex items-center gap-1.5 text-[11px] text-slate-500">
                      {job.experience && <span>{job.experience}</span>}
                      {job.experience && job.education && <span className="text-slate-300">·</span>}
                      {job.education && <span>{job.education}</span>}
                      <span className="text-slate-300">·</span>
                      <span
                        className={
                          job.clean_mode === 'llm' ? 'text-indigo-600' : 'text-slate-500'
                        }
                      >
                        {job.clean_mode === 'llm' ? 'LLM 清洗' : '规则降级'}
                      </span>
                    </div>
                  </td>

                  {/* Company & District */}
                  <td className="px-4 py-3.5 align-top">
                    <div className="font-medium text-slate-800">{job.company}</div>
                    <div className="mt-1 text-[11px] text-slate-500">
                      {job.city}
                      {job.district ? ` · ${job.district}` : ''}
                      {job.company_scale ? ` · ${job.company_scale}` : ''}
                    </div>
                  </td>

                  {/* Raw -> Standard Salary */}
                  <td className="px-4 py-3.5 align-top">
                    <div className="flex items-center gap-1.5 font-mono tabular-nums">
                      <span className="text-[11px] text-slate-500 line-through decoration-slate-300">
                        {job.raw_salary || '未标注'}
                      </span>
                      <ArrowRight className="h-3 w-3 shrink-0 text-slate-400" />
                      <span className="font-semibold text-slate-900">
                        {formatStandardSalary(job)}
                      </span>
                    </div>
                    {job.salary_note && (
                      <div className="mt-1">
                        <span className="inline-flex rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                          {job.salary_note}
                        </span>
                      </div>
                    )}
                  </td>

                  {/* 3 AI Skills */}
                  <td className="px-4 py-3.5 align-top">
                    <div className="flex flex-wrap gap-1">
                      {job.ai_skills.map((skill) => (
                        <span
                          key={skill}
                          className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] text-slate-700"
                        >
                          {skill}
                        </span>
                      ))}
                    </div>
                  </td>

                  {/* 25-char Summary */}
                  <td className="max-w-[220px] px-4 py-3.5 align-top text-slate-600">
                    <p className="leading-relaxed">{job.ai_summary}</p>
                  </td>

                  {/* HR Active & First Seen */}
                  <td className="px-4 py-3.5 align-top">
                    <div className="text-[11px] font-medium text-slate-700">
                      {job.active_status || '活跃度未知'}
                    </div>
                    <div className="mt-1 font-mono text-[11px] text-slate-400 tabular-nums">
                      {job.first_seen_at.slice(0, 16)}
                    </div>
                  </td>

                  {/* Action */}
                  <td className="whitespace-nowrap px-4 py-3.5 text-right align-top">
                    <div className="inline-flex flex-nowrap items-center justify-end gap-1.5">
                      {job.source_url && (
                        <a
                          href={job.source_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          onClick={(e) => e.stopPropagation()}
                          title={
                            job.source_mode === 'live' && job.source_url.includes('/job_detail/')
                              ? '打开 BOSS 直聘该岗位真实详情页'
                              : '当前为内置演示样本，点击跳转 BOSS 直聘同城同岗位搜索页；本地真实采集模式可直达岗位详情页'
                          }
                          className="inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-lg bg-indigo-600 px-2.5 py-1.5 text-[11px] font-medium text-white shadow-sm transition hover:bg-indigo-700"
                        >
                          {job.source_mode === 'live' && job.source_url.includes('/job_detail/')
                            ? '直达详情'
                            : '搜同款岗位'}
                          <ExternalLink className="h-3 w-3 shrink-0" />
                        </a>
                      )}
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelectJob(job);
                        }}
                        className="inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-[11px] font-medium text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700"
                      >
                        <Columns2 className="h-3.5 w-3.5 shrink-0" />
                        清洗对比
                      </button>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
