export type CleanMode = 'llm' | 'rule_fallback';
export type SourceMode = 'demo' | 'live';
export type TriggerType = 'manual_demo' | 'manual_live' | 'scheduled';
export type RunStatus =
  | 'running'
  | 'waiting_human_verify'
  | 'success'
  | 'degraded'
  | 'warning_captcha'
  | 'failed';
export type StepStatus =
  | 'pending'
  | 'running'
  | 'success'
  | 'degraded'
  | 'warning'
  | 'failed'
  | 'skipped';
export type JobSort = 'newest' | 'salary_desc' | 'salary_asc';

export interface ConfigUpdate {
  city?: string;
  city_code?: string;
  keyword?: string;
  schedule_time?: string;
  schedule_enabled?: boolean;
  llm_base_url?: string;
  llm_api_key?: string;
  clear_api_key?: boolean;
  llm_model?: string;
  max_items?: number;
}

export interface ConfigView {
  city: string;
  city_code: string;
  keyword: string;
  schedule_time: string;
  schedule_enabled: boolean;
  llm_base_url: string;
  llm_api_key_masked: string;
  has_api_key: boolean;
  llm_model: string;
  max_items: number;
  supported_cities: string[];
}

export interface JobItem {
  job_key: string;
  title: string;
  company: string;
  city: string;
  district: string;
  raw_salary: string;
  active_status: string;
  experience: string;
  education: string;
  company_scale: string;
  raw_tags: string[];
  source_url: string;
  salary_min_k: number | null;
  salary_max_k: number | null;
  salary_months: number | null;
  salary_note: string;
  ai_skills: string[];
  ai_summary: string;
  clean_mode: CleanMode;
  source_mode: SourceMode;
  first_seen_at: string;
  last_seen_at: string;
  is_new_today: boolean;
}

export interface JobDetail extends JobItem {
  raw_payload: Record<string, unknown>;
}

export interface JobFilters {
  q?: string;
  city?: string;
  new_only?: boolean;
  min_salary?: number;
  max_salary?: number;
  job_type?: string;
  experience?: string;
  education?: string;
  company_scale?: string;
  active_status?: string;
  skill?: string;
  clean_mode?: CleanMode;
  sort?: JobSort;
}

export interface JobList {
  total: number;
  items: JobItem[];
  available_skills: string[];
  available_cities: string[];
  available_experiences?: string[];
  available_educations?: string[];
  available_scales?: string[];
  available_active_statuses?: string[];
}

export interface RunStep {
  step_id: number;
  name: string;
  status: StepStatus;
  duration_ms: number;
  detail: string;
}

export interface WorkflowRun {
  run_id: string;
  trigger_type: TriggerType;
  status: RunStatus;
  city: string;
  keyword: string;
  started_at: string;
  finished_at: string | null;
  duration_ms: number;
  fetched_count: number;
  new_count: number;
  updated_count: number;
  cleaned_llm_count: number;
  cleaned_rule_count: number;
  warning_message: string | null;
  steps: RunStep[];
}

export interface DemoOptions {
  simulate_new_batch?: boolean;
  simulate_captcha?: boolean;
}

export interface ActiveWarning {
  level: 'warning';
  code: 'captcha_required' | 'session_expired';
  message: string;
}

export type SessionStage = 'cached' | 'refreshed' | 'expired' | 'skipped';

export interface SessionCheck {
  checked_at: string;
  ok: boolean;
  stage: SessionStage;
  code: number | null;
  message: string;
}

export interface SessionStatus {
  last_check: SessionCheck | null;
  next_check: string | null;
  auto_check_enabled: boolean;
}

export interface Overview {
  public_demo_mode: boolean;
  city: string;
  keyword: string;
  total_jobs: number;
  new_today_count: number;
  avg_salary_min_k: number | null;
  avg_salary_max_k: number | null;
  llm_cleaned_count: number;
  rule_cleaned_count: number;
  schedule_enabled: boolean;
  schedule_time: string;
  next_run_time: string | null;
  last_run: WorkflowRun | null;
  active_warning: ActiveWarning | null;
}

export interface LiveAccepted {
  run_id: string;
  status: 'running';
}

export interface CloudNotice {
  mode: 'cloud_demo_notice';
  message: string;
}

export type LiveRunResponse = LiveAccepted | CloudNotice;

export interface PrdDocument {
  title: string;
  content: string;
}
