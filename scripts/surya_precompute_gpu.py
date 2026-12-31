#!/usr/bin/env python3
"""Run real Surya 1.0 GPU inference and write the compact 2024-05-10 bundle.

This is the operational GPU/Colab path for Stage 1 precompute. It is never
imported by the request path. Run it on a T4-class or better GPU (roughly 16 GB
VRAM and 20 GB free disk). It downloads pinned Surya checkpoints and SDO frames,
runs the base model and public task heads, writes and validates the compact
bundle, then zips it for download.

The public task heads do not expose every value in Sophon's bundle contract
directly. The script runs each official head where possible and explicitly marks
derived/proxy values in ``manifest.json`` (``headStatus`` + ``caveats``) rather
than presenting them as official head outputs.

Usage::

    python scripts/surya_precompute_gpu.py
    python scripts/surya_precompute_gpu.py --work-dir /content/sophon_surya_precompute
"""

from __future__ import annotations

import argparse
import contextlib
import gc
import hashlib
import importlib.util
import json
import math
import random
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

EVENT_ID = "2024-05-10"
SURYA_COMMIT = "78b827e4c9e01343210d4c896d6e915c0e03003e"

HF_BASE_REPO = "nasa-ibm-ai4science/Surya-1.0"
HF_BASE_REVISION = "5cc4b5386d5f78fda3896b1389589d4e173bf212"
FLARE_REPO = "nasa-ibm-ai4science/solar_flares_surya"
FLARE_REVISION = "ec7c42ab22fbf126c4bfffadb420f6e45a669832"
AR_REPO = "nasa-ibm-ai4science/ar_segmentation_surya"
AR_REVISION = "73a6de53c4bea812f7bc2ac29b9351ae2f2fe5fe"
WIND_REPO = "nasa-ibm-ai4science/solar_wind_surya"
WIND_REVISION = "6ac4aa79a96f8785a1ab300842d13727e52b58a5"

# Training-split constants from nasa-ibm-ai4science/Surya-bench-solarwind
# (train.csv V min=240 km/s, max=800 km/s). Upstream config_infer.yaml points at
# validation.csv, whose min/max differ.
WIND_TRAIN_MIN = 240.0
WIND_TRAIN_MAX = 800.0
WIND_TRAIN_PTP = WIND_TRAIN_MAX - WIND_TRAIN_MIN

PACKAGES = [
    "einops",
    "timm",
    "peft",
    "h5py",
    "hdf5plugin",
    "pyyaml",
    "matplotlib",
    "scipy",
    "huggingface_hub",
    "requests",
]

EVENT_START = datetime(2024, 5, 10, 0, 0, tzinfo=UTC)
FLARE_REF_TIMES = [EVENT_START + timedelta(hours=hour) for hour in range(24)]
WIND_INPUT_TIMES = [
    datetime(2024, 5, 6, 0, 0, tzinfo=UTC) + timedelta(days=day) for day in range(5)
]
BASE_INPUT_TIMES = [EVENT_START - timedelta(hours=1), EVENT_START]
ALL_FRAME_TIMES = sorted(set(FLARE_REF_TIMES + WIND_INPUT_TIMES + BASE_INPUT_TIMES))


@dataclass(frozen=True)
class PipelinePaths:
    work_dir: Path
    data_dir: Path
    assets_dir: Path
    output_root: Path
    output_dir: Path
    surya_dir: Path
    zip_path: Path


@dataclass(frozen=True)
class AssetBundle:
    base_config: Path
    base_scalers: Path
    base_weights: Path
    flare_weights: Path
    ar_weights: Path
    wind_weights: Path
    model_cfg: dict[str, Any]
    scalers_cfg: dict[str, Any]
    channels: list[str]
    flare_cfg: dict[str, Any]
    ar_cfg: dict[str, Any]
    wind_cfg: dict[str, Any]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\nUsage::")[0])
    parser.add_argument(
        "--work-dir",
        type=Path,
        default=None,
        help="Scratch/work directory (default: /content/sophon_surya_precompute in "
        "Colab, otherwise ./sophon_surya_precompute).",
    )
    parser.add_argument(
        "--skip-install",
        action="store_true",
        help="Skip pip-installing the Python dependencies (useful if already installed).",
    )
    parser.add_argument(
        "--no-download",
        action="store_true",
        help="Only write the zip and print its path; do not call google.colab.files.download.",
    )
    return parser.parse_args(argv)


def run(cmd: list[str | Path], **kwargs: Any) -> None:
    print("+", " ".join(str(part) for part in cmd), flush=True)
    subprocess.run([str(part) for part in cmd], check=True, **kwargs)


def build_paths(work_dir: Path) -> PipelinePaths:
    work_dir = work_dir.resolve()
    data_dir = work_dir / "data"
    assets_dir = work_dir / "assets"
    output_root = work_dir / "out"
    surya_dir = work_dir / "Surya"
    for directory in (work_dir, data_dir, assets_dir, output_root, surya_dir.parent):
        directory.mkdir(parents=True, exist_ok=True)
    return PipelinePaths(
        work_dir=work_dir,
        data_dir=data_dir,
        assets_dir=assets_dir,
        output_root=output_root,
        output_dir=output_root / EVENT_ID,
        surya_dir=surya_dir,
        zip_path=work_dir / f"surya_precomputed_{EVENT_ID}.zip",
    )


def install_packages() -> None:
    run([sys.executable, "-m", "pip", "install", "-q", *PACKAGES])


def prepare_surya_checkout(surya_dir: Path) -> None:
    if not (surya_dir / ".git").exists():
        run(
            [
                "git",
                "clone",
                "-q",
                "https://github.com/NASA-IMPACT/Surya.git",
                surya_dir,
            ]
        )
    try:
        run(["git", "-C", surya_dir, "checkout", "-q", SURYA_COMMIT])
    except subprocess.CalledProcessError:
        run(["git", "-C", surya_dir, "fetch", "-q", "origin"])
        run(["git", "-C", surya_dir, "checkout", "-q", SURYA_COMMIT])
    if str(surya_dir) not in sys.path:
        sys.path.insert(0, str(surya_dir))


