import { useEffect, useRef, useState } from 'react';
import {
  ChevronDown,
  FileText,
  Loader2,
  Play,
  Radar,
  Settings2,
  ShieldAlert,
  Sparkles,
  Zap,
} from 'lucide-react';
import type { DemoOptions, Overview } from '../types';

interface HeaderProps {
  overview: Overview | null;
  isLiveRunning: boolean;
  isDemoRunning: boolean;
  onRunLive: () => void;
  onRunDemo: (options?: DemoOptions) => void;
  onOpenConfig: () => void;
  onOpenPrd: () => void;
}

export function Header({
  overview,
  isLiveRunning,
  isDemoRunning,
  onRunLive,
  onRunDemo,
  onOpenConfig,
  onOpenPrd,
}: HeaderProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, []);

  const triggerDemo = (options?: DemoOptions) => {
    setMenuOpen(false);
    onRunDemo(options);
  };

  const isPublic = overview?.public_demo_mode ?? true;
  const targetCity = overview?.city ?? '成都';
  const targetKeyword = overview?.keyword ?? 'AI 应用';

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-6 py-3.5">
        {/* Left: Brand & Mode Badges */}
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-sm">
              <Radar className="h-4.5 w-4.5" />
            </div>
            <div>
              <h1 className="text-base font-semibold tracking-tight text-slate-900">
                成都 BOSS 岗位监控雷达
              </h1>
            </div>
          </div>

          <div className="h-4 w-px bg-slate-200 hidden sm:block" />

          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${
              isPublic
                ? 'border-indigo-200 bg-indigo-50 text-indigo-700'
                : 'border-emerald-200 bg-emerald-50 text-emerald-700'
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                isPublic ? 'bg-indigo-500' : 'bg-emerald-500'
              }`}
            />
            {isPublic ? '公网演示模式' : '本地采集模式'}
          </span>

          <span className="inline-flex items-center rounded-md border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs font-medium text-slate-700">
            监控目标：{targetCity} · {targetKeyword}
          </span>
        </div>

        {/* Right: Primary & Secondary Actions */}
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onRunLive}
            disabled={isLiveRunning}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white shadow-sm transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isLiveRunning ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Zap className="h-3.5 w-3.5" />
            )}
            {isLiveRunning ? '采集中…' : '立即抓取'}
          </button>

          {/* Demo Workflow Split / Dropdown Button */}
          <div className="relative" ref={menuRef}>
            <button
              type="button"
              onClick={() => setMenuOpen((prev) => !prev)}
              disabled={isDemoRunning}
              aria-expanded={menuOpen}
              aria-haspopup="menu"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 shadow-sm transition hover:border-slate-300 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isDemoRunning ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-600" />
              ) : (
                <Play className="h-3.5 w-3.5 text-indigo-600" />
              )}
              运行演示工作流
              <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
            </button>

            {menuOpen && (
              <div
                role="menu"
                className="absolute right-0 mt-1.5 w-64 rounded-xl border border-slate-200 bg-white p-1.5 shadow-lg ring-1 ring-slate-900/5"
              >
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => triggerDemo({})}
                  className="flex w-full items-start gap-2.5 rounded-lg px-3 py-2 text-left transition hover:bg-slate-50"
                >
                  <Play className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600" />
                  <div>
                    <div className="text-xs font-medium text-slate-900">标准演示演练</div>
                    <div className="text-[11px] text-slate-500">
                      重跑成都基准样本并验证幂等去重
                    </div>
                  </div>
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => triggerDemo({ simulate_new_batch: true })}
                  className="flex w-full items-start gap-2.5 rounded-lg px-3 py-2 text-left transition hover:bg-slate-50"
                >
                  <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                  <div>
                    <div className="text-xs font-medium text-slate-900">模拟增量新批次</div>
                    <div className="text-[11px] text-slate-500">
                      注入新发现成都岗位并触发「今日新增」打标
                    </div>
                  </div>
                </button>
                <div className="my-1 border-t border-slate-100" />
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => triggerDemo({ simulate_captcha: true })}
                  className="flex w-full items-start gap-2.5 rounded-lg px-3 py-2 text-left transition hover:bg-amber-50/70"
                >
                  <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                  <div>
                    <div className="text-xs font-medium text-amber-900">模拟滑块风控容灾</div>
                    <div className="text-[11px] text-amber-700/80">
                      触发安全验证告警并验证历史岗位零丢失
                    </div>
                  </div>
                </button>
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={onOpenConfig}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 shadow-sm transition hover:border-slate-300 hover:bg-slate-50"
          >
            <Settings2 className="h-3.5 w-3.5 text-slate-500" />
            任务配置
          </button>

          <button
            type="button"
            onClick={onOpenPrd}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 shadow-sm transition hover:border-slate-300 hover:bg-slate-50"
          >
            <FileText className="h-3.5 w-3.5 text-slate-500" />
            需求文档与复盘
          </button>
        </div>
      </div>
    </header>
  );
}
