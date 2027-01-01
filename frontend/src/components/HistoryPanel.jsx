import React, { useEffect } from 'react';
import { Clock, History as HistoryIcon, Trash2, X } from 'lucide-react';
import { timeAgo } from '../utils/format';

export default function HistoryPanel({ open, items, onClose, onSelect, onRemove, onClear }) {
  useEffect(() => {
    if (!open) return undefined;
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div
        className="absolute inset-0 animate-fade-in bg-black/60 backdrop-blur-sm"
        onClick={onClose}
      />

      <aside className="relative flex h-full w-full max-w-md animate-slide-in-right flex-col border-l border-white/10 bg-ink-900/95 shadow-2xl shadow-black/60 backdrop-blur-2xl">
        <div className="flex items-center justify-between border-b border-white/[0.07] px-5 py-4">
          <div className="flex items-center gap-2.5">
            <HistoryIcon className="h-4 w-4 text-fuchsia-300" />
            <h2 className="text-sm font-semibold text-white">Recent runs</h2>
            <span className="rounded-full border border-white/10 bg-white/[0.05] px-2 py-0.5 text-[10px] font-semibold text-zinc-400">
              {items.length}
            </span>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-zinc-400 transition-colors hover:bg-white/10 hover:text-white"
            aria-label="Close history"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="scrollbar-thin flex-1 overflow-y-auto p-3">
          {items.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center gap-3 px-6 text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-white/10 bg-white/[0.03]">
                <Clock className="h-5 w-5 text-zinc-500" />
              </div>
              <p className="text-sm font-medium text-zinc-300">No history yet</p>
              <p className="text-xs leading-relaxed text-zinc-500">
                Completed runs are saved locally in your browser so you can pick up where you left off.
              </p>
            </div>
          ) : (
            <ul className="space-y-2">
              {items.map((item) => (
                <li key={item.id} className="group relative">
                  <button
                    onClick={() => onSelect(item)}
                    className="w-full rounded-xl border border-white/[0.07] bg-white/[0.03] p-3.5 pr-10 text-left transition-colors hover:border-fuchsia-400/30 hover:bg-white/[0.06]"
                  >
                    <p className="line-clamp-2 text-sm font-medium leading-snug text-zinc-100">
                      {item.user_prompt || '(empty prompt)'}
                    </p>
                    {item.response && (
                      <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-zinc-500">
                        {item.response.slice(0, 160)}
                      </p>
                    )}
                    <div className="mt-2.5 flex items-center gap-2 text-[10px] text-zinc-500">
                      <span className="max-w-[140px] truncate rounded-md border border-white/10 bg-white/[0.04] px-1.5 py-0.5 font-mono text-zinc-400">
                        {item.model}
                      </span>
                      <span>{timeAgo(item.created_at)}</span>
                    </div>
                  </button>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      onRemove(item.id);
                    }}
                    className="absolute right-2.5 top-2.5 rounded-lg p-1.5 text-zinc-600 opacity-0 transition-all hover:bg-rose-500/15 hover:text-rose-300 focus:opacity-100 group-hover:opacity-100"
                    title="Remove from history"
                    aria-label="Remove from history"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        {items.length > 0 && (
          <div className="border-t border-white/[0.07] p-4">
            <button
              onClick={onClear}
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl border border-rose-400/20 bg-rose-500/10 px-3 py-2 text-xs font-medium text-rose-200 transition-colors hover:bg-rose-500/20"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Clear history
            </button>
          </div>
        )}
      </aside>
    </div>
  );
}
