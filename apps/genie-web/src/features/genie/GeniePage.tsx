import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from 'react';
import { useToast } from '../../app/toast';
import {
  AlertTriangleIcon,
  BagIcon,
  CheckIcon,
  CloseIcon,
  PlusIcon,
  SendIcon,
  ShieldCheckIcon,
  SparkleIcon,
  TrashIcon,
} from '../../components/ui/Icons';
import { Badge, Button, Drawer } from '../../components/ui/Primitives';
import { api, ApiError } from '../../services/api';
import type {
  ConversationSummaryResponse,
  InferenceStatusResponse,
} from '../../types/api';
import { cn, formatRelativeDate, summarizeToolPayload, toolHumanLabel } from '../../utils/format';
import { useAuth } from '../auth/AuthContext';
import { useCart } from '../cart/CartContext';
import { CartPanel } from '../cart/CartPanel';
import { useVoice } from './useVoice';

interface ToolTraceItem {
  id: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  status: 'running' | 'done' | 'error';
  error_code?: string | null;
  summary?: string;
}

interface UIMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  provider?: string | null;
  model?: string | null;
  toolTraces?: ToolTraceItem[];
  warnings?: string[];
  streaming?: boolean;
  error?: string | null;
}

const STARTER_PROMPTS = [
  'Find vegetarian restaurants in Bengaluru under ₹300',
  'Bhai kuch spicy veg order kar do 300 ke andar, no peanuts',
  'Show me Jain-friendly dinner options',
  'Kuch halka aur tasty suggest karo abhi ke liye',
];