def download_assets(assets_dir: Path) -> AssetBundle:
    import torch
    import yaml
    from huggingface_hub import hf_hub_download

    def download_asset(repo_id: str, filename: str, revision: str, local_subdir: str) -> Path:
        path = Path(
            hf_hub_download(
                repo_id=repo_id,
                filename=filename,
                revision=revision,
                local_dir=str(assets_dir / local_subdir),
            )
        )
        print(
            f"Asset: {repo_id}@{revision[:12]}/{filename} -> {path} "
            f"({path.stat().st_size / 1e6:.0f} MB)"
        )
        return path

    base_config = download_asset(HF_BASE_REPO, "config.yaml", HF_BASE_REVISION, "base")
    base_scalers = download_asset(HF_BASE_REPO, "scalers.yaml", HF_BASE_REVISION, "base")
    base_weights = download_asset(HF_BASE_REPO, "surya.366m.v1.pt", HF_BASE_REVISION, "base")
    flare_weights = download_asset(FLARE_REPO, "solar_flare_weights.pth", FLARE_REVISION, "flare")
    ar_weights = download_asset(AR_REPO, "ar_segmentation_weights.pth", AR_REVISION, "ar")
    wind_weights = download_asset(WIND_REPO, "solar_wind_weights.pth", WIND_REVISION, "wind")

    model_cfg = yaml.safe_load(base_config.read_text())
    scalers_cfg = yaml.safe_load(base_scalers.read_text())
    channels = list(model_cfg["data"]["sdo_channels"])
    assert len(channels) == 13, channels

    def load_yaml(path: Path) -> dict[str, Any]:
        return yaml.safe_load(path.read_text())

    surya_dir = assets_dir.parent / "Surya"
    flare_cfg = load_yaml(
        surya_dir / "downstream_examples/solar_flare_forcasting/config_infer.yaml"
    )
    ar_cfg = load_yaml(surya_dir / "downstream_examples/ar_segmentation/config_infer.yaml")
    wind_cfg = load_yaml(surya_dir / "downstream_examples/solar_wind_forcasting/config_infer.yaml")

    dtype_map = {
        "float16": torch.float16,
        "bfloat16": torch.bfloat16,
        "float32": torch.float32,
    }
    for cfg in (flare_cfg, ar_cfg, wind_cfg):
        cfg["dtype"] = dtype_map[cfg["dtype"]]
        cfg["data"]["scalers"] = scalers_cfg
        assert cfg["data"]["channels"] == channels, cfg["job_id"]
    for cfg in (flare_cfg, wind_cfg):
        cfg["pretrained_path"] = str(base_weights)

    print("Base channels:", channels)
    print("Head configs loaded and patched with local scaler/pretrained paths.")
    return AssetBundle(
        base_config=base_config,
        base_scalers=base_scalers,
        base_weights=base_weights,
        flare_weights=flare_weights,
        ar_weights=ar_weights,
        wind_weights=wind_weights,
        model_cfg=model_cfg,
        scalers_cfg=scalers_cfg,
        channels=channels,
        flare_cfg=flare_cfg,
        ar_cfg=ar_cfg,
        wind_cfg=wind_cfg,
    )


def download_frames(data_dir: Path, frame_times: list[datetime]) -> None:
    import requests

    def frame_path(when: datetime) -> Path:
        return data_dir / f"{when:%Y%m%d_%H%M}.nc"

    def frame_url(when: datetime) -> str:
        return f"https://nasa-surya-bench.s3.amazonaws.com/{when:%Y/%m}/{when:%Y%m%d_%H%M}.nc"

    def remote_size(url: str) -> int:
        request = urllib.request.Request(url, method="HEAD")
        with urllib.request.urlopen(request, timeout=60) as response:
            return int(response.headers.get("Content-Length", "0"))

    def download_frame(when: datetime) -> Path:
        destination = frame_path(when)
        url = frame_url(when)
        expected = remote_size(url)
        if destination.exists() and destination.stat().st_size == expected:
            return destination
        partial = destination.with_suffix(".nc.part")
        for attempt in range(1, 4):
            try:
                started = time.time()
                with requests.get(url, stream=True, timeout=300) as response:
                    response.raise_for_status()
                    with open(partial, "wb") as handle:
                        for chunk in response.iter_content(chunk_size=8 * 1024 * 1024):
                            if chunk:
                                handle.write(chunk)
                actual = partial.stat().st_size
                if expected and actual != expected:
                    raise OSError(f"size mismatch: got {actual}, expected {expected}")
                partial.replace(destination)
                print(
                    f"  {destination.name}: {actual / 1e6:.0f} MB in {time.time() - started:.1f}s",
                    flush=True,
                )
                return destination
            except Exception as exc:
                print(f"  retry {attempt}/3 {destination.name}: {exc}", flush=True)
                if partial.exists():
                    partial.unlink()
                time.sleep(2 * attempt)
        raise RuntimeError(f"Failed to download {url}")

    print(f"Downloading/verifying {len(frame_times)} SDO frames from S3...")
    for timestamp in frame_times:
        download_frame(timestamp)
    total_downloaded = sum(frame_path(ts).stat().st_size for ts in frame_times)
    print(f"All {len(frame_times)} SDO frames present ({total_downloaded / 1e9:.2f} GB).")


def load_torch_file(path: Path, *, weights_only: bool = True) -> Any:
    import torch

    try:
        return torch.load(path, map_location="cpu", weights_only=weights_only)
    except Exception:
        return torch.load(path, map_location="cpu", weights_only=False)


