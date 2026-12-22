# Project Sophon: Frontend Design Guide (Agent Prompt)

> Paste everything below the line into your coding agent. If your repo already has a stack, tell the agent to keep it; the stack in section 9 is only a default.

---

## 0. Your task

You are building the frontend for **Project Sophon**, a heliospheric risk intelligence dashboard. It takes solar forecasts (from IBM/NASA's Surya model), CME propagation estimates and atmospheric models, and turns them into **asset-level risk for satellites** (and later spacecraft and grid infrastructure). The product is *predicted risk for a specific asset*, not a dashboard of solar images.

Build a multi-screen dashboard that feels like a premium, cinematic mission-control tool: dark, warm, sun-lit, with a dotted/halftone "smoke" aesthetic, and charts that **draw themselves** when a screen opens.

This is a hackathon demo, so optimise for: (1) visual wow in the first 5 seconds, (2) a clear story from "Sun does something" to "this satellite is at risk", (3) honesty about what is real and what is mock data.

## 1. Reference analysis (what to borrow from each image)

**Reference A: "Ostrand" (primary aesthetic and colour scheme).** This is the main look.
- Near-black warm brown/maroon background with burnt-orange and amber accents. This is our Sun palette.
- A hero panel whose image sits behind a **dotted halftone screen** with a soft glow, so the picture reads as made of dots with a smoky fade at the edges.
- Frosted, low-contrast glass panels with hairline borders and generous radius (~16-20px).
- Left sidebar with icon + label + count badges; breadcrumb top bar; pill-style date/range toggles; one bright primary button top-right.
- Ranked list with a percentage match column; selected row highlighted with a faint orange wash.
- Bar chart where **one peak bar is orange and the rest are dim**, with a floating tooltip pill ("19:15 . peak 100") and a dashed vertical marker for an event.
- Big tabular numerals for the key value (the "usable light" time window), small stat rows beneath.

**Reference B: "Quarra" (map and live-flow language).**
- **Dot-matrix world map** (land drawn as a grid of small dots) with glowing arcs/lightning-style lines travelling between nodes, plus node labels with counts.
- KPI cards with a **mini bar sparkline** and a delta ("+6.1 pt vs last Mon").
- A stacked bar chart *built out of dots/stipple*, with a highlighted time chip on the x-axis and a hover tooltip.
- A grid of small squares that fills up as a progress visual (56/64 landed).
- "Live" status pill, "Updated 12s ago", status dots (Running / Approval).

**Reference C: "Sable" (creative chart and typographic language).**
- **Serif display type** for headline numbers and screen titles ("$4.43M", "Q4 FORECAST"), paired with a clean sans for UI. This contrast is what makes it feel premium.
- The **fan / ribbon chart**: a solid line for the known past, a dashed line for the projection, and a bundle of grainy, noisy, glowing ribbons fanning out and converging on a bright point. It reads as "many possible futures". We use this for forecast uncertainty and for distance-from-Sun / orbit views.
- Hairline grid with **"+" registration marks** at panel corners, like a technical drawing.
- A scenario toggle in the legend ("If Arden slips" in red): we reuse this idea for "If CME arrives early / faster".
- Stat strip along the top with big numerals, tiny sparkline bars on the right, and a red "slipping" delta.

**Do not copy any reference's branding, copy, or data.** Borrow the visual language only.

## 2. Design principles

1. **Warm = the Sun, cool = Earth-side assets.** Solar origin and propagation data use the ember/amber scale. Satellites, Earth and orbits use a restrained cool ice-blue accent. Seeing warm light travel into a cool object *is* the product story.
2. **Dots, grain, and glow over flat fills.** Prefer stippled, halftone or grainy rendering for hero visuals. Keep UI chrome (panels, tables, text) crisp and quiet so the hero visuals pop.
3. **One hero per screen.** Each screen has a single large, dramatic visual, supported by small dense panels. Everything else is subdued.
4. **Uncertainty is always visible.** Never show a bare number. Pair forecasts with a band, a confidence value, or a fan of ensemble members.
5. **Risk colour is semantic, not decorative.** Brand orange is for emphasis and data. Safe/warning/critical colours appear only for risk state, and always with an icon and a text label (never colour alone).
6. **Motion explains.** Things draw in so the eye follows cause to effect. No gratuitous bounce.
7. **Honest labelling.** A small persistent badge reads **"Decision-support prototype . Sample data"** (like "Sample data" in Reference C). Mock values must come from one clearly named mock data layer, never hard-coded in components.

## 3. Design tokens

Define these as CSS variables (and mirror them in the Tailwind/theme config). Do not scatter raw hex values through components.

```css
:root {
  /* Surfaces: warm near-black with a maroon lean */
  --bg-0: #070403;            /* page */
  --bg-1: #0E0807;            /* panels */
  --bg-2: #170D0A;            /* raised / hover */
  --smoke-1: #3A1410;         /* background smoke gradient stops */
  --smoke-2: #5A1E12;

  /* Lines */
  --line: rgba(255, 200, 160, 0.08);
  --line-strong: rgba(255, 200, 160, 0.16);

  /* Text */
  --text-0: #F6EDE6;
  --text-1: #B9A89C;
  --text-2: #7A6A5F;

  /* Sun scale (primary brand + data emphasis) */
  --sun-100: #FFF1DC;         /* white-hot core */
  --sun-200: #FFD08A;
  --sun-300: #F9A94B;
  --sun-400: #FF8A3D;
  --sun-500: #F26A1B;         /* primary ember */
  --sun-600: #C94F0E;
  --sun-glow: rgba(242, 106, 27, 0.35);

  /* Earth-side accent (satellites, orbits, Earth) */
  --ice-300: #B7D3F2;
  --ice-500: #8FB8E8;
  --ice-glow: rgba(143, 184, 232, 0.30);

  /* Risk state (semantic only; always paired with icon + label) */
  --risk-nominal:  #5CD6B8;
  --risk-watch:    #F2C14B;
  --risk-warning:  #FF7A2E;
  --risk-critical: #FF3B3B;

  /* Shape */
  --radius-panel: 18px;
  --radius-chip: 999px;
  --radius-sm: 10px;

  /* Motion */
  --ease-out: cubic-bezier(0.22, 1, 0.36, 1);
  --dur-fast: 180ms;
  --dur-med: 420ms;
  --dur-draw: 1100ms;
}
```

**Typography**
- UI: **Inter** (400/500/600). Always enable `font-variant-numeric: tabular-nums` for any number that updates or sits in a column.
- Display (screen titles, hero numerals, risk score): **Instrument Serif** (or Newsreader as a fallback). Large, light, slightly tracked.
- Data/IDs/timestamps/coordinates: **JetBrains Mono** at 11-12px, uppercase micro-labels with letter-spacing 0.08em.
- Scale: micro-label 11px, body 13-14px, panel title 14px/600, KPI numeral 36-44px serif, hero numeral 64-96px serif.

**Panels:** `background: linear-gradient(180deg, rgba(255,255,255,0.03), rgba(255,255,255,0.01)), var(--bg-1)`, `border: 1px solid var(--line)`, `backdrop-filter: blur(12px)`, inner top highlight (`inset 0 1px 0 rgba(255,255,255,0.04)`). Hover raises border to `--line-strong`. Add small "+" registration marks at the outer corners of the main grid (Reference C).

## 4. The "smoke / dotted screen" effect (key aesthetic)

Build this as a reusable `<DotScreen>` wrapper/shader, used behind hero panels and as a very faint full-page background.

Layers, bottom to top:
1. **Base image or procedural field** (solar disk render, Earth, or a warm smoke gradient).
2. **Halftone/dither pass:** convert luminance to dot size on a regular grid (6-8px pitch). Brighter pixels = bigger, hotter-coloured dots. Implement with a WebGL fragment shader (preferred) or a canvas 2D loop; a CSS fallback is `radial-gradient` dots with `mask-image` over a blurred copy of the image.
3. **Grain:** animated film noise at 4-8% opacity (SVG `feTurbulence` or a small noise texture shifted each frame).
4. **Glow:** soft radial bloom (`mix-blend-mode: screen`) in `--sun-glow` around bright regions.
5. **Vignette and smoke edges:** fade the panel edges into `--bg-0` with a mask so the image dissolves into the dark instead of ending in a hard rectangle.

Rules: pointer-reactive parallax is welcome but subtle (max ~6px). Cap devicePixelRatio at 2. Pause animation when the tab is hidden or the panel is off-screen. Honour `prefers-reduced-motion` by rendering a static frame.

## 5. Screens

The app shell is shared: left sidebar (232px, icons + labels + count badges, collapsible), top bar with breadcrumb, a **scenario selector**, a time-range toggle (24h / 72h / 7d), a "Live" or "Replay" pill with "Updated Ns ago", a notifications bell, and one primary action button. A command palette (Cmd/Ctrl+K) searches assets and screens.

Sidebar order: **Risk Overview**, Solar (Surya), Heliosphere, Atmosphere, Orbits, Assets, Reports.

**Scenario scrubber (important for the demo):** a timeline control that lets the presenter drag through a historical or simulated CME event. Every screen reads the same scrubber time, so the whole dashboard "plays" the event: solar flare, CME launch, propagation, arrival, satellite exposure. Include play/pause and 1x/4x/16x speed.

### 5.1 Risk Overview (primary / landing screen)
Answers: *"Are our satellites safe now, and will they be?"*
- **Top KPI strip** (Reference C style: serif numerals + mini bar sparkline + delta): Assets at risk, Highest risk score, Next CME arrival (countdown), Forecast confidence.
- **Hero (left, large):** dot-matrix Earth map (Reference B) with satellite ground tracks and glowing arcs. Satellites are ice-blue nodes; their ring/halo changes to the risk state colour as risk rises. A warm "CME front" sweeps in from the sun side of the map as the scrubber advances. Click a node to open the asset drawer.
- **Hero (right) or below:** **Risk forecast fan chart** (Reference C): per-selected-asset risk score over the next 72h. Solid line = past, dashed = median forecast, grainy ribbons = ensemble spread, a dashed vertical line = predicted arrival window. Legend toggles "If CME arrives early" in red.
- **Asset ranking list** (Reference A's match list): satellite name, orbit (alt/inc), risk score as a percentage, risk-state pill with icon, time-to-onset, and a tiny bar. Sorted by risk. Selected row has an orange wash.
- **Recommended actions panel:** AI-generated, evidence-linked ("Raise perigee by X before T+18h"). Each action has an "Evidence" link that opens the evidence drawer (see 5.6) and an Approve/Dismiss control, like the "Approve move" card in Reference B.
- **Alert feed:** compact timeline of state changes with timestamps.

### 5.2 Solar (Surya predictions)
- **Hero:** the Sun as a dotted/halftone disk (use sample SDO-style imagery or a procedural disk) with active regions marked as small glowing rings and labels. A slow rotation or shimmer is fine.
- **Flare probability panel:** bar chart (Reference A style) for M-class and X-class probability across the next 24h; the peak bar is orange, others dim, with a tooltip pill.
- **Solar wind forecast:** line with uncertainty band, up to 4 days, speed in km/s.
- **Active regions table:** ID, size, magnetic complexity, flare probability bar.
- **Model card strip:** "Surya 1.0 . spatiotemporal foundation model" with input channels and last inference time. Make clear this is the solar stage only.

### 5.3 Heliosphere (propagation)
This is where the Reference C fan chart becomes a spatial graph.
- **Hero:** top-down heliosphere view. The Sun at the left or centre, **concentric distance rings labelled in AU**, Earth (and optionally Mars) as markers on their orbits. The CME is a dotted wedge/front expanding outward with a grainy, glowing leading edge. Faint dotted streamlines for solar wind.
- **Arrival ensemble:** a fan/ribbon chart of CME front distance vs time converging on Earth's orbit line; the arrival window is a shaded band on that line.
- **Stat cards:** estimated speed, arrival window (start-end), transit time remaining, ensemble spread.
- State clearly in a small caption which propagation product is used (e.g. WSA-ENLIL forecast products, consumed not simulated by us).

### 5.4 Atmosphere (drag and "the math")
- **Density-vs-altitude profile:** vertical chart with the satellite's altitude marked, and a second line showing disturbed vs quiet-day density.
- **Inputs panel:** F10.7 / EUV and geomagnetic index as compact stat cards with sparklines.
- **Drag calculation panel ("show the math"):** render the governing equation in a clean math style (KaTeX), e.g. `a_drag = -1/2 . rho . v^2 . (Cd . A / m)`, with live values substituted beneath and the result highlighted in orange. Seeing the numbers flow through the formula is the point.
- **Orbit decay chart:** altitude vs time, quiet vs storm, dashed vs solid, with the delta annotated.

### 5.5 Orbits (distance and tracking)
- Dotted globe or flat map with satellite orbits drawn as thin glowing ellipses/tracks, plus a toggle to a **distance-from-Sun view** using the Reference C ribbon style.
- Per-satellite telemetry strip: altitude, inclination, speed, next pass over the CME-exposed sector.

### 5.6 Asset detail drawer and Evidence/Report
- Slide-over drawer per asset: risk score (serif, large), state pill, risk breakdown (drag, radiation, charging) as three small bar rows, forecast fan, and recommended action.
- **Evidence view:** AI-generated report with inline citations. Every claim links to the model output or data source that produced it (Surya output, propagation product, drag calc). Include a small "pipeline trace" showing which models were invoked and in what order. The agent orchestrates; it does not invent predictions, and the UI should make that auditable.

## 6. Components to build (shared)

`AppShell`, `Sidebar`, `TopBar`, `ScenarioScrubber`, `Panel`, `RegistrationMarks`, `StatCard` (numeral + delta + sparkline), `Sparkline` (mini bars), `StatusPill` (icon + label + colour), `Chip`/`SegmentedControl`, `TooltipPill`, `DotScreen`, `DotMap`, `ArcLayer`, `FanChart`, `BarChart` (dim bars + highlighted peak + marker), `DotBars` (stippled bars), `SquareGridProgress`, `AssetRow`, `AssetDrawer`, `CountdownTimer`, `EquationBlock`, `EvidenceCard`, `CommandPalette`.

## 7. Motion spec: "everything draws itself"

Every screen runs an **entrance timeline** when opened (and when its data scope changes). Build one reusable `useEntrance` hook / timeline helper so timing is consistent.

Sequence (approximate):
1. **0 ms:** shell is already visible; panels fade up 8px with a 40ms stagger (`--dur-med`, `--ease-out`).
2. **150 ms:** hero visual resolves: the dot screen fades from sparse dots to full density and glows in.
3. **300 ms:** line charts **draw on** via `stroke-dasharray`/`stroke-dashoffset` (`--dur-draw`); dashed projection lines draw after the solid part finishes.
4. **300-700 ms:** bars **grow from the baseline** with a 30-50ms stagger left to right; the peak bar lights up last with a small pulse.
5. **400 ms:** fan-chart ribbons emit from the "now" point and spread (particle or alpha-masked reveal), converging on the target point.
6. **500 ms:** map arcs trace from origin to destination with a travelling bright head and a fading tail; nodes pop in with a soft ring ping.
7. **Throughout:** KPI numbers **count up** (500-900ms, tabular nums so width doesn't jitter); sparklines fill; tooltips and labels fade in last.

```ts
// draw-on for an SVG path
const len = path.getTotalLength();
path.style.strokeDasharray = `${len}`;
path.style.strokeDashoffset = `${len}`;
path.animate(
  [{ strokeDashoffset: len }, { strokeDashoffset: 0 }],
  { duration: 1100, easing: 'cubic-bezier(0.22,1,0.36,1)', fill: 'forwards', delay }
);
```

Rules: total entrance should land within ~1.6s so the presenter is never waiting. Hover and state changes use `--dur-fast`. Risk-state changes get a single soft pulse, not a flashing loop; **critical** alone may pulse slowly (2s). Respect `prefers-reduced-motion`: render final states instantly, keep only opacity fades.

## 8. Data and honesty

- Create a typed **mock data layer** (`/src/data/mock/`) that mirrors the planned API contract: `environmental_conditions`, `predicted_space_weather`, `asset_exposure`, `risk_assessment`, `uncertainty`, `evidence`. Components consume this shape through a single `useRiskAssessment()`-style hook so the mock can be swapped for the real `POST /api/v1/risk/assess` later without touching UI code.
- Provide one scripted scenario (a CME event timeline) and 5-8 sample satellites with varied altitudes and inclinations so the ranking has visible spread (some safe, some watch, one or two warning/critical).
- Every number that is invented must live in the mock layer. Do not present mock values as measured or model output; keep the persistent **"Decision-support prototype . Sample data"** badge in the top bar.
- Surya is the solar stage only. Do not label any panel in a way that implies Surya predicts CME arrival or geomagnetic storm intensity.

## 9. Suggested stack (adapt to the repo)

React + TypeScript + Vite, Tailwind (tokens mapped to CSS variables), Framer Motion or GSAP for orchestration, d3 (scales/paths) with custom SVG for charts, canvas or WebGL for dot screens, particle ribbons and the dot-matrix map (react-three-fiber or raw WebGL is fine for the globe and shaders), KaTeX for equations, `topojson` land data to generate the dot-matrix map. Routing per screen; shared scrubber state in a small store (Zustand or equivalent).

## 10. Quality bar and accessibility

- Contrast: body text at least 4.5:1 against panels; micro-labels at least 3:1 and never below 11px.
- Risk state is never colour-only: always icon + text.
- Full keyboard navigation, visible focus ring in `--sun-300`, labelled controls, chart summaries available as text for screen readers.
- Target 60fps on a laptop; throttle shaders and cap particle counts; lazy-load heavy screens.
- Responsive down to 1280px wide for the demo; a graceful single-column layout below that is nice-to-have.

## 11. Build order

1. Tokens, fonts, `AppShell`, `Panel`, `StatCard`, `StatusPill`.
2. `DotScreen` and the entrance-animation hook (these define the look; get them right early).
3. Risk Overview with mock data: map, fan chart, asset ranking, actions.
4. Scenario scrubber wired across all screens.
5. Solar, Heliosphere, Atmosphere, Orbits, Evidence screens.
6. Polish pass: motion timing, grain/glow tuning, reduced-motion, performance.

**Definition of done:** open any screen and watch it draw itself in under ~1.6s; drag the scrubber and see the CME front move across the heliosphere view, the risk fan update, and satellites change risk state on the map; open an asset and trace a recommendation back to its evidence.