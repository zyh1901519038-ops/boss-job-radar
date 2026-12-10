import { useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Circle,
  History,
  Loader2,
  MinusCircle,
  RotateCcw,
  XCircle,
} from 'lucide-react';
import type { RunStatus, StepStatus, TriggerType, WorkflowRun } from '../types';

interface WorkflowPipelineProps {
  displayRun: WorkflowRun | null;
  latestRunId: string | null;
  runs: WorkflowRun[];
  onSelectRun: (run: WorkflowRun) => void;
  onResetToLatest: () => void;
}

const TRIGGER_LABELS: Record<TriggerType, string> = {
  manual_demo: '演示触发',
  manual_live: '手动抓取',
  scheduled: '定时调度',
};

const RUN_STATUS_META: Record<RunStatus, { label: string; badgeClass: string }> = {
  running: {
    label: '执行中',
    badgeClass: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  },
  waiting_human_verify: {
    label: '等待人工验证',
    badgeClass: 'bg-amber-50 text-amber-800 border-amber-300',
  },
  success: {
    label: '执行成功',
    badgeClass: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  },
  degraded: {
    label: '已降级完成',
    badgeClass: 'bg-amber-50 text-amber-700 border-amber-200',
  },
  warning_captcha: {
    label: '风控告警终止',
    badgeClass: 'bg-amber-50 text-amber-800 border-amber-300',
  },
  failed: {
    label: '执行失败',
    badgeClass: 'bg-rose-50 text-rose-700 border-rose-200',
  },
};

function StepIcon({ status }: { status: StepStatus }) {
  switch (status) {
    case 'success':
      return <CheckCircle2 className="h-4 w-4 text-emerald-600" />;
    case 'degraded':
    case 'warning':
      return <AlertTriangle className="h-4 w-4 text-amber-600" />;
    case 'running':
      return <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />;
    case 'failed':
      return <XCircle className="h-4 w-4 text-rose-600" />;
    case 'skipped':
      return <MinusCircle className="h-4 w-4 text-slate-400" />;
    default:
      return <Circle className="h-4 w-4 text-slate-300" />;
  }
}

const STEP_STATUS_TEXT: Record<StepStatus, string> = {
  pending: '待执行',
  running: '运行中',
  success: '成功',
  degraded: '规则降级',
  warning: '风控告警',
  failed: '失败',
  skipped: '已跳过',
};

const STEP_CARD_RING: Record<StepStatus, string> = {
  pending: 'border-slate-200 bg-slate-50/50',
  running: 'border-indigo-300 bg-indigo-50/40 ring-1 ring-indigo-200',
  success: 'border-slate-200 bg-white',
  degraded: 'border-amber-200 bg-amber-50/40',
  warning: 'border-amber-300 bg-amber-50/60',
  failed: 'border-rose-200 bg-rose-50/40',
  skipped: 'border-slate-200 bg-slate-50/70 opacity-75',
};

