# InferFlow frontend architecture (proposed)

## Phase 3 as built

The layout below is the target. Phase 3 differs from it: the landing page stays at `app/page.tsx`, its code lives in `components/marketing/{model,visual,sections}`, the docs pages are plain TSX (no MDX or search yet), and no chart library was added.

## Principles
Server Components by default; client components only for interaction, canvas and live data. Marketing, docs and product code do not import each other, except `components/ui`. Backend stays unchanged.

## Layout

```text
frontend/src/
  app/
    (marketing)/page.tsx
    docs/[[...slug]]/page.tsx
    (auth)/login, register
    (app)/app/layout.tsx        session check, shell
    (app)/app/<screen>/         page, loading, error
    overview/page.tsx           public health
    api/session/route.ts        login, register, logout
    api/proxy/[...path]/route.ts
  components/
    ui/                         shared primitives
    marketing/<section>/        one folder per story section
    marketing/scene/            canvas, gateway, particles
    app/shell/                  sidebar, top bar
    app/<feature>/              feature components and hooks
    docs/
  content/docs/                 MDX
  lib/api/                      client, generated types, errors
  lib/session/                  server-only cookie helpers
  styles/                       tokens.css, base.css
```

## Component hierarchy

```text
MarketingPage
  SiteHeader
  StoryProvider (scroll progress ref)
    GatewayCanvas (lazy, client)  or  StaticDiagrams
    Hero, Problem, Connectivity, Security, Routing, Caching, Intelligence, ConsolePreview, FinalCta
  SiteFooter

AppLayout
  Sidebar (groups filtered by role), TopBar (organization, health)
  Screen: PageHeader, StatCards / DataTable / Forms
```

`ConsolePreview` renders the same presentational components as the dashboard with fixtures, so the preview cannot drift from the product. Data fetching stays in the feature containers.

## Authentication and API access

The backend returns a JWT in the login response body and expects `Authorization: Bearer`. It sets no cookie.

1. The browser posts credentials to a Next.js route handler.
2. The handler calls `/api/v1/auth/login` and stores the token in an `httpOnly`, `SameSite=Lax` cookie (`Secure` in production). The browser's JavaScript never sees it.
3. Server Components read the API directly; client mutations go through `/api/proxy`, which allows only `/api/v1/*` and checks `Origin` on writes.
4. A 401 clears the cookie and redirects to `/login`.
5. Sign-out clears the cookie only. The backend has no revocation, so a copied token stays valid until it expires.

Why not `localStorage`: any injected script could read the token. Cost: one extra server hop and a server-side `API_BASE_URL`. The public health check keeps using `NEXT_PUBLIC_API_BASE_URL`.

The UI hides actions by role for clarity; the backend remains the enforcement point.

| Role | Can additionally |
|---|---|
| viewer | read providers, models, policies, requests, analytics, benchmarks, keys |
| developer | create and revoke keys, run benchmarks |
| admin | providers, models, policies, cache invalidation, organization, members, key rotation, audit logs |
| owner | everything above |

## Screens and endpoints

| Screen | Endpoints |
|---|---|
| Overview | health, `analytics/overview`, `requests`, `audit-logs` (admin) |
| Gateway | health, `auth/organization`, endpoint and code samples |
| Providers, Models | `providers`, `models` CRUD |
| Routing | `routing-policies`, including version history and rollback |
| Caching | `auth/organization` toggles, policy semantic settings, `cache/invalidate`, hit counts |
| Usage, Cost, Performance | `analytics/overview` (1 to 2160 hours) |
| Request logs | `requests`, `requests/{id}` (attempts, usage, routing explanation) |
| Benchmarks | `benchmarks` |
| API keys | `api-keys`, revoke, rotate |
| Team | `organizations/{id}/memberships` |
| Security | `audit-logs` |
| Settings | `auth/organization` |

The Caching screen lists what must be true for each cache to be **active** (organization switch, policy allowance, request flag), since a single switch is not enough for similarity caching. The server's global setting and TTLs are not readable from the API, and the screen says so.

## State

- Server data: fetched on the server, refreshed with `router.refresh()` after mutations.
- Filters, window, page: URL search parameters.
- Forms and dialogs: local state.
- Scroll progress and pointer: refs, never React state.
- No global state library.

## API layer and errors

- Types generated from the FastAPI schema (`openapi-typescript`, dev only), committed, checked in CI.
- One `apiFetch` returning typed results; maps the backend error envelope, `request_id` and `Retry-After`.
- Secrets: credential fields are write-only, never refilled; no request bodies are logged.

## Proposed dependencies

| Package | Reason | Alternative rejected |
|---|---|---|
| `@next/mdx`, `remark-gfm` | Docs from Markdown with components | Separate docs framework: second design system |
| `minisearch` | Small client-side docs search | Hosted search: external service |
| `recharts` (dashboard and story only, lazy) | Accessible standard charts | Hand-built SVG: more code to maintain |
| `openapi-typescript` (dev) | Keeps types honest | Hand-written types drift |

Removed in Phase 2: `framer-motion`, `postprocessing`, `@react-three/postprocessing`. No Tailwind: the repository uses plain CSS, so this adds CSS Modules and shared tokens.

## Testing
Vitest and Testing Library for components, proxy and session logic. `playwright-core` is already installed for screenshot and browser checks. Add one end-to-end path with the mock provider: register, add provider and model, create key, send request, see it in logs.
