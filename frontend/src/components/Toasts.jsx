import React from 'react';
import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react';

const STYLES = {
  success: {
    icon: CheckCircle2,
    accent: 'text-emerald-300',
    border: 'border-emerald-400/25',
  },
  error: {
    icon: AlertCircle,
    accent: 'text-rose-300',
    border: 'border-rose-400/25',
  },
  info: {
    icon: Info,
    accent: 'text-sky-300',
    border: 'border-sky-400/25',
  },
};

export default function Toasts({ toasts, onDismiss }) {
  if (!toasts.length) return null;

  return (
    <div className="pointer-events-none fixed bottom-5 right-5 z-[70] flex w-full max-w-sm flex-col gap-2 px-4 sm:px-0">
      {toasts.map((toast) => {
        const style = STYLES[toast.type] || STYLES.info;
        const Icon = style.icon;
        return (
          <div
            key={toast.id}
            role="status"
            className={`pointer-events-auto flex animate-slide-up items-center gap-3 rounded-xl border ${style.border} bg-ink-900/95 px-4 py-3 text-sm text-zinc-100 shadow-2xl shadow-black/50 backdrop-blur-xl`}
          >
            <Icon className={`h-4 w-4 shrink-0 ${style.accent}`} />
            <span className="flex-1 leading-snug">{toast.message}</span>
            <button
              onClick={() => onDismiss(toast.id)}
              className="rounded-md p-1 text-zinc-500 transition-colors hover:bg-white/10 hover:text-zinc-200"
              aria-label="Dismiss notification"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
