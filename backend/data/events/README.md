# Offline event fixtures

The benchmark event is **`2024-05-10`** — the G5 Mother's Day geomagnetic storm.

- **UTC window:** `2024-05-07T00:00Z` to `2024-05-13T00:00Z`
- **Primary CME:** `2024-05-08T05:36:00-CME-001`
- **ENLIL estimated shock arrival:** `2024-05-10T12:14Z`

The 2024-05-10 event sits outside Surya's 2011–2019 training era, so Surya
outputs for it must be labelled `out_of_sample` and documented honestly in the
precompute manifest.

## Layout

Fixtures live under `backend/data/events/<event_id>/<source>/<file>` and carry
provenance (source URL, capture timestamp, and unit) with every parsed record.
Adapters should read these deterministically when `OFFLINE_REPLAY=1` and never
make live network calls in tests.

Planned fixture folders: `donki/`, `goes/`, `swpc/`, `omni/`, `tle/`, and small
`core-sdo` metadata JSON. Keep bulky raw archives (full netCDF / weights) out of
git; the Surya precomputed bundle lives separately under
`backend/data/surya_precomputed/2024-05-10/`.
