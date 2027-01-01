# InferFlow design system

Extends the current identity. Two surfaces share tokens but not style: **marketing** (editorial, motion) and **product** (dense, calm).

## Colors

| Token | Value | Use |
|---|---|---|
| `--navy-950` | `#0B1222` | Dark marketing background |
| `--navy-900` | `#14213D` | Sidebar, primary text on light |
| `--navy-700` | `#233356` | Raised dark surfaces |
| `--cream-100` | `#F4EDE0` | Light background |
| `--cream-50` | `#FFFAF2` | Cards |
| `--coral-500` | `#FF6B5B` | Accent: fills, lines, particles |
| `--coral-700` | `#A8362C` | Coral **text** on light backgrounds |
| `--grey-600` | `#465370` | Secondary text on light |
| `--grey-300` | `#A9B2C6` | Secondary text on dark |

Status colors (ok, warning, error) keep the existing ink/background pairs and always carry a text label.

Contrast rules, computed with the WCAG formula:

| Pair | Ratio | Rule |
|---|---|---|
| Navy 900 on coral 500 | 5.71 | Primary button: navy text |
| Cream 50 on coral 500 | 2.69 | Never |
| Coral 500 on cream 100 | 2.40 | Never for text |
| Coral 700 on cream 100 | 5.59 | Allowed |
| Grey 600 on cream 100 | 6.60 | Allowed |
| Grey 300 on navy 950 | 8.78 | Allowed |

Chart series, in order: navy 900, coral 500, `#6E829E`, `#B08A4A`, `#3F7F6D`. Always add a legend or direct label, and check the set for color-vision safety in Phase 2.

Gradients: only for dark-to-light section transitions and light trails. Glass: only the sticky header and hero overlays, never dashboard cards.

## Typography

| Role | Font | Size / line height |
|---|---|---|
| Display (hero) | Instrument Serif | `clamp(40px, 6vw, 72px)` / 1.05 |
| Marketing heading | Instrument Serif | `clamp(30px, 4vw, 48px)` / 1.1 |
| Page title (product) | Geist 600 | 24 / 32 |
| Card title | Geist 600 | 16 / 24 |
| Body | Geist | marketing 17 / 28, product 14 / 20 |
| Caption | Geist | 13 / 18 |
| Code, IDs, numbers | Geist Mono | 13 / 20 |

Minimum 12 px anywhere. No serif inside the dashboard except the wordmark. Numeric columns use tabular figures.

## Spacing, layout, shape

- Spacing scale (px): 4, 8, 12, 16, 24, 32, 48, 64, 96, 128.
- Marketing: 12 columns, max 1200 px, gutter `clamp(20px, 5vw, 80px)`, section padding 96 to 128.
- Product: 248 px sidebar, 56 px top bar, content max 1440 px, card padding 16 to 24.
- Radius: 6 (inputs), 10 (cards), 999 (marketing buttons and status chips only).
- Elevation: borders first; one shadow level for popovers and dialogs.

## Components

| Component | Notes |
|---|---|
| Button, LinkButton | primary, secondary, ghost, danger; pending state |
| Field, Input, Select, Switch, Slider | visible label, inline error |
| Card, StatCard | StatCard shows unit and time window |
| DataTable | becomes stacked rows under 640 px |
| Dialog, Drawer | focus trapped, Escape closes; confirm before destructive actions |
| Badge, StatusDot, DemoBadge | status always has text |
| EmptyState, ErrorState, Skeleton | every data view uses all three |
| SecretReveal | one-time API key display with copy |
| ChartFrame | title, unit, legend, data table alternative |
| CodeBlock | copy button, language label |

## Motion

| Token | Value | Use |
|---|---|---|
| `--dur-fast` | 120 ms | hover, press |
| `--dur-base` | 200 ms | dialogs, tabs |
| `--dur-story` | 600 ms | marketing reveals |
| `--ease-out` | `cubic-bezier(.2,.8,.2,1)` | default |

- Motion must show a state change or direction of a request.
- One ambient loop on screen at most; it stops off screen.
- Dashboard: no scroll reveals, no animated counters.
- `prefers-reduced-motion`: no canvas, no looping, instant transitions.

## Responsive

| Range | Behaviour |
|---|---|
| under 640 | Single column, SVG story diagrams, drawer navigation, stacked table rows, 44 px touch targets |
| 640 to 1023 | Two columns, collapsed sidebar, lighter or no 3D |
| 1024 and up | Full sidebar, persistent canvas |

## Writing

Say what a control does ("Invalidate cache"). Show units on every number. Label estimates "Estimated" and follow `usage_source`. Label sample values "Illustrative demo data".

## Implementation status (Phase 2)

- Tokens: `frontend/src/styles/tokens.css`. Font tokens are prefixed `--if-` to avoid clashing with the legacy variables in `globals.css`, which go away as pages move over.
- Components: `frontend/src/components/ui/`. Preview: run `pnpm dev` and open `/design-system` (404 in production).
- Built: Button, LinkButton, TextField, SelectField, Switch, Card, StatCard, Badge, DemoBadge, EmptyState, ErrorState, Skeleton, Dialog, DataTable, CodeBlock, SecretReveal.
- Phase 3 uses native range inputs, so no Slider component was added.
- Deferred to first use: Drawer and ChartFrame, including the chart color check (Phase 4). Destructive-action confirmation is composed from Dialog.
