---
marp: true
title: Project Sophon - Teammate Brief
paginate: true
---

# Project Sophon
## What we're building, in plain language

**Audience:** teammates  
**Goal of this deck:** make sure we all share the same mental picture of the problem, the system, and our demo.

<!-- These slides are written in Marp-compatible Markdown. You can also just read them as plain Markdown. -->

---

# 1. The problem (why this matters)

The Sun sometimes throws out a huge cloud of hot, charged gas called a **CME** (coronal mass ejection).

If that cloud hits Earth, it can:
- **Push satellites lower** (the upper atmosphere heats up and gets "thicker", so satellites feel more drag)
- **Mess up GPS and radio**
- **Damage electronics** with radiation / charging
- **Stress power grids** on the ground

The hard part is not "space weather exists."  
The hard part is: **"What does this mean for *my* asset, and how sure are we?"**

---

# 2. The story we are following

We follow **one Earth-directed CME** from start to finish:

1. **Something happens on the Sun**  
   "Did the Sun just erupt? How serious does it look?"

2. **The cloud travels toward Earth**  
   "Is it coming at us? When will it arrive? How hard will it hit?"

3. **It affects a real asset**  
   "What happens to *this specific satellite*?"

The output is not a pretty dashboard number.  
The output is a **decision-ready answer** with:
- a risk result
- a confidence range (uncertainty)
- evidence / sources for every number

---

# 3. The big picture (our pipeline)

```text
STAGE 1: SUN                STAGE 2: TRAVEL              STAGE 3: ASSET IMPACT
--------------------        ---------------------        ----------------------
Sun images (SDO)            CME speed/direction          Atmosphere gets heated
      |                     width/from catalogs                |
      v                           |                            v
Surya (AI model)                  v                     Satellite drag increases
- what might happen         Physics/model estimate       Orbit drops faster
- flare/activity signals    (ENLIL or DBEM)              Radiation/charging risk
      |                           |                            |
      +-------------+-------------+-------------+--------------+
                                                |
                                                v
                                 OUR PRODUCT (the "translation layer")
                                 - picks/runs the right models
                                 - collects evidence
                                 - gives risk + uncertainty + explanation
```

**Key idea:** we are not building a new Sun model. We are building the layer that turns public space-weather forecasts into an **asset decision**.

---

# 4. The three stages, in plain words

| Stage | Question | Kind of tool | Example output |
|---|---|---|---|
| **1. Sun** | "Did something erupt?" | AI model (Surya) + observations | "Active region looks risky; flare chance is X" |
| **2. Travel** | "Will it hit us, and when?" | Physics / empirical models | "Arrival window: Tue 06:00–18:00 UTC, Kp may reach 7" |
| **3. Asset** | "What does it do to my satellite?" | Physics/risk models | "Drag may increase a lot; orbit lifetime drops; confidence medium" |

Two kinds of models:
- **AI model (Surya):** learned from past data, gives predictions/probabilities.
- **Physics/empirical models:** use equations or known relationships, give physical quantities.

We use both. They answer different questions.

---

# 5. Stage 1 — Watching the Sun (Surya)

**Where the data comes from:** NASA's SDO satellite takes pictures of the Sun every ~12 minutes in many "channels" (different wavelengths = different layers/temperatures).

**What Surya is:** an AI foundation model from IBM + NASA trained on years of SDO images.

**What goes in:**
- recent Sun images (13 channels, 2 time steps an hour apart)

**What comes out (depending on the task head):**
- predicted future Sun images
- flare probability (e.g., chance of a flare in next 24h)
- active-region maps (where the "danger zones" are)
- solar-wind speed estimate near Earth

**Why it helps us:** it gives early evidence from the Sun side.

---

# 6. Important: what Surya does NOT do

This keeps us honest:

Surya **does not** tell us:
- the CME's exact direction in 3D
- when the CME will arrive at Earth
- how much drag a specific satellite will feel

So Surya is **Stage 1 evidence**, not the whole system.

**Our rule:** the AI gives evidence; the physics/forecast models handle travel and impact.  
We don't ask one model to do a job it wasn't built for.

---

# 7. Stage 2 — The trip to Earth

After a CME launches, we need to estimate its journey.

**Inputs we can use (from catalogs/alerts):**
- CME start time
- speed
- direction / width
- source location on the Sun
(DONKI is a useful machine-friendly JSON source for this.)

**Models:**
- **WSA-ENLIL:** physics simulation of the solar wind/CME moving through space (the "heavy" model)
- **DBEM:** simpler/faster empirical model, good for quick estimates and uncertainty ranges

