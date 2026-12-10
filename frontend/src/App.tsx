import { useCallback, useEffect, useRef, useState } from 'react';
import { CheckCircle2, AlertCircle } from 'lucide-react';
import { api, ApiError } from './api';
import { ConfigDrawer } from './components/ConfigDrawer';
import { DiffDrawer } from './components/DiffDrawer';
import { Header } from './components/Header';
import { JobsSection } from './components/JobsSection';
import { KpiStrip } from './components/KpiStrip';
import { PrdModal } from './components/PrdModal';
import { SessionStatusBar } from './components/SessionStatusBar';
import { WarningBanner } from './components/WarningBanner';
import { WorkflowPipeline } from './components/WorkflowPipeline';
import type {
  ConfigUpdate,
  ConfigView,
  DemoOptions,
  JobDetail,
  JobFilters,
  JobItem,
  JobList,
  Overview,
  PrdDocument,
  SessionStatus,
  WorkflowRun,
} from './types';

interface ToastState {
  type: 'success' | 'error';
  message: string;
}

export default function App() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [runs, setRuns] = useState<WorkflowRun[]>([]);
  const [selectedRun, setSelectedRun] = useState<WorkflowRun | null>(null);
  const [liveRun, setLiveRun] = useState<WorkflowRun | null>(null);

  const [filters, setFilters] = useState<JobFilters>({ sort: 'newest' });
  const [jobList, setJobList] = useState<JobList | null>(null);
  const [jobsLoading, setJobsLoading] = useState(true);

  const [isDemoRunning, setIsDemoRunning] = useState(false);
  const [isLiveRunning, setIsLiveRunning] = useState(false);
  const [sessionStatus, setSessionStatus] = useState<SessionStatus | null>(null);
  const [isSessionChecking, setIsSessionChecking] = useState(false);

  const [cloudNotice, setCloudNotice] = useState<string | null>(null);
  const [dismissedWarning, setDismissedWarning] = useState(false);
  const [toast, setToast] = useState<ToastState | null>(null);

  // Diff Drawer
  const [diffOpen, setDiffOpen] = useState(false);
  const [diffLoading, setDiffLoading] = useState(false);
  const [diffJob, setDiffJob] = useState<JobDetail | null>(null);
  const [diffError, setDiffError] = useState<string | null>(null);

  // Config Drawer
  const [configOpen, setConfigOpen] = useState(false);
  const [config, setConfig] = useState<ConfigView | null>(null);
  const [configSaving, setConfigSaving] = useState(false);
  const [configError, setConfigError] = useState<string | null>(null);

  // PRD Modal
  const [prdOpen, setPrdOpen] = useState(false);
  const [prdLoading, setPrdLoading] = useState(false);
  const [prdDoc, setPrdDoc] = useState<PrdDocument | null>(null);
  const [prdError, setPrdError] = useState<string | null>(null);

  const pollTimerRef = useRef<number | null>(null);
  const toastTimerRef = useRef<number | null>(null);
  const filtersRef = useRef<JobFilters>(filters);
  filtersRef.current = filters;

  const showToast = useCallback((type: 'success' | 'error', message: string) => {
    setToast({ type, message });
    if (toastTimerRef.current) {
      window.clearTimeout(toastTimerRef.current);
    }
    toastTimerRef.current = window.setTimeout(() => {
      setToast(null);
    }, 3800);
  }, []);

  const fetchOverviewAndRuns = useCallback(async () => {
    const [ov, runList] = await Promise.all([api.getOverview(), api.getRuns()]);
    setOverview(ov);
    setRuns(runList);
    return ov;
  }, []);

  const fetchJobs = useCallback(async (activeFilters: JobFilters) => {
    setJobsLoading(true);
    try {
      const data = await api.getJobs(activeFilters);
      setJobList(data);
    } finally {
      setJobsLoading(false);
    }
  }, []);

  const fetchSessionStatus = useCallback(async () => {
    try {
      const status = await api.getSessionStatus();
      setSessionStatus(status);
      return status;
    } catch {
      return null;
    }
  }, []);

  const refreshAll = useCallback(async () => {
    await Promise.all([fetchOverviewAndRuns(), fetchJobs(filtersRef.current)]);
  }, [fetchOverviewAndRuns, fetchJobs]);

  // Initial load
  useEffect(() => {
    let active = true;
    (async () => {
      try {
        await Promise.all([
          fetchOverviewAndRuns(),
          fetchJobs({ sort: 'newest' }),
          fetchSessionStatus(),
        ]);
      } catch (err) {
        if (active) {
          showToast('error', err instanceof Error ? err.message : '初始化数据加载失败');
        }
      }
    })();
    return () => {
      active = false;
      if (pollTimerRef.current) window.clearInterval(pollTimerRef.current);
      if (toastTimerRef.current) window.clearTimeout(toastTimerRef.current);
    };
  }, [fetchOverviewAndRuns, fetchJobs, fetchSessionStatus, showToast]);

  // Re-fetch jobs when filters change
  const isFirstFilterRun = useRef(true);
  useEffect(() => {
    if (isFirstFilterRun.current) {
      isFirstFilterRun.current = false;
      return;
    }
    fetchJobs(filters).catch((err) => {
      showToast('error', err instanceof Error ? err.message : '筛选岗位失败');
    });
  }, [filters, fetchJobs, showToast]);

  const stopPolling = useCallback(() => {
    if (pollTimerRef.current !== null) {
      window.clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  }, []);

  const handleRunDemo = async (options?: DemoOptions) => {
    setIsDemoRunning(true);
    setDismissedWarning(false);
    setSelectedRun(null);
    try {
      const run = await api.runDemo(options);
      await refreshAll();
      if (run.status === 'warning_captcha') {
        showToast('error', '已模拟滑块风控告警，历史岗位数据已安全保留');
      } else if (options?.simulate_new_batch) {
        showToast(
          'success',
          `增量批次完成：采集 ${run.fetched_count} 条，新增 ${run.new_count} 条岗位`
        );
      } else {
        showToast(
          'success',
          `演示工作流完成：共处理 ${run.fetched_count} 条，耗时 ${run.duration_ms} ms`
        );
      }
    } catch (err) {
      showToast('error', err instanceof Error ? err.message : '演示工作流执行失败');
    } finally {
      setIsDemoRunning(false);
    }
  };

  const handleRunLive = async () => {
    setIsLiveRunning(true);
    setDismissedWarning(false);
    setSelectedRun(null);
    try {
      const res = await api.runLive();
      if ('mode' in res) {
        setCloudNotice(res.message);
        setIsLiveRunning(false);
        return;
      }
      const runId = res.run_id;
      showToast('success', '已启动本地真实浏览器采集，正在实时追踪进度…');
      stopPolling();

      const pollOnce = async () => {
        try {
          const detail = await api.getRunDetail(runId);
          setLiveRun(detail);
          if (detail.status !== 'running' && detail.status !== 'waiting_human_verify') {
            stopPolling();
            setIsLiveRunning(false);
            setLiveRun(null);
            await refreshAll();
            if (detail.status === 'warning_captcha') {
              showToast('error', detail.warning_message || '安全验证超时，已保留历史岗位');
            } else if (detail.status === 'failed') {
              showToast('error', detail.warning_message || '采集失败，请检查本地环境');
            } else {
              showToast(
                'success',
                `真实采集完成：新增 ${detail.new_count} 条，更新 ${detail.updated_count} 条`
              );
            }
          }
        } catch {
          stopPolling();
          setIsLiveRunning(false);
        }
      };

      await pollOnce();
      pollTimerRef.current = window.setInterval(pollOnce, 1500);
    } catch (err) {
      setIsLiveRunning(false);
      showToast('error', err instanceof Error ? err.message : '启动抓取失败');
    }
  };

  const handleSelectJob = async (job: JobItem) => {
    setDiffOpen(true);
    setDiffLoading(true);
    setDiffError(null);
    setDiffJob(null);
    try {
      const detail = await api.getJobDetail(job.job_key);
      setDiffJob(detail);
    } catch (err) {
      setDiffError(err instanceof Error ? err.message : '获取岗位详情失败');
    } finally {
      setDiffLoading(false);
    }
  };

  const handleOpenConfig = async () => {
    setConfigOpen(true);
    setConfigError(null);
    try {
      const cfg = await api.getConfig();
      setConfig(cfg);
    } catch (err) {
      setConfigError(err instanceof Error ? err.message : '读取配置失败');
    }
  };

  const handleSaveConfig = async (update: ConfigUpdate) => {
    setConfigSaving(true);
    setConfigError(null);
    try {
      const updated = await api.updateConfig(update);
      setConfig(updated);
      setConfigOpen(false);
      await fetchOverviewAndRuns();
      showToast('success', '任务配置已保存并立即生效');
    } catch (err) {
      setConfigError(
        err instanceof ApiError ? err.message : '保存配置失败，请检查输入项'
      );
    } finally {
      setConfigSaving(false);
    }
  };

  const handleCheckSession = async () => {
    if (!sessionStatus?.auto_check_enabled) return;
    setIsSessionChecking(true);
    try {
      const check = await api.checkSession();
      setSessionStatus((prev) =>
        prev
          ? { ...prev, last_check: check }
          : { last_check: check, next_check: null, auto_check_enabled: true }
      );
      await fetchOverviewAndRuns();
      if (check.ok) {
        showToast('success', 'BOSS 登录态有效，可正常执行采集');
      } else {
        showToast('error', check.message || 'BOSS 登录态已过期，请重新扫码登录');
      }
    } catch (err) {
      showToast('error', err instanceof Error ? err.message : '登录态自检失败');
    } finally {
      setIsSessionChecking(false);
    }
  };

  const handleOpenPrd = async () => {
    setPrdOpen(true);
    if (prdDoc) return;
    setPrdLoading(true);
    setPrdError(null);
    try {
      const doc = await api.getPrd();
      setPrdDoc(doc);
    } catch (err) {
      setPrdError(err instanceof Error ? err.message : '加载 PRD 文档失败');
    } finally {
      setPrdLoading(false);
    }
  };

  const activeRun = liveRun ?? overview?.last_run ?? null;
  const displayRun = selectedRun ?? activeRun;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <Header
        overview={overview}
        isLiveRunning={isLiveRunning}
        isDemoRunning={isDemoRunning}
        onRunLive={handleRunLive}
        onRunDemo={handleRunDemo}
        onOpenConfig={handleOpenConfig}
        onOpenPrd={handleOpenPrd}
      />

      <main className="mx-auto max-w-[1440px] space-y-5 px-6 py-6">
        <WarningBanner
          activeWarning={overview?.active_warning ?? null}
          activeRun={activeRun}
          cloudNotice={cloudNotice}
          dismissedWarning={dismissedWarning}
          onDismissWarning={() => setDismissedWarning(true)}
          onDismissCloudNotice={() => setCloudNotice(null)}
          onRetryDemo={() => handleRunDemo({})}
        />

        <KpiStrip overview={overview} />

        <SessionStatusBar
          sessionStatus={sessionStatus}
          checking={isSessionChecking}
          onCheckNow={handleCheckSession}
        />

        <WorkflowPipeline
          displayRun={displayRun}
          latestRunId={activeRun?.run_id ?? null}
          runs={runs}
          onSelectRun={(run) => setSelectedRun(run)}
          onResetToLatest={() => setSelectedRun(null)}
        />

        <JobsSection
          jobList={jobList}
          filters={filters}
          loading={jobsLoading}
          targetCity={overview?.city}
          onChangeFilters={setFilters}
          onSelectJob={handleSelectJob}
        />
      </main>

      <footer className="border-t border-slate-200 bg-white/70 py-4 text-center text-[11px] text-slate-400">
        BOSS 岗位智能监控雷达 · 支持全国多城切换的 AI 自动化岗位情报工作台
      </footer>

      <DiffDrawer
        open={diffOpen}
        loading={diffLoading}
        job={diffJob}
        error={diffError}
        onClose={() => setDiffOpen(false)}
      />

      <ConfigDrawer
        open={configOpen}
        config={config}
        saving={configSaving}
        error={configError}
        isPublicDemo={overview?.public_demo_mode ?? true}
        onClose={() => setConfigOpen(false)}
        onSave={handleSaveConfig}
      />

      <PrdModal
        open={prdOpen}
        loading={prdLoading}
        doc={prdDoc}
        error={prdError}
        onClose={() => setPrdOpen(false)}
      />

      {/* Toast Notification */}
      {toast && (
        <div
          role="status"
          aria-live="polite"
          className={`fixed bottom-5 right-5 z-50 flex items-center gap-2 rounded-xl border px-4 py-2.5 text-xs font-medium shadow-lg ${
            toast.type === 'success'
              ? 'border-emerald-200 bg-white text-emerald-800'
              : 'border-amber-200 bg-white text-amber-900'
          }`}
        >
          {toast.type === 'success' ? (
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          ) : (
            <AlertCircle className="h-4 w-4 text-amber-600" />
          )}
          <span>{toast.message}</span>
        </div>
      )}
    </div>
  );
}