export function WorkflowPipeline({
  displayRun,
  latestRunId,
  runs,
  onSelectRun,
  onResetToLatest,
}: WorkflowPipelineProps) {
  const [historyOpen, setHistoryOpen] = useState(false);

  const isViewingHistory =
    displayRun !== null && latestRunId !== null && displayRun.run_id !== latestRunId;
  const statusMeta = displayRun
    ? RUN_STATUS_META[displayRun.status]
    : RUN_STATUS_META.success;

  return (
    <section
      aria-label="5 步 AI 自动化工作流流水线"
      className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
    >
      {/* Top Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <h2 className="text-sm font-semibold text-slate-900">
            5 步 AI 自动化工作流链路
          </h2>
          {displayRun && (
            <>
              <span
                className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium ${statusMeta.badgeClass}`}
              >
                {statusMeta.label}
              </span>
              <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] text-slate-600">
                {TRIGGER_LABELS[displayRun.trigger_type]}
              </span>
              <span className="font-mono text-[11px] text-slate-500 tabular-nums">
                批次 #{displayRun.run_id.slice(0, 8)} · 耗时 {displayRun.duration_ms} ms
              </span>
              <span className="hidden text-[11px] text-slate-500 md:inline">
                （采集{' '}
                <strong className="font-mono font-medium text-slate-700 tabular-nums">
                  {displayRun.fetched_count}
                </strong>{' '}
                / 新增{' '}
                <strong className="font-mono font-medium text-emerald-700 tabular-nums">
                  {displayRun.new_count}
                </strong>{' '}
                / 更新{' '}
                <strong className="font-mono font-medium text-slate-700 tabular-nums">
                  {displayRun.updated_count}
                </strong>
                ）
              </span>
            </>
          )}
        </div>

        <div className="flex items-center gap-2">
          {isViewingHistory && (
            <button
              type="button"
              onClick={onResetToLatest}
              className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1.5 text-xs font-medium text-indigo-700 transition hover:bg-indigo-100"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              返回最新批次
            </button>
          )}
          <button
            type="button"
            onClick={() => setHistoryOpen((prev) => !prev)}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
              historyOpen
                ? 'border-indigo-300 bg-indigo-50 text-indigo-700'
                : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
            }`}
          >
            <History className="h-3.5 w-3.5" />
            执行历史
            <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-600 tabular-nums">
              {runs.length}
            </span>
          </button>
        </div>
      </div>

      {/* 5 Horizontal Nodes */}
      {displayRun ? (
        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-5">
          {displayRun.steps.map((step, index) => (
            <div key={step.step_id} className="relative flex flex-col">
              <div
                className={`flex h-full flex-col justify-between rounded-lg border p-3.5 transition ${STEP_CARD_RING[step.status]}`}
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
                      <span className="flex h-4.5 w-4.5 items-center justify-center rounded-full bg-slate-100 font-mono text-[10px] font-semibold text-slate-700">
                        {index + 1}
                      </span>
                      {STEP_STATUS_TEXT[step.status]}
                    </span>
                    <StepIcon status={step.status} />
                  </div>
                  <div className="mt-2 text-xs font-semibold text-slate-900">{step.name}</div>
                  <p className="mt-1 line-clamp-2 text-[11px] leading-relaxed text-slate-600">
                    {step.detail || '等待前置节点完成…'}
                  </p>
                </div>

                <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-2 font-mono text-[11px] text-slate-400 tabular-nums">
                  <span>STEP 0{step.step_id}</span>
                  <span>{step.duration_ms} ms</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="mt-4 rounded-lg border border-dashed border-slate-200 py-8 text-center text-xs text-slate-500">
          暂无工作流执行记录，请点击右上角「运行演示工作流」启动首次任务。
        </div>
      )}

      {/* Expandable Execution History Panel */}
      {historyOpen && (
        <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50/70 p-3">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-xs font-medium text-slate-700">
              最近运行记录（点击任意批次可回放 5 步执行轨迹）
            </span>
            <span className="font-mono text-[11px] text-slate-400">最多保留最近 30 条</span>
          </div>
          {runs.length === 0 ? (
            <div className="py-4 text-center text-xs text-slate-400">暂无历史批次</div>
          ) : (
            <div className="max-h-56 space-y-1.5 overflow-y-auto pr-1">
              {runs.map((run) => {
                const selected = displayRun?.run_id === run.run_id;
                const meta = RUN_STATUS_META[run.status];
                return (
                  <button
                    key={run.run_id}
                    type="button"
                    onClick={() => onSelectRun(run)}
                    className={`flex w-full flex-wrap items-center justify-between gap-2 rounded-lg border px-3 py-2 text-left text-xs transition ${
                      selected
                        ? 'border-indigo-300 bg-indigo-50/70 text-slate-900'
                        : 'border-slate-200 bg-white text-slate-700 hover:border-slate-300 hover:bg-slate-50'
                    }`}
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-[11px] font-medium text-slate-800">
                        #{run.run_id.slice(0, 8)}
                      </span>
                      <span
                        className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${meta.badgeClass}`}
                      >
                        {meta.label}
                      </span>
                      <span className="text-[11px] text-slate-500">
                        {TRIGGER_LABELS[run.trigger_type]} · {run.city} · {run.keyword}
                      </span>
                    </div>
                    <div className="flex items-center gap-3 font-mono text-[11px] text-slate-500 tabular-nums">
                      <span>+{run.new_count} 新增</span>
                      <span>{run.duration_ms} ms</span>
                      <span>{run.started_at}</span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
