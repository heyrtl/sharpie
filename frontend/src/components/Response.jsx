import React, { useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import rehypeHighlight from 'rehype-highlight';
import rehypeRaw from 'rehype-raw';
import remarkGfm from 'remark-gfm';
import {
  AlertTriangle,
  Bug,
  Check,
  Code2,
  Copy,
  Lightbulb,
  MessageSquareText,
  PenLine,
} from 'lucide-react';
import { copyText } from '../utils/clipboard';
import { formatDuration } from '../utils/format';

const EXAMPLES = [
  {
    icon: Code2,
    title: 'Explain a concept',
    description: 'Clear explanation with examples',
    system: 'You are a patient senior engineer. Explain concepts clearly with practical examples.',
    user: 'Explain how the JavaScript event loop works, with a small example.',
  },
  {
    icon: PenLine,
    title: 'Polish writing',
    description: 'Rewrite text to be crisp and clear',
    system: 'You are a sharp editor. Improve clarity and flow without changing the meaning.',
    user: 'Rewrite this to be clearer and more concise:\n\n',
  },
  {
    icon: Lightbulb,
    title: 'Brainstorm ideas',
    description: 'Kick off a list of creative options',
    system: 'You are a creative strategist who gives specific, non-obvious ideas.',
    user: 'Brainstorm 10 names for a self-hosted note-taking app.',
  },
  {
    icon: Bug,
    title: 'Debug an issue',
    description: 'Get likely causes and next steps',
    system: 'You are a debugging partner. Be concise, list likely causes, and suggest how to verify each one.',
    user: 'I have a bug where ... What are the likely causes?',
  },
];

function CodeBlock({ children, ...props }) {
  const preRef = useRef(null);
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    const ok = await copyText(preRef.current?.innerText || '');
    if (ok) {
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    }
  };

  return (
    <div className="group relative my-4">
      <button
        onClick={handleCopy}
        className="absolute right-2 top-2 z-10 inline-flex items-center gap-1 rounded-lg border border-white/10 bg-ink-800/90 px-2 py-1 text-[10px] font-medium text-zinc-300 opacity-0 transition-opacity hover:bg-ink-700 focus:opacity-100 group-hover:opacity-100"
        title="Copy code"
      >
        {copied ? <Check className="h-3 w-3 text-emerald-300" /> : <Copy className="h-3 w-3" />}
        {copied ? 'Copied' : 'Copy'}
      </button>
      <pre ref={preRef} {...props}>
        {children}
      </pre>
    </div>
  );
}

function StatusPill({ loading, error, hasResponse }) {
  if (error) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-400/25 bg-rose-500/10 px-2 py-0.5 text-[10px] font-medium text-rose-200">
        <span className="h-1.5 w-1.5 rounded-full bg-rose-400" />
        Error
      </span>
    );
  }
  if (loading) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-fuchsia-400/25 bg-fuchsia-500/10 px-2 py-0.5 text-[10px] font-medium text-fuchsia-200">
        <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-fuchsia-400" />
        Streaming
      </span>
    );
  }
  if (hasResponse) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/25 bg-emerald-500/10 px-2 py-0.5 text-[10px] font-medium text-emerald-200">
        <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
        Complete
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.04] px-2 py-0.5 text-[10px] font-medium text-zinc-400">
      <span className="h-1.5 w-1.5 rounded-full bg-zinc-500" />
      Idle
    </span>
  );
}