**Outputs:**
- arrival time window (not a single magic timestamp)
- expected speed / strength
- possible geomagnetic impact (e.g., Kp estimate)

**Why a window?** Small input errors become big timing errors. Uncertainty is part of the answer.

---

# 8. Stage 3 — What happens to the asset

We start with a **satellite in low Earth orbit (LEO)** (simple, relatable first asset).

**The chain:**
1. Solar storm heats Earth's upper atmosphere.
2. The atmosphere expands / gets denser at satellite altitude.
3. Denser air = more **drag**.
4. More drag = satellite slows down and its orbit drops faster.

**What we want to report:**
- "normal" vs "storm" drag/risk level
- orbit lifetime / decay impact (rough but explained)
- radiation/charging risk level (where data supports it)
- confidence: low / medium / high (and why)

**Plain example:** like driving a car into thicker air — you slow down faster. The satellite is the car; the heated atmosphere is the thicker air.

---

# 9. Our real product: the translation layer

The world already has space-weather data and models.  
What's missing is the translation into an asset owner's question.

**What Sophon does:**

```text
Public data/models  -->  Sophon translation layer  -->  Asset decision
(obs, Surya, DONKI,      (orchestrate, validate,       "This CME likely raises
 ENLIL/DBEM, etc.)        compute risk, explain)         drag risk for Sat X.
                                                         Arrival window: ...
                                                         Confidence: medium.
                                                         Sources: ..."
```

**The product behavior:**
- agents **choose and explain** which model/result to use
- agents **never invent numbers**
- every answer includes **uncertainty + evidence**

---

# 10. Data sources (the ingredients)

| Source | What it gives us | Format | Why we need it |
|---|---|---|---|
| **SDO (AIA/HMI)** | Sun images / magnetic field | FITS / netCDF | Input to Surya, "before" picture |
| **GOES** | X-ray flare strength, particles | JSON / netCDF | Check flare severity |
| **DONKI** | CME catalog + linked ENLIL runs | JSON | Fastest path to CME parameters & arrival/Kp estimates |
| **DSCOVR/ACE (L1)** | Real solar wind near Earth | JSON/text | "What actually arrived" ground truth |
| **OMNI** | Clean historical solar wind + indices | text table | Replay past events offline |
| **CDAW** | CME catalog (human-readable) | HTML/text | Sanity check CME speed/details |

For the hackathon: we pick **one real event** and download just the data around it (not the whole archive).

---

# 11. What we are building for the hackathon

**Demo scope (keep it tight):**
- one historical, Earth-directed CME event
- run the chain end-to-end
- show the answer for one LEO satellite

**The demo should show:**
1. The Sun event (images / evidence)
2. The CME travel estimate (arrival window + uncertainty)
3. The asset impact (drag/risk)
4. The final report: answer + confidence + sources

**What "good" looks like:**
- clear story, not just charts
- honest uncertainty
- traceable numbers (we can point to where each number came from)

---

# 12. How the pieces fit (team mental model)

```text
[Data layer]      SDO / GOES / DONKI / L1 / OMNI
     |
[Model layer]     Surya (Sun evidence) + ENLIL/DBEM (travel) + drag/risk model (asset)
     |
[Orchestration]   Agent/workflow: fetch -> run/select -> validate -> explain
     |
[Interface]       API/report: "risk answer for this asset" + uncertainty + evidence
```

**Division of work (simple view):**
- **Data:** get the event data, make loaders/parsers
- **Models:** run Surya slice / read DONKI-ENLIL / compute drag risk
- **Glue:** connect outputs into one timeline
- **Product:** report/UI that explains the answer clearly

(We can map names to these boxes in our team chat.)

---

# 13. Key terms cheat sheet

- **CME:** a big cloud of solar plasma thrown into space.
- **Flare:** a burst of radiation from the Sun (arrives fast, ~8 min).
- **Solar wind:** the constant stream of particles from the Sun.
- **L1:** a point in space ~1.5M km from Earth where we measure incoming solar wind early.
- **Kp:** a 0–9 "how disturbed Earth's magnetic field is" score (higher = worse storm).
- **Bz (southward):** magnetic direction that makes storms couple strongly to Earth.
- **LEO:** low Earth orbit (where ISS-like satellites fly).
- **Drag:** air resistance on a satellite; increases when storms heat the upper atmosphere.
- **Arrival window:** the time range when the CME might hit (a range because inputs are uncertain).
- **Ensemble:** run a model many times with small input changes to get a range.

---

# 14. The one-sentence takeaway

> **Sophon follows one solar eruption from the Sun to a satellite and turns messy space-weather forecasts into a clear risk answer with uncertainty and evidence.**

If we keep this sentence true in the demo, we're on track.
