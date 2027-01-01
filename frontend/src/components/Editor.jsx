import React from 'react';
import { Play, Sparkles, Square, Terminal } from 'lucide-react';

const MAX_PROMPT_LENGTH = 5000;

export default function Editor({
  systemPrompt,
  setSystemPrompt,
  userPrompt,
  setUserPrompt,
  onRun,
  onStop,
  loading,
}) {
  const handleKeyDown = (e) => {
    // Cmd/Ctrl + Enter to run
    if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
      e.preventDefault();
      if (!loading) onRun();
    }
  };

  return (
    <div className="flex h-full flex-col gap-4">
      {/* Panel header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg border border-violet-400/20 bg-violet-500/15">
            <Terminal className="h-3.5 w-3.5 text-violet-300" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-white">Prompt editor</h2>
            <p className="text-[11px] text-zinc-500">Craft the system and user messages</p>
          </div>
        </div>
        <div className="hidden items-center gap-1.5 text-[11px] text-zinc-500 sm:flex">
          <kbd className="kbd">⌘</kbd>
          <span>+</span>
          <kbd className="kbd">↵</kbd>
          <span className="ml-1">to run</span>
        </div>
      </div>

      {/* System prompt */}
      <div>
        <div className="mb-1.5 flex items-center justify-between">
          <label htmlFor="system-prompt" className="flex items-center gap-1.5 text-xs font-medium text-zinc-300">
            <Sparkles className="h-3 w-3 text-amber-300" />
            System prompt
          </label>
          <span className="font-mono text-[10px] text-zinc-600">
            {systemPrompt.length}/{MAX_PROMPT_LENGTH}
          </span>
        </div>
        <textarea
          id="system-prompt"
          value={systemPrompt}
          onChange={(e) => setSystemPrompt(e.target.value)}
          placeholder="You are a helpful assistant..."
          maxLength={MAX_PROMPT_LENGTH}
          className="field h-24 resize-none"
          disabled={loading}
        />
      </div>

      {/* User prompt */}
      <div className="flex min-h-0 flex-1 flex-col">
        <div className="mb-1.5 flex items-center justify-between">
          <label htmlFor="user-prompt" className="text-xs font-medium text-zinc-300">
            User prompt
          </label>
          <span className="font-mono text-[10px] text-zinc-600">
            {userPrompt.length}/{MAX_PROMPT_LENGTH}
          </span>
        </div>
        <textarea
          id="user-prompt"
          value={userPrompt}
          onChange={(e) => setUserPrompt(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Write your prompt here..."
          maxLength={MAX_PROMPT_LENGTH}
          className="field min-h-[180px] flex-1 resize-none"
          disabled={loading}
        />
      </div>

      {/* Action row */}
      <div className="flex items-center justify-between gap-3 pt-1">
        <p className="hidden text-[11px] text-zinc-500 sm:block">
          Press <span className="kbd">Ctrl</span> / <span className="kbd">⌘</span> +{' '}
          <span className="kbd">Enter</span> to run
        </p>

        {loading ? (
          <button
            onClick={onStop}
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl border border-rose-400/30 bg-rose-500/15 px-5 py-2.5 text-sm font-semibold text-rose-100 transition-colors hover:bg-rose-500/25 sm:w-auto"
          >
            <Square className="h-3.5 w-3.5 fill-current" />
            Stop generating
          </button>
        ) : (
          <button
            onClick={onRun}
            disabled={!userPrompt.trim()}
            className="btn-primary w-full !py-2.5 sm:w-auto"
          >
            <Play className="h-3.5 w-3.5 fill-current" />
            Run prompt
          </button>
        )}
      </div>
    </div>
  );
}
