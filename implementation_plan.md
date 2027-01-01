# InferFlow frontend redesign: audit and implementation plan

Status: **plan approved 31 Dec 2026. Phases 2 (design system) and 3 (landing page, docs intro and Quickstart) implemented.** The overview page is not yet changed.
Audited: `main` at `b27a1f8`, 31 Dec 2026. Branch: `frontend-redesign`.

## 1. Baseline

| Check | Result |
|---|---|
| `pnpm typecheck`, `pnpm lint` | Pass |
| `pnpm test` | 16/16 pass |
| `pnpm build` | Pass. `/` first load 112 kB (3D chunks load later), `/overview` 106 kB |
| `uv run pytest` | 69 pass, 2 skipped |
| Rendered pages | Screenshotted at 1440x900 and 390x844 with software WebGL. No page errors, no horizontal overflow |

Not tested: a live backend with Postgres and Redis, real GPUs, real phones, screen readers.

## 2. What exists

### Frontend
- Next.js 15.5 App Router, React 19, TypeScript strict. Two routes: `/` and `/overview`.
- Plain CSS (`globals.css`, `landing.css`). There is **no Tailwind**.
- 3D: React Three Fiber scene of about 2,000 lines (`scene/`), with drei and GSAP.
- API integration: health checks only (`lib/health.ts`).
- **No authentication, login, or any call to `/api/v1`.**
- `framer-motion`, `postprocessing`, `@react-three/postprocessing` are installed but not imported. `public/models/inferflow-core.glb` (4.1 MB) is not referenced.

### Backend (ahead of the frontend and of the README)
- OpenAI-style `POST /v1/chat/completions` with streaming, deterministic routing, fallback and idempotency.
- Control API under `/api/v1`: auth, organization, memberships, API keys, providers, models, routing policies (versioned, rollback), requests, analytics overview, cache invalidation, benchmarks, audit logs.
- Provider types: `openai_compatible`, `openrouter`, `gemini`, `ollama`, `mock`.
- AES-256-GCM credential encryption, hashed API keys, tenant scoping, rate limits, quotas.

`README.md`, `PROJECT_PROGRESS.md` and the sidebar's "Soon" labels still describe Phase 1.

### Keep, rework, replace

| Keep | Rework | Replace |
|---|---|---|
| Navy / cream / coral, Instrument Serif + Geist, logo | Landing copy and section structure | Current 3D scene |
| WebGL and reduced-motion fallback logic, error boundary | `/overview` into the authenticated shell | SVG "console preview" |
| `lib/health.ts` and its tests, skip links, focus styles | Poster image, chapter navigation | "Soon" placeholders |

## 3. Current problems

**Visual and narrative**
1. The pipe scene shows objects, not a process. Nothing shows a request being checked against cache, scored and routed.
2. No problem statement, caching story or analytics story.
3. Routing section: factor chips sit on top of the third destination node at 1440 px.
4. Mobile: the desktop scene is reused; in the last section the chip graphic covers the subheading.
5. Small text: several 10 to 11 px labels, and the preview's code is hard to read.

**Claims that the code does not fully support**

| Current page says | What the code does | Proposed wording or action |
|---|---|---|
| "Every LLM provider" | Five adapter types, one of them a mock | "One endpoint for your model providers" |
| "Zero raw prompt storage" | Prompts are not stored by default, but **responses** are: exact cache (Redis), semantic cache (database), idempotency records (24 h) | "Prompts are not logged by default. Responses are stored only for caching and idempotent retries" |
| `base_url="https://api.inferflow.com/v1"` | No evidence of a hosted deployment | Use `http://127.0.0.1:8000/v1` until you confirm a domain |
| "InferFlow Cloud: managed gateway" | Same | Remove, or label "planned" |

**Gaps between your brief and the backend**

| Brief asks for | Reality | v1 handling |
|---|---|---|
| Anthropic provider | No native adapter | Show as reachable through OpenRouter or a compatible endpoint; no Anthropic guide claiming direct support |
| Python and JS SDKs | None exist | Document the official OpenAI SDKs pointed at InferFlow; mark InferFlow SDKs "planned" |
| Projects | No model or endpoint | Leave out of navigation |
| Test connection | No endpoint | Leave out; show enabled state and last request outcome only where known |
| Cost, requests, tokens over time; provider and model comparison; latency distribution | Analytics returns totals and averages for one window | Show window totals. No invented time series |
| Cache savings | Cache hits create no usage record | Show hit counts and calls avoided, **no money saved** |
| TTL settings | Environment variables only, not exposed by API | Explain in docs; no control in UI |
| Edit or remove team members | List and add/change role for existing users only | Offer exactly that |
| Semantic caching | 64-dimension character n-gram hash: it matches **similar spelling, not meaning** | Call it "similarity caching" and say so plainly |

