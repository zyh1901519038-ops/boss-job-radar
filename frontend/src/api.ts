import type {
  ConfigUpdate,
  ConfigView,
  DemoOptions,
  JobDetail,
  JobFilters,
  JobList,
  LiveRunResponse,
  Overview,
  PrdDocument,
  SessionCheck,
  SessionStatus,
  WorkflowRun,
} from './types';

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  });
  if (!res.ok) {
    let message = `请求失败 (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body?.detail === 'string') {
        message = body.detail;
      } else if (Array.isArray(body?.detail) && body.detail[0]?.msg) {
        message = body.detail[0].msg;
      }
    } catch {
      // ignore json parse error
    }
    throw new ApiError(res.status, message);
  }
  return (await res.json()) as T;
}

export function buildJobsQuery(filters: JobFilters): string {
  const params = new URLSearchParams();
  if (filters.q?.trim()) params.set('q', filters.q.trim());
  if (filters.city) params.set('city', filters.city);
  if (filters.new_only) params.set('new_only', 'true');
  if (filters.min_salary !== undefined) params.set('min_salary', String(filters.min_salary));
  if (filters.max_salary !== undefined) params.set('max_salary', String(filters.max_salary));
  if (filters.job_type) params.set('job_type', filters.job_type);
  if (filters.experience) params.set('experience', filters.experience);
  if (filters.education) params.set('education', filters.education);
  if (filters.company_scale) params.set('company_scale', filters.company_scale);
  if (filters.active_status) params.set('active_status', filters.active_status);
  if (filters.skill?.trim()) params.set('skill', filters.skill.trim());
  if (filters.clean_mode) params.set('clean_mode', filters.clean_mode);
  if (filters.sort) params.set('sort', filters.sort);
  return params.toString();
}

export function getExportUrl(filters: JobFilters, format: 'csv' | 'json'): string {
  const params = new URLSearchParams(buildJobsQuery(filters));
  params.set('format', format);
  return `/api/jobs/export?${params.toString()}`;
}

export const api = {
  getOverview: () => request<Overview>('/api/overview'),

  getJobs: (filters: JobFilters) => {
    const qs = buildJobsQuery(filters);
    return request<JobList>(qs ? `/api/jobs?${qs}` : '/api/jobs');
  },

  getJobDetail: (jobKey: string) =>
    request<JobDetail>(`/api/jobs/${encodeURIComponent(jobKey)}`),

  getRuns: () => request<WorkflowRun[]>('/api/runs'),

  getRunDetail: (runId: string) =>
    request<WorkflowRun>(`/api/runs/${encodeURIComponent(runId)}`),

  runDemo: (options?: DemoOptions) =>
    request<WorkflowRun>('/api/runs/demo', {
      method: 'POST',
      body: JSON.stringify(options ?? {}),
    }),

  runLive: () =>
    request<LiveRunResponse>('/api/runs/live', {
      method: 'POST',
    }),

  getConfig: () => request<ConfigView>('/api/config'),

  updateConfig: (update: ConfigUpdate) =>
    request<ConfigView>('/api/config', {
      method: 'PUT',
      body: JSON.stringify(update),
    }),

  getPrd: () => request<PrdDocument>('/api/docs/prd'),

  getSessionStatus: () => request<SessionStatus>('/api/session/status'),

  checkSession: () =>
    request<SessionCheck>('/api/session/check', {
      method: 'POST',
    }),
};
