# Sophon Dashboard

The frontend for **Project Sophon** - heliospheric risk intelligence for satellites. It takes
solar forecasts, CME propagation estimates and atmospheric models and turns them into
**asset-level risk**: which satellite is exposed, how badly, when, and why.

> **This is a decision-support prototype running on sample data.** Every number comes from the
> mock layer in `src/data/mock/`; nothing here is a measurement or an operational forecast.
> The "Decision-support prototype · Sample data" badge in the top bar is deliberate and should
> stay until the real API is wired in.

## Run it

```bash
npm install
npm run dev      # http://localhost:5173
npm run build    # type-check + production build
npm run preview
```

## Screens

| Screen | What it answers |
| --- | --- |
| **Risk Overview** | Are our satellites safe now, and will they be? Map, risk fan, ranking, actions, alert feed. |
| **Solar (Surya)** | What the Sun is doing: halftone disk, flare probability, solar wind, active regions. |
| **Heliosphere** | Where the CME is between Sun and Earth, and when the front arrives. |
| **Atmosphere** | Why it matters: density profile, drag equation with live values, orbit decay. |
| **Orbits** | Ground track and per-asset orbit profile with telemetry. |
| **Assets** | The sample fleet register; click a row for the full risk dossier. |
| **Reports** | The evidence view: every claim traced to the model output behind it. |

Screens are hash-addressable (`/#solar`, `/#reports`, ...), which is handy for demos and screenshots.

## The one clock

Everything is driven by a single **scenario scrubber** (`src/store/scenario.ts`): a scripted
Earth-directed CME from T-6h to T+48h. Dragging it (or pressing play, 1x/4x/16x) moves the
whole dashboard through the event: the CME wedge expands, the risk fan's "now" line moves,
satellite states change, the alert feed fills in. All screens read the same clock.

## Architecture

```
src/
  data/mock/        typed contracts + scenario derivation (the only place numbers are invented)
    types.ts        mirrors the planned POST /api/v1/risk/assess response
    assets.ts       the sample fleet (8 satellites, LEO/MEO/GEO, 300-35,786 km)
    scenario.ts     the event clock, risk curves, solar wind / Kp / flare series
    index.ts        buildAssessment() and the useRiskAssessment() seam
  store/scenario.ts scrubber + selection state (zustand)
  components/
    charts/         uPlot wrappers: UPlotChart, FanChart, BandChart, BarChart, LineChart
    layout/         Sidebar, TopBar, ScenarioScrubber
    ...             Panel, StatCard, StatusPill, Sparkline, DotScreen, DotMap, AssetDrawer
  screens/          one file per screen
  styles/index.css  Tailwind import + design tokens (@theme) + base styles
  lib/              formatting helpers, screen registry
```

### Swapping in the real data

Components never import mock values directly - they go through `useRiskAssessment()` in
`src/data/mock/index.ts`. Replace the body of that hook with a fetch to the real endpoint and
keep the return type (`RiskAssessment`), and the UI needs no changes.

### Styling

Tailwind v4 with the design tokens declared in `@theme` inside `src/styles/index.css` - colours
(`bg-bg-1`, `text-sun-300`, `border-line`), fonts (`font-display`, `font-mono`) and radii
(`rounded-panel`, `rounded-chip`). Components own their utility classes; no raw hex values in
component code.

The palette is intentional: **warm = the Sun** (ember/amber), **cool = Earth-side assets**
(ice blue), **risk colours are semantic only** and always ship with an icon + text label.

### Charts

uPlot everywhere, wrapped once in `components/charts/UPlotChart.tsx`. The wrapper creates the
plot on mount and calls `setData()` when the scrubber moves, so dragging the timeline doesn't
tear down and rebuild every chart.

## Status

Working draft: all seven screens, the shared scrubber, the asset drawer and the evidence view.

Stubbed or deferred for the first pass:

- the scenario selector dropdown and the 24h/72h/7d range toggle are visual only
- command palette (Cmd/Ctrl+K) not built yet
- `DotScreen` is a canvas halftone, not the WebGL shader from the design guide
- no real routing library - screen state is a hash
- reduced-motion is honoured globally via CSS; per-chart draw-on animations are still to do
