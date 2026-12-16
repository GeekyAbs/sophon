# Glossary

Every hard term in the proposal and the plan, explained for someone who knows software but not space physics.

How to read this: terms are grouped by theme, not alphabetically. If you only want the acronyms, jump to the [quick acronym table](#quick-acronym-table) at the end. Where a concept has a CS analogy, it is included - analogies are approximate, the definition is the real one.

---

## 1. Space weather basics

**Heliophysics** - The study of the Sun, the solar wind, and how they interact with planets and spacecraft. Literally "Sun physics". The domain Surya was built for.

**Space weather** - The conditions in near-Earth space driven by the Sun: radiation, magnetic storms, plasma clouds, particles. The "weather" of the space environment. It matters because it can damage satellites, disrupt GPS and radio, and induce currents in power grids.

**Solar wind** - The constant stream of charged particles (mostly protons and electrons) flowing out of the Sun at 300-800 km/s. Think of it as a continuous network stream from the Sun; disturbances are spikes on top of it.

**Plasma** - A gas so hot that electrons are stripped from atoms, making it electrically conductive. Because it conducts, it carries magnetic fields with it. The solar wind and CMEs are plasma.

**Corona** - The Sun's outer atmosphere, millions of degrees, visible during eclipses. The source region of the solar wind and CMEs.

**Photosphere** - The visible "surface" of the Sun. Sunspots and magnetic fields are measured here.

**Chromosphere** - A layer between photosphere and corona, seen in H-alpha and some UV channels (e.g. AIA 304).

**Coronal hole** - A darker, open-magnetic-field region of the corona. It is where fast solar wind escapes. High-speed streams from coronal holes can cause storms even without a CME.

**Active region (AR)** - A magnetically complex, bright area of the Sun, usually around sunspots, where flares and CMEs are born. They get numbered, e.g. AR 3664 was the monster region that produced the May 2024 storm. Surya has a head that segments these.

**Sunspot** - A cooler, darker patch on the photosphere with strong magnetic field. The visible marker of an active region.

**Solar cycle** - The ~11-year rise and fall of solar activity (sunspots, flares). Cycle 25 is the current one (peaking around 2024-2026). More activity = more events.

**Solar flare** - A sudden burst of electromagnetic radiation from an active region, from radio to X-rays. It reaches Earth in ~8 minutes. Ranked by peak X-ray brightness.

**Flare class** - A, B, C, M, X, each 10x stronger than the previous (with a 1-9 sub-scale, e.g. M8.6, X1.0). C = minor, M = medium, X = major. Defined from GOES 1-8 Angstrom X-ray flux: X class = 1e-4 W/m2.
- *CS analogy:* like severity levels SEV1-SEV5, but logarithmic.

**Coronal mass ejection (CME)** - A billion-tonne cloud of plasma and magnetic field hurled off the Sun, much slower than a flare (hours to days to reach Earth) and much more impactful for geomagnetic storms. Flare and CME often happen together but are different phenomena.

**Halo CME** - A CME seen as a full ring around the coronagraph occulting disk, meaning it is coming roughly toward (or away from) the observer. A halo in LASCO is a decent sign it may be Earth-directed, but not proof.

**ICME** - Interplanetary CME: the part of a CME that has reached from the Sun out into the solar wind. Usually followed by a **sheath** (compressed piled-up plasma behind the shock).

**Shock** - The compressed front of a fast CME plowing into slower solar wind, like a sonic boom in plasma. The shock arrival is what ENLIL predicts as "arrival time".

**Solar energetic particles (SEP)** - High-energy protons/electrons accelerated by flares and shocks. They arrive early (tens of minutes to hours), penetrate spacecraft and human tissue, and are a radiation hazard.

**EUV / UV** - Extreme ultraviolet / ultraviolet. EUV (e.g. 94, 131, 171, 193, 211, 304, 335 A) shows the corona at different temperatures; UV (1600 A) shows lower atmosphere. These are the SDO AIA channels Surya consumes.

**Irradiance / spectra** - How much light energy arrives at a given wavelength. Surya's EUV-spectra head predicts the 5-35 nm spectrum, which matters for the upper atmosphere heating.

**Magnetic field (B)** - Measured in tesla, but in space physics almost always **nT** (nanotesla, 1e-9 T). Earth's surface field is ~50,000 nT; solar wind is ~5 nT; storms can push it much higher.

**Magnetogram** - An image of the Sun's magnetic field. Line-of-sight magnetogram = one component (HMI `M`); vector magnetogram = all three components (HMI `Bx, By, Bz`).

**Open / closed magnetic field** - Closed loops trap plasma (active regions, coronal loops); open field lines let plasma escape (coronal holes, solar wind).

**Flux rope** - A twisted tube of magnetic field, often the core of a CME. "Flux rope and shock candidate" is a common CME description in catalogues.

**MHD (magnetohydrodynamics)** - The equations describing plasma as a conducting fluid coupled to a magnetic field: conservation of mass, momentum, energy + Maxwell's equations. ENLIL and EUHFORIA solve these numerically on a 3-D grid.
- *CS analogy:* a physics-based simulation (finite-volume solver) as opposed to a learned model.

**Cone model** - A simple geometric representation of a CME as a cone with a speed, direction (latitude/longitude), and half-angle, injected into an MHD model. Easy to compute from coronagraph images.

**Ensemble** - Running a model many times with slightly different inputs (speed, width, drag, solar wind) to get a distribution of outcomes instead of one number. DBEM is literally built around this.
- *CS analogy:* Monte Carlo over input uncertainty.

**Arrival window** - The time range in which a CME is likely to hit Earth, from the ensemble spread. Typically many hours wide.

---

## 2. Earth's magnetic environment and indices

**Magnetosphere** - The bubble carved out of the solar wind by Earth's magnetic field. When the solar wind's field is opposed to Earth's (southward Bz), energy enters efficiently and a storm happens.

**Geomagnetic storm** - The global disturbance of Earth's magnetic field when a CME hits. Ranked G1-G5 by NOAA. The G5 in May 2024 gave auroras at low latitudes.

**Bz (Bz GSM)** - The north-south component of the solar wind magnetic field in Geocentric Solar Magnetic coordinates. **Negative Bz (southward) is the key coupling driver** - it is the single most watched number in storm forecasting.

**GSE / GSM coordinates** - Two standard coordinate frames for field vectors. GSE: X points from Earth to Sun, Z north, Y completes. GSM: same but rotated so Z aligns with Earth's magnetic dipole. GSE is for raw data, GSM is for magnetospheric coupling. Components are `Bx, By, Bz`.

**Kp index** - A 0-9 index (in thirds: 0-, 0, 0+, ... 9) of how disturbed the geomagnetic field is over 3-hour intervals, from a network of observatories. Kp 5 = storm threshold (G1), Kp 7 = strong, Kp 9 = extreme. Stored as `Kp*10` (integer 0-90) in datasets.
- *CS analogy:* a normalized load metric, except it is global and 3-hourly.

**Ap** - Linearized Kp, in nT. `ap` (3-hourly) and `Ap` (daily average) are used as input to atmosphere models.

**Dst index** - Another storm index in nT, measuring the ring-current intensity; goes negative during storms (e.g. -412 nT in May 2024). More negative = stronger. Hourly. Derived from low-latitude magnetometers.
- *CS analogy:* another aggregate metric, like a smoothed max of the disturbance.

**AE / AL / AU** - Auroral electrojet indices (nT), measuring currents in the auroral zone: AE total, AL lower (westward) envelope, AU upper (eastward). Related to substorms.

**PCN** - Polar Cap North index, measuring the magnetic disturbance at Thule/Greenland. Sensitive to open flux.

**SYM-H** - A high-resolution (1-min) Dst-like index.

**NOAA scales** - R (radio blackout, from flares), S (solar radiation storm, from protons), G (geomagnetic storm, from CMEs), each 1-5. This is the vocabulary the public and insurers use.

**F10.7** - The 10.7 cm solar radio flux, a proxy for solar EUV activity. Used as input to atmosphere models (it heats the thermosphere) and as a solar-cycle indicator. Units 10^-22 W/m2/Hz.

**Aurora** - Light from particles precipitating into the upper atmosphere. A visible symptom, and a useful sanity check for the demo.

**Ionosphere** - The charged layer of the upper atmosphere (roughly 60-1000 km) that bends and delays radio signals. Affected by flares (sudden ionization) and storms.

**Thermosphere** - The neutral upper atmosphere above ~90 km, where LEO satellites fly (the ISS at ~400 km is in it). It expands when heated by EUV/geomagnetic energy, which increases drag.

**Exosphere** - The outermost, extremely thin part of the atmosphere.

---

## 3. Satellites, orbits, drag

**LEO / MEO / GEO** - Low Earth orbit (<~2000 km), medium (GPS ~20,000 km), geostationary (~35,786 km). Drag matters mostly in LEO.

**Inclination** - The angle between the orbit plane and the equator (0 deg = equatorial, 90 deg = polar, e.g. 51.6 deg for the ISS). Determines which latitudes a satellite visits, and therefore which active regions/auroral zones it is exposed to.

**Semi-major axis (a)** - Half the long axis of the orbit; essentially the orbit size. Drag removes orbital energy, so `a` shrinks and the orbit decays.

**Perigee / apogee** - Lowest / highest points of the orbit.

**TLE (Two-Line Element)** - A compact text format describing an orbit at an epoch. Two lines of numbers plus a name line. Consumed by SGP4.

**SGP4** - Standard Simplified General Perturbations model, the canonical propagator for TLEs (includes drag via a `B*` term). Libraries: `python-sgp4`, Skyfield.

**Atmospheric drag** - The force from hitting thin air at orbital speed: `a = 0.5 * rho * v^2 * Cd * A/m`.
- `rho` = atmospheric density (kg/m3), from a model like MSIS
- `v` = orbital speed (~7.6 km/s at 400 km)
- `Cd` = drag coefficient, ~2.2
- `A/m` = area-to-mass ratio (m2/kg), an asset property

**Ballistic coefficient** - `m / (Cd * A)`, the "how much drag a thing feels" number. Higher = less affected.

**Orbit decay / lifetime** - Cumulative drag lowers the orbit; without reboost a satellite re-enters early. During a storm, thermospheric density can jump by a factor of 2-10, which is exactly why drag is the hackathon risk focus.

**Spacecraft charging** - Buildup of electric charge on a spacecraft from the hot plasma environment, which can cause discharges and electronics damage. A separate hazard from radiation.

**Radiation belts (Van Allen belts)** - Trapped energetic electrons and protons held by Earth's field. Satellites crossing them accumulate dose. Models AP8/AE8 are the classic empirical maps.

**Dose** - Energy deposited per unit mass (Gray or rad). For electronics, usually quoted in krad(Si). We can only produce a *relative* dose score in a hackathon, not a validated absolute one.

---

## 4. The power grid and GIC

**GIC (geomagnetically induced current)** - A quasi-DC current induced in long conductors (power lines, pipelines, railways) by the changing geomagnetic field during a storm. It can saturate transformers, cause overheating, and trip protective relays.

**Geoelectric field (E)** - The electric field (V/km) induced at the Earth's surface by `dB/dt`. It is what couples the space environment to the grid.

**dB/dt** - Rate of change of the ground magnetic field (nT/s). The faster the field swings, the bigger the induced field. This is the input to GIC models.

**Earth conductivity / 1-D layered earth** - How easily induced currents flow in the ground. Modelled as layers of rock with different conductivities. Matters a lot for how much GIC a given `dB/dt` produces.

**Transformer** - The expensive piece of grid equipment that GIC can damage (half-cycle saturation, hot-spot heating, reactive power loss).

**Bus admittance matrix (BAM)** - A network representation of the power grid used to solve for GIC flows. `GIC_BAM` implements it.

---

## 5. Missions, instruments and data sources

**SDO (Solar Dynamics Observatory)** - NASA Sun-watching satellite (2010-). Carries AIA and HMI. Source of Surya's training data.

**AIA (Atmospheric Imaging Assembly)** - SDO instrument taking full-disk EUV/UV images at 4096x4096, every 12 s. The 8 channels Surya uses.

**HMI (Helioseismic and Magnetic Imager)** - SDO instrument producing magnetograms and Dopplergrams (magnetic field + velocity). The 5 channels Surya uses.

**JSOC** - Joint Science Operations Center, the archive for SDO AIA/HMI data. Data is organised in "series" like `aia.lev1_euv_12s`, `hmi.M_720s`.

**GOES** - NOAA's geostationary weather satellites, carrying space-weather instruments: X-ray sensors (XRS), particle detectors (SEISS), magnetometers, and SUVI (solar EUV imager). Flare class comes from GOES.

**SOHO / LASCO** - ESA/NASA solar observatory (1995-) carrying the LASCO coronagraphs (C2, C3), which block the Sun's disk to see CMEs. The CDAW catalogue is built from it.

**Coronagraph** - A telescope with an occulting disk that blocks the bright solar disk, letting the fainter corona and CMEs be seen.

**DSCOVR** - NOAA spacecraft at L1 measuring solar wind and magnetic field. Operational since 2016; being retired in the 2020s.

**ACE** - NASA Advanced Composition Explorer at L1, measuring magnetic field, plasma and energetic particles. Long-running backup.

**SOLAR-1** - The newer NOAA L1 solar wind monitor that took over real-time duties as DSCOVR retired (2026).

**L1 Lagrange point** - The gravitational balance point ~1.5 million km sunward of Earth. Spacecraft there see the solar wind 20-60 minutes before Earth does - the only real warning time.

**STEREO A/B** - NASA twin spacecraft in heliocentric orbits, giving side views of the Sun and CMEs. STEREO B was lost in 2014.

**Parker Solar Probe / Solar Orbiter** - Missions flying close to the Sun; useful for physics, not for the demo.

**GONG** - Global Oscillation Network Group, ground-based solar telescopes producing the magnetograms that drive WSA.

**SWPC** - NOAA Space Weather Prediction Center (Boulder). Publishes operational forecasts, WSA-ENLIL products, JSON data feeds and alerts.

**CCMC** - Community Coordinated Modeling Center (NASA Goddard). Runs research models on request, hosts DONKI, WSA-ENLIL, EUHFORIA.

**DONKI** - Database of Notifications, Knowledge and Information at CCMC: a machine-readable catalogue of CMEs, flares, SEPs, geomagnetic storms, with linked ENLIL runs. JSON REST API. *This is the single most useful data source for the hackathon.*

**CDAW CME catalog** - NASA's manual catalogue of every LASCO CME since 1996, with speed, width, angle, mass. Text/HTML.

**OMNI** - NASA's merged near-Earth solar wind + index dataset (hourly, 1963-now). The clean historical table.

**NCEI** - NOAA's National Centers for Environmental Information, the long-term archive for SWPC and GOES data.

**NOMADS** - NOAA operational data server where WSA-ENLIL output files are published.

---

## 6. Models and tools

**WSA (Wang-Sheeley-Arge)** - Semi-empirical coronal model: takes a magnetogram and computes the solar wind speed and field at the coronal base. The first half of WSA-ENLIL.

**ENLIL** - 3-D MHD heliospheric simulation (named after the Sumerian god of wind). Takes WSA output + CME cone parameters and predicts conditions out to Earth and beyond. Not open source for us to run; we consume its published runs.

**EUHFORIA** - European MHD model (coronal + heliospheric, CME-capable), developed at KU Leuven. Available to institutes and via CCMC/EUHFORIA Online. The open-source alternative to ENLIL.

**DBEM (Drag-Based Ensemble Model)** - Open Python model that treats a CME as a blob subject to aerodynamic drag from the solar wind, runs an ensemble over uncertain speed/width/drag/solar wind speed, and returns an arrival probability, time and speed distribution. Lightweight, fully open - ideal for the hackathon.

**DBM (Drag-Based Model)** - The single-run parent of DBEM.

**cone / CME cone parameters** - The input triplet (direction, half-angle, speed) used to inject a CME into ENLIL or EUHFORIA.

**MSIS / NRLMSISE-00 / MSIS2.x** - Empirical models of the neutral atmosphere: density and composition vs altitude, latitude, time, solar and geomagnetic activity. `pymsis` is the Python wrapper. Note: MSIS2 is not free for commercial use; NRLMSISE-00 is.

**IGRF** - International Geomagnetic Reference Field: the standard model of Earth's internal magnetic field. Used by IRBEM and orbit/attitude code.

**AP8 / AE8** - Classic empirical models of trapped proton (AP8) and electron (AE8) fluxes in the radiation belts. Bundled into IRBEM. Old but open.

**IRBEM** - Library for magnetic coordinates, drift shells, field models and radiation-belt models. Fortran core, Python/MATLAB/IDL wrappers.

**PyIRI / IRI** - International Reference Ionosphere: empirical electron-density model. PyIRI is a fast pure-Python global implementation.

**D-RAP** - D-Region Absorption Prediction: NOAA model of HF radio absorption from X-rays and protons.

**SGP4 / Skyfield / Orekit** - Orbit propagation libraries.

**geopulse / GIC_BAM** - Python tools for computing GIC in grounded networks from geomagnetic data and network models.

**PFSS** - Potential Field Source Surface: a simple model extrapolating the coronal magnetic field from photospheric magnetograms. Optional extra, useful for context.

---

## 7. The AI side

**Foundation model** - A large model pretrained on broad data, then adapted to many tasks. Surya is this for solar images.

**Pretext task** - The self-supervised task used during pretraining. For Surya: predict the next SDO image(s) from previous ones ("time advancement"). The model learns physics-ish representations without labels.

**Downstream task / head** - A specific task the pretrained model is adapted to (flare forecasting, active-region segmentation, solar wind, EUV spectra) via a small task-specific "head" or fine-tuning.

**Parameter** - A learned weight. Surya has 366 million.

**Transformer** - The attention-based architecture. Surya uses a spatiotemporal variant.

**Attention** - The mechanism that lets each token weigh information from other tokens. Surya uses short-range (local window) + long-range (low-rank global) attention to keep 65k tokens tractable.

**Spectral gating** - A Surya-specific block: FFT the tokens, multiply by learnable frequency weights, inverse FFT. It acts as a learned frequency filter and saves memory.

**Token / patch** - The model chops the 4096x4096 image into 16x16 patches, each embedded as a token; 65,536 tokens for 13x2 channels.

**Embedding** - The vector representation of each token.

**Pretraining / fine-tuning** - Train on the big unlabeled task first, then adapt to specific labeled tasks.

**LoRA (Low-Rank Adaptation)** - A parameter-efficient fine-tuning trick: freeze the base weights, learn small low-rank updates. Surya's downstream heads were trained this way.

**PEFT** - The general family of parameter-efficient fine-tuning methods (LoRA is one).

**Zero-shot** - Using the model on a task with no task-specific training. Surya's image forecasting is evaluated zero-shot.

**Inference** - Running a trained model forward. Full-resolution Surya inference is the expensive step for us.

**Rollout / autoregressive** - Feeding the model's own output back as input to predict further ahead (1h, 2h, ...). Like an autoregressive language model, but for images.

**MSE (mean squared error)** - The pretraining loss: squared difference between predicted and true pixels.

**Signum-log normalization** - `sign(x) * log(1 + |x|)`, applied before standard scaling to tame the huge dynamic range (quiet Sun vs flare). The paper scales values by 1e-2 first.

**Train/test split** - The paper trains on 2011-2019 and holds out days 15-31 of each year, with buffer days. If you demo an event in the test period, nobody can accuse you of leakage.

**Data leakage** - When test information sneaks into training. The reason for the buffer days and the year-based split.

**Baseline / persistence** - The dumb comparison. Persistence = "tomorrow equals today". Models must beat it.

**Metrics** - RMSE (error), IoU (segmentation overlap), TSS (true skill statistic, for yes/no forecasts like flares), MAPE (percentage error). Different tasks need different ones.

---

## 8. Statistics and uncertainty

**Uncertainty / confidence interval** - A range around an estimate. DBEM produces a distribution of arrival times; we quote the median plus a lower/upper bound (e.g. 5th-95th percentile).

**Quantile / percentile** - The value below which a fraction of the distribution lies. The 90th percentile is a pessimistic case.

**Spread** - The width of an ensemble distribution. Big spread = low confidence.

**Ensemble member** - One run of the ensemble with one set of inputs.

**Bias** - A systematic error (model always late, always overpredicts), as opposed to random noise.

**Proxy** - An indirect stand-in for the thing you actually want (e.g. F10.7 as a proxy for EUV heating, TEC as a proxy for GNSS delay). Always labelled as such.

**Fill value** - A sentinel number meaning "missing" in a dataset (`9999.9` in OMNI, `-1` in some JSON). Always check before averaging.
- *CS analogy:* `null`, but encoded as a magic number, which is why it silently poisons means if you forget.

---

## 9. Data formats and conventions

**FITS** - Flexible Image Transport System: the astronomy standard for images/arrays with a rich header. Used by SDO, GONG, WSA.
- *CS analogy:* a self-describing binary array + metadata header (like a numpy array plus a JSON header).

**netCDF** - Self-describing, typed, multi-dimensional array format with named variables and units. Used by Surya, ENLIL, GOES archives, EUHFORIA.
- *CS analogy:* HDF5's friendlier cousin; `xarray` is `pandas` for it.

**HDF5** - Hierarchical binary container. Some space data uses it; netCDF4 is built on it.

**CDF** - Common Data Format (NASA), older container for time series. Use `cdflib`.

**JSON** - Used by SWPC live feeds, DONKI, and our API.

**CSV** - DBEM inputs, simple tables.

**Fixed-width ASCII** - OMNI2: each column has a byte position, not a delimiter. Parse with a format string, not `split()`.

**TLE** - Two-line orbital element set (text).

**Cadence** - Time between samples (12 s AIA, 12 min HMI vector, 1 min GOES X-ray, 1 hour OMNI).

**Time tag / UTC** - All times are UTC, ISO-8601 like `2024-05-08T05:36Z`. Store timezone-aware, always.

**Data gap** - Missing intervals (instrument outage, downlink gap). Catalogues list them; check before concluding "no CME".

**Stonyhurst heliographic coordinates** - Longitude/latitude on the Sun as seen from Earth (the frame CME directions like `S22W10` use). Carrington coordinates rotate with the Sun and are used for synoptic maps.

**Heliocentric distance** - Distance from the Sun's centre in solar radii (Rs) or AU. "21.5 Rs" is where WSA outputs, "1 AU" is Earth.

**Solar radius (Rs)** - 695,700 km. A common unit in the inner heliosphere.

**AU** - Astronomical unit, 149.6 million km, the Sun-Earth distance.

**nT, p/cm3, km/s, nPa** - The working units: nanotesla (field), particles per cm3 (density), km/s (speed), nanopascal (pressure). Convert to SI once, at the boundary, and store units with every value.

---

## 10. App / engineering terms used in the plan

**REST API** - HTTP+JSON service interface. Our `POST /api/v1/risk/assess` contract.

**Orchestrator** - The component that decides which model to call in what order and assembles the results.

**Agent** - An LLM-driven component that can choose tools and write text. In Sophon, agents *orchestrate and explain*, they do not predict.

**Grounded generation** - Generating text only from retrieved, cited data, rather than from the model's memory. The rule that keeps the report defensible.

**Evidence block** - The structured record of every number's source, time, model version and uncertainty, attached to the API response.

**Risk score** - Our summarized exposure number (e.g. 0-100) built from the physical quantities. Must always come with its inputs and formula visible.

**Decision-support** - A tool that informs a human decision; explicitly not an operational forecast with safety responsibility.

---

## Quick acronym table

| Acronym | Expansion | One-liner |
|---|---|---|
| AIA | Atmospheric Imaging Assembly | SDO EUV/UV imager |
| HMI | Helioseismic and Magnetic Imager | SDO magnetograph |
| SDO | Solar Dynamics Observatory | NASA Sun satellite |
| CME | Coronal Mass Ejection | plasma cloud from the Sun |
| ICME | Interplanetary CME | CME in the solar wind |
| SEP | Solar Energetic Particle | high-energy protons/electrons |
| AR | Active Region | magnetically complex source area |
| MHD | Magnetohydrodynamics | plasma-as-fluid physics equations |
| WSA | Wang-Sheeley-Arge | coronal solar wind model |
| ENLIL | (Sumerian wind god) | 3-D MHD heliosphere model |
| EUHFORIA | EUropean Heliospheric FORecasting Information Asset | open MHD model |
| DBEM | Drag-Based Ensemble Model | open CME arrival ensemble |
| DBM | Drag-Based Model | single-run parent of DBEM |
| L1 | Lagrange point 1 | solar wind monitoring point |
| GIC | Geomagnetically Induced Current | grid current from storms |
| Kp | (geomagnetic index) | 0-9 storm index |
| Dst | Disturbance storm time | nT ring-current index |
| AE/AL/AU | Auroral Electrojet indices | auroral activity |
| F10.7 | 10.7 cm flux | solar activity/EUV proxy |
| TEC | Total Electron Content | ionospheric GNSS delay driver |
| HF | High Frequency | shortwave radio |
| GNSS | Global Navigation Satellite System | GPS et al. |
| LEO | Low Earth Orbit | where drag matters |
| TLE | Two-Line Element | orbit description |
| SGP4 | Simplified General Perturbations 4 | TLE propagator |
| GSE/GSM | Geocentric Solar Ecliptic/Magnetic | field coordinate frames |
| nT | nanotesla | magnetic field unit |
| MSIS | Mass Spectrometer Incoherent Scatter | atmosphere model family |
| IGRF | International Geomagnetic Reference Field | Earth field model |
| IRBEM | International Radiation Belt Environment Modeling | belt/coordinates library |
| IRI | International Reference Ionosphere | ionosphere model |
| DONKI | Database Of Notifications, Knowledge, Information | CCMC event catalogue |
| SWPC | Space Weather Prediction Center | NOAA operational center |
| CCMC | Community Coordinated Modeling Center | NASA model center |
| NCEI | National Centers for Environmental Information | NOAA archive |
| NOMADS | NOAA Operational Model Archive and Distribution System | model output server |
| GONG | Global Oscillation Network Group | ground magnetograms |
| LASCO | Large Angle and Spectrometric Coronagraph | SOHO coronagraphs |
| SOHO | Solar and Heliospheric Observatory | ESA/NASA solar observatory |
| GOES | Geostationary Operational Environmental Satellite | NOAA geostationary sats |
| DSCOVR | Deep Space Climate Observatory | L1 solar wind monitor |
| ACE | Advanced Composition Explorer | L1 solar wind monitor |
| LoRA | Low-Rank Adaptation | cheap fine-tuning |
| PEFT | Parameter-Efficient Fine-Tuning | family containing LoRA |
| MSE | Mean Squared Error | training loss |
| RMSE | Root Mean Squared Error | error metric |
| IoU | Intersection over Union | segmentation metric |
| TSS | True Skill Statistic | binary forecast metric |
| MAPE | Mean Absolute Percentage Error | relative error metric |
| FITS | Flexible Image Transport System | astronomy image format |
| CDF | Common Data Format | NASA array format |
