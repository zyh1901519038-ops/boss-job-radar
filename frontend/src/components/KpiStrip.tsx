import { Briefcase, Clock, Sparkles, TrendingUp } from 'lucide-react';
import type { Overview } from '../types';

interface KpiStripProps {
  overview: Overview | null;
}

export function KpiStrip({ overview }: KpiStripProps) {
  const totalJobs = overview?.total_jobs ?? 0;
  const newToday = overview?.new_today_count ?? 0;
  const avgMin = overview?.avg_salary_min_k;
  const avgMax = overview?.avg_salary_max_k;
  const llmCount = overview?.llm_cleaned_count ?? 0;
  const ruleCount = overview?.rule_cleaned_count ?? 0;
  const scheduleEnabled = overview?.schedule_enabled ?? true;
  const scheduleTime = overview?.schedule_time ?? '09:00';
  const nextRun = overview?.next_run_time;

  const salaryRangeText =
    avgMin !== null && avgMin !== undefined && avgMax !== null && avgMax !== undefined
      ? `${avgMin.toFixed(1)}K – ${avgMax.toFixed(1)}K`
      : '暂无统计';

  const formatNextRun = (iso: string | null | undefined) => {
    if (!iso) return '未安排下一次执行';
    return iso.replace('T', ' ').slice(0, 16);
  };

  return (
    <section aria-label="核心监控指标" className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {/* KPI 1: Total Jobs */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center justify-between">
          <span className="text-xs font-medium text-slate-500">监控岗位总数</span>
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-slate-100 text-slate-600">
            <Briefcase className="h-3.5 w-3.5" />
          </div>
        </div>
        <div className="mt-2.5 flex items-baseline gap-2">
          <span className="font-mono text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">
            {totalJobs}
          </span>
          <span className="text-xs text-slate-500">条去重岗位</span>
        </div>
        <div className="mt-2 flex items-center gap-2 text-[11px] text-slate-500">
          <span>
            LLM 清洗{' '}
            <strong className="font-mono font-medium text-slate-700 tabular-nums">{llmCount}</strong>
          </span>
          <span className="text-slate-300">·</span>
          <span>
            规则降级{' '}
            <strong className="font-mono font-medium text-slate-700 tabular-nums">
              {ruleCount}
            </strong>
          </span>
        </div>
      </div>

      {/* KPI 2: New Today */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center justify-between">
          <span className="text-xs font-medium text-slate-500">今日新增岗位</span>
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-50 text-emerald-600">
            <Sparkles className="h-3.5 w-3.5" />
          </div>
        </div>
        <div className="mt-2.5 flex items-baseline gap-2">
          <span className="font-mono text-2xl font-semibold tracking-tight text-emerald-700 tabular-nums">
            {newToday}
          </span>
          <span className="inline-flex items-center rounded-full bg-emerald-50 px-2 py-0.5 font-mono text-[11px] font-medium text-emerald-700 ring-1 ring-inset ring-emerald-200 tabular-nums">
            +{newToday} 增量
          </span>
        </div>
        <p className="mt-2 text-[11px] text-slate-500">
          基于首次捕获时间（<span className="font-mono">first_seen_at</span>）自动打标
        </p>
      </div>

      {/* KPI 3: Standardized Salary Range */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center justify-between">
          <span className="text-xs font-medium text-slate-500">标准月薪均值区间</span>
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
            <TrendingUp className="h-3.5 w-3.5" />
          </div>
        </div>
        <div className="mt-2.5 flex items-baseline gap-2">
          <span className="font-mono text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">
            {salaryRangeText}
          </span>
        </div>
        <p className="mt-2 text-[11px] text-slate-500">已统一折算为 12 薪标准月薪口径</p>
      </div>

      {/* KPI 4: Schedule Status */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center justify-between">
          <span className="text-xs font-medium text-slate-500">定时调度状态</span>
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-slate-100 text-slate-600">
            <Clock className="h-3.5 w-3.5" />
          </div>
        </div>
        <div className="mt-2.5 flex items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium ${
              scheduleEnabled
                ? 'bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-200'
                : 'bg-slate-100 text-slate-600 ring-1 ring-inset ring-slate-200'
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                scheduleEnabled ? 'bg-emerald-500' : 'bg-slate-400'
              }`}
            />
            {scheduleEnabled ? '已启用' : '已暂停'}
          </span>
          <span className="font-mono text-sm font-semibold text-slate-900 tabular-nums">
            每日 {scheduleTime}
          </span>
        </div>
        <p className="mt-2 truncate text-[11px] text-slate-500">
          下次执行：<span className="font-mono text-slate-700 tabular-nums">{formatNextRun(nextRun)}</span>
        </p>
      </div>
    </section>
  );
}