def load_normalized_frame(when: datetime, data_dir: Path, asset: AssetBundle) -> Any:
    import h5py
    import hdf5plugin  # noqa: F401  # must be imported before h5py
    import numpy as np

    path = data_dir / f"{when:%Y%m%d_%H%M}.nc"
    output = np.empty((len(asset.channels), 4096, 4096), dtype=np.float32)
    with h5py.File(path, "r") as handle:
        missing = [channel for channel in asset.channels if channel not in handle]
        if missing:
            raise KeyError(f"{path.name} missing channels: {missing}")
        for index, channel in enumerate(asset.channels):
            data = np.asarray(handle[channel][...], dtype=np.float32)
            data = np.squeeze(data)
            if data.shape != (4096, 4096):
                raise ValueError(f"{path.name}:{channel} shape {data.shape}")
            np.nan_to_num(data, copy=False, nan=0.0, posinf=0.0, neginf=0.0)
            scaler = asset.scalers_cfg[channel]
            scale = float(scaler["sl_scale_factor"])
            mean = float(scaler["mean"])
            std = float(scaler["std"])
            epsilon = float(scaler.get("epsilon", 1e-8))
            data *= np.float32(scale)
            data = np.sign(data) * np.log1p(np.abs(data))
            data -= np.float32(mean)
            data /= np.float32(std + epsilon)
            output[index] = data
    return output


def resolve_compute_dtype(configured_dtype: Any) -> Any:
    """Pick a runtime dtype compatible with the attached GPU.

    Upstream configs use float32 for the flare/wind heads and bfloat16 for the
    AR head. Colab T4 GPUs lack native bfloat16 support, so fall back to
    float16 autocast there while preserving upstream choices on Ampere+ GPUs.
    """

    import torch

    if configured_dtype is torch.bfloat16:
        return torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    if configured_dtype is torch.float32:
        return torch.float32 if torch.cuda.is_bf16_supported() else torch.float16
    return configured_dtype


def forward_frames(
    model: Any,
    frames_np: list[Any],
    dt_hours: list[float],
    device: Any,
    autocast_dtype: Any | None = None,
) -> Any:
    import numpy as np
    import torch

    if len(frames_np) != len(dt_hours):
        raise ValueError("frames and time_delta_input lengths must match")
    if autocast_dtype is None:
        autocast_dtype = resolve_compute_dtype(torch.float32)
    stacked = np.stack(frames_np, axis=1)  # C, T, H, W
    x = torch.from_numpy(stacked).unsqueeze(0).to(device)
    del stacked
    batch = {
        "ts": x,
        "time_delta_input": torch.tensor([dt_hours], dtype=torch.float32, device=device),
    }
    autocast_context = (
        contextlib.nullcontext()
        if autocast_dtype is torch.float32
        else torch.amp.autocast("cuda", dtype=autocast_dtype)
    )
    with torch.no_grad(), autocast_context:
        output = model(batch)
    if isinstance(output, dict):
        output = output.get("forecast", next(iter(output.values())))
    result = output.detach().float().cpu()
    del x, batch
    return result


def load_base_model(asset: AssetBundle, device: Any) -> Any:
    import inspect

    from surya.models.helio_spectformer import HelioSpectFormer

    cfg_section = asset.model_cfg.get("model", asset.model_cfg)
    init_params = inspect.signature(HelioSpectFormer.__init__).parameters
    valid_kwargs = {key: value for key, value in cfg_section.items() if key in init_params}
    if "in_chans" in init_params and "in_chans" not in valid_kwargs:
        valid_kwargs["in_chans"] = len(asset.channels)
    if "time_embedding" in init_params and "time_embedding" not in valid_kwargs:
        valid_kwargs["time_embedding"] = {"type": "linear", "time_dim": 2}
    model = HelioSpectFormer(**valid_kwargs)
    state = load_torch_file(asset.base_weights, weights_only=True)
    if isinstance(state, dict):
        for key in ("state_dict", "model"):
            if key in state and isinstance(state[key], dict):
                state = state[key]
                break
    state = {key.replace("module.", ""): value for key, value in state.items()}
    missing, unexpected = model.load_state_dict(state, strict=False)
    del state
    if missing or unexpected:
        raise RuntimeError(
            f"Base Surya state_dict mismatch: missing={missing[:5]}, unexpected={unexpected[:5]}"
        )
    model = model.to(device).eval()
    gc.collect()
    return model


def run_base_preview(paths: PipelinePaths, asset: AssetBundle, device: Any) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    import torch

    def denormalize_channel(data: Any, scaler_entry: dict[str, Any]) -> Any:
        mean = float(scaler_entry["mean"])
        std = float(scaler_entry["std"])
        epsilon = float(scaler_entry.get("epsilon", 1e-8))
        scale = float(scaler_entry["sl_scale_factor"])
        restored = data.astype(np.float32, copy=True) * (std + epsilon) + mean
        restored = np.sign(restored) * np.expm1(np.abs(restored))
        return (restored / scale).astype(np.float32, copy=False)

    base_model = load_base_model(asset, device)
    base_frames = [
        load_normalized_frame(EVENT_START - timedelta(hours=1), paths.data_dir, asset),
        load_normalized_frame(EVENT_START, paths.data_dir, asset),
    ]
    base_out = forward_frames(
        base_model,
        base_frames,
        [1.0, 0.0],
        device,
        resolve_compute_dtype(torch.float32),
    )
    del base_model, base_frames
    gc.collect()
    torch.cuda.empty_cache()

    if tuple(base_out.shape) != (1, len(asset.channels), 4096, 4096):
        raise RuntimeError(f"Unexpected base forecast shape: {tuple(base_out.shape)}")
    base_pred_norm = base_out[0].numpy()
    del base_out
    if not np.isfinite(base_pred_norm).all():
        raise RuntimeError("Base Surya forecast contains non-finite values")
    aia171_index = asset.channels.index("aia171")
    aia171_forecast = denormalize_channel(base_pred_norm[aia171_index], asset.scalers_cfg["aia171"])
    del base_pred_norm

    preview_small = aia171_forecast[::8, ::8]
    del aia171_forecast
    np.nan_to_num(preview_small, copy=False, nan=0.0, posinf=0.0, neginf=0.0)
    vmax = float(np.percentile(preview_small, 99.5))
    if not np.isfinite(vmax) or vmax <= 0:
        vmax = 1.0
    preview_path = paths.output_dir / "preview_aia171.png"
    plt.imsave(
        preview_path,
        preview_small,
        cmap="afmhot",
        vmin=0.0,
        vmax=vmax,
        origin="lower",
    )
    del preview_small
    print(
        f"Base Surya 1.0 one-hour-ahead forecast for 2024-05-10T01:00Z "
        f"(initialized at 2024-05-10T00:00Z) complete; wrote {preview_path.name} "
        f"({preview_path.stat().st_size / 1e3:.0f} KB)"
    )


