# Project Sophon - Consolidated Technical Plan

> Plain-language plan for the hackathon build.
> Goal: one Earth-directed CME, followed end to end, ending in an asset risk answer with uncertainty and evidence.

This document takes the proposal and turns every name in it into something concrete: a link, a file format, what goes in, what comes out, and how we use it. No marketing words where a normal word will do.

---

## 1. What we are building, in one paragraph

The Sun throws off a cloud of plasma (a **CME**). We want to answer, for one specific asset (starting with a satellite in low Earth orbit):

1. Did the Sun just do something? (Surya, the AI model)
2. Is the cloud coming at us, when, and how hard? (physics models: WSA-ENLIL, or DBEM)
3. What does that do to *my* satellite? (risk models: atmosphere, orbit, radiation)

We are not building a new Sun model. We are building the **translation layer** between public forecasts and an asset decision. The product is the answer, with a confidence range and a list of sources.

---

## 2. The whole chain on one page

```
                        STAGE 1: SUN                      STAGE 2: TRAVEL                 STAGE 3: ASSET
 ┌─────────────────────────────────────────┐   ┌──────────────────────────────┐   ┌────────────────────────────┐
 │ SDO images (13 channels, every 12 min)   │   │ CME speed / direction / width│   │ atmospheric density        │
 │            │                            │   │            │                 │   │        │                   │
 │            v                            │   │            v                 │   │        v                   │
 │  Surya 1.0 (AI foundation model)         │   │ WSA-ENLIL (physics MHD)      │   │ drag on the satellite      │
 │  - next images                          │   │   or DBEM (empirical drag)   │   │ orbit decay / lifetime     │
 │  - flare probability                    │   │            │                 │   │ radiation dose             │
 │  - active regions                       │   │            v                 │   │ charging, GIC, HF/GNSS     │
 │  - solar wind (L1 speed)                 │   │ arrival time window,         │   │        │                   │
 │            │                            │   │ speed, density, Kp estimate  │   │        v                   │
 └────────────┼────────────────────────────┘   └──────────────┼──────────────┘   └────────────┼───────────────┘
              └───────────────────────────────────────────────┴───────────────────────────────┘
                                                              │
                                                              v
                                     ┌─────────────────────────────────────────┐
                                     │ L5: orchestration + API + report        │
                                     │ agents route models, collect evidence,  │
                                     │ build the risk score and the explanation│
                                     └─────────────────────────────────────────┘
```

Two kinds of model live in this picture, and it helps to keep them apart:

- **AI model** (Surya): learned from data, outputs images or probabilities.
- **Physics / empirical models** (ENLIL, EUHFORIA, DBEM, MSIS, IGRF, AP8): equations or lookup tables, outputs physical quantities.

The agents sit on top and only *choose and explain*. They never invent a number.

---

## 3. Layer 1 - Data we ingest

### 3.1 SDO (Solar Dynamics Observatory) - AIA and HMI

| | |
|---|---|
| What it is | NASA satellite watching the Sun since 2010. AIA takes EUV/UV images; HMI takes magnetic field and velocity maps. |
| Link | https://sdo.gsfc.nasa.gov/data/ - archive at JSOC: http://jsoc.stanford.edu |
| Format (raw) | **FITS** files, 4096x4096 pixels per image, one file per channel per time step |
| Format (what Surya uses) | **netCDF**, float32, shape `[13, 4096, 4096]`, one file per 12-minute cadence (~630 MB per file, ~257 TB total) |
| Input | nothing (it is an observation) |
| Output | 13 aligned channels: 8 AIA (94, 131, 171, 193, 211, 304, 335, 1600 A) + 5 HMI (line-of-sight B, Bx, By, Bz, line-of-sight velocity) |
| How we use it | input to Surya; also the "before" picture for the report |

Useful detail from the paper: Surya's data is 2010-2024, but training used 2011-2019. The saved preprocessed files are on Hugging Face as `nasa-ibm-ai4science/core-sdo`. For a hackathon, download the few hours around the chosen event instead of the whole archive.

### 3.2 Solar wind at L1 - DSCOVR / ACE (now SOLAR-1)

