import { useState } from 'react';
import { Link } from '../../app/router';
import { useToast } from '../../app/toast';
import { CheckIcon, ShieldCheckIcon, SparkleIcon } from '../../components/ui/Icons';
import { Button } from '../../components/ui/Primitives';
import { CANONICAL_ALLERGENS, CITIES, cn } from '../../utils/format';
import { useAuth } from '../auth/AuthContext';

type ClientTab = 'claude' | 'cursor' | 'inspector' | 'python' | 'curl';

const MCP_TOOLS: Array<{ name: string; desc: string; example: string }> = [
  {
    name: 'search_restaurants',
    desc: 'Search restaurants by city, cuisine, typo-tolerant food/dish query (e.g. "biriani", "panir", "dossa"), rating, budget, and diet.',
    example: '"Find spicy veg food in Bengaluru under ₹300"',
  },
  {
    name: 'get_menu',
    desc: 'Fetch a restaurant menu with optional dish query, diet filter, max price, spice level, and allergen exclusions.',
    example: '"Show peanut-free veg dishes at R001"',
  },
  {
    name: 'add_to_cart',
    desc: 'Add 1–50 units of a dish to the authenticated user’s cart. Enforces closed-restaurant, diet, and allergen guardrails in code.',
    example: '"Add 2 Masala Dosas (D0001) to my cart"',
  },
  {
    name: 'view_cart',
    desc: 'Read active cart items, authoritative DB subtotal, delivery fee estimate, total, and budget warnings.',
    example: '"What is in my cart right now?"',
  },
  {
    name: 'preview_order',
    desc: 'Generate a server-side, single-use, hash-bound confirmation_id with ETA and total breakdown (flags orders > ₹2,000).',
    example: '"Preview my order before placing it"',
  },
  {
    name: 'place_order',
    desc: 'Place the order using a valid unexpired confirmation_id from preview_order (and high_value_confirmed=true above ₹2,000).',
    example: '"Yes, place the order with that confirmation ID"',
  },
  {
    name: 'track_order',
    desc: 'View live status & audit trail (PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED) for an owned order.',
    example: '"Where is my order TG-...?"',
  },
  {
    name: 'cancel_order',
    desc: 'Cancel an eligible owned order with an optional reason.',
    example: '"Cancel my latest order"',
  },
];

