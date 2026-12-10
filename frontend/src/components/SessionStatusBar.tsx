import { KeyRound, Loader2, RefreshCw } from 'lucide-react';
import type { SessionStatus } from '../types';

interface SessionStatusBarProps {
  sessionStatus: SessionStatus | null;
  checking: boolean;
  onCheckNow: () => void;
}

function formatDateTime(value: string | null | undefined): string {
  if (!value) return '暂无记录';
  return value.replace('T', ' ').slice(0, 16);
}

export function SessionStatusBar({
  sessionStatus,
  checking,
  onCheckNow,
}: SessionStatusBarProps) {
  if (!sessionStatus) {
    return null;
  }

  const { auto_check_enabled: autoCheckEnabled, last_check: lastCheck, next_check: nextCheck } =
    sessionStatus;

  if (!autoCheckEnabled) {
    return (
      <section
        aria-label="登录态状态"
        data-testid="session-status-card"
        className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm"
      >
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
            <KeyRound className="h-3.5 w-3.5" />
          </div>
          <span className="text-xs font-medium text-slate-500">BOSS 登录态</span>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700 ring-1 ring-inset ring-indigo-200">
            <span className="h-1.5 w-1.5 rounded-full bg-indigo-500" />
            公网演示模式 · 免登录
          </span>
          <span className="text-xs text-slate-500">
            云端演示环境不启动本地浏览器，亦不执行登录态周检
          </span>
        </div>
      </section>
    );
  }

  const hasResult = lastCheck !== null && lastCheck.stage !== 'skipped';
  const isValid = hasResult && lastCheck.ok;
  const isExpired = hasResult && !lastCheck.ok;

  const badgeClass = isValid
    ? 'bg-emerald-50 text-emerald-700 ring-emerald-200'
    : isExpired
      ? 'bg-amber-50 text-amber-800 ring-amber-200'
      : 'bg-slate-100 text-slate-600 ring-slate-200';

  const dotClass = isValid
    ? 'bg-emerald-500'
    : isExpired
      ? 'bg-amber-500'
      : 'bg-slate-400';

  const statusLabel = isValid ? '有效' : isExpired ? '已过期' : '尚未检测';

  return (
    <section
      aria-label="登录态状态"
      data-testid="session-status-card"
      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm"
    >
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <div className="flex items-center gap-2.5">
          <div
            className={`flex h-7 w-7 items-center justify-center rounded-lg ${
              isExpired
                ? 'bg-amber-50 text-amber-600'
                : isValid
                  ? 'bg-emerald-50 text-emerald-600'
                  : 'bg-slate-100 text-slate-600'
            }`}
          >
            <KeyRound className="h-3.5 w-3.5" />
          </div>
          <span className="text-xs font-medium text-slate-500">BOSS 登录态</span>
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${badgeClass}`}
          >
            <span className={`h-1.5 w-1.5 rounded-full ${dotClass}`} />
            {statusLabel}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500">
          <span>
            上次检查：
            <strong className="font-mono font-medium text-slate-700 tabular-nums">
              {formatDateTime(lastCheck?.checked_at)}
            </strong>
          </span>
          <span className="hidden text-slate-300 sm:inline">·</span>
          <span>
            下次周检：
            <strong className="font-mono font-medium text-slate-700 tabular-nums">
              {nextCheck ? formatDateTime(nextCheck) : '未安排'}
            </strong>
          </span>
          {isExpired && lastCheck?.message && (
            <>
              <span className="hidden text-slate-300 sm:inline">·</span>
              <span className="text-amber-800">{lastCheck.message}</span>
            </>
          )}
        </div>
      </div>

      <button
        type="button"
        onClick={onCheckNow}
        disabled={checking}
        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 shadow-sm transition hover:border-slate-300 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
      >
        {checking ? (
          <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-600" />
        ) : (
          <RefreshCw className="h-3.5 w-3.5 text-slate-500" />
        )}
        {checking ? '自检中…' : '立即自检'}
      </button>
    </section>
  );
}