export default function Response({ response, loading, error, stats, onUseExample }) {
  const [copied, setCopied] = useState(false);
  const [viewMode, setViewMode] = useState('rendered'); // 'rendered' or 'raw'

  const handleCopy = async () => {
    const ok = await copyText(response);
    if (ok) {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  return (
    <div className="flex h-full flex-col">
      {/* Panel header */}
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg border border-fuchsia-400/20 bg-fuchsia-500/15">
            <MessageSquareText className="h-3.5 w-3.5 text-fuchsia-300" />
          </div>
          <div className="flex items-center gap-2">
            <h2 className="text-sm font-semibold text-white">Response</h2>
            <StatusPill loading={loading} error={error} hasResponse={Boolean(response)} />
          </div>
        </div>

        <div className="flex items-center gap-2">
          {response && !loading && (
            <>
              <div className="flex rounded-lg border border-white/10 bg-white/[0.03] p-0.5">
                {['rendered', 'raw'].map((mode) => (
                  <button
                    key={mode}
                    onClick={() => setViewMode(mode)}
                    className={`rounded-md px-2.5 py-1 text-[11px] font-medium capitalize transition-colors ${
                      viewMode === mode
                        ? 'bg-white/15 text-white shadow-sm'
                        : 'text-zinc-400 hover:text-zinc-100'
                    }`}
                  >
                    {mode === 'rendered' ? 'Rendered' : 'Raw'}
                  </button>
                ))}
              </div>
              <button
                onClick={handleCopy}
                className="btn-ghost !px-2.5 !py-1.5 text-[11px]"
                title="Copy response"
              >
                {copied ? <Check className="h-3.5 w-3.5 text-emerald-300" /> : <Copy className="h-3.5 w-3.5" />}
                {copied ? 'Copied' : 'Copy'}
              </button>
            </>
          )}
        </div>
      </div>

      {/* Stats strip */}
      {stats && !loading && !error && (
        <div className="mb-2.5 flex items-center gap-3 font-mono text-[10px] text-zinc-500">
          <span>~{stats.tokens} tokens</span>
          <span className="text-zinc-700">•</span>
          <span>{stats.chars} chars</span>
          <span className="text-zinc-700">•</span>
          <span>{formatDuration(stats.durationMs)}</span>
        </div>
      )}

      {/* Body */}
      <div className="relative flex-1 overflow-hidden rounded-xl border border-white/10 bg-ink-950/70">
        {loading && (
          <div className="pointer-events-none absolute inset-x-0 top-0 z-10 h-0.5 animate-pulse bg-gradient-to-r from-violet-500 via-fuchsia-400 to-amber-300" />
        )}

        <div className="scrollbar-thin h-full overflow-y-auto p-5">
          {error && (
            <div className={`flex items-start gap-3 rounded-xl border border-rose-400/20 bg-rose-500/10 p-4 text-sm text-rose-100 ${response ? 'mb-4' : ''}`}>
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-300" />
              <div>
                <p className="font-medium">Generation failed</p>
                <p className="mt-1 break-words font-mono text-xs text-rose-200/80">{error}</p>
              </div>
            </div>
          )}
          {loading && !response && !error ? (
            <div className="space-y-4">
              <div className="flex items-center gap-2 text-sm text-zinc-400">
                <span className="inline-flex gap-1">
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-fuchsia-400 [animation-delay:-0.3s]" />
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-fuchsia-400 [animation-delay:-0.15s]" />
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-fuchsia-400" />
                </span>
                Thinking
              </div>
              <div className="space-y-2.5">
                <div className="skeleton h-3 w-3/4 animate-shimmer rounded-full" />
                <div className="skeleton h-3 w-full animate-shimmer rounded-full" />
                <div className="skeleton h-3 w-5/6 animate-shimmer rounded-full" />
                <div className="skeleton h-3 w-2/3 animate-shimmer rounded-full" />
              </div>
            </div>
          ) : response ? (
            viewMode === 'rendered' ? (
              <div className="md-body">
                <ReactMarkdown
                  remarkPlugins={[remarkGfm]}
                  rehypePlugins={[rehypeHighlight, rehypeRaw]}
                  components={{
                    pre: ({ node, children, ...props }) => (
                      <CodeBlock {...props}>{children}</CodeBlock>
                    ),
                    code({ node, className, children, ...props }) {
                      // react-markdown v10 no longer passes `inline`; infer
                      // block code from a language class or embedded newline.
                      const isBlock =
                        Boolean(className) || String(children).includes('\n');
                      return (
                        <code className={className} {...props}>
                          {children}
                        </code>
                      );
                    },
                  }}
                >
                  {response}
                </ReactMarkdown>
              </div>
            ) : (
              <pre className="whitespace-pre-wrap break-words font-mono text-[13px] leading-relaxed text-zinc-200">
                {response}
                {loading && (
                  <span className="ml-0.5 inline-block h-4 w-2 animate-blink rounded-sm bg-fuchsia-400 align-middle" />
                )}
              </pre>
            )
          ) : error ? null : (
            <div className="flex h-full flex-col items-center justify-center py-8 text-center">
              <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl border border-white/10 bg-gradient-to-br from-violet-500/20 via-fuchsia-500/10 to-amber-400/10">
                <MessageSquareText className="h-6 w-6 text-fuchsia-300" />
              </div>
              <h3 className="text-base font-semibold text-white">Ready when you are</h3>
              <p className="mt-1.5 max-w-xs text-xs leading-relaxed text-zinc-500">
                Run a prompt to see the response stream in here. Or start from one of these:
              </p>

              <div className="mt-6 grid w-full max-w-md grid-cols-1 gap-2.5 sm:grid-cols-2">
                {EXAMPLES.map((example) => {
                  const Icon = example.icon;
                  return (
                    <button
                      key={example.title}
                      onClick={() => onUseExample?.(example)}
                      className="group rounded-xl border border-white/[0.07] bg-white/[0.03] p-3 text-left transition-all hover:border-fuchsia-400/30 hover:bg-white/[0.06]"
                    >
                      <Icon className="mb-2 h-4 w-4 text-zinc-400 transition-colors group-hover:text-fuchsia-300" />
                      <p className="text-xs font-semibold text-zinc-200">{example.title}</p>
                      <p className="mt-0.5 text-[11px] leading-snug text-zinc-500">
                        {example.description}
                      </p>
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
