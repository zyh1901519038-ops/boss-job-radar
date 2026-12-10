import { useEffect, useState } from 'react';
import { KeyRound, Loader2, Save, ShieldCheck, Trash2, X } from 'lucide-react';
import type { ConfigUpdate, ConfigView } from '../types';

interface ConfigDrawerProps {
  open: boolean;
  config: ConfigView | null;
  saving: boolean;
  error: string | null;
  isPublicDemo: boolean;
  onClose: () => void;
  onSave: (update: ConfigUpdate) => Promise<void>;
}

export function ConfigDrawer({
  open,
  config,
  saving,
  error,
  isPublicDemo,
  onClose,
  onSave,
}: ConfigDrawerProps) {
  const [city, setCity] = useState('全国');
  const [keyword, setKeyword] = useState('AI 应用');
  const [scheduleTime, setScheduleTime] = useState('09:00');
  const [scheduleEnabled, setScheduleEnabled] = useState(true);
  const [maxItems, setMaxItems] = useState(20);
  const [llmBaseUrl, setLlmBaseUrl] = useState('https://api.openai.com/v1');
  const [llmModel, setLlmModel] = useState('gpt-4o-mini');
  const [newApiKey, setNewApiKey] = useState('');
  const [clearApiKey, setClearApiKey] = useState(false);

  useEffect(() => {
    if (open && config) {
      setCity(config.city);
      setKeyword(config.keyword);
      setScheduleTime(config.schedule_time);
      setScheduleEnabled(config.schedule_enabled);
      setMaxItems(config.max_items);
      setLlmBaseUrl(config.llm_base_url);
      setLlmModel(config.llm_model);
      setNewApiKey('');
      setClearApiKey(false);
    }
  }, [open, config]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const payload: ConfigUpdate = {
      city: city.trim(),
      keyword: keyword.trim(),
      schedule_time: scheduleTime,
      schedule_enabled: scheduleEnabled,
      max_items: maxItems,
      llm_base_url: llmBaseUrl.trim(),
      llm_model: llmModel.trim(),
      clear_api_key: clearApiKey,
    };
    if (newApiKey.trim() && !clearApiKey) {
      payload.llm_api_key = newApiKey.trim();
    }
    await onSave(payload);
  };

  const supportedCities = config?.supported_cities ?? ['全国', '北京', '上海', '深圳', '杭州', '成都'];
  const quickCities = ['全国', '北京', '上海', '深圳', '杭州', '成都'].filter((c) =>
    supportedCities.includes(c)
  );
  const trimmedCity = city.trim();
  const isBuiltinCity = Boolean(trimmedCity && supportedCities.includes(trimmedCity));

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/35 backdrop-blur-[1px]"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="任务配置抽屉"
    >
      <div
        className="flex h-full w-full max-w-lg flex-col bg-white shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <h3 className="text-base font-semibold text-slate-900">任务与模型配置</h3>
            <p className="mt-0.5 text-xs text-slate-500">
              修改后立即生效并自动更新定时调度任务
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="关闭任务配置抽屉"
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit} className="flex flex-1 flex-col overflow-hidden">
          <div className="flex-1 space-y-5 overflow-y-auto px-6 py-5">
            {error && (
              <div
                role="alert"
                className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700"
              >
                {error}
              </div>
            )}

            {/* Target Section */}
            <div className="space-y-3.5">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                监控目标与调度
              </h4>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label
                    htmlFor="cfg-city"
                    className="mb-1 block text-xs font-medium text-slate-700"
                  >
                    目标城市
                  </label>
                  <input
                    id="cfg-city"
                    type="text"
                    list="cfg-city-options"
                    required
                    value={city}
                    onChange={(e) => setCity(e.target.value)}
                    placeholder="选择或输入任意城市/区县，如：全国、宜宾、上海"
                    className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/15"
                  />
                  <datalist id="cfg-city-options">
                    {supportedCities.map((c) => (
                      <option key={c} value={c} />
                    ))}
                  </datalist>
                </div>

                <div>
                  <label
                    htmlFor="cfg-max-items"
                    className="mb-1 block text-xs font-medium text-slate-700"
                  >
                    单次最大采集数
                  </label>
                  <input
                    id="cfg-max-items"
                    type="number"
                    min={1}
                    max={100}
                    value={maxItems}
                    onChange={(e) => setMaxItems(Number(e.target.value) || 20)}
                    className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 font-mono text-xs text-slate-900 tabular-nums focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/15"
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                {trimmedCity && (
                  <p
                    className={`text-[11px] font-medium ${
                      isBuiltinCity ? 'text-emerald-600' : 'text-indigo-600'
                    }`}
                  >
                    {isBuiltinCity
                      ? `✓ 已匹配内置城市：${trimmedCity}`
                      : `✓ 支持自定义地区「${trimmedCity}」：保存后将自动采用全国编码联合检索`}
                  </p>
                )}
                <p className="text-[11px] text-slate-500">
                  支持全国及 {supportedCities.length}{' '}
                  个主要城市/地级市一键搜索选择，输入任意未收录区县也会自动切换全国联合检索
                </p>
                {quickCities.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5">
                    {quickCities.map((c) => {
                      const active = city.trim() === c;
                      return (
                        <button
                          key={c}
                          type="button"
                          onClick={() => setCity(c)}
                          className={`rounded-md border px-2 py-0.5 text-[11px] font-medium transition ${
                            active
                              ? 'border-indigo-300 bg-indigo-50 text-indigo-700'
                              : 'border-slate-200 bg-slate-50 text-slate-600 hover:border-slate-300 hover:bg-white'
                          }`}
                        >
                          {c}
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>

              <div>
                <label
                  htmlFor="cfg-keyword"
                  className="mb-1 block text-xs font-medium text-slate-700"
                >
                  岗位关键词
                </label>
                <input
                  id="cfg-keyword"
                  type="text"
                  required
                  value={keyword}
                  onChange={(e) => setKeyword(e.target.value)}
                  placeholder="例如：AI 应用、大模型产品经理、Python"
                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/15"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label
                    htmlFor="cfg-schedule-time"
                    className="mb-1 block text-xs font-medium text-slate-700"
                  >
                    每日定时抓取时间（HH:MM）
                  </label>
                  <input
                    id="cfg-schedule-time"
                    type="time"
                    required
                    value={scheduleTime}
                    onChange={(e) => setScheduleTime(e.target.value)}
                    className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 font-mono text-xs text-slate-900 tabular-nums focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/15"
                  />
                </div>

                <div className="flex flex-col justify-end">
                  <label className="flex cursor-pointer items-center justify-between rounded-lg border border-slate-200 bg-slate-50/70 px-3 py-2">
                    <span className="text-xs font-medium text-slate-700">启用每日定时任务</span>
                    <input
                      type="checkbox"
                      checked={scheduleEnabled}
                      onChange={(e) => setScheduleEnabled(e.target.checked)}
                      className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                    />
                  </label>
                </div>
              </div>
            </div>

            <div className="border-t border-slate-200" />

            {/* LLM Section */}
            <div className="space-y-3.5">
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  AI 清洗模型（OpenAI 兼容接口）
                </h4>
                <span className="inline-flex items-center gap-1 text-[11px] text-emerald-700">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  密钥脱敏存储
                </span>
              </div>

              <div>
                <label
                  htmlFor="cfg-llm-url"
                  className="mb-1 block text-xs font-medium text-slate-700"
                >
                  API Base URL
                </label>
                <input
                  id="cfg-llm-url"
                  type="url"
                  value={llmBaseUrl}
                  onChange={(e) => setLlmBaseUrl(e.target.value)}
                  placeholder="https://api.openai.com/v1"
                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 font-mono text-xs text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/15"
                />
              </div>

              <div>
                <label
                  htmlFor="cfg-llm-model"
                  className="mb-1 block text-xs font-medium text-slate-700"
                >
                  模型名称
                </label>
                <input
                  id="cfg-llm-model"
                  type="text"
                  required
                  value={llmModel}
                  onChange={(e) => setLlmModel(e.target.value)}
                  placeholder="gpt-4o-mini"
                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 font-mono text-xs text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/15"
                />
              </div>

              <div>
                <div className="mb-1 flex items-center justify-between">
                  <label
                    htmlFor="cfg-llm-key"
                    className="text-xs font-medium text-slate-700"
                  >
                    API Key（留空保持不变）
                  </label>
                  {config?.has_api_key ? (
                    <span className="inline-flex items-center gap-1 rounded bg-emerald-50 px-2 py-0.5 font-mono text-[11px] text-emerald-700">
                      <KeyRound className="h-3 w-3" />
                      当前：{config.llm_api_key_masked}
                    </span>
                  ) : (
                    <span className="text-[11px] text-slate-400">
                      当前未配置（自动使用规则引擎降级）
                    </span>
                  )}
                </div>

                <input
                  id="cfg-llm-key"
                  type="password"
                  value={newApiKey}
                  disabled={clearApiKey}
                  onChange={(e) => setNewApiKey(e.target.value)}
                  placeholder={
                    config?.has_api_key
                      ? '输入新的 API Key 以覆盖当前密钥'
                      : 'sk-xxxxxxxxxxxxxxxx'
                  }
                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 font-mono text-xs text-slate-900 disabled:bg-slate-100 disabled:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/15"
                />

                {config?.has_api_key && (
                  <label className="mt-2 inline-flex cursor-pointer items-center gap-1.5 text-xs text-rose-600">
                    <input
                      type="checkbox"
                      checked={clearApiKey}
                      onChange={(e) => {
                        setClearApiKey(e.target.checked);
                        if (e.target.checked) setNewApiKey('');
                      }}
                      className="h-3.5 w-3.5 rounded border-rose-300 text-rose-600 focus:ring-rose-500"
                    />
                    <Trash2 className="h-3 w-3" />
                    清空已保存的 API Key（切换为规则引擎降级）
                  </label>
                )}

                {isPublicDemo && (
                  <p className="mt-2 rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-[11px] leading-relaxed text-slate-500">
                    公网演示模式下，您填写的 API Key 仅保存在当前浏览器临时会话中，不会写入服务器磁盘或共享给其他访客。
                  </p>
                )}
              </div>
            </div>
          </div>

          {/* Footer */}
          <div className="flex items-center justify-end gap-2.5 border-t border-slate-200 bg-slate-50/70 px-6 py-3.5">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-200 bg-white px-4 py-2 text-xs font-medium text-slate-700 transition hover:bg-slate-50"
            >
              取消
            </button>
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-medium text-white shadow-sm transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {saving ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Save className="h-3.5 w-3.5" />
              )}
              {saving ? '保存中…' : '保存配置'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