| | |
|---|---|
| What it is | Spacecraft ~1.5 million km sunward of Earth measuring the incoming solar wind before it hits us. |
| Link | https://www.spaceweather.gov/products/solar-wind - JSON/text service: https://services.swpc.noaa.gov/text/rtsw/data/ |
| Format | **JSON** (up to 7 days) and plain text; archive as **netCDF/CDF** at NOAA NCEI |
| Input | nothing |
| Output | magnetic field `bt, bx_gsm, by_gsm, bz_gsm` (nT), plasma `density` (p/cm3), `speed` (km/s), `temperature` (K) |
| How we use it | ground truth for "what actually arrived" vs what ENLIL predicted; also an input to drag and GIC models |

Note for 2026: DSCOVR is being retired and NOAA's real-time solar wind now comes from **SOLAR-1**, with ACE as backup. The data product and fields are the same, so code written against the JSON service keeps working. Historical events still use DSCOVR/ACE archives.

### 3.3 Historical solar wind and indices - OMNI

| | |
|---|---|
| What it is | NASA's merged hourly dataset (1963 to now) of near-Earth solar wind plus geomagnetic indices. This is the "clean table" version of 3.2. |
| Link | https://omniweb.gsfc.nasa.gov/html/ow_data.html |
| Format | **fixed-width ASCII**, one line per hour, 56 columns, fill values like `9999.9` |
| Key columns | field magnitude and GSE/GSM components, density, speed, temperature, Kp*10, Dst, AE, F10.7, proton fluxes |
| How we use it | replay a past event offline, no network needed; gives Kp/Dst for calibrating the risk engine |

### 3.4 GOES X-ray and particles

| | |
|---|---|
| What it is | NOAA geostationary satellites measuring X-rays (flare strength) and energetic particles. |
| Link | https://www.spaceweather.gov/products/goes-x-ray-flux - live JSON example: `https://services.swpc.noaa.gov/json/goes/primary/xrays-1-day.json` |
| Format | **JSON** (live), **netCDF** (archive at NCEI) |
| Output (JSON fields) | `time_tag`, `satellite`, `flux`, `observed_flux`, `electron_correction`, `energy` (`0.05-0.4nm` and `0.1-0.8nm`) |
| How we use it | flare labels (C/M/X class) to check Surya's flare probability; proton flux for radiation exposure |

### 3.5 CME catalogues - CDAW and DONKI

**CDAW SOHO/LASCO CME catalog** - https://cdaw.gsfc.nasa.gov/CME_list/

- Format: HTML monthly tables plus a text-only version; Version 2 is the default since May 2024.
- One row per CME: first appearance time, central position angle (CPA), sky-plane width, linear speed, second-order speed, acceleration, mass, kinetic energy, measurement angle, remarks. Halo CMEs are marked.
- Use: human-readable history and a sanity check on a CME's speed.

**DONKI (NASA CCMC)** - https://ccmc.gsfc.nasa.gov/tools/DONKI/ , API through https://api.nasa.gov

- Format: **JSON**, one object per event. This is the machine-friendly catalogue and the one to build on.
- Real example (one CME from 2024-05-08, trimmed):

```json
{
  "activityID": "2024-05-08T05:36:00-CME-001",
  "startTime": "2024-05-08T05:36Z",
  "sourceLocation": "S22W10",
  "activeRegionNum": 13664,
  "cmeAnalyses": [{
    "isMostAccurate": true,
    "time21_5": "2024-05-08T09:30Z",
    "latitude": -7.0, "longitude": 9.0, "halfAngle": 43.0,
    "speed": 870.0, "type": "C",
    "enlilList": [{
      "estimatedShockArrivalTime": "2024-05-10T12:14Z",
      "kp_90": 6, "kp_135": 7, "kp_180": 8,
      "impactList": [{"location": "STEREO A", "arrivalTime": "2024-05-10T07:28Z"}]
    }]
  }],
  "linkedEvents": [{"activityID": "2024-05-08T04:20:00-FLR-001"}]
}
```

- Use: this single JSON gives us CME speed, width, direction, the ENLIL arrival estimate, the Kp estimate, and the linked flare. For the hackathon it is the shortest path from "something erupted" to "here is the arrival window".