**Compatibility limits to document** (request schema rejects unknown fields): `content` must be a string (no image parts); parameters such as `n`, `stream_options`, `frequency_penalty` or `max_completion_tokens` return 422; there is no `/v1/models`. Streaming requests are never cached. Do not advertise it as a full drop-in replacement.

## 4. Proposed design

### Story: one request, followed down the page
A single persistent canvas holds one gateway. Scrolling changes its state instead of moving the camera between separate props.

| # | Section | Gateway state | Interaction |
|---|---|---|---|
| 1 | Hero: "Your AI infrastructure. Intelligently optimized." | Provider streams converge, pass through, reach cache, local or external | None; ambient flow |
| 2 | The problem | No 3D. Tangled SVG lines beside one hub | Before/after toggle |
| 3 | Connectivity | Provider ports light up | Select a provider type |
| 4 | Security | Boundary ring closes around the gateway | Step through a request |
| 5 | Routing | Gateway opens to show candidates | Simulator: strategy, latency limit, provider outage |
| 6 | Caching | Request loops back on hit, continues on miss | Exact vs similarity switch |
| 7 | Intelligence | No 3D. Charts labelled "Illustrative demo data" | Window switch |
| 8 | Console preview | No 3D. Real dashboard components with demo fixtures | Tabs |
| 9 | Final CTA and footer | Small resting gateway | Links |

The "potential reduction in calls" in section 6 is arithmetic on a visitor-chosen repeat rate, labelled as such. The routing simulator reuses the rules in `routing/engine.py` (hard limits first, then weighted score) on made-up models.

### Animation strategy
- Keep R3F and drei. Rebuild the scene from simple procedural geometry with instanced particles.
- Scroll progress goes into a ref; `useFrame` reads it. No React re-render per scroll.
- Keep GSAP only if scroll timelines need it (ScrollTrigger ships inside `gsap`). CSS handles DOM transitions.
- Remove the three unused packages and the unused GLB.
- Render on demand; pause when off screen or the tab is hidden.
- Mobile and reduced motion: vertical SVG diagrams per section, no canvas.

### Routes
```text
/                      marketing
/docs/[...slug]        documentation
/login, /register      new, uses existing auth API
/app                   overview
/app/{gateway,providers,models,routing,caching}
/app/{usage,costs,requests,requests/[id],performance,benchmarks}
/app/{api-keys,team,security,settings}
/overview              public health page stays at this URL
```

Details are in `docs/frontend/FRONTEND_ARCHITECTURE.md`; visuals in `docs/frontend/DESIGN_SYSTEM.md`.

## 5. Phases

| Phase | Work | Main files | Done when |
|---|---|---|---|
| 1 Audit | This plan | the three documents | You approve |
| 2 Design system | Tokens, UI primitives, chart wrappers, remove unused deps | `src/styles/`, `src/components/ui/`, `package.json` | Primitives tested; contrast checked |
| 3 Landing + docs skeleton | Nine sections, new scene, docs layout and Quickstart (so CTAs have a target) | `components/marketing/`, `app/(marketing)/`, `app/docs/` | Desktop, mobile and reduced-motion screenshots reviewed |
| 4 Dashboard | 4a session and shell; 4b overview, providers, models, API keys; 4c routing, caching; 4d usage, cost, logs, performance, benchmarks; 4e team, security, settings | `app/(app)/`, `lib/api/` | Each screen works against a real local backend |
| 5 Documentation | Remaining guides, API reference from OpenAPI, search | `content/docs/` | Every example run against the backend |
| 6 QA | Type check, lint, tests, build, browser, accessibility and responsive passes | tests, CI | All green and visually reviewed |

Each phase starts with what will change and why, and ends with test results and notes.

## 6. Risks

| Risk | Mitigation |
|---|---|
| Session token handling is new security surface | httpOnly cookie, server-side proxy with an allowlist, origin check on writes, tests |
| JWT lasts 60 minutes with no refresh | Clear "session expired" redirect; refresh tokens would be a later backend task |
| 3D cost on ordinary laptops | Draw-call and frame-time budget, device pixel ratio cap, static fallback |
| Landing tests assert current headings and forbid "Get started" links | Update them in Phase 3 to protect the same intent: no fake controls |
| Demo data mistaken for real | One `DemoBadge` component; fixtures only under marketing |
| Frontend types drift from the API | Generate types from `/openapi.json` |
| `requests` list has no provider name and caps at 200 | Join with the models list; paginate; do not derive totals from it |

## 7. Approved decisions

1. InferFlow is treated as self-hosted. No hosted service or `api.inferflow.com` is assumed.
2. Unsupported features stay out of the UI; they are listed in `docs/frontend/FUTURE_FEATURES.md`.
3. The current 3D scene is replaced by an interactive gateway showing caching, routing and model execution (Phase 3).
4. Sessions use an HttpOnly, SameSite cookie behind a Next.js proxy, with no backend change (Phase 4).
