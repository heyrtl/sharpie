import React, { useState, useEffect, useRef } from 'react';
import { Heart, Highlighter } from 'lucide-react';
import Header from './components/Header';
import Editor from './components/Editor';
import Response from './components/Response';
import Settings from './components/Settings';
import HistoryPanel from './components/HistoryPanel';
import Toasts from './components/Toasts';
import { generateStream, savePrompt, getPrompt, forkPrompt } from './utils/api';
import { copyText } from './utils/clipboard';
import { exportPrompt } from './utils/exportPrompt';
import { estimateTokens } from './utils/format';
import {
  loadHistory,
  addHistoryEntry,
  removeHistoryEntry,
  clearHistory,
} from './utils/history';

const DEFAULT_SYSTEM_PROMPT = 'You are a helpful assistant.';

function App() {
  const [systemPrompt, setSystemPrompt] = useState(DEFAULT_SYSTEM_PROMPT);
  const [userPrompt, setUserPrompt] = useState('');
  const [response, setResponse] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [model, setModel] = useState('qwen2.5:3b');
  const [showSettings, setShowSettings] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [currentPromptId, setCurrentPromptId] = useState(null);
  const [copied, setCopied] = useState(false);
  const [stats, setStats] = useState(null);
  const [history, setHistory] = useState(() => loadHistory());
  const [toasts, setToasts] = useState([]);
  const abortControllerRef = useRef(null);

  const pushToast = (message, type = 'success') => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((toast) => toast.id !== id));
    }, 3200);
  };

  const dismissToast = (id) => {
    setToasts((prev) => prev.filter((toast) => toast.id !== id));
  };

  useEffect(() => {
    // Check if loading shared prompt from URL
    const params = new URLSearchParams(window.location.search);
    const promptId = params.get('p');

    if (promptId) {
      loadSharedPrompt(promptId);
    }

    return () => {
      abortControllerRef.current?.abort();
    };
  }, []);

  const loadSharedPrompt = async (promptId) => {
    try {
      const data = await getPrompt(promptId);
      setSystemPrompt(data.system_prompt);
      setUserPrompt(data.user_prompt);
      setModel(data.model);
      if (data.response) {
        setResponse(data.response);
      }
      setCurrentPromptId(promptId);
    } catch (err) {
      console.error('Failed to load prompt:', err);
      setError('Failed to load shared prompt');
      pushToast('Failed to load shared prompt', 'error');
    }
  };

  const handleRun = async () => {
    if (loading || !userPrompt.trim()) return;

    // Cancel any previous in-flight request before starting a new one.
    abortControllerRef.current?.abort();
    const controller = new AbortController();
    abortControllerRef.current = controller;

    setLoading(true);
    setError(null);
    setResponse('');
    setStats(null);

    const startedAt = performance.now();
    let fullResponse = '';
    let failed = false;

    await generateStream(
      systemPrompt,
      userPrompt,
      model,
      (chunk) => {
        fullResponse += chunk;
        setResponse(fullResponse);
      },
      (err) => {
        failed = true;
        setError(err);
        setLoading(false);
      },
      { signal: controller.signal }
    );

    if (abortControllerRef.current === controller) {
      abortControllerRef.current = null;
      setLoading(false);

      if (fullResponse && !failed) {
        const durationMs = performance.now() - startedAt;
        setStats({
          durationMs,
          chars: fullResponse.length,
          tokens: estimateTokens(fullResponse),
        });
        setHistory(
          addHistoryEntry({
            system_prompt: systemPrompt,
            user_prompt: userPrompt,
            model,
            response: fullResponse,
            duration_ms: Math.round(durationMs),
          })
        );
      }
    }
  };

  const handleStop = () => {
    abortControllerRef.current?.abort();
    // Keep the partial response that was already generated.
    setLoading(false);
  };

  const handleShare = async () => {
    try {
      const data = await savePrompt(systemPrompt, userPrompt, model, response);
      const url = `${window.location.origin}${window.location.pathname}?p=${data.id}`;

      setCurrentPromptId(data.id);

      // Update URL without reload
      window.history.pushState({}, '', `?p=${data.id}`);

      const didCopy = await copyText(url);
      if (didCopy) {
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
        pushToast('Share link copied to clipboard');
      } else {
        pushToast('Share link created, but copying failed', 'info');
      }
    } catch (err) {
      console.error('Failed to share:', err);
      setError('Failed to create share link');
      pushToast('Failed to create share link', 'error');
    }
  };

  const handleExport = () => {
    exportPrompt({ systemPrompt, userPrompt, model, response });
    pushToast('Prompt exported as JSON');
  };

  const handleImportFile = async (file) => {
    try {
      const text = await file.text();
      const data = JSON.parse(text);

      if (!data || typeof data !== 'object' || Array.isArray(data)) {
        throw new Error('Invalid prompt file');
      }
      if (typeof data.user_prompt !== 'string') {
        throw new Error('Missing "user_prompt" field');
      }

      setSystemPrompt(typeof data.system_prompt === 'string' ? data.system_prompt : '');
      setUserPrompt(data.user_prompt);
      if (typeof data.model === 'string' && data.model.trim()) {
        setModel(data.model.trim());
      }
      setResponse(typeof data.response === 'string' ? data.response : '');
      setError(null);
      setStats(null);
      setCurrentPromptId(null);
      window.history.pushState({}, '', window.location.pathname);
      pushToast('Prompt imported from JSON');
    } catch (err) {
      console.error('Failed to import prompt:', err);
      pushToast(err.message || 'Failed to import prompt file', 'error');
    }
  };

  const handleFork = async () => {
    if (!currentPromptId) {
      setResponse('');
      setCurrentPromptId(null);
      window.history.pushState({}, '', window.location.pathname);
      pushToast('Started a fresh prompt', 'info');
      return;
    }

    try {
      const data = await forkPrompt(currentPromptId, systemPrompt, userPrompt, model);
      const url = `${window.location.origin}${window.location.pathname}?p=${data.id}`;

      setCurrentPromptId(data.id);
      setResponse('');
      setStats(null);

      window.history.pushState({}, '', `?p=${data.id}`);

      const didCopy = await copyText(url);
      if (didCopy) {
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
        pushToast('Fork created and link copied');
      } else {
        pushToast('Fork created', 'info');
      }
    } catch (err) {
      console.error('Failed to fork:', err);
      setError('Failed to fork prompt');
      pushToast('Failed to fork prompt', 'error');
    }
  };

  const handleUseExample = (example) => {
    setSystemPrompt(example.system);
    setUserPrompt(example.user);
    setResponse('');
    setError(null);
    setStats(null);
    setCurrentPromptId(null);
  };

  const handleSelectHistory = (item) => {
    setSystemPrompt(item.system_prompt || '');
    setUserPrompt(item.user_prompt || '');
    setModel(item.model || 'qwen2.5:3b');
    setResponse(item.response || '');
    setError(null);
    setStats(null);
    setCurrentPromptId(null);
    window.history.pushState({}, '', window.location.pathname);
    setHistoryOpen(false);
  };

  const handleRemoveHistory = (id) => {
    setHistory(removeHistoryEntry(id));
  };

  const handleClearHistory = () => {
    setHistory(clearHistory());
    pushToast('History cleared', 'info');
  };

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden text-zinc-100">
      {/* Ambient background */}
      <div aria-hidden="true" className="pointer-events-none fixed inset-0 -z-10 overflow-hidden bg-ink-950">
        <div className="absolute -left-32 -top-40 h-[520px] w-[520px] rounded-full bg-violet-600/25 blur-[130px]" />
        <div className="absolute -right-40 top-1/3 h-[560px] w-[560px] rounded-full bg-fuchsia-600/20 blur-[140px]" />
        <div className="absolute -bottom-48 left-1/3 h-[500px] w-[500px] rounded-full bg-amber-500/10 blur-[140px]" />
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top,rgba(255,255,255,0.06),transparent_55%)]" />
      </div>

      <Header
        model={model}
        onOpenSettings={() => setShowSettings(true)}
        onOpenHistory={() => setHistoryOpen(true)}
        onFork={handleFork}
        onShare={handleShare}
        onExport={handleExport}
        onImportFile={handleImportFile}
        copied={copied}
        historyCount={history.length}
        canExport={Boolean(userPrompt.trim())}
      />

      <main className="mx-auto flex w-full max-w-7xl flex-1 flex-col px-4 pb-6 pt-6 sm:px-6">
        <div className="grid flex-1 grid-cols-1 gap-5 lg:grid-cols-2">
          {/* Left: Editor */}
          <section className="glass flex min-h-[540px] flex-col rounded-2xl p-5 shadow-2xl shadow-black/40 sm:p-6 lg:h-[calc(100vh-10.5rem)]">
            <Editor
              systemPrompt={systemPrompt}
              setSystemPrompt={setSystemPrompt}
              userPrompt={userPrompt}
              setUserPrompt={setUserPrompt}
              onRun={handleRun}
              onStop={handleStop}
              loading={loading}
            />
          </section>

          {/* Right: Response */}
          <section className="glass flex min-h-[540px] flex-col rounded-2xl p-5 shadow-2xl shadow-black/40 sm:p-6 lg:h-[calc(100vh-10.5rem)]">
            <Response
              response={response}
              loading={loading}
              error={error}
              stats={stats}
              onUseExample={handleUseExample}
            />
          </section>
        </div>

        {/* Footer */}
        <footer className="mt-6 flex flex-wrap items-center justify-center gap-1.5 text-center text-xs text-zinc-600">
          <span className="inline-flex items-center gap-1.5">
            Built with <Heart className="h-3 w-3 fill-rose-500/70 text-rose-500/70" /> by
          </span>
          <a
            href="https://twitter.com/heyrtl"
            target="_blank"
            rel="noopener noreferrer"
            className="text-zinc-400 transition-colors hover:text-fuchsia-300"
          >
            @heyrtl
          </a>
          <span className="text-zinc-800">•</span>
          <a
            href="https://github.com/heyrtl/sharpie"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 text-zinc-400 transition-colors hover:text-fuchsia-300"
          >
            <Highlighter className="h-3 w-3" />
            Open Source
          </a>
          <span className="text-zinc-800">•</span>
          <span className="text-zinc-500">Runs on your machine</span>
        </footer>
      </main>

      {/* Overlays */}
      {showSettings && (
        <Settings model={model} setModel={setModel} onClose={() => setShowSettings(false)} />
      )}

      <HistoryPanel
        open={historyOpen}
        items={history}
        onClose={() => setHistoryOpen(false)}
        onSelect={handleSelectHistory}
        onRemove={handleRemoveHistory}
        onClear={handleClearHistory}
      />

      <Toasts toasts={toasts} onDismiss={dismissToast} />
    </div>
  );
}

export default App;