---

## 4. Layer 2 - Surya (the AI part)

| | |
|---|---|
| Full name | Surya: Foundation Model for Heliophysics (IBM Research + NASA, 2025) |
| Size | 366M parameters, spatiotemporal transformer with spectral gating and long-short attention |
| Paper | https://arxiv.org/abs/2508.14112 |
| Model weights | https://huggingface.co/nasa-ibm-ai4science/Surya-1.0 |
| Code | https://github.com/NASA-IMPACT/Surya (Apache-2.0) |
| Training data | https://huggingface.co/datasets/nasa-ibm-ai4science/core-sdo |
| Task-specific heads | `nasa-ibm-ai4science/solar_flares_surya`, `ar_segmentation_surya`, `solar_wind_surya`, `euv_spectra_surya` |
| Surya 2.0 (later, bigger) | https://arxiv.org/abs/2612.19091 - weights not publicly released, which is why the plan stays on 1.0 |

**Input**

- Two SDO frames, one hour apart, preprocessed to a common grid (0.6 arcsec/pixel, disk centred), normalized with a scaled signum-log transform.
- Tensor shape `[13, 2, 4096, 4096]` (13 channels x 2 times). At 16x16 patches this becomes 65,536 tokens.
- In practice: netCDF files from `core-sdo`, loaded by the repo's dataloader.

**Output**

- Next SDO frame(s): `[13, 4096, 4096]`, saved as `prediction.nc` by the easy-inference script.
- Through the fine-tuned heads: flare probability (up to 24 h ahead), active-region masks, L1 solar wind speed (4-day lead), EUV spectra (1343 bands, 5-35 nm).

**How we use it**

- Stage 1 evidence: "active region present, flare probability X, predicted EUV evolution".
- Its solar-wind head gives an independent check next to ENLIL.
- We do **not** ask Surya for CME direction or arrival time. It does not do that.

**Reality check**

- Full-resolution inference is heavy (the paper trains on 128 A100s; rollout tuning on 64). Budget an 80 GB-class GPU, or run the smallest useful slice (one event, short rollout) and say so honestly in the demo.
- Confirm the Hugging Face weights are downloadable without a gate before committing the team to this path. If they are not, the fallback is the task-specific heads plus the published paper results, clearly labelled.

---

## 5. Layer 3 - Propagation (the physics / empirical models)

This is the layer the user asked about: the "second layer" models are indeed open or openly-runnable mathematical/physics models.

### 5.1 WSA-ENLIL (primary choice for the hackathon)

| | |
|---|---|
| What it is | Two models chained. **WSA** is a semi-empirical model of the solar wind near the Sun, driven by ground-based GONG magnetograms. **ENLIL** is a 3-D magnetohydrodynamic (MHD) simulation of the solar wind from the Sun out past Earth. A CME is injected as a cone. |
| Link (docs + plots) | https://www.spaceweather.gov/products/wsa-enlil-solar-wind-prediction |
| Output files | https://nomads.ncep.noaa.gov/pub/data/nccf/com/wsa_enlil/prod/ |
| Format | **netCDF** (`.nc`) for 3-D output and time series; **FITS** for the WSA coronal input (`wsa.mrid00000000.gong_z.fits`, `wsa_vel_21.5rs_*_gong.fits`) |
| Example files seen in the live product directory | `wsa_enlil.mrid00000000.inputs.tar.gz`, `wsa_enlil.mrid00000000.suball.nc` (~131 MB) |
| Input | GONG synoptic magnetogram + CME cone parameters (time, speed, direction, width) |
| Output | 3-D grid of solar wind density, speed, temperature, magnetic field; plus a time series at Earth/L1 (`evo.l1.nc` in current versions) |
| How we use it | for the chosen event, take the archived run (NCEI / CCMC) and read the L1 time series: arrival time, speed, density, and the Kp estimate. We do **not** run ENLIL ourselves. |

The easiest machine-readable version is already in DONKI: each CME analysis carries `enlilList` with `estimatedShockArrivalTime`, `kp_90/135/180`, and per-body `impactList` (Earth, Mars, STEREO A, etc.). For the hackathon, start from DONKI and use the NOMADS/NCEI netCDF only if we need the actual time series.