def load_upstream_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def apply_peft_lora(model: Any, cfg: dict[str, Any]) -> Any:
    from peft import LoraConfig, get_peft_model

    lora = cfg["model"].get("lora_config", {})
    peft_config = LoraConfig(
        r=lora.get("r", 16),
        lora_alpha=lora.get("lora_alpha", 32),
        target_modules=lora.get(
            "target_modules",
            ["q_proj", "v_proj", "k_proj", "out_proj", "fc1", "fc2"],
        ),
        lora_dropout=lora.get("lora_dropout", 0.1),
        bias=lora.get("bias", "none"),
    )
    return get_peft_model(model, peft_config)


def load_checkpoint_state(path: Path) -> dict[str, Any]:
    state = load_torch_file(path, weights_only=False)
    if "model_state_dict" in state:
        state = state["model_state_dict"]
    elif "state_dict" in state:
        state = state["state_dict"]
    if any(key.startswith("module.") for key in state):
        state = {key.replace("module.", ""): value for key, value in state.items()}
    return state


def build_spectformer_1d(
    model_cls: Any,
    cfg: dict[str, Any],
    checkpoint_path: Path,
    device: Any,
    *,
    load_base_pretrained: bool,
) -> Any:
    model = model_cls(
        img_size=cfg["model"]["img_size"],
        patch_size=cfg["model"]["patch_size"],
        in_chans=cfg["model"]["in_channels"],
        embed_dim=cfg["model"]["embed_dim"],
        time_embedding=cfg["model"]["time_embedding"],
        depth=cfg["model"]["depth"],
        num_heads=cfg["model"]["num_heads"],
        mlp_ratio=cfg["model"]["mlp_ratio"],
        drop_rate=cfg["model"]["drop_rate"],
        dtype=cfg["dtype"],
        window_size=cfg["model"]["window_size"],
        dp_rank=cfg["model"]["dp_rank"],
        learned_flow=cfg["model"]["learned_flow"],
        use_latitude_in_learned_flow=cfg["use_latitude_in_learned_flow"],
        init_weights=cfg["model"]["init_weights"],
        checkpoint_layers=cfg["model"]["checkpoint_layers"],
        n_spectral_blocks=cfg["model"]["spectral_blocks"],
        rpe=cfg["model"]["rpe"],
        ensemble=cfg["model"]["ensemble"],
        finetune=cfg["model"]["finetune"],
        nglo=cfg["model"]["nglo"],
        dropout=cfg["model"]["dropout"],
        num_penultimate_transformer_layers=0,
        num_penultimate_heads=0,
        num_outputs=1,
        config=cfg,
    )
    if load_base_pretrained:
        model_state = model.state_dict()
        base_state = load_torch_file(Path(cfg["pretrained_path"]), weights_only=True)
        if isinstance(base_state, dict):
            for key in ("state_dict", "model"):
                if key in base_state and isinstance(base_state[key], dict):
                    base_state = base_state[key]
                    break
        base_state = {key.replace("module.", ""): value for key, value in base_state.items()}
        filtered = {
            key: value
            for key, value in base_state.items()
            if key in model_state and value.shape == model_state[key].shape
        }
        model_state.update(filtered)
        model.load_state_dict(model_state, strict=True)
        del model_state, base_state, filtered
    if cfg["model"].get("use_lora", False):
        model = apply_peft_lora(model, cfg)
    head_state = load_checkpoint_state(checkpoint_path)
    model.load_state_dict(head_state, strict=True)
    del head_state
    model = model.to(device).eval()
    gc.collect()
    return model


def run_flare_head(
    paths: PipelinePaths, asset: AssetBundle, device: Any
) -> tuple[list[int], list[float], list[float]]:
    import torch

    flare_models = load_upstream_module(
        "sophon_flare_models",
        paths.surya_dir / "downstream_examples/solar_flare_forcasting/models.py",
    )
    flare_model = build_spectformer_1d(
        flare_models.HelioSpectformer1D,
        asset.flare_cfg,
        asset.flare_weights,
        device,
        load_base_pretrained=True,
    )

    flare_times = [int(timestamp.timestamp()) for timestamp in FLARE_REF_TIMES]
    flare_m_probs: list[float] = []
    flare_compute_dtype = resolve_compute_dtype(asset.flare_cfg["dtype"])
    prev_frame = load_normalized_frame(EVENT_START - timedelta(hours=1), paths.data_dir, asset)
    for reference_time in FLARE_REF_TIMES:
        current_frame = load_normalized_frame(reference_time, paths.data_dir, asset)
        output = forward_frames(
            flare_model,
            [prev_frame, current_frame],
            [1.0, 0.0],
            device,
            flare_compute_dtype,
        )
        logit = float(output.reshape(-1)[0].item())
        if not math.isfinite(logit):
            raise RuntimeError(f"Non-finite flare logit at {reference_time}")
        probability = float(torch.sigmoid(torch.tensor(logit, dtype=torch.float64)).item())
        flare_m_probs.append(probability)
        print(
            f"flare {reference_time:%Y-%m-%dT%H:%MZ} logit={logit:+.4f} p(M1.0+)={probability:.4f}",
            flush=True,
        )
        del output
        prev_frame = current_frame
        torch.cuda.empty_cache()
    flare_x_probs = list(flare_m_probs)
    del flare_model, prev_frame, current_frame
    gc.collect()
    torch.cuda.empty_cache()
    print(f"Flare head completed for {len(flare_m_probs)} hourly reference times.")
    return flare_times, flare_m_probs, flare_x_probs