export function ConnectMcpPage() {
  const { push } = useToast();
  const { isAuthenticated, selectedCity } = useAuth();

  const origin =
    typeof window !== 'undefined' ? window.location.origin : 'https://twiggy-genie-chi-bice.vercel.app';
  const mcpUrl = `${origin}/mcp`;
  const evalUrl = `${origin}/api/eval/token`;

  const [tab, setTab] = useState<ClientTab>('claude');
  const [diet, setDiet] = useState<'veg' | 'nonveg' | 'jain' | 'eggetarian'>('veg');
  const [city, setCity] = useState<string>(selectedCity || 'Bengaluru');
  const [budget, setBudget] = useState<number>(500);
  const [allergens, setAllergens] = useState<string[]>(['peanut']);
  const [generatedToken, setGeneratedToken] = useState<string>('');
  const [generating, setGenerating] = useState(false);
  const [showToken, setShowToken] = useState(false);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  const existingToken =
    typeof window !== 'undefined' && isAuthenticated
      ? window.localStorage.getItem('tg_access_token') || ''
      : '';
  const activeToken = generatedToken || existingToken;
  const displayToken = activeToken || '<YOUR_BEARER_TOKEN>';
  const maskedToken = activeToken ? `${activeToken.slice(0, 12)}••••••••••••` : '<YOUR_BEARER_TOKEN>';

  const copy = async (key: string, text: string, label = 'Copied to clipboard') => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      push({ tone: 'success', title: label });
      window.setTimeout(() => setCopiedKey(null), 1800);
    } catch {
      push({ tone: 'info', title: 'Copy manually', description: 'Select the snippet and press Ctrl+C.' });
    }
  };

  const toggleAllergen = (code: string) => {
    setAllergens((prev) => (prev.includes(code) ? prev.filter((a) => a !== code) : [...prev, code]));
  };

  const handleGenerateToken = async () => {
    setGenerating(true);
    try {
      const res = await fetch(evalUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ diet, allergens, city, budget: Number(budget) || 500 }),
      });
      if (!res.ok) {
        const body = await res.text();
        throw new Error(body || `HTTP ${res.status}`);
      }
      const data = (await res.json()) as { token: string };
      setGeneratedToken(data.token);
      setShowToken(false);
      push({ tone: 'success', title: 'Fresh MCP Bearer token generated!' });
    } catch (err) {
      push({
        tone: 'error',
        title: 'Could not generate token',
        description: err instanceof Error ? err.message : 'Please try again.',
      });
    } finally {
      setGenerating(false);
    }
  };

  const configSnippets: Record<ClientTab, { title: string; path?: string; code: string }> = {
    claude: {
      title: 'Claude Desktop',
      path: 'claude_desktop_config.json',
      code: JSON.stringify(
        {
          mcpServers: {
            'twiggy-genie': {
              url: mcpUrl,
              headers: {
                Authorization: `Bearer ${showToken ? displayToken : maskedToken}`,
              },
            },
          },
        },
        null,
        2
      ),
    },
    cursor: {
      title: 'Cursor',
      path: '.cursor/mcp.json',
      code: JSON.stringify(
        {
          mcpServers: {
            'twiggy-genie': {
              type: 'streamable-http',
              url: mcpUrl,
              headers: {
                Authorization: `Bearer ${showToken ? displayToken : maskedToken}`,
              },
            },
          },
        },
        null,
        2
      ),
    },
    inspector: {
      title: 'MCP Inspector',
      code: `Transport: Streamable HTTP\nURL:       ${mcpUrl}\nHeader:    Authorization: Bearer ${showToken ? displayToken : maskedToken}`,
    },
    python: {
      title: 'Python MCP SDK v2',
      code: `import asyncio, httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

MCP_URL = "${mcpUrl}"
TOKEN = "${showToken ? displayToken : maskedToken}"

async def main():
    async with httpx.AsyncClient(headers={"Authorization": f"Bearer {TOKEN}"}) as hc:
        async with streamable_http_client(MCP_URL, http_client=hc) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                print([t.name for t in tools.tools])
                res = await session.call_tool(
                    "search_restaurants",
                    {"city": "${city}", "query": "biriani"},
                )
                print(res.content[0].text)

asyncio.run(main())`,
    },
    curl: {
      title: 'curl (Get Test Token + List Tools)',
      code: `# 1. Get a fresh test Bearer token
curl -X POST ${evalUrl} \\
  -H "Content-Type: application/json" \\
  -d '{"diet":"${diet}","allergens":${JSON.stringify(allergens)},"city":"${city}","budget":${Number(budget) || 500}}'

# 2. Initialize MCP session (replace <TOKEN>)
curl -X POST ${mcpUrl} \\
  -H "Authorization: Bearer ${showToken ? displayToken : maskedToken}" \\
  -H "Content-Type: application/json" \\
  -H "Accept: application/json, text/event-stream" \\
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"curl","version":"1.0"}}}'`,
    },
  };

  // Copy uses the real unmasked token when available so paste-and-go works immediately!
  const getRawCopySnippet = (key: ClientTab) =>
    configSnippets[key].code.replace(maskedToken, displayToken);

  return (
    <div className="mx-auto max-w-[1040px] px-4 py-8 sm:px-6">
      <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-[var(--shadow-sm)]">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[var(--brand-soft)] px-3 py-1 text-[11px] font-extrabold uppercase tracking-wide text-[#FF5200]">
            <SparkleIcon className="h-3.5 w-3.5" />
            Model Context Protocol (MCP)
          </span>
          <span className="inline-flex items-center gap-1 rounded-full bg-[var(--accent-soft)] px-2.5 py-1 text-[11px] font-bold text-[#1BA672]">
            <ShieldCheckIcon className="h-3.5 w-3.5" />
            Streamable HTTP · Bearer JWT · 8 Tools
          </span>
        </div>

        <h1 className="mt-3 text-2xl font-extrabold tracking-tight text-[var(--ink)] sm:text-3xl">
          Connect Twiggy Genie to Any AI Assistant
        </h1>
        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-[var(--ink-secondary)]">
          Use Claude Desktop, Cursor, MCP Inspector, or any Python/TypeScript MCP client to
          discover restaurants, filter menus with strict allergen &amp; diet guardrails, manage
          carts, and place orders through Twiggy’s live MCP server.
        </p>

        {/* Endpoint Box */}
        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border-strong)] bg-[var(--bg-subtle)] px-4 py-3">
          <div className="min-w-0">
            <p className="text-[10px] font-extrabold uppercase tracking-wider text-[var(--ink-muted)]">
              MCP Server Endpoint (no Origin header required)
            </p>
            <code className="block truncate font-mono text-sm font-bold text-[var(--ink)]">
              {mcpUrl}
            </code>
          </div>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => void copy('url', mcpUrl, 'MCP URL copied')}
          >
            {copiedKey === 'url' ? <CheckIcon className="h-4 w-4 text-[#1BA672]" /> : null}
            {copiedKey === 'url' ? 'Copied' : 'Copy URL'}
          </Button>
        </div>
      </div>

      {/* Step 1: Get a Bearer Token */}
      <section className="mt-6 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6">
        <h2 className="text-lg font-extrabold text-[var(--ink)]">
          Step 1 — Get a Bearer Token
        </h2>
        <p className="mt-1 text-xs text-[var(--ink-muted)]">
          Every MCP call is authenticated per user via <code>Authorization: Bearer &lt;TOKEN&gt;</code>.
          {isAuthenticated
            ? ' You can copy your signed-in account token below, or mint a fresh isolated test profile.'
            : ' Mint a fresh isolated test profile below (no signup required), or sign in to use your own account.'}
        </p>

        <div className="mt-4 grid gap-3 sm:grid-cols-4">
          <div>
            <label className="mb-1 block text-[11px] font-bold text-[var(--ink-secondary)]">Diet</label>
            <select
              value={diet}
              onChange={(e) => setDiet(e.target.value as typeof diet)}
              className="h-10 w-full rounded-lg border border-[var(--border-strong)] bg-[var(--bg)] px-2.5 text-sm font-semibold text-[var(--ink)]"
            >
              <option value="veg">veg</option>
              <option value="jain">jain</option>
              <option value="eggetarian">eggetarian</option>
              <option value="nonveg">nonveg</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-[11px] font-bold text-[var(--ink-secondary)]">City</label>
            <select
              value={city}
              onChange={(e) => setCity(e.target.value)}
              className="h-10 w-full rounded-lg border border-[var(--border-strong)] bg-[var(--bg)] px-2.5 text-sm font-semibold text-[var(--ink)]"
            >
              {CITIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-[11px] font-bold text-[var(--ink-secondary)]">
              Budget (₹ INR)
            </label>
            <input
              type="number"
              min={100}
              max={10000}
              value={budget}
              onChange={(e) => setBudget(Number(e.target.value))}
              className="h-10 w-full rounded-lg border border-[var(--border-strong)] bg-[var(--bg)] px-3 text-sm font-semibold text-[var(--ink)]"
            />
          </div>
          <div className="flex items-end">
            <Button onClick={() => void handleGenerateToken()} disabled={generating} className="h-10 w-full">
              {generating ? 'Generating...' : 'Generate Test Token'}
            </Button>
          </div>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-1.5">
          <span className="mr-1 text-[11px] font-bold text-[var(--ink-muted)]">Allergens:</span>
          {CANONICAL_ALLERGENS.map((a) => (
            <button
              key={a.code}
              type="button"
              onClick={() => toggleAllergen(a.code)}
              className={cn(
                'cursor-pointer rounded-full border px-2.5 py-0.5 text-[11px] font-semibold transition',
                allergens.includes(a.code)
                  ? 'border-[#FF5200] bg-[var(--brand-soft)] text-[#FF5200]'
                  : 'border-[var(--border-strong)] bg-[var(--bg)] text-[var(--ink-secondary)]'
              )}
            >
              {a.label}
            </button>
          ))}
        </div>

        {activeToken && (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#1BA672]/35 bg-[var(--accent-soft)]/60 px-3.5 py-2.5 text-xs">
            <div className="min-w-0 flex-1">
              <span className="font-bold text-[#1BA672]">
                {generatedToken ? 'Fresh test token ready: ' : 'Using your signed-in account token: '}
              </span>
              <code className="break-all font-mono text-[11px] text-[var(--ink)]">
                {showToken ? activeToken : maskedToken}
              </code>
            </div>
            <div className="flex shrink-0 items-center gap-2">
              <button
                type="button"
                onClick={() => setShowToken((v) => !v)}
                className="cursor-pointer rounded-lg border border-[var(--border-strong)] bg-[var(--surface)] px-2.5 py-1 text-[11px] font-bold text-[var(--ink-secondary)]"
              >
                {showToken ? 'Hide' : 'Show'}
              </button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => void copy('tok', activeToken, 'Bearer token copied')}
              >
                {copiedKey === 'tok' ? 'Copied!' : 'Copy Token'}
              </Button>
            </div>
          </div>
        )}
      </section>

      {/* Step 2: Paste Config */}
      <section className="mt-6 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-extrabold text-[var(--ink)]">
            Step 2 — Add Twiggy Genie to Your Client
          </h2>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => void copy('cfg', getRawCopySnippet(tab), 'Config copied (with token)')}
          >
            {copiedKey === 'cfg' ? <CheckIcon className="h-4 w-4 text-[#1BA672]" /> : null}
            {copiedKey === 'cfg' ? 'Copied' : 'Copy Config'}
          </Button>
        </div>

        <div className="no-scrollbar mt-4 flex gap-2 overflow-x-auto border-b border-[var(--border)] pb-2">
          {(Object.keys(configSnippets) as ClientTab[]).map((k) => (
            <button
              key={k}
              type="button"
              onClick={() => setTab(k)}
              className={cn(
                'shrink-0 cursor-pointer rounded-full px-3.5 py-1.5 text-xs font-bold transition',
                tab === k
                  ? 'bg-[#FF5200] text-white'
                  : 'bg-[var(--bg-subtle)] text-[var(--ink-secondary)] hover:text-[var(--ink)]'
              )}
            >
              {configSnippets[k].title}
            </button>
          ))}
        </div>

        {configSnippets[tab].path && (
          <p className="mt-3 text-[11px] font-medium text-[var(--ink-muted)]">
            Save into <code>{configSnippets[tab].path}</code> and restart your client:
          </p>
        )}
        <pre className="mt-2 overflow-x-auto rounded-xl bg-[#0B0F19] p-4 font-mono text-xs leading-relaxed text-[#E5E7EB]">
          {configSnippets[tab].code}
        </pre>
        {!activeToken && (
          <p className="mt-2 text-[11px] text-[var(--ink-muted)]">
            Tip: Click <strong>Generate Test Token</strong> above to auto-fill a real token into the copy button.
          </p>
        )}
      </section>

      {/* Step 3: Available Tools */}
      <section className="mt-6 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6">
        <h2 className="text-lg font-extrabold text-[var(--ink)]">Available MCP Tools (8)</h2>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[600px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--border)] text-[var(--ink-muted)]">
                <th className="py-2 pr-3 font-extrabold">Tool</th>
                <th className="py-2 pr-3 font-extrabold">What It Does</th>
                <th className="py-2 font-extrabold">Example Prompt</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border)]">
              {MCP_TOOLS.map((t) => (
                <tr key={t.name}>
                  <td className="py-3 pr-3 align-top">
                    <code className="rounded bg-[var(--bg-subtle)] px-2 py-0.5 font-mono text-[11px] font-bold text-[#FF5200]">
                      {t.name}
                    </code>
                  </td>
                  <td className="py-3 pr-3 align-top text-[var(--ink-secondary)]">{t.desc}</td>
                  <td className="py-3 align-top italic text-[var(--ink-muted)]">{t.example}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border)] pt-4 text-xs">
          <span className="text-[var(--ink-muted)]">
            Want to chat right in the browser instead?
          </span>
          <div className="flex gap-2">
            <Link to="/genie" className="font-bold text-[#FF5200] hover:underline">
              Open Genie AI →
            </Link>
            <a
              href={`${origin}/docs`}
              target="_blank"
              rel="noreferrer"
              className="font-bold text-[var(--ink-secondary)] hover:text-[var(--ink)]"
            >
              OpenAPI Docs ↗
            </a>
          </div>
        </div>
      </section>
    </div>
  );
}