### 5.2 EUHFORIA (open-source alternative)

| | |
|---|---|
| What it is | European MHD model (KU Leuven) of the corona + heliosphere with CME injection. Same family of physics as ENLIL, but the code is distributed to institutes and can be run by us. |
| Link | https://euhforia.com - CCMC hosted page: https://ccmc.gsfc.nasa.gov/models/EUHFORIA~1.0.4 - browser front end: https://euhforiaonline.com |
| Format | netCDF output; HPC run (Fortran/MPI) |
| Input | magnetogram, CME parameters, run settings |
| Output | 3-D MHD fields + time series at selected locations (Earth, Mars, spacecraft) |
| How we use it | not in the hackathon. Keep it as the "we could own the propagation step later" option, because we cannot run ENLIL ourselves. |

### 5.3 DBEM (Drag-Based Ensemble Model)

| | |
|---|---|
| What it is | A much simpler, fully open CME arrival model. A CME is a blob that gets pushed or slowed by the solar wind ("aerodynamic drag"). It runs many variants and gives a distribution of arrival times instead of one number. |
| Link | https://github.com/mdumbovic/DBEM (Python) |
| Input 1 | `INPUT/CME_input.csv` - one row per ensemble member: `ID`, CME start date & time, `lat`, `phi_CME` (Stonyhurst longitude), `omega` (half width), `v0` (initial speed) |
| Input 2 | `INPUT/model_input.txt` - `gamma`, `gamma_err` (drag), `wc`, `wc_err` (solar wind speed), `R0` (start distance), `htarget` (1 Mercury, 2 Venus, 3 Earth, 4 Mars, 5 STEREO A, 6 STEREO B) |
| Output | `OUTPUT/results.txt` (median arrival time, transit time, arrival speed + confidence intervals), `OUTPUT/ensemble_runs.txt` (every run), `OUTPUT/DBEM_results.pdf`, arrival probability printed to the terminal |
| How we use it | cross-check on ENLIL: if both agree on the window, we say so; if not, we widen the uncertainty. Also the cheapest way to show a Mars target (stretch goal). |

### 5.4 How the three fit together

```
DONKI CME (speed, width, direction) ──> WSA-ENLIL run ──> arrival window + L1 conditions + Kp
                                    └─> DBEM ──────────> arrival probability + window + speed
Surya solar-wind head ──────────────────────────────────> independent L1 speed estimate
                                    all three ────────> uncertainty band for stage 3
```

---

## 6. Layer 4 - The risk engine (asset specific)

This is where Sophon adds value. Each block is a small, well-documented model with a clear input and output.

### 6.1 Satellite drag and orbit decay (the hackathon focus)

**Step A - atmospheric density.** Use `pymsis` (Python wrapper of the NRLMSIS family).

| | |
|---|---|
| Link | https://github.com/SWxTREC/pymsis |
| Models | NRLMSISE-00, MSIS2.0, MSIS2.1 |
| Input | date/time array, longitude, latitude, altitude (km), optional F10.7, F10.7a, Ap, or `geomagnetic_activity=-1` for storm-time |
| Output | array `[ndates, nlons, nlats, nalts, 11]`; index 0 = **total mass density (kg/m3)**, the rest are species (He, O, N2, O2, Ar, N, H, ...) and temperature |
| How we use it | feed it the ENLIL storm-time conditions (speed, density proxy, Kp) at the satellite's altitude and get density up vs quiet time |

**Step B - drag force on the satellite.**

```
a_drag = 0.5 * rho * v^2 * Cd * (A / m)
```

- `rho` from pymsis (kg/m3)
- `v` relative speed, roughly the orbital speed (~7.6 km/s at 400 km)
- `Cd` drag coefficient, typically ~2.2
- `A/m` area-to-mass ratio, an asset property (e.g. m2/kg)

