import { AlertTriangle, Info, RefreshCw, X } from 'lucide-react';
import type { ActiveWarning, WorkflowRun } from '../types';

interface WarningBannerProps {
  activeWarning: ActiveWarning | null;
  activeRun: WorkflowRun | null;
  cloudNotice: string | null;
  dismissedWarning: boolean;
  onDismissWarning: () => void;
  onDismissCloudNotice: () => void;
  onRetryDemo: () => void;
}

export function WarningBanner({
  activeWarning,
  activeRun,
  cloudNotice,
  dismissedWarning,
  onDismissWarning,
  onDismissCloudNotice,
  onRetryDemo,
}: WarningBannerProps) {
  const isWaitingHuman = activeRun?.status === 'waiting_human_verify';
  const isSessionExpired = activeWarning?.code === 'session_expired';
  const isCaptchaWarning =
    activeRun?.status === 'warning_captcha' || (activeWarning !== null && !isSessionExpired);

  const warningText =
    (isSessionExpired ? activeWarning?.message : activeRun?.warning_message) ||
    activeWarning?.message ||
    '检测到 BOSS 直聘安全验证，已停止本次采集并保留历史岗位。';

  const showCaptchaBanner =
    (isWaitingHuman || isCaptchaWarning || isSessionExpired) && !dismissedWarning;

  if (!showCaptchaBanner && !cloudNotice) {
    return null;
  }

  return (
    <div className="space-y-3">
      {showCaptchaBanner && (
        <div
          role="alert"
          data-testid="captcha-warning-banner"
          className="flex flex-col gap-3 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3.5 text-amber-950 shadow-sm sm:flex-row sm:items-center sm:justify-between"
        >
          <div className="flex items-start gap-3">
            <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-amber-100 text-amber-700">
              <AlertTriangle className="h-4.5 w-4.5" />
            </div>
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-semibold text-amber-950">
                  {isSessionExpired
                    ? '登录态已失效（定时采集会中断）'
                    : isWaitingHuman
                      ? '等待人工完成浏览器安全验证'
                      : '风控安全验证告警（已自动容灾）'}
                </span>
                <span className="rounded bg-amber-200/70 px-1.5 py-0.5 font-mono text-[11px] font-medium text-amber-900">
                  {isSessionExpired
                    ? 'SESSION_EXPIRED'
                    : isWaitingHuman
                      ? 'WAITING_HUMAN_VERIFY'
                      : 'CAPTCHA_REQUIRED'}
                </span>
              </div>
              <p className="text-xs leading-relaxed text-amber-900/90">
                {warningText}
                {isSessionExpired
                  ? ' 在本机运行 python tools/login_once.py 重新扫码即可恢复，恢复后本提示自动消失；数据库中的历史岗位不会受影响。'
                  : ' 系统已自动保留数据库中的全部历史可用岗位数据，不会清空现有看板。'}
                {!isSessionExpired && isWaitingHuman
                  ? ' 请在本地弹出的 Chromium 浏览器窗口中完成滑块或登录验证，工作流将自动恢复。'
                  : ''}
                {!isSessionExpired && !isWaitingHuman
                  ? ' 如在本地采集模式，请前往浏览器完成验证后重试；公网演示模式可点击右侧按钮恢复标准演练。'
                  : ''}
              </p>
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-2 self-end sm:self-center">
            {!isWaitingHuman && !isSessionExpired && (
              <button
                type="button"
                onClick={onRetryDemo}
                className="inline-flex items-center gap-1.5 rounded-lg border border-amber-300 bg-white px-3 py-1.5 text-xs font-medium text-amber-900 shadow-sm transition hover:bg-amber-100/60"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                重新运行演练
              </button>
            )}
            <button
              type="button"
              onClick={onDismissWarning}
              aria-label="关闭告警提示"
              className="rounded-lg p-1.5 text-amber-700 transition hover:bg-amber-200/50"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}

      {cloudNotice && (
        <div
          role="status"
          data-testid="cloud-notice-banner"
          className="flex items-start justify-between gap-3 rounded-xl border border-indigo-200 bg-indigo-50/80 px-4 py-3 text-indigo-950 shadow-sm"
        >
          <div className="flex items-start gap-2.5">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600" />
            <p className="text-xs leading-relaxed text-indigo-900">{cloudNotice}</p>
          </div>
          <button
            type="button"
            onClick={onDismissCloudNotice}
            aria-label="关闭云端模式提示"
            className="rounded-md p-1 text-indigo-600 transition hover:bg-indigo-100"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      )}
    </div>
  );
}