export function GeniePage() {
  const { push } = useToast();
  const { profile, allergens, selectedCity } = useAuth();
  const { itemCount, refreshCart } = useCart();

  const [status, setStatus] = useState<InferenceStatusResponse | null>(null);
  const [conversations, setConversations] = useState<ConversationSummaryResponse[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<UIMessage[]>([]);
  const [input, setInput] = useState('');
  const [streaming, setStreaming] = useState(false);
  const [loadingConv, setLoadingConv] = useState(false);
  const [showSidebarDrawer, setShowSidebarDrawer] = useState(false);
  const [showCartDrawer, setShowCartDrawer] = useState(false);

  const abortRef = useRef<AbortController | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const sendRef = useRef<(rawText: string) => Promise<void>>(async () => {});

  const voice = useVoice({
    onTranscript: (text, isFinal) => {
      setInput(text);
      if (isFinal) {
        void sendRef.current(text);
      }
    },
  });

  const scrollToBottom = useCallback(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, scrollToBottom]);

  useEffect(() => {
    const controller = new AbortController();
    api.agentStatus(controller.signal).then(setStatus).catch(() => setStatus(null));
    api
      .listConversations(controller.signal)
      .then(setConversations)
      .catch(() => setConversations([]));
    return () => {
      controller.abort();
      abortRef.current?.abort();
    };
  }, []);

  const loadConversation = async (id: string) => {
    if (streaming) abortRef.current?.abort();
    setLoadingConv(true);
    setActiveConvId(id);
    setShowSidebarDrawer(false);
    try {
      const detail = await api.getConversation(id);
      const mapped: UIMessage[] = detail.messages
        .filter((m) => m.role === 'user' || m.role === 'assistant')
        .map((m) => {
          const metaWarn = Array.isArray(m.metadata_json?.safety_warnings)
            ? (m.metadata_json!.safety_warnings as string[])
            : undefined;
          return {
            id: m.id,
            role: m.role === 'user' ? 'user' : 'assistant',
            content: m.content,
            provider: m.provider,
            model: m.model,
            warnings: metaWarn,
          };
        });
      // Attach historical tool invocations to the final assistant message hint if none inline
      if (detail.tool_invocations.length > 0 && mapped.length > 0) {
        const lastAssistantIdx = [...mapped].reverse().findIndex((m) => m.role === 'assistant');
        if (lastAssistantIdx !== -1) {
          const realIdx = mapped.length - 1 - lastAssistantIdx;
          mapped[realIdx] = {
            ...mapped[realIdx],
            toolTraces: detail.tool_invocations.slice(-6).map((inv) => ({
              id: inv.id,
              tool_name: inv.tool_name,
              arguments: inv.arguments_json,
              status: inv.is_error ? 'error' : 'done',
              error_code: inv.error_code,
              summary: summarizeToolPayload(
                inv.tool_name,
                inv.result_json || {},
                inv.is_error
              ),
            })),
          };
        }
      }
      setMessages(mapped);
    } catch (err) {
      push({
        tone: 'error',
        title: 'Could not open conversation',
        description: err instanceof ApiError ? err.message : 'Please try again.',
      });
    } finally {
      setLoadingConv(false);
    }
  };

  const handleNewConversation = () => {
    abortRef.current?.abort();
    setActiveConvId(null);
    setMessages([]);
    setShowSidebarDrawer(false);
  };

  const handleDeleteConversation = async (id: string) => {
    try {
      await api.deleteConversation(id);
      setConversations((prev) => prev.filter((c) => c.id !== id));
      if (activeConvId === id) {
        setActiveConvId(null);
        setMessages([]);
      }
      push({ tone: 'info', title: 'Conversation deleted' });
    } catch (err) {
      push({
        tone: 'error',
        title: 'Delete failed',
        description: err instanceof ApiError ? err.message : 'Please try again.',
      });
    }
  };

  const sendMessage = async (rawText: string) => {
    const text = rawText.trim();
    if (!text || streaming) return;

    const userMsg: UIMessage = {
      id: `u-${Date.now()}`,
      role: 'user',
      content: text,
    };
    const assistantId = `a-${Date.now()}`;
    const assistantMsg: UIMessage = {
      id: assistantId,
      role: 'assistant',
      content: '',
      toolTraces: [],
      warnings: [],
      streaming: true,
    };

    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    setInput('');
    setStreaming(true);

    const controller = new AbortController();
    abortRef.current = controller;

    const updateAssistant = (fn: (m: UIMessage) => UIMessage) => {
      setMessages((prev) => prev.map((m) => (m.id === assistantId ? fn(m) : m)));
    };

    let shouldRefreshCart = false;
    try {
      await api.streamChat(
        { message: text, conversation_id: activeConvId },
        {
          onStatus: (d) => {
            if (d.conversation_id) setActiveConvId(d.conversation_id);
            updateAssistant((m) => ({ ...m, provider: d.provider, model: d.model }));
          },
          onTextDelta: (d) => {
            updateAssistant((m) => ({ ...m, content: `${m.content}${d.text}` }));
          },
          onToolCall: (d) => {
            const trace: ToolTraceItem = {
              id: `tc-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
              tool_name: d.tool_name,
              arguments: d.arguments,
              status: 'running',
            };
            updateAssistant((m) => ({
              ...m,
              toolTraces: [...(m.toolTraces || []), trace],
            }));
          },
          onToolResult: (d) => {
            if (
              d.tool_name === 'add_to_cart' ||
              d.tool_name === 'view_cart' ||
              d.tool_name === 'place_order'
            ) {
              shouldRefreshCart = true;
            }
            const summary = summarizeToolPayload(d.tool_name, d.result || {}, d.is_error);
            updateAssistant((m) => {
              const traces = [...(m.toolTraces || [])];
              const idx = traces.findIndex(
                (t) => t.tool_name === d.tool_name && t.status === 'running'
              );
              if (idx !== -1) {
                traces[idx] = {
                  ...traces[idx],
                  status: d.is_error ? 'error' : 'done',
                  error_code: d.error_code,
                  summary,
                };
              } else {
                traces.push({
                  id: `tr-${Date.now()}`,
                  tool_name: d.tool_name,
                  arguments: {},
                  status: d.is_error ? 'error' : 'done',
                  error_code: d.error_code,
                  summary,
                });
              }
              return { ...m, toolTraces: traces };
            });
          },
          onWarning: (d) => {
            updateAssistant((m) => ({
              ...m,
              warnings: Array.from(new Set([...(m.warnings || []), ...(d.warnings || [])])),
            }));
          },
          onError: (d) => {
            updateAssistant((m) => ({
              ...m,
              streaming: false,
              error: d.message || 'Inference stream encountered an error.',
            }));
          },
          onDone: (doneData) => {
            setActiveConvId(doneData.conversation_id);
            updateAssistant((m) => ({
              ...m,
              id: doneData.message_id || m.id,
              content: doneData.reply || m.content,
              provider: doneData.provider,
              model: doneData.model,
              warnings: doneData.safety_warnings || m.warnings,
              streaming: false,
            }));
            if (voice.autoSpeak && doneData.reply) {
              voice.speak(doneData.reply);
            }
          },
        },
        controller.signal
      );

      if (shouldRefreshCart) void refreshCart();
      api.listConversations().then(setConversations).catch(() => {});
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        updateAssistant((m) => ({ ...m, streaming: false }));
      } else {
        const msg = err instanceof ApiError ? err.message : 'Stream interrupted.';
        updateAssistant((m) => ({ ...m, streaming: false, error: msg }));
      }
    } finally {
      setStreaming(false);
      abortRef.current = null;
    }
  };
  sendRef.current = sendMessage;

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      void sendMessage(input);
    }
  };

  const SidebarContent = (
    <div className="flex h-full flex-col">
      <div className="p-4">
        <Button onClick={handleNewConversation} className="w-full" size="md">
          <PlusIcon className="h-4 w-4" />
          New Conversation
        </Button>

        <a
          href="/mcp-setup"
          className="mt-2 flex items-center justify-center rounded-xl border border-[#FF5200]/30 bg-[var(--brand-soft)]/60 px-3 py-2 text-[11px] font-bold text-[#FF5200] transition hover:bg-[#FF5200] hover:text-white"
        >
          Connect External AI (MCP) →
        </a>

        {/* Active Inference Status */}
        <div className="mt-4 rounded-2xl border border-[var(--border)] bg-[var(--surface-muted)]/70 p-3 text-[11px]">
          <div className="flex items-center justify-between gap-2">
            <span className="font-mono uppercase tracking-wider text-[var(--ink-muted)]">
              Inference
            </span>
            <Badge tone={status?.available ? (status.provider === 'mock' ? 'amber' : 'green') : 'red'}>
              <span
                className={cn(
                  'h-1.5 w-1.5 rounded-full',
                  status?.available
                    ? status.provider === 'mock'
                      ? 'bg-[var(--warn)]'
                      : 'bg-[var(--accent)]'
                    : 'bg-[var(--danger)]'
                )}
              />
              {status ? (status.provider === 'mock' ? 'Mock Dev' : status.available ? 'Connected' : 'Offline') : 'Checking'}
            </Badge>
          </div>
          {status && (
            <p className="mt-1.5 truncate font-mono text-[10px] text-[var(--ink-secondary)]">
              {status.model}
            </p>
          )}
          <p className="mt-1 text-[10px] leading-snug text-[var(--ink-muted)]">
            {profile?.dietary_preference ? `Diet: ${profile.dietary_preference}` : 'Diet: default'} ·{' '}
            {selectedCity}
            {allergens.length > 0 ? ` · No ${allergens.join(', ')}` : ''}
          </p>
        </div>
      </div>

      {/* History */}
      <div className="thin-scroll flex-1 overflow-y-auto px-3 pb-4">
        <p className="px-2 pb-2 font-mono text-[10px] font-medium uppercase tracking-wider text-[var(--ink-muted)]">
          Recent Chats ({conversations.length})
        </p>
        {conversations.length === 0 ? (
          <p className="px-2 text-xs text-[var(--ink-muted)]">
            Your conversations will appear here automatically.
          </p>
        ) : (
          <div className="space-y-1">
            {conversations.map((conv) => (
              <div
                key={conv.id}
                className={cn(
                  'group flex items-center justify-between gap-1 rounded-xl px-2.5 py-2 text-xs transition',
                  activeConvId === conv.id
                    ? 'bg-[var(--surface)] font-semibold text-[var(--ink)] shadow-[var(--shadow-xs)] border border-[var(--border-strong)]'
                    : 'text-[var(--ink-secondary)] hover:bg-[var(--surface-muted)] hover:text-[var(--ink)]'
                )}
              >
                <button
                  type="button"
                  onClick={() => void loadConversation(conv.id)}
                  className="min-w-0 flex-1 cursor-pointer text-left"
                >
                  <p className="truncate">{conv.title || 'Conversation'}</p>
                  <p className="mt-0.5 text-[10px] font-normal text-[var(--ink-muted)]">
                    {formatRelativeDate(conv.updated_at)}
                  </p>
                </button>
                <button
                  type="button"
                  aria-label="Delete conversation"
                  onClick={() => void handleDeleteConversation(conv.id)}
                  className="cursor-pointer rounded-lg p-1 text-[var(--ink-muted)] opacity-0 transition hover:bg-[var(--danger-soft)] hover:text-[var(--danger)] group-hover:opacity-100"
                >
                  <TrashIcon className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="mx-auto grid h-[calc(100vh-5rem-56px)] max-w-[1600px] grid-cols-1 bg-[var(--bg)] md:h-[calc(100vh-5rem)] lg:grid-cols-[270px_minmax(0,1fr)_360px]">
      {/* Left sidebar (desktop) */}
      <aside className="hidden border-r border-[var(--border)] bg-[var(--bg-subtle)]/55 lg:block">
        {SidebarContent}
      </aside>

      {/* Center conversational canvas */}
      <section className="flex min-h-0 flex-col bg-[var(--bg)]">
        {/* Workspace subheader */}
        <div className="flex items-center justify-between gap-2 border-b border-[var(--border)] bg-[var(--bg)]/80 px-4 py-2.5 backdrop-blur">
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => setShowSidebarDrawer(true)}
              className="rounded-full border border-[var(--border-strong)] bg-[var(--surface)] px-3 py-1 text-xs font-semibold text-[var(--ink)] lg:hidden"
            >
              Chats
            </button>
            <span className="flex h-7 w-7 items-center justify-center rounded-full bg-[var(--brand)] text-white">
              <SparkleIcon className="h-4 w-4" />
            </span>
            <div className="leading-tight">
              <h1 className="font-display text-base font-medium text-[var(--ink)]">Genie AI</h1>
              <p className="text-[11px] text-[var(--ink-muted)]">
                MCP-backed assistant · Live SSE stream
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <a
              href="/mcp-setup"
              className="inline-flex items-center gap-1 rounded-full border border-[#FF5200]/35 bg-[var(--brand-soft)] px-2.5 py-1 text-[11px] font-bold text-[#FF5200] transition hover:bg-[#FF5200] hover:text-white"
            >
              MCP Setup
            </a>
            <Badge tone="green" className="hidden sm:inline-flex">
              <ShieldCheckIcon className="h-3 w-3" />
              Backend-enforced safety
            </Badge>
            <button
              type="button"
              onClick={() => setShowCartDrawer(true)}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-full border border-[var(--border-strong)] bg-[var(--surface)] px-3 py-1 text-xs font-semibold text-[var(--ink)] lg:hidden"
            >
              <BagIcon className="h-3.5 w-3.5" />
              Cart {itemCount > 0 ? `(${itemCount})` : ''}
            </button>
          </div>
        </div>

        {/* Message feed */}
        <div className="thin-scroll flex-1 overflow-y-auto px-4 py-6 sm:px-6">
          {loadingConv ? (
            <p className="py-12 text-center text-sm text-[var(--ink-muted)]">
              Loading conversation...
            </p>
          ) : messages.length === 0 ? (
            <div className="mx-auto flex min-h-full max-w-2xl flex-col items-center justify-center py-8 text-center">
              <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-3xl bg-[var(--brand-soft)] text-[var(--brand)] shadow-[var(--shadow-sm)]">
                <SparkleIcon className="h-7 w-7" />
              </div>
              <h2 className="font-display text-3xl font-medium text-[var(--ink)] sm:text-4xl">
                What are you craving tonight?
              </h2>
              <p className="mt-2 max-w-md text-sm leading-relaxed text-[var(--ink-secondary)]">
                Ask Genie to discover restaurants, filter by spice or allergens, build your cart,
                or preview an order. Every action runs transparently through MCP.
              </p>

              {status?.provider === 'mock' && (
                <p className="mt-4 inline-flex items-center gap-1.5 rounded-full border border-[var(--warn)]/30 bg-[var(--warn-soft)] px-3.5 py-1 text-[11px] font-medium text-[var(--warn)]">
                  Running in deterministic mock mode (no live remote LLM configured yet).
                </p>
              )}

              <div className="mt-8 grid w-full gap-2.5 sm:grid-cols-2">
                {STARTER_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    onClick={() => void sendMessage(prompt)}
                    className="cursor-pointer rounded-2xl border border-[var(--border-strong)] bg-[var(--surface)] px-4 py-3.5 text-left text-xs font-medium leading-snug text-[var(--ink)] shadow-[var(--shadow-xs)] transition hover:-translate-y-0.5 hover:border-[var(--brand)]/50 hover:shadow-[var(--shadow-sm)]"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="mx-auto max-w-3xl space-y-5">
              {messages.map((msg) => (
                <div
                  key={msg.id}
                  className={cn(
                    'animate-fade-up flex flex-col gap-2',
                    msg.role === 'user' ? 'items-end' : 'items-start'
                  )}
                >
                  {/* Visible MCP Tool Execution Timeline */}
                  {msg.role === 'assistant' && msg.toolTraces && msg.toolTraces.length > 0 && (
                    <div className="w-full max-w-[92%] space-y-1.5">
                      {msg.toolTraces.map((trace) => (
                        <div
                          key={trace.id}
                          className={cn(
                            'rounded-2xl border px-3.5 py-2.5 text-xs',
                            trace.status === 'error'
                              ? 'border-[var(--danger)]/25 bg-[var(--danger-soft)]'
                              : trace.status === 'running'
                                ? 'border-[var(--brand)]/30 bg-[var(--brand-soft)]/60'
                                : 'border-[var(--border)] bg-[var(--surface)]'
                          )}
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="inline-flex items-center gap-2 font-medium text-[var(--ink)]">
                              {trace.status === 'running' && (
                                <span className="h-2 w-2 animate-pulse rounded-full bg-[var(--brand)]" />
                              )}
                              {trace.status === 'done' && (
                                <CheckIcon className="h-3.5 w-3.5 text-[var(--accent)]" />
                              )}
                              {trace.status === 'error' && (
                                <AlertTriangleIcon className="h-3.5 w-3.5 text-[var(--danger)]" />
                              )}
                              {toolHumanLabel(trace.tool_name)}
                              {trace.status === 'running' ? '...' : ''}
                            </span>
                            <code className="rounded-full bg-[var(--surface-muted)] px-2 py-0.5 font-mono text-[10px] text-[var(--ink-muted)]">
                              {trace.tool_name}
                            </code>
                          </div>
                          {trace.summary && (
                            <p className="mt-1 text-[11px] text-[var(--ink-secondary)]">
                              {trace.summary}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  )}

                  {/* Message bubble */}
                  <div
                    className={cn(
                      'max-w-[90%] rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap sm:max-w-[82%]',
                      msg.role === 'user'
                        ? 'rounded-br-md bg-[var(--ink)] text-[var(--bg)] shadow-[var(--shadow-xs)]'
                        : 'rounded-bl-md border border-[var(--border)] bg-[var(--surface)] text-[var(--ink)] shadow-[var(--shadow-xs)]'
                    )}
                  >
                    {msg.content ? (
                      <span className={cn(msg.streaming && 'streaming-caret')}>{msg.content}</span>
                    ) : msg.streaming ? (
                      <span className="inline-flex items-center gap-1.5 text-xs text-[var(--ink-muted)]">
                        <span className="h-2 w-2 animate-pulse rounded-full bg-[var(--brand)]" />
                        Thinking...
                      </span>
                    ) : msg.error ? null : (
                      <span className="text-xs text-[var(--ink-muted)]">No response text.</span>
                    )}

                    {msg.error && (
                      <div className="mt-2 flex items-start gap-2 rounded-xl bg-[var(--danger-soft)] p-2.5 text-xs text-[var(--danger)]">
                        <AlertTriangleIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                        <span>{msg.error}</span>
                      </div>
                    )}
                  </div>

                  {/* Safety Warnings */}
                  {msg.warnings && msg.warnings.length > 0 && (
                    <div className="w-full max-w-[90%] space-y-1">
                      {msg.warnings.map((w, i) => (
                        <div
                          key={i}
                          className="flex items-start gap-2 rounded-xl border border-[var(--warn)]/30 bg-[var(--warn-soft)] px-3 py-2 text-[11px] text-[var(--warn)]"
                        >
                          <AlertTriangleIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                          <span>{w}</span>
                        </div>
                      ))}
                    </div>
                  )}

                  {msg.role === 'assistant' && !msg.streaming && msg.model && (
                    <div className="flex items-center gap-2 px-1">
                      <span className="font-mono text-[10px] text-[var(--ink-muted)]">
                        {msg.provider} · {msg.model}
                      </span>
                      {voice.ttsSupported && msg.content && (
                        <button
                          type="button"
                          onClick={() => (voice.speaking ? voice.stopSpeaking() : voice.speak(msg.content))}
                          className="cursor-pointer rounded-full border border-[var(--border)] px-2 py-0.5 text-[10px] font-bold text-[var(--ink-secondary)] hover:border-[#FF5200] hover:text-[#FF5200]"
                        >
                          {voice.speaking ? 'Stop Audio' : 'Read Aloud'}
                        </button>
                      )}
                    </div>
                  )}
                </div>
              ))}
              <div ref={bottomRef} />
            </div>
          )}
        </div>

        {/* Composer with Voice Ordering (EN / Hinglish) */}
        <div className="border-t border-[var(--border)] bg-[var(--bg)]/95 p-3 sm:p-4">
          <div className="mx-auto mb-2 flex max-w-3xl flex-wrap items-center justify-between gap-2 text-[11px]">
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => voice.setLang(voice.lang === 'en-IN' ? 'hi-IN' : 'en-IN')}
                className="cursor-pointer rounded-full border border-[var(--border-strong)] bg-[var(--surface)] px-2.5 py-0.5 font-bold text-[var(--ink-secondary)] transition hover:border-[#FF5200] hover:text-[#FF5200]"
                title="Switch voice recognition & reply language"
              >
                Mic Lang: {voice.lang === 'en-IN' ? 'English (IN)' : 'Hinglish / Hindi'}
              </button>
              {voice.ttsSupported && (
                <button
                  type="button"
                  onClick={() => {
                    if (voice.autoSpeak) voice.stopSpeaking();
                    voice.setAutoSpeak((v) => !v);
                  }}
                  className={cn(
                    'cursor-pointer rounded-full border px-2.5 py-0.5 font-bold transition',
                    voice.autoSpeak
                      ? 'border-[#1BA672] bg-[var(--accent-soft)] text-[#1BA672]'
                      : 'border-[var(--border-strong)] bg-[var(--surface)] text-[var(--ink-secondary)]'
                  )}
                >
                  Auto-Speak: {voice.autoSpeak ? 'ON' : 'OFF'}
                </button>
              )}
            </div>
            {voice.listening && (
              <span className="animate-pulse font-bold text-[#FF5200]">Listening... speak your order</span>
            )}
            {voice.voiceError && (
              <span className="font-semibold text-[var(--danger)]">{voice.voiceError}</span>
            )}
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void sendMessage(input);
            }}
            className="mx-auto flex max-w-3xl items-end gap-2 rounded-2xl border border-[var(--border-strong)] bg-[var(--surface)] p-2 shadow-[var(--shadow-sm)] focus-within:border-[var(--brand)] focus-within:ring-2 focus-within:ring-[var(--brand)]/15"
          >
            <textarea
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={onKeyDown}
              placeholder={
                voice.lang === 'hi-IN'
                  ? 'Speak or type in Hinglish (e.g. "kuch spicy veg 300 ke andar")...'
                  : 'Ask Genie for restaurants, dietary filters, cart updates...'
              }
              className="thin-scroll max-h-32 flex-1 resize-none bg-transparent px-2.5 py-2 text-sm text-[var(--ink)] placeholder:text-[var(--ink-muted)] focus:outline-none"
            />
            {voice.sttSupported && !streaming && (
              <Button
                type="button"
                variant={voice.listening ? 'primary' : 'secondary'}
                size="sm"
                onClick={() => (voice.listening ? voice.stopListening() : voice.startListening())}
                aria-label={voice.listening ? 'Stop voice input' : 'Start voice input'}
                className={cn('h-9 shrink-0 rounded-xl px-2.5 text-xs font-bold', voice.listening && 'animate-pulse')}
              >
                {voice.listening ? 'Stop Mic' : 'Mic'}
              </Button>
            )}
            {streaming ? (
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => abortRef.current?.abort()}
                className="h-9 shrink-0"
              >
                <CloseIcon className="h-3.5 w-3.5" />
                Stop
              </Button>
            ) : (
              <Button
                type="submit"
                size="sm"
                disabled={!input.trim()}
                aria-label="Send message"
                className="h-9 w-9 shrink-0 rounded-xl p-0"
              >
                <SendIcon className="h-4 w-4" />
              </Button>
            )}
          </form>
          <p className="mx-auto mt-1.5 max-w-3xl text-center text-[10px] text-[var(--ink-muted)]">
            Genie never places an order without your explicit preview &amp; confirmation.
          </p>
        </div>
      </section>

      {/* Right persistent live cart panel (desktop) */}
      <aside className="hidden border-l border-[var(--border)] bg-[var(--surface-elevated)] lg:block">
        <CartPanel compact />
      </aside>

      {/* Mobile drawers */}
      <Drawer open={showSidebarDrawer} onClose={() => setShowSidebarDrawer(false)} title="Conversations">
        {SidebarContent}
      </Drawer>
      <Drawer open={showCartDrawer} onClose={() => setShowCartDrawer(false)} title={`Your Cart (${itemCount})`}>
        <CartPanel compact onNavigateAway={() => setShowCartDrawer(false)} />
      </Drawer>
    </div>
  );
}