**Step C - orbit.** Use `python-sgp4` (https://github.com/brandon-rhodes/python-sgp4) for TLE propagation, or Skyfield (https://rhodesmill.org/skyfield/) / Orekit (https://www.orekit.org/) for a fuller propagator. Integrate the drag acceleration over an orbit to get semi-major-axis decay per day and the resulting lifetime reduction.

**Output for the API:** density ratio (storm / quiet), delta altitude per day, remaining lifetime estimate, and a simple low/medium/high exposure score.

> Example asset: 400 km, 51.6 deg inclination, A/m = 0.01 m2/kg. A 20% density increase at 400 km raises drag ~20%, which shows up as tens of metres of extra decay per day. That is the kind of number the demo should show, with the formula visible.

### 6.2 Radiation exposure

| | |
|---|---|
| Model | IRBEM-LIB (International Radiation Belt Environment Modeling) |
| Link | https://github.com/PRBEM/IRBEM (LGPL-3.0, Fortran with Python wrapper) |
| Input | time, spacecraft position (km), magnetic field model choice (IGRF internal + external models) |
| Output | magnetic coordinates (L*, B/B0, drift shell), plus trapped-belt fluxes from the AE8/AP8 models bundled with the library |
| How we use it | map the asset orbit into the belts, get proton/electron flux for the storm's field configuration, combine with GOES proton flux for solar energetic particles, and report a relative dose score |

### 6.3 Geomagnetically induced currents (GIC) for the grid

| | |
|---|---|
| Model | `geopulse` - unified GIC engine (Python, Apache-2.0, active 2026) |
| Link | https://github.com/shibaji7/geopulse |
| Also | `GIC_BAM` (bus admittance matrix method, GPL-3.0): https://github.com/smarsalvinade/GIC_BAM |
| Input | ground magnetic field time series (nT), earth conductivity structure, network/transformer data |
| Output | geoelectric field (V/km) and GIC per substation/line (A) |
| How we use it | for the utility story: turn the storm's dB/dt into a GIC estimate for a sample grid, and flag transformers above a threshold |

Simplified fallback if the network data is too much: plane-wave 1-D earth model, `E = dB/dt / sqrt(mu0 * sigma)`, then a single-node GIC proxy. Label it as a proxy.

### 6.4 Ionosphere / GNSS / HF radio

| | |
|---|---|
| Model | PyIRI - Python implementation of the International Reference Ionosphere |
| Link | https://github.com/victoriyaforsythe/PyIRI |
| Input | year, month, day, F10.7, solar and geomagnetic indices, global grid |
| Output | electron density and ionospheric parameters on the whole grid for the whole day |
| How we use it | TEC proxy for GNSS delay, and the basis for a critical frequency / HF absorption estimate. NOAA's D-RAP (https://www.spaceweather.gov/products/d-region-absorption-predictions-d-rap) is the reference product for HF absorption |

Keep this block "exposure only" in the hackathon. Do not claim a validated HF outage prediction.

---

## 7. Layer 5 - Orchestration, API, and the report

Nothing here predicts. Agents do four jobs:

1. **Route**: decide which models apply to this asset (satellite -> drag + radiation; grid -> GIC; aviation -> radiation + HF).
2. **Fill gaps**: pull the missing input (e.g. a TLE, an F10.7 value, the CME record).
3. **Correlate**: align everything on one UTC timeline, keep units and sources.
4. **Explain**: write the report with a citation for every number.

Suggested stack: FastAPI (https://fastapi.tiangolo.com) + a small orchestrator + a model registry JSON. Each model adapter has the same shape:

```python
{
  "model": "pymsis", "version": "0.x", "source": "https://github.com/SWxTREC/pymsis",
  "input": {"time": "...", "lat": 0, "lon": 0, "alt_km": 400, "kp": 5},
  "output": {"density_kg_m3": 3.1e-12},
  "units": {"density_kg_m3": "kg/m^3"},
  "uncertainty": {"density_kg_m3": "factor 2"}
}
```

The API contract from the proposal stays as is:

```
POST /api/v1/risk/assess
{
  "asset_type": "satellite",
  "orbit": {"altitude_km": 400, "inclination_deg": 51.6, "forecast_horizon_hours": 72}
}
```

and returns six blocks: `environmental_conditions`, `predicted_space_weather`, `asset_exposure`, `risk_assessment`, `uncertainty`, `evidence`.

Rules that keep it defensible:
- Every number carries `value`, `unit`, `source`, `timestamp`, `model_version`, `uncertainty`.
- The LLM writes prose only from the evidence block. It is not allowed to compute or invent a value.
- The report ends with the caveat: decision-support prototype, not an operational forecast.

---

## 8. Formats cheat sheet

| Format | Where it shows up | What to know |
|---|---|---|
| **FITS** | SDO raw images, GONG synoptic maps, WSA coronal output | Astronomy container: image + header. Read with `astropy.io.fits` / `sunpy`. |
| **netCDF** | Surya input/output, ENLIL output, GOES archive, EUHFORIA | Multi-dimensional arrays + named variables + units. Read with `xarray` / `netCDF4`. |
| **JSON** | SWPC real-time data, DONKI, our API | Nested key/value. Easy for the agent layer. |
| **CSV** | DBEM CME ensemble input | Plain table, header row. |
| **Fixed-width ASCII** | OMNI2 hourly | Column positions matter; fill values like `9999.9` mean missing. |
| **TLE** | Satellite orbit state | Two lines, read by `sgp4`/Skyfield. |
| **CDF** | Older space-physics archives | Use `cdflib` or `spacepy`. |

Unit traps to standardize early: nT (magnetic field), p/cm3 vs m-3 (density), km/s, nPa (pressure), K, kg/m3 (atmospheric density), A (GIC), V/km (geoelectric field).

---

## 9. Hackathon scope - one scenario, end to end

**Event choice.** Pick one Earth-directed CME that has (a) SDO coverage in Surya's test split (days 15-31 of a year, 2011-2019), (b) a DONKI CME record with an ENLIL run, and (c) OMNI data. The 2015-03-17 St Patrick's Day storm is a good candidate (Surya's own paper shows it), but verify the ENLIL archive for that date before committing. The May 2024 storm has excellent DONKI/ENLIL records but sits outside Surya's training era; that is fine for an "apply to new data" demo if the weights load, but weaker for validation.

**Steps**

1. **Ingest**: pull the SDO hours around the event from `core-sdo`; pull DONKI CME + linked flare; pull OMNI for the same day; pull the ENLIL L1 time series or the DONKI ENLIL estimate.
2. **Surya**: run easy inference on the event window -> `prediction.nc`; run the flare head -> probability; run the active-region head -> mask. Save all outputs with timestamps.
3. **Correlate**: match the Surya flare window to the DONKI flare/CME record. Show the timeline.
4. **Propagate**: read the ENLIL arrival window and Kp estimate; run DBEM with the DONKI CME speed/width/direction -> arrival probability and window. Combine: `arrival = [min, max]`, `confidence = f(spread)`.
5. **Asset risk**: for 3 sample satellites (different altitude / A/m), run pymsis with storm-time conditions -> density; compute drag -> decay per day; rank the satellites.
6. **Report**: one API call returns the six blocks; the agent writes a 1-page grounded report with an evidence list.
7. **Stretch**: add Mars as a target (DBEM supports it, ENLIL impact lists include Mars) to show location independence.

**Demo output** (exactly as the proposal says): CME arrival window, per-satellite exposure ranking, recommended action, confidence band, all from one API call.

---

## 10. Build order and team split (suggested)

| Order | Work | Owner | Why first |
|---|---|---|---|
| 1 | Event pick + data download scripts (SDO, DONKI, OMNI) | Data | everything depends on it |
| 2 | Surya inference works on one window | Solar ML | highest technical risk; do it early |
| 3 | ENLIL read + DBEM run, one combined arrival window | Propagation | gives the timeline |
| 4 | pymsis + drag calculation for one satellite | Risk | the core value number |
| 5 | API skeleton with the six blocks, fake-then-real values | Agents/API | lets the demo exist before the models are perfect |
| 6 | Grounded report + UI | Agents/Frontend | the thing the judges see |
| 7 | Radiation and GIC blocks, Mars target | stretch | only after 1-6 are solid |

---

## 11. Open questions to settle in the first hour

1. **Surya weights**: are `nasa-ibm-ai4science/Surya-1.0` and the task heads downloadable, and is there a GPU with enough memory? If not, what is the fallback?
2. **Event**: which date has SDO + DONKI ENLIL + OMNI all available?
3. **ENLIL data**: do we use the DONKI JSON estimate (easy) or the archived netCDF time series (more real)? Both if time allows.
4. **DONKI API key**: `DEMO_KEY` works but is rate-limited; get a free key at https://api.nasa.gov.
5. **MSIS licence**: MSIS2.x is not free for commercial use; NRLMSISE-00 is. Use NRLMSISE-00 for anything customer-facing.
6. **Asset numbers**: which sample satellites, with what A/m and Cd? Put them in a config file with sources.

---

## 12. All links in one place

**AI / solar**
- Surya paper: https://arxiv.org/abs/2508.14112
- Surya 2.0 paper: https://arxiv.org/abs/2612.19091
- Surya weights: https://huggingface.co/nasa-ibm-ai4science/Surya-1.0
- Surya code: https://github.com/NASA-IMPACT/Surya
- Surya data: https://huggingface.co/datasets/nasa-ibm-ai4science/core-sdo
- SDO data: https://sdo.gsfc.nasa.gov/data/ - JSOC: http://jsoc.stanford.edu
- SunPy: https://sunpy.org

**Real-time and historical space weather**
- SWPC solar wind: https://www.spaceweather.gov/products/solar-wind
- SWPC data service: https://services.swpc.noaa.gov/text/rtsw/data/
- OMNI: https://omniweb.gsfc.nasa.gov/html/ow_data.html
- GOES X-ray: https://www.spaceweather.gov/products/goes-x-ray-flux
- CDAW CME catalog: https://cdaw.gsfc.nasa.gov/CME_list/
- DONKI: https://ccmc.gsfc.nasa.gov/tools/DONKI/ - API key: https://api.nasa.gov

**Propagation**
- WSA-ENLIL: https://www.spaceweather.gov/products/wsa-enlil-solar-wind-prediction
- ENLIL files: https://nomads.ncep.noaa.gov/pub/data/nccf/com/wsa_enlil/prod/
- SWPC archive: https://www.ncei.noaa.gov/cloud-access/space-weather-portal
- EUHFORIA: https://euhforia.com - https://ccmc.gsfc.nasa.gov/models/EUHFORIA~1.0.4
- DBEM: https://github.com/mdumbovic/DBEM

**Asset risk**
- pymsis: https://github.com/SWxTREC/pymsis
- python-sgp4: https://github.com/brandon-rhodes/python-sgp4
- Skyfield: https://rhodesmill.org/skyfield/
- Orekit: https://www.orekit.org/
- IRBEM: https://github.com/PRBEM/IRBEM
- geopulse: https://github.com/shibaji7/geopulse
- GIC_BAM: https://github.com/smarsalvinade/GIC_BAM
- PyIRI: https://github.com/victoriyaforsythe/PyIRI
- D-RAP: https://www.spaceweather.gov/products/d-region-absorption-predictions-d-rap

**App**
- FastAPI: https://fastapi.tiangolo.com

---

## 13. Plain-words glossary

- **CME**: a billion-tonne cloud of magnetized plasma thrown off by the Sun.
- **Solar wind**: the constant stream of charged particles from the Sun.
- **L1**: the point ~1.5 million km toward the Sun where spacecraft measure the wind before it reaches Earth.
- **MHD**: magnetohydrodynamics - the equations that treat plasma as a conducting fluid. ENLIL and EUHFORIA solve them.
- **Flare class**: C, M, X, each 10x stronger than the last, from GOES X-ray flux.
- **Kp**: a 0-9 index of how disturbed Earth's magnetic field is. Roughly the "storm level".
- **Dst**: another storm index, in nT; more negative = stronger storm.
- **GIC**: current induced in power lines and pipelines by a changing magnetic field.
- **TEC**: total electron content of the ionosphere; drives GNSS error.
- **Ensemble**: running a model many times with slightly different inputs to get a spread instead of one answer.
- **Foundation model**: a large model pretrained on a lot of data, then adapted to several tasks.
