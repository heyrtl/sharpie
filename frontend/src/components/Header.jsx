import React, { useRef } from 'react';
import {
  Check,
  ChevronDown,
  Clock,
  Cpu,
  Download,
  GitFork,
  Highlighter,
  Settings as SettingsIcon,
  Share2,
  Upload,
} from 'lucide-react';

export default function Header({
  model,
  onOpenSettings,
  onOpenHistory,
  onFork,
  onShare,
  onExport,
  onImportFile,
  copied,
  historyCount,
  canExport,
}) {
  const fileInputRef = useRef(null);

  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    if (file) onImportFile(file);
    // Allow re-importing the same file.
    e.target.value = '';
  };

  return (
    <header className="sticky top-0 z-40 border-b border-white/[0.06] bg-ink-950/70 backdrop-blur-xl">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        {/* Brand */}
        <div className="flex items-center gap-3">
          <div className="relative flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-violet-500 via-fuchsia-500 to-amber-400 shadow-lg shadow-fuchsia-500/25">
            <Highlighter className="h-5 w-5 text-white" strokeWidth={2.4} />
          </div>
          <div className="leading-tight">
            <h1 className="text-lg font-bold tracking-tight text-white">Sharpie</h1>
            <p className="text-[11px] font-medium text-zinc-500">AI prompt playground</p>
          </div>
        </div>

        {/* Actions */}
        <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
          <button
            onClick={onOpenSettings}
            className="btn-ghost !px-2.5 !py-1.5 max-w-[190px] text-xs"
            title="Change model"
          >
            <Cpu className="h-3.5 w-3.5 shrink-0 text-violet-300" />
            <span className="truncate font-mono">{model}</span>
            <ChevronDown className="h-3.5 w-3.5 shrink-0 text-zinc-500" />
          </button>

          <div className="mx-0.5 hidden h-5 w-px bg-white/10 sm:block" />

          <button onClick={onOpenHistory} className="btn-ghost relative !px-2.5 !py-1.5 text-xs" title="Prompt history">
            <Clock className="h-3.5 w-3.5" />
            <span className="hidden md:inline">History</span>
            {historyCount > 0 && (
              <span className="ml-0.5 rounded-full bg-fuchsia-500/20 px-1.5 py-0.5 text-[10px] font-semibold text-fuchsia-200">
                {historyCount}
              </span>
            )}
          </button>

          <button onClick={onFork} className="btn-ghost !px-2.5 !py-1.5 text-xs" title="Fork this prompt">
            <GitFork className="h-3.5 w-3.5" />
            <span className="hidden md:inline">Fork</span>
          </button>

          <button
            onClick={() => fileInputRef.current?.click()}
            className="btn-ghost !px-2.5 !py-1.5 text-xs"
            title="Import prompt from JSON"
          >
            <Upload className="h-3.5 w-3.5" />
            <span className="hidden lg:inline">Import</span>
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept=".json,application/json"
            className="hidden"
            onChange={handleFileChange}
          />

          <button
            onClick={onExport}
            disabled={!canExport}
            className="btn-ghost !px-2.5 !py-1.5 text-xs"
            title="Export prompt as JSON"
          >
            <Download className="h-3.5 w-3.5" />
            <span className="hidden lg:inline">Export</span>
          </button>

          <button
            onClick={onShare}
            className="btn-primary !px-3 !py-1.5 text-xs"
            title="Save and copy share link"
          >
            {copied ? <Check className="h-3.5 w-3.5" /> : <Share2 className="h-3.5 w-3.5" />}
            {copied ? 'Copied!' : 'Share'}
          </button>

          <button
            onClick={onOpenSettings}
            className="btn-ghost !px-2.5 !py-1.5"
            title="Settings"
            aria-label="Open settings"
          >
            <SettingsIcon className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </header>
  );
}
