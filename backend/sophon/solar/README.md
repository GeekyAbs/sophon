# Surya precompute runbook

Stage 1 does **not** run Surya in the request path. A GPU/Colab run produces one
compact, schema-validated bundle for the replay event, committed under:

```text
backend/data/surya_precomputed/2024-05-10/
├── manifest.json
├── flare_forecast.json
├── active_regions.json
├── solar_wind_l1.json
└── preview_aia171.png
```

The bundle target is **under 5 MB**. Never commit model weights (`.pt` / `.pth`), raw
SDO NetCDF files (`.nc`), or `prediction.nc`; `.gitignore` excludes them.

## Bundle contract and provenance

`backend/sophon/solar/precompute.py` owns the manifest/artifact contract and the
`sophon.solar.precompute.validate_bundle` validator. The bundle schemas are:

- `flare_forecast.json` — 24 hourly probabilities (`mClassProb`, `xClassProb`), 0–1,
  with an `uncertainty` note.
- `active_regions.json` — non-empty list of active regions (`id`, `sizeUhem`,
  `magClass`, `mProb`, `xProb`, `diskXPct`, `diskYPct`, optional `maskPath`).
- `solar_wind_l1.json` — 96 hourly points with `median`, `p10`, `p90` band and
  `unit: "km/s"`, plus an `uncertainty` note.
- `manifest.json` — `eventId`, `model`, `modelVersion`, `generationMode`,
  `outOfSample`, `generatedAt`, `inputTimestamps`, `sourceUrls`, `headStatus`,
  `caveats`, optional `previewFile`.

`manifest.headStatus` records per-output honesty (`official_head`,
`fallback_proxy`, or `mock`) so downstream consumers can see which values came
from an official checkpoint and which are documented proxies.

## 1. CPU dry-run / mock validation

Use this locally or in CI to exercise the bundle contract without a GPU or network:

```bash
cd backend
.venv/bin/python -m sophon.solar.precompute \
  --dry-run --event-id 2024-05-10 \
  --output-dir /tmp/opencode/surya_precompute_dry_run
```

The dry-run writes deterministic synthetic artifacts and marks
`generationMode: "mock"`, `headStatus[*].status: "mock"`, and explicit caveats. It
is **never** real Surya inference. It refuses to overwrite an existing non-mock
bundle unless `--force` is passed.

Run the backend checks:

```bash
just ci
```

## 2. Real GPU/Colab precompute (event `2024-05-10`)

Use the standalone GPU pipeline script
[`scripts/surya_precompute_gpu.py`](../../../scripts/surya_precompute_gpu.py).
On a GPU machine or in Google Colab with a **T4 GPU or better**:

```bash
python scripts/surya_precompute_gpu.py
```

In Colab, upload the script (or clone the repo at this branch/PR) and run the same
command. The script installs its own Python dependencies; pass `--skip-install` if
they are already present. It accepts `--work-dir PATH` for scratch downloads and
`--no-download` to skip the Colab download call while still writing the zip.

The script:

1. Clones `NASA-IMPACT/Surya` pinned at commit
   `78b827e4c9e01343210d4c896d6e915c0e03003e`.
2. Downloads pinned HF checkpoints/config/scalers:
   - base `nasa-ibm-ai4science/Surya-1.0` (`surya.366m.v1.pt`,
     `config.yaml`, `scalers.yaml`),
   - task heads `solar_flares_surya`, `ar_segmentation_surya`,
     `solar_wind_surya`.
3. Downloads the required hourly SDO frames from the public S3 bucket
   `nasa-surya-bench` (`https://nasa-surya-bench.s3.amazonaws.com/YYYY/MM/YYYYMMDD_HHMM.nc`).
   29 frames / ~13 GB are needed; total disk use is about 20 GB.
4. Runs the real base Surya 1.0 one-step forecast at `2024-05-10T00:00Z` and renders
   `preview_aia171.png`.
5. Runs the real task heads and writes the bundle:
   - **Flare:** official `solar_flares_surya` binary M1.0+ head at 24 hourly
     reference times (`2024-05-10T00:00Z`–`23:00Z`). The public head has only one
     binary M1.0+ logit, so `xClassProb` is a conservative upper-bound proxy equal
     to `mClassProb`; this is marked `fallback_proxy` and in `caveats`.
   - **Active regions:** official `ar_segmentation_surya` mask at
     `2024-05-10T00:00Z`; regions come from connected components of the binary
     mask. `magClass` is `unclassified`, `sizeUhem` is a pixel-fraction proxy, and
     per-region `mProb`/`xProb` copy the disk-wide flare proxy at that time because
     the public head provides no per-region probabilities/classes. Marked
     `fallback_proxy` and in `caveats`.
   - **Solar wind:** official `solar_wind_surya` 4-day-lead head at daily input
     cadence `2024-05-06..10T00:00Z` (targets `2024-05-10..14`), unnormalized with
     the **training-split** constants `min=240 km/s`, `ptp=560 km/s` (not the
     upstream infer config's validation-split constants). The five daily outputs
     are linearly interpolated to 96 hourly points; `p10`/`p90` are heuristic
     `±15%` bounds, not calibrated uncertainty. Marked `fallback_proxy` and in
     `caveats`.
6. Flags `outOfSample: true` and documents that `2024-05-10` lies outside Surya's
   2011–2019 training era. Upstream config dtypes are preserved on bfloat16-capable
   GPUs; on T4-class GPUs the script uses float16 autocast and casts the AR head
   from bfloat16 to float16.
7. Validates the bundle locally, zips `2024-05-10/`, and calls
   `google.colab.files.download()` after the run finishes (unless `--no-download`).

Expected bundle size is under 5 MB (mostly `preview_aia171.png`; JSON files are
small). Keep the Colab runtime alive until the zip download completes.

### Committing the downloaded bundle

1. Unzip `surya_precomputed_2024-05-10.zip`.
2. Copy the `2024-05-10/` directory to `backend/data/surya_precomputed/2024-05-10/`.
3. Validate from the backend environment:

```bash
cd backend
.venv/bin/python - <<'PY'
from pathlib import Path
from sophon.solar.precompute import validate_bundle

manifest = validate_bundle(Path("data/surya_precomputed/2024-05-10"))
print(manifest.event_id, manifest.generation_mode, manifest.out_of_sample)
PY
```

4. Confirm the committed folder has only the five compact bundle files and no
   `.nc`, `.pt`, `.pth`, or `prediction.nc` artifacts. Run `just ci` and commit.

## 3. Loading the bundle into Stage 1

`sophon.solar.loader` reads the committed bundle through the `SolarProvider`
seam. The default `PrecomputedSolarProvider` validates the artifacts, aligns the
UTC series, propagates provenance/caveats, and emits the Stage 1 output plus
`EvidenceRecord` entries:

```python
from datetime import UTC, datetime

from sophon.solar.loader import run_solar_stage

output, evidence = run_solar_stage(
    "2024-05-10",
    datetime(2024, 5, 10, 0, 0, tzinfo=UTC),
    run_id="run-2024-05-10",
)
```

A future live inference provider implements the same `SolarProvider` protocol
and can be passed through `provider=` without changing the orchestrator. The
request path must not run the GPU precompute script or any Surya inference.

## Scope and follow-up

This runbook covers precompute generation and the compact event bundle (#5, #6),
plus loading the bundle into the Stage 1 request path and emitting evidence
records (#7).