def extract_active_regions(
    probability: Any, flare_m_ref: float, flare_x_ref: float
) -> tuple[list[dict[str, Any]], float, str | None]:
    import numpy as np
    from scipy import ndimage as ndi

    height, width = probability.shape
    yy, xx = np.ogrid[:height, :width]
    disk = ((yy - (height - 1) / 2.0) ** 2 + (xx - (width - 1) / 2.0) ** 2) <= (
        0.5 * min(height, width)
    ) ** 2
    disk_pixels = int(disk.sum())
    min_area = max(200, int(0.00005 * disk_pixels))
    labels = None
    component_ids: list[int] = []
    threshold_used: float | None = None
    fallback_note: str | None = None
    for threshold in (0.5, 0.35, 0.2):
        candidate = (probability >= threshold) & disk
        lab, count = ndi.label(candidate)
        if count == 0:
            continue
        counts = np.bincount(lab.ravel())
        ids = [idx for idx in range(1, count + 1) if counts[idx] >= min_area]
        if ids:
            labels = lab
            component_ids = ids
            threshold_used = threshold
            break
    if labels is None:
        values = probability[disk]
        threshold_used = float(np.quantile(values, 0.999))
        lab, count = ndi.label((probability >= threshold_used) & disk)
        counts = np.bincount(lab.ravel()) if count else np.array([0])
        ids = [idx for idx in range(1, count + 1) if counts[idx] >= max(1, min_area // 10)]
        if not ids:
            lab = np.zeros((height, width), dtype=np.int32)
            flat_index = int(np.argmax(probability))
            y_index, x_index = divmod(flat_index, width)
            lab[y_index, x_index] = 1
            counts = np.array([0, 1], dtype=np.int64)
            ids = [1]
            threshold_used = float(probability[y_index, x_index])
        labels = lab
        component_ids = ids
        fallback_note = (
            "Active-region mask recovered with fallback threshold "
            f"{threshold_used:.4f} to guarantee at least one region."
        )
    counts = np.bincount(labels.ravel())
    component_ids = sorted(component_ids, key=lambda idx: int(counts[idx]), reverse=True)[:12]
    centers = ndi.center_of_mass(labels, labels, component_ids)
    regions = []
    for index, component_id in enumerate(component_ids, start=1):
        cy, cx = centers[index - 1]
        area_px = int(counts[component_id])
        regions.append(
            {
                "id": f"SURYA-AR-{index:02d}",
                "sizeUhem": round(1_000_000.0 * area_px / disk_pixels, 1),
                "magClass": "unclassified",
                "mProb": round(float(flare_m_ref), 6),
                "xProb": round(float(flare_x_ref), 6),
                "diskXPct": round(float(np.clip(100.0 * cx / (width - 1), 0.0, 100.0)), 2),
                "diskYPct": round(float(np.clip(100.0 * cy / (height - 1), 0.0, 100.0)), 2),
                "maskPath": None,
            }
        )
    assert threshold_used is not None
    return regions, threshold_used, fallback_note


def run_ar_head(
    paths: PipelinePaths,
    asset: AssetBundle,
    device: Any,
    flare_m_probs: list[float],
    flare_x_probs: list[float],
) -> tuple[list[dict[str, Any]], float, str | None]:
    import torch

    ar_models = load_upstream_module(
        "sophon_ar_models",
        paths.surya_dir / "downstream_examples/ar_segmentation/models.py",
    )
    cfg = asset.ar_cfg
    model = ar_models.HelioSpectformer2D(
        img_size=cfg["model"]["img_size"],
        patch_size=cfg["model"]["patch_size"],
        in_chans=cfg["model"]["in_channels"],
        embed_dim=cfg["model"]["embed_dim"],
        time_embedding=cfg["model"]["time_embedding"],
        depth=cfg["model"]["depth"],
        n_spectral_blocks=cfg["model"]["spectral_blocks"],
        num_heads=cfg["model"]["num_heads"],
        mlp_ratio=cfg["model"]["mlp_ratio"],
        drop_rate=cfg["model"]["drop_rate"],
        dtype=cfg["dtype"],
        window_size=cfg["model"]["window_size"],
        dp_rank=cfg["model"]["dp_rank"],
        learned_flow=cfg["model"]["learned_flow"],
        use_latitude_in_learned_flow=cfg["use_latitude_in_learned_flow"],
        init_weights=cfg["model"]["init_weights"],
        checkpoint_layers=cfg["model"]["checkpoint_layers"],
        rpe=cfg["model"]["rpe"],
        finetune=cfg["model"]["finetune"],
        config=cfg,
    )
    if cfg["model"].get("use_lora", False):
        model = apply_peft_lora(model, cfg)
    head_state = load_checkpoint_state(asset.ar_weights)
    model.load_state_dict(head_state, strict=True)
    del head_state
    ar_compute_dtype = resolve_compute_dtype(cfg["dtype"])
    model = model.to(device=device, dtype=ar_compute_dtype).eval()
    gc.collect()

    ar_frame = load_normalized_frame(EVENT_START, paths.data_dir, asset)
    ar_out = forward_frames(model, [ar_frame], [0.0], device, ar_compute_dtype)
    del model, ar_frame
    gc.collect()
    torch.cuda.empty_cache()
    if ar_out.ndim != 4 or ar_out.shape[0] != 1 or ar_out.shape[1] != 1:
        raise RuntimeError(f"Unexpected AR output shape: {tuple(ar_out.shape)}")
    if not torch.isfinite(ar_out).all():
        raise RuntimeError("AR segmentation head produced non-finite values")
    ar_prob = torch.sigmoid(ar_out[0, 0]).float().numpy()
    del ar_out
    active_regions, threshold_used, fallback_note = extract_active_regions(
        ar_prob, flare_m_probs[0], flare_x_probs[0]
    )
    del ar_prob
    print(f"AR head completed: {len(active_regions)} regions at threshold {threshold_used}")
    for region in active_regions:
        print(
            f"  {region['id']}: size={region['sizeUhem']} uHem "
            f"center=({region['diskXPct']}, {region['diskYPct']})%"
        )
    if fallback_note:
        print(fallback_note)
    return active_regions, threshold_used, fallback_note


def run_wind_head(
    paths: PipelinePaths, asset: AssetBundle, device: Any
) -> tuple[list[int], list[float], list[float], list[float]]:
    import numpy as np
    import torch

    wind_models = load_upstream_module(
        "sophon_wind_models",
        paths.surya_dir / "downstream_examples/solar_wind_forcasting/models.py",
    )
    wind_model = build_spectformer_1d(
        wind_models.HelioSpectformer1D,
        asset.wind_cfg,
        asset.wind_weights,
        device,
        load_base_pretrained=True,
    )

    daily_times: list[int] = []
    daily_speeds: list[float] = []
    wind_compute_dtype = resolve_compute_dtype(asset.wind_cfg["dtype"])
    for reference_time in WIND_INPUT_TIMES:
        frame = load_normalized_frame(reference_time, paths.data_dir, asset)
        output = forward_frames(wind_model, [frame], [0.0], device, wind_compute_dtype)
        raw_normalized = float(output.reshape(-1)[0].item())
        del output, frame
        speed = raw_normalized * WIND_TRAIN_PTP + WIND_TRAIN_MIN
        if not math.isfinite(speed):
            raise RuntimeError(f"Non-finite solar-wind prediction at {reference_time}")
        speed = max(1.0, speed)  # Keep physical speed positive if head extrapolates.
        target_time = reference_time + timedelta(days=4)
        daily_times.append(int(target_time.timestamp()))
        daily_speeds.append(speed)
        print(
            f"wind {reference_time:%Y-%m-%dT%H:%MZ} -> "
            f"{target_time:%Y-%m-%dT%H:%MZ}: {speed:.2f} km/s "
            f"(raw={raw_normalized:.4f})",
            flush=True,
        )
        torch.cuda.empty_cache()
    del wind_model
    gc.collect()
    torch.cuda.empty_cache()

    hourly_times = [EVENT_START + timedelta(hours=hour) for hour in range(96)]
    anchor_hours = np.array(
        [
            (datetime.fromtimestamp(ts, tz=UTC) - EVENT_START).total_seconds() / 3600.0
            for ts in daily_times
        ],
        dtype=np.float64,
    )
    hour_offsets = np.arange(96, dtype=np.float64)
    median_hourly = np.interp(hour_offsets, anchor_hours, np.array(daily_speeds, dtype=np.float64))
    p10_hourly = median_hourly * 0.85
    p90_hourly = median_hourly * 1.15
    wind_times = [int(timestamp.timestamp()) for timestamp in hourly_times]
    solar_wind_median = [round(float(value), 3) for value in median_hourly]
    solar_wind_p10 = [round(float(value), 3) for value in p10_hourly]
    solar_wind_p90 = [round(float(value), 3) for value in p90_hourly]
    print(
        f"Solar-wind head complete: {len(daily_speeds)} daily anchors -> "
        f"{len(wind_times)} hourly points (2024-05-10T00:00Z..2024-05-13T23:00Z)."
    )
    return wind_times, solar_wind_median, solar_wind_p10, solar_wind_p90


def utc_iso(when: datetime) -> str:
    return when.astimezone(UTC).isoformat().replace("+00:00", "Z")


def write_bundle(
    output_dir: Path,
    *,
    flare_times: list[int],
    flare_m_probs: list[float],
    flare_x_probs: list[float],
    active_regions: list[dict[str, Any]],
    ar_threshold_used: float,
    ar_fallback_note: str | None,
    wind_times: list[int],
    solar_wind_median: list[float],
    solar_wind_p10: list[float],
    solar_wind_p90: list[float],
) -> dict[str, Any]:
    generated_at = datetime.now(UTC).replace(microsecond=0)
    caveats = [
        (
            f"{EVENT_ID} lies outside Surya's 2011-2019 training era; all outputs are "
            "out-of-sample and are not operational forecasts."
        ),
        (
            "Flare head solar_flares_surya is a binary M1.0+ next-24h classifier with a "
            "single logit; xClassProb is a conservative upper bound set equal to "
            "mClassProb because the public head has no X-class output."
        ),
        (
            "Active-region segmentation produces a binary mask only; magClass is "
            "'unclassified', sizeUhem is a pixel-fraction proxy (not calibrated to "
            "NOAA SWPC), and per-region mProb/xProb copy the disk-wide flare-head proxy "
            "at 2024-05-10T00:00Z because the head provides no per-region probabilities "
            "or magnetic classes."
        ),
        (
            "Solar-wind head solar_wind_surya outputs a single normalized v_L1 scalar at "
            "4-day lead; it was run at daily 2024-05-06..10T00:00Z inputs, unnormalized "
            "with training-split constants min=240 km/s and ptp=560 km/s (not the "
            "validation-split constants in the upstream infer config), linearly "
            "interpolated to 96 hourly points (2024-05-10T00:00Z..2024-05-13T23:00Z), "
            "and p10/p90 are heuristic +/-15% bounds, not calibrated uncertainty."
        ),
        (
            f"Pinned revisions: base {HF_BASE_REPO}@{HF_BASE_REVISION}; "
            f"flare {FLARE_REPO}@{FLARE_REVISION}; "
            f"AR {AR_REPO}@{AR_REVISION}; "
            f"wind {WIND_REPO}@{WIND_REVISION}; "
            f"Surya code {SURYA_COMMIT}."
        ),
        (
            "preview_aia171.png is rendered from the base Surya 1.0 one-hour-ahead "
            "forecast valid 2024-05-10T01:00Z and initialized from inputs "
            "2024-05-09T23:00Z and 2024-05-10T00:00Z."
        ),
        (
            "Heads initialize with upstream config dtypes; on GPUs without native "
            "bfloat16 (e.g. Colab T4), float16 autocast is used and the AR head is "
            "cast from bfloat16 to float16 for inference."
        ),
    ]
    if ar_fallback_note:
        caveats.append(ar_fallback_note)

    manifest = {
        "eventId": EVENT_ID,
        "model": "Surya 1.0",
        "modelVersion": "surya.366m.v1.0",
        "generationMode": "precomputed",
        "outOfSample": True,
        "generatedAt": utc_iso(generated_at),
        "inputTimestamps": [utc_iso(timestamp) for timestamp in ALL_FRAME_TIMES],
        "sourceUrls": [
            "https://huggingface.co/nasa-ibm-ai4science/Surya-1.0",
            "https://huggingface.co/nasa-ibm-ai4science/solar_flares_surya",
            "https://huggingface.co/nasa-ibm-ai4science/ar_segmentation_surya",
            "https://huggingface.co/nasa-ibm-ai4science/solar_wind_surya",
            "https://github.com/NASA-IMPACT/Surya",
            "https://huggingface.co/datasets/nasa-ibm-ai4science/core-sdo",
            "https://nasa-surya-bench.s3.amazonaws.com/",
        ],
        "hfRepoId": HF_BASE_REPO,
        "hfRevision": HF_BASE_REVISION,
        "headStatus": [
            {
                "name": "base_forecast",
                "status": "official_head",
                "detail": (
                    "Base Surya 1.0 13-channel one-hour-ahead forecast initialized from "
                    "t-1h and 2024-05-10T00:00Z inputs (valid 2024-05-10T01:00Z); "
                    "preview_aia171.png rendered from predicted AIA 171."
                ),
            },
            {
                "name": "solar_flares_surya",
                "status": "official_head",
                "detail": (
                    f"Official flare head (revision {FLARE_REVISION}) evaluated at 24 "
                    "hourly reference times 2024-05-10T00:00Z..23:00Z; sigmoid of single "
                    "M1.0+ logit mapped to mClassProb."
                ),
            },
            {
                "name": "flare_x_class_proxy",
                "status": "fallback_proxy",
                "detail": (
                    "xClassProb is set equal to mClassProb as a conservative upper "
                    "bound; the public flare head has no X-class output."
                ),
            },
            {
                "name": "ar_segmentation_surya",
                "status": "official_head",
                "detail": (
                    f"Official AR segmentation head (revision {AR_REVISION}) evaluated "
                    f"at 2024-05-10T00:00Z; binary mask threshold {ar_threshold_used}."
                ),
            },
            {
                "name": "ar_region_attributes",
                "status": "fallback_proxy",
                "detail": (
                    "Region size/centroid derived from connected components of the "
                    "binary mask; magClass='unclassified'; per-region mProb/xProb copy "
                    "the disk-wide flare proxy at 2024-05-10T00:00Z."
                ),
            },
            {
                "name": "solar_wind_surya",
                "status": "official_head",
                "detail": (
                    f"Official solar-wind head (revision {WIND_REVISION}) evaluated at "
                    "daily 2024-05-06..10T00:00Z inputs (4-day lead) and unnormalized "
                    "with training-split min=240, ptp=560."
                ),
            },
            {
                "name": "solar_wind_hourly_band",
                "status": "fallback_proxy",
                "detail": (
                    "96 hourly points linearly interpolated between the five "
                    "4-day-lead daily outputs; p10/p90 are heuristic +/-15% bounds, not "
                    "calibrated model intervals."
                ),
            },
        ],
        "caveats": caveats,
        "previewFile": "preview_aia171.png",
    }

    flare_doc = {
        "times": flare_times,
        "mClassProb": [round(float(value), 6) for value in flare_m_probs],
        "xClassProb": [round(float(value), 6) for value in flare_x_probs],
        "uncertainty": (
            "Point estimates from the official solar_flares_surya M1.0+ binary head "
            "at 24 hourly reference times; xClassProb is a conservative upper-bound "
            "proxy equal to mClassProb, not a separate X-class head output."
        ),
    }

    solar_wind_doc = {
        "times": wind_times,
        "median": solar_wind_median,
        "p10": solar_wind_p10,
        "p90": solar_wind_p90,
        "unit": "km/s",
        "uncertainty": (
            "Official solar_wind_surya 4-day-lead point estimates at daily anchors, "
            "linearly interpolated to hourly; p10/p90 are heuristic +/-15% bounds, not "
            "calibrated model uncertainty."
        ),
    }

    def write_json(path: Path, payload: Any) -> None:
        path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    write_json(output_dir / "manifest.json", manifest)
    write_json(output_dir / "flare_forecast.json", flare_doc)
    write_json(output_dir / "active_regions.json", active_regions)
    write_json(output_dir / "solar_wind_l1.json", solar_wind_doc)
    return manifest


def validate_bundle_local(bundle_dir: Path) -> tuple[dict[str, Any], int]:
    root = Path(bundle_dir)
    for filename in (
        "manifest.json",
        "flare_forecast.json",
        "active_regions.json",
        "solar_wind_l1.json",
    ):
        assert (root / filename).is_file(), f"missing {filename}"

    manifest_doc = json.loads((root / "manifest.json").read_text())
    assert manifest_doc["eventId"] == EVENT_ID
    assert manifest_doc["model"] == "Surya 1.0"
    assert manifest_doc["modelVersion"] == "surya.366m.v1.0"
    assert manifest_doc["generationMode"] == "precomputed"
    assert manifest_doc["outOfSample"] is True
    generated = datetime.fromisoformat(manifest_doc["generatedAt"].replace("Z", "+00:00"))
    assert generated.tzinfo is not None and generated.utcoffset() is not None
    assert manifest_doc["sourceUrls"]
    assert manifest_doc["headStatus"]
    allowed_statuses = {"official_head", "fallback_proxy", "mock"}
    for entry in manifest_doc["headStatus"]:
        assert entry["name"] and entry["detail"]
        assert entry["status"] in allowed_statuses
        assert entry["status"] != "mock", "real bundle must not contain mock status"
    assert manifest_doc["caveats"]
    assert any("out-of-sample" in caveat.lower() for caveat in manifest_doc["caveats"])

    flare_doc = json.loads((root / "flare_forecast.json").read_text())
    assert len(flare_doc["times"]) == 24
    assert len(flare_doc["mClassProb"]) == len(flare_doc["xClassProb"]) == 24
    assert all(a < b for a, b in zip(flare_doc["times"], flare_doc["times"][1:], strict=False))
    assert all(0.0 <= value <= 1.0 for value in flare_doc["mClassProb"] + flare_doc["xClassProb"])
    assert flare_doc["uncertainty"]

    regions_doc = json.loads((root / "active_regions.json").read_text())
    assert isinstance(regions_doc, list) and regions_doc
    for region in regions_doc:
        for key in (
            "id",
            "sizeUhem",
            "magClass",
            "mProb",
            "xProb",
            "diskXPct",
            "diskYPct",
        ):
            assert key in region, f"region missing {key}"
        assert region["sizeUhem"] >= 0.0
        assert 0.0 <= region["mProb"] <= 1.0
        assert 0.0 <= region["xProb"] <= 1.0
        assert 0.0 <= region["diskXPct"] <= 100.0
        assert 0.0 <= region["diskYPct"] <= 100.0

    wind_doc = json.loads((root / "solar_wind_l1.json").read_text())
    assert len(wind_doc["times"]) == 96
    assert len(wind_doc["median"]) == len(wind_doc["p10"]) == len(wind_doc["p90"]) == 96
    assert all(a < b for a, b in zip(wind_doc["times"], wind_doc["times"][1:], strict=False))
    for p10, median, p90 in zip(wind_doc["p10"], wind_doc["median"], wind_doc["p90"], strict=True):
        assert p10 <= median <= p90
    assert wind_doc["unit"] == "km/s"
    assert wind_doc["uncertainty"]

    preview_file = manifest_doc.get("previewFile")
    if preview_file:
        preview = root / preview_file
        assert preview.is_file() and preview.stat().st_size > 0
        assert preview.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"

    files = [path for path in root.rglob("*") if path.is_file()]
    assert not any(path.suffix.lower() in {".nc", ".pt", ".pth"} for path in files), (
        "raw NetCDF or weight files must not be in the bundle"
    )
    total_bytes = sum(path.stat().st_size for path in files)
    assert total_bytes < 5 * 1024 * 1024, f"bundle too large: {total_bytes / 1e6:.2f} MB"
    return manifest_doc, total_bytes


def zip_bundle(output_dir: Path, zip_path: Path, *, no_download: bool) -> tuple[Path, str]:
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(
        zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as archive:
        for path in sorted(output_dir.rglob("*")):
            if path.is_file():
                archive.write(
                    path,
                    arcname=f"{EVENT_ID}/{path.relative_to(output_dir).as_posix()}",
                )
    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    print(f"Created {zip_path} ({zip_path.stat().st_size / 1024:.0f} KiB, sha256={digest})")
    if not no_download:
        try:
            from google.colab import files

            files.download(str(zip_path))
        except Exception as exc:
            print("Colab download unavailable; retrieve the zip manually:", zip_path)
            print(exc)
    return zip_path, digest


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.skip_install:
        install_packages()

    work_dir = (
        args.work_dir
        if args.work_dir is not None
        else (Path("/content") if Path("/content").is_dir() else Path.cwd())
        / "sophon_surya_precompute"
    )
    paths = build_paths(work_dir)
    prepare_surya_checkout(paths.surya_dir)

    import torch

    random.seed(42)
    import numpy as np

    np.random.seed(42)
    torch.manual_seed(42)
    torch.cuda.manual_seed_all(42)

    assert torch.cuda.is_available(), (
        "No GPU detected. Use a GPU/Colab runtime with a T4 or better GPU."
    )
    gpu_name = torch.cuda.get_device_name(0)
    vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)
    free_disk_gb = shutil.disk_usage(paths.work_dir).free / (1024**3)
    print(f"Connected to {gpu_name} ({vram_gb:.1f} GB VRAM)")
    print(f"Free disk: {free_disk_gb:.1f} GiB (run needs roughly 20 GiB before cleanup)")
    print(f"Surya checkout: {paths.surya_dir} @ {SURYA_COMMIT}")
    print(f"Workspace: {paths.work_dir}")
    if free_disk_gb < 18:
        print("WARNING: free disk may be too small for all frames and checkpoints.")

    asset = download_assets(paths.assets_dir)
    download_frames(paths.data_dir, ALL_FRAME_TIMES)

    if paths.output_dir.exists():
        shutil.rmtree(paths.output_dir)
    paths.output_dir.mkdir(parents=True, exist_ok=True)

    device = torch.device("cuda")
    run_base_preview(paths, asset, device)
    flare_times, flare_m_probs, flare_x_probs = run_flare_head(paths, asset, device)
    active_regions, ar_threshold_used, ar_fallback_note = run_ar_head(
        paths, asset, device, flare_m_probs, flare_x_probs
    )
    wind_times, solar_wind_median, solar_wind_p10, solar_wind_p90 = run_wind_head(
        paths, asset, device
    )
    write_bundle(
        paths.output_dir,
        flare_times=flare_times,
        flare_m_probs=flare_m_probs,
        flare_x_probs=flare_x_probs,
        active_regions=active_regions,
        ar_threshold_used=ar_threshold_used,
        ar_fallback_note=ar_fallback_note,
        wind_times=wind_times,
        solar_wind_median=solar_wind_median,
        solar_wind_p10=solar_wind_p10,
        solar_wind_p90=solar_wind_p90,
    )
    manifest_checked, bundle_bytes = validate_bundle_local(paths.output_dir)
    for path in sorted(paths.output_dir.iterdir()):
        print(f"  {path.name}: {path.stat().st_size} bytes")
    print(
        f"Bundle validation passed for {manifest_checked['eventId']}: "
        f"{len(active_regions)} regions, total {bundle_bytes / 1024:.0f} KiB."
    )
    zip_bundle(paths.output_dir, paths.zip_path, no_download=args.no_download)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
