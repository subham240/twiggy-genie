interface ModuleItem {
  name: string;
  phase: string;
  description: string;
}

const MODULES: ModuleItem[] = [
  {
    name: 'Twiggy Commerce API',
    phase: 'Phase 1 shell · Phase 2 full',
    description: 'FastAPI backend exposing GET /health in Phase 1; catalog, cart, auth, and orders in Phase 2.',
  },
  {
    name: 'Twiggy MCP Server',
    phase: 'Phase 3',
    description: 'Official Python MCP SDK over Streamable HTTP for external AI assistant interoperability.',
  },
  {
    name: 'Genie Web Application',
    phase: 'Phase 1 shell · Phase 4 full',
    description: 'Responsive React, TypeScript, Vite, and Tailwind CSS ordering interface.',
  },
  {
    name: 'AI Agent & Evaluations',
    phase: 'Phase 5',
    description: 'Provider-independent assistant layer with prompt-injection defenses and intent evals.',
  },
];

export function HomePage() {
  return (
    <section className="space-y-8">
      <div className="space-y-3">
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">
          Project Foundation Ready
        </h1>
        <p className="max-w-2xl text-sm leading-relaxed text-slate-600 sm:text-base">
          This minimal shell establishes the frontend layout and responsive baseline for Twiggy
          Genie. Full discovery, menu browsing, cart, checkout, authentication, and AI assistant
          features will be implemented in subsequent phases.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        {MODULES.map((mod) => (
          <article
            key={mod.name}
            className="rounded-lg border border-slate-200 bg-white p-5 shadow-xs"
          >
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="text-base font-medium text-slate-900">{mod.name}</h2>
              <span className="text-xs font-medium text-slate-500">{mod.phase}</span>
            </div>
            <p className="mt-2 text-sm text-slate-600">{mod.description}</p>
          </article>
        ))}
      </div>
    </section>
  );
}
