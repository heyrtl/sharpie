import React, { useState, useEffect, useCallback } from 'react';
import { Check, Cloud, Cpu, RefreshCw, X } from 'lucide-react';
import { getModels } from '../utils/api';

export default function Settings({ model, setModel, onClose }) {
  const [catalog, setCatalog] = useState({ providers: [] });
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const loadModels = useCallback(async (isRefresh = false) => {
    if (isRefresh) setRefreshing(true);
    try {
      const data = await getModels();
      let providers = Array.isArray(data.providers) ? data.providers : [];

      // Fallback for older backends that only return { models: [...] }.
      if (!providers.length) {
        providers = [
          {
            id: 'ollama',
            name: 'Ollama',
            configured: true,
            models: data.models?.length ? data.models : ['qwen2.5:3b'],
            key_env: null,
          },
        ];
      }

      setCatalog({ providers });
    } catch (error) {
      console.error('Failed to load models:', error);
      setCatalog({
        providers: [
          {
            id: 'ollama',
            name: 'Ollama',
            configured: true,
            models: ['qwen2.5:3b'],
            key_env: null,
          },
        ],
      });
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    loadModels();
  }, [loadModels]);

  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [onClose]);

  const providers = catalog.providers;
  const ollamaProvider = providers.find((p) => p.id === 'ollama');
  let configuredGroups = providers.filter(
    (p) => p.configured && Array.isArray(p.models) && p.models.length > 0
  );

  // Make sure the currently selected model is always shown and selectable.
  const allModels = configuredGroups.flatMap((p) => p.models);
  if (model && !allModels.includes(model)) {
    const ollamaIndex = configuredGroups.findIndex((p) => p.id === 'ollama');
    if (ollamaIndex >= 0) {
      configuredGroups = configuredGroups.map((p, i) =>
        i === ollamaIndex ? { ...p, models: [model, ...p.models] } : p
      );
    } else {
      configuredGroups = [
        { id: 'ollama', name: 'Ollama', configured: true, models: [model] },
        ...configuredGroups,
      ];
    }
  }

  const unconfigured = providers.filter((p) => !p.configured && p.id !== 'ollama');

  const renderOption = (name, group) => {
    const isRemote = group.id !== 'ollama';
    const prefix = `${group.id}/`;
    const label = isRemote && name.startsWith(prefix) ? name.slice(prefix.length) : name;
    const selected = name === model;

    return (
      <button
        key={name}
        onClick={() => setModel(name)}
        className={`flex w-full items-center gap-3 rounded-xl border px-3.5 py-2.5 text-left transition-all ${
          selected
            ? 'border-fuchsia-400/40 bg-fuchsia-500/10'
            : 'border-white/[0.07] bg-white/[0.03] hover:border-white/20 hover:bg-white/[0.06]'
        }`}
      >
        {isRemote ? (
          <Cloud className="h-4 w-4 shrink-0 text-sky-300" />
        ) : (
          <Cpu className="h-4 w-4 shrink-0 text-violet-300" />
        )}
        <div className="min-w-0 flex-1">
          <p className="truncate font-mono text-xs text-zinc-100">{label}</p>
          <p className="mt-0.5 text-[10px] text-zinc-500">
            {isRemote ? `${group.name} API` : 'Local model'}
          </p>
        </div>
        {selected && (
          <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-violet-500 via-fuchsia-500 to-amber-400">
            <Check className="h-3 w-3 text-white" strokeWidth={3} />
          </span>
        )}
      </button>
    );
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="flex max-h-[85vh] w-full max-w-md animate-slide-up flex-col rounded-2xl border border-white/10 bg-ink-900/95 shadow-2xl shadow-black/60 backdrop-blur-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-white/[0.07] px-5 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-violet-400/20 bg-violet-500/15">
              <Cpu className="h-4 w-4 text-violet-300" />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-white">Settings</h2>
              <p className="text-[11px] text-zinc-500">Choose which model answers your prompts</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-zinc-400 transition-colors hover:bg-white/10 hover:text-white"
            aria-label="Close settings"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="scrollbar-thin flex-1 overflow-y-auto p-5">
          <div className="mb-2.5 flex items-center justify-between">
            <span className="text-xs font-medium text-zinc-300">Model</span>
            <button
              onClick={() => loadModels(true)}
              disabled={refreshing || loading}
              className="inline-flex items-center gap-1.5 text-[11px] font-medium text-zinc-400 transition-colors hover:text-zinc-100 disabled:opacity-50"
              title="Refresh model list"
            >
              <RefreshCw className={`h-3 w-3 ${refreshing ? 'animate-spin' : ''}`} />
              Refresh
            </button>
          </div>

          {loading ? (
            <div className="space-y-2">
              {[0, 1, 2].map((i) => (
                <div key={i} className="skeleton h-[54px] animate-shimmer rounded-xl" />
              ))}
            </div>
          ) : (
            <div className="space-y-4">
              {ollamaProvider && !ollamaProvider.configured && (
                <div className="rounded-xl border border-amber-400/20 bg-amber-500/10 px-3 py-2 text-[11px] leading-relaxed text-amber-200">
                  Ollama isn&apos;t reachable. Cloud models still work if configured.
                </div>
              )}

              {configuredGroups.map((group) => (
                <div key={group.id}>
                  <p className="mb-2 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
                    {group.id === 'ollama' ? (
                      <Cpu className="h-3 w-3 text-violet-300/80" />
                    ) : (
                      <Cloud className="h-3 w-3 text-sky-300/80" />
                    )}
                    {group.name}
                  </p>
                  <div className="space-y-2">
                    {group.models.map((name) => renderOption(name, group))}
                  </div>
                </div>
              ))}

              {unconfigured.length > 0 && (
                <div>
                  <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-zinc-600">
                    Available cloud providers
                  </p>
                  <div className="space-y-1.5">
                    {unconfigured.map((provider) => (
                      <div
                        key={provider.id}
                        className="flex items-center justify-between gap-2 rounded-lg border border-white/[0.05] bg-white/[0.02] px-3 py-1.5"
                      >
                        <span className="flex items-center gap-2 text-[11px] text-zinc-400">
                          <Cloud className="h-3.5 w-3.5 text-zinc-600" />
                          {provider.name}
                        </span>
                        <code className="rounded bg-white/[0.04] px-1.5 py-0.5 font-mono text-[10px] text-zinc-500">
                          {provider.key_env}
                        </code>
                      </div>
                    ))}
                  </div>
                  <p className="mt-2 text-[10px] leading-relaxed text-zinc-600">
                    Run{' '}
                    <code className="rounded bg-white/[0.04] px-1 py-0.5 font-mono text-zinc-500">
                      python cli.py secrets set {`<provider>`}
                    </code>{' '}
                    on the machine running Sharpie (or set the env var) to enable its models.
                  </p>
                </div>
              )}
            </div>
          )}

          <p className="mt-4 text-[11px] leading-relaxed text-zinc-500">
            Ollama models are auto-detected from your instance. Cloud models appear once their key
            is configured on the machine running Sharpie — via the secrets command or an
            environment variable. Keys are never entered or stored in the browser.
          </p>
        </div>

        {/* Footer */}
        <div className="border-t border-white/[0.07] p-4">
          <button onClick={onClose} className="btn-primary w-full !py-2.5">
            Done
          </button>
        </div>
      </div>
    </div>
  );
}
