import { useEffect } from 'react';
import {
  ArrowRight,
  CheckCircle2,
  Cpu,
  Database,
  ExternalLink,
  Loader2,
  Sparkles,
  X,
} from 'lucide-react';
import type { JobDetail } from '../types';

interface DiffDrawerProps {
  open: boolean;
  loading: boolean;
  job: JobDetail | null;
  error: string | null;
  onClose: () => void;
}

const RAW_FIELD_LABELS: Record<string, string> = {
  title: '原始岗位名',
  company: '公司名称',
  city: '目标城市',
  district: '所在区域',
  raw_salary: '原始薪资文本',
  active_status: 'HR 活跃状态',
  experience: '经验要求',
  education: '学历要求',
  company_scale: '公司规模',
  raw_tags: '原始标签',
  description: '岗位原始描述',
  source_url: '来源页面',
};

export function DiffDrawer({ open, loading, job, error, onClose }: DiffDrawerProps) {
  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  const formatSalary = (detail: JobDetail) => {
    if (detail.salary_min_k === null || detail.salary_max_k === null) {
      return '薪资面议（无法数值折算）';
    }
    return `${detail.salary_min_k.toFixed(1)}K – ${detail.salary_max_k.toFixed(1)}K / 月（12薪口径）`;
  };

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/35 backdrop-blur-[1px]"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="清洗前后对比抽屉"
    >
      <div
        className="flex h-full w-full max-w-2xl flex-col bg-white shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-4 border-b border-slate-200 px-6 py-4">
          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-base font-semibold text-slate-900">
                数据清洗前后对比（Raw → Structured）
              </h3>
              {job && (
                <span
                  className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium ${
                    job.clean_mode === 'llm'
                      ? 'border-indigo-200 bg-indigo-50 text-indigo-700'
                      : 'border-amber-200 bg-amber-50 text-amber-800'
                  }`}
                >
                  <Cpu className="h-3 w-3" />
                  {job.clean_mode === 'llm' ? 'LLM 清洗' : '规则引擎降级'}
                </span>
              )}
            </div>
            {job && (
              <p className="mt-1 text-xs text-slate-500">
                {job.title} · {job.company}（{job.city}
                {job.district ? ` · ${job.district}` : ''}）
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="关闭清洗对比抽屉"
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-6">
          {loading ? (
            <div className="flex flex-col items-center justify-center py-20 text-slate-500">
              <Loader2 className="h-6 w-6 animate-spin text-indigo-600" />
              <span className="mt-2 text-xs">正在加载岗位清洗详情…</span>
            </div>
          ) : error ? (
            <div className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-xs text-rose-700">
              {error}
            </div>
          ) : job ? (
            <div className="space-y-5">
              {/* Highlight Salary Conversion Strip */}
              <div className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-4">
                <div className="text-[11px] font-medium text-indigo-700">
                  核心字段折算：非标薪资文本 → 12 薪标准月薪
                </div>
                <div className="mt-2 flex flex-wrap items-center gap-2 font-mono text-sm tabular-nums">
                  <span className="rounded-md border border-slate-200 bg-white px-2.5 py-1 text-slate-600">
                    {job.raw_salary || '未标注'}
                  </span>
                  <ArrowRight className="h-4 w-4 text-indigo-500" />
                  <span className="rounded-md bg-indigo-600 px-2.5 py-1 font-semibold text-white">
                    {formatSalary(job)}
                  </span>
                  {job.salary_note && (
                    <span className="rounded-md border border-indigo-200 bg-white px-2 py-0.5 text-xs text-indigo-700">
                      {job.salary_note}
                    </span>
                  )}
                </div>
              </div>

              {/* Two-column comparison */}
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                {/* Left: Raw Payload */}
                <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-4">
                  <div className="flex items-center gap-1.5 border-b border-slate-200 pb-2.5">
                    <Database className="h-4 w-4 text-slate-500" />
                    <h4 className="text-xs font-semibold text-slate-800">
                      原始采集字段（Raw Payload）
                    </h4>
                  </div>
                  <dl className="mt-3 space-y-2.5 text-xs">
                    {Object.entries(job.raw_payload).map(([key, value]) => {
                      const label = RAW_FIELD_LABELS[key] ?? key;
                      const formatted = Array.isArray(value)
                        ? value.join('、')
                        : value === null || value === undefined || value === ''
                          ? '—'
                          : String(value);
                      return (
                        <div key={key} className="space-y-0.5">
                          <dt className="text-[11px] text-slate-400">
                            {label} <span className="font-mono text-[10px]">({key})</span>
                          </dt>
                          <dd className="break-words font-medium text-slate-700">{formatted}</dd>
                        </div>
                      );
                    })}
                  </dl>
                </div>

                {/* Right: Structured Output */}
                <div className="rounded-xl border border-emerald-200/80 bg-white p-4 shadow-sm">
                  <div className="flex items-center gap-1.5 border-b border-slate-200 pb-2.5">
                    <Sparkles className="h-4 w-4 text-emerald-600" />
                    <h4 className="text-xs font-semibold text-slate-900">
                      AI 结构化清洗结果
                    </h4>
                  </div>

                  <dl className="mt-3 space-y-3 text-xs">
                    <div>
                      <dt className="text-[11px] text-slate-400">标准月薪区间（K）</dt>
                      <dd className="mt-0.5 font-mono font-semibold text-slate-900 tabular-nums">
                        {formatSalary(job)}
                      </dd>
                    </div>

                    <div>
                      <dt className="text-[11px] text-slate-400">3 个核心技能标签（ai_skills）</dt>
                      <dd className="mt-1.5 flex flex-wrap gap-1.5">
                        {job.ai_skills.map((skill) => (
                          <span
                            key={skill}
                            className="inline-flex items-center gap-1 rounded-md border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-700"
                          >
                            <CheckCircle2 className="h-3 w-3" />
                            {skill}
                          </span>
                        ))}
                      </dd>
                    </div>

                    <div>
                      <dt className="text-[11px] text-slate-400">25 字亮点摘要（ai_summary）</dt>
                      <dd className="mt-1 rounded-lg border border-slate-200 bg-slate-50 p-2.5 leading-relaxed text-slate-800">
                        {job.ai_summary}
                      </dd>
                    </div>

                    <div>
                      <dt className="text-[11px] text-slate-400">清洗引擎标识</dt>
                      <dd className="mt-0.5 font-medium text-slate-800">
                        {job.clean_mode === 'llm'
                          ? 'LLM 清洗（大模型语义提炼）'
                          : '规则引擎降级（确定性零故障兜底）'}
                      </dd>
                    </div>

                    <div>
                      <dt className="text-[11px] text-slate-400">去重唯一键（job_key）</dt>
                      <dd className="mt-0.5 break-all font-mono text-[11px] text-slate-700">
                        {job.job_key}
                      </dd>
                    </div>

                    <div className="grid grid-cols-2 gap-2 pt-1">
                      <div>
                        <dt className="text-[11px] text-slate-400">首次发现时间</dt>
                        <dd className="mt-0.5 font-mono text-[11px] text-slate-700 tabular-nums">
                          {job.first_seen_at}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-[11px] text-slate-400">最近捕获时间</dt>
                        <dd className="mt-0.5 font-mono text-[11px] text-slate-700 tabular-nums">
                          {job.last_seen_at}
                        </dd>
                      </div>
                    </div>

                    {job.source_url && (
                      <div className="space-y-1.5 pt-2">
                        <a
                          href={job.source_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white shadow-sm transition hover:bg-indigo-700"
                        >
                          {job.source_mode === 'live' && job.source_url.includes('/job_detail/')
                            ? '前往 BOSS 真实详情页'
                            : '前往 BOSS 搜同款岗位'}
                          <ExternalLink className="h-3.5 w-3.5 shrink-0" />
                        </a>
                        <p className="text-[11px] leading-relaxed text-slate-400">
                          {job.source_mode === 'live' && job.source_url.includes('/job_detail/')
                            ? '已捕获真实 BOSS 岗位详情页链接，点击直达原帖。'
                            : '注：当前为内置演示样本，无真实详情 ID，点击将跳转同城同岗位搜索页；本地真实采集模式可直达具体岗位详情页。'}
                        </p>
                      </div>
                    )}
                  </dl>
                </div>
              </div>

              {/* Raw JSON Code Preview */}
              <div>
                <h4 className="mb-1.5 text-[11px] font-medium text-slate-500">
                  原始 JSON 快照（供审计与回归排查）
                </h4>
                <pre className="max-h-48 overflow-auto rounded-lg border border-slate-200 bg-slate-900 p-3 font-mono text-[11px] leading-relaxed text-slate-100">
                  {JSON.stringify(job.raw_payload, null, 2)}
                </pre>
              </div>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
}
