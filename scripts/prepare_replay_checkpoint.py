#!/usr/bin/env python3
"""Prepare replay checkpoints for flash-risk-v4.

This helper prepares both of the local checkpoint locations that matter here:

- `code/agent_diy/ckpt/` for preload-based local development startup
- `code/ckpt/` for Kaiwu eval / battle style replay loading

It also updates `code/conf/configure_app.toml` so local development preload can
start from the chosen checkpoint.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import zipfile
from pathlib import Path


CHECKPOINTS = {
    "200k": {
        "step": 199537,
        "zip": "train/backup_model/gorge_chase-diy-199537-2026_04_20_05_42_10-15.0.1.zip",
        "note": "Closest saved model before the 200k monitor node.",
    },
    "250k": {
        "step": 250516,
        "zip": "train/backup_model/gorge_chase-diy-250516-2026_04_20_06_39_14-15.0.1.zip",
        "note": "Closest saved model to the 250k monitor node.",
    },
    "569k": {
        "step": 569396,
        "zip": "train/backup_model/gorge_chase-diy-569396-2026_04_21_09_19_20-15.0.1.zip",
        "note": "Strong overnight checkpoint with the best balanced late-run behavior.",
    },
    "622k": {
        "step": 622246,
        "zip": "train/backup_model/gorge_chase-diy-622246-2026_04_21_10_19_25-15.0.1.zip",
        "note": "Strongest stable late checkpoint from the overnight long run.",
    },
    "648k": {
        "step": 648689,
        "zip": "train/backup_model/gorge_chase-diy-648689-2026_04_21_10_49_28-15.0.1.zip",
        "note": "Latest overnight archive, useful for comparison but not the recommended first replay.",
    },
    "650721": {
        "step": 650721,
        "zip": "train/backup_model/gorge_chase-diy-650721-2026_04_21_21_20_44-15.0.1.zip",
        "note": "Late continue-train checkpoint from the v8 tactical-split run.",
    },
    "650747": {
        "step": 650747,
        "zip": "train/backup_model/gorge_chase-diy-650747-2026_04_21_21_20_45-15.0.1.zip",
        "note": "Latest auto-stop checkpoint from the v8 tactical-split run.",
    },
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prepare a replay checkpoint for local development.")
    parser.add_argument(
        "checkpoint",
        nargs="?",
        help="Checkpoint alias or raw train step to prepare.",
    )
    parser.add_argument("--disable-preload", action="store_true", help="Disable preload_model after replay work.")
    parser.add_argument("--list", action="store_true", help="List known replay checkpoints.")
    return parser.parse_args()


def update_configure_app(config_path: Path, *, preload_model: bool, preload_model_id: int | None) -> None:
    text = config_path.read_text(encoding="utf-8")
    text = re.sub(r"(?m)^preload_model\s*=\s*(true|false)\s*$", f"preload_model = {'true' if preload_model else 'false'}", text)
    if preload_model_id is not None:
        text = re.sub(r"(?m)^preload_model_id\s*=\s*\d+\s*$", f"preload_model_id = {preload_model_id}", text)
    config_path.write_text(text, encoding="utf-8")


def extract_checkpoint_member(zip_path: Path, member_name: str, target_path: Path) -> Path:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as archive:
        if member_name not in archive.namelist():
            raise FileNotFoundError(f"{member_name} not found in {zip_path}")
        with archive.open(member_name) as src, target_path.open("wb") as dst:
            shutil.copyfileobj(src, dst)
    return target_path


def extract_checkpoint(zip_path: Path, ckpt_dir: Path, step: int) -> Path:
    member_name = f"ckpt/model.ckpt-{step}.pkl"
    target_path = ckpt_dir / f"model.ckpt-{step}.pkl"
    return extract_checkpoint_member(zip_path, member_name, target_path)


def extract_kaiwu_metadata(zip_path: Path, ckpt_dir: Path) -> Path:
    return extract_checkpoint_member(zip_path, "ckpt/kaiwu.json", ckpt_dir / "kaiwu.json")


def load_kaiwu_metadata(kaiwu_json_path: Path) -> dict:
    text = kaiwu_json_path.read_text(encoding="utf-8", errors="replace").strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        decoder = json.JSONDecoder()
        data, _ = decoder.raw_decode(text)
        return data


def normalize_kaiwu_metadata(kaiwu_json_path: Path, step: int) -> None:
    data = load_kaiwu_metadata(kaiwu_json_path)
    data["train_step"] = int(step)
    data["algorithm"] = "diy"
    model_name = f"model.ckpt-{step}.pkl"
    data["model_file_path"] = [f"ckpt/{model_name}"]
    kaiwu_json_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def find_backup_zip_for_step(repo_root: Path, step: int) -> Path:
    backup_dir = repo_root / "train" / "backup_model"
    candidates = sorted(
        backup_dir.glob(f"gorge_chase-diy-{step}-*.zip"),
        key=lambda item: item.stat().st_mtime,
        reverse=True,
    )
    if not candidates:
        raise FileNotFoundError(f"no backup zip found for step {step} under {backup_dir}")
    return candidates[0]


def resolve_checkpoint(repo_root: Path, checkpoint_spec: str) -> dict[str, object]:
    checkpoint_spec = checkpoint_spec.strip()
    if checkpoint_spec in CHECKPOINTS:
        item = dict(CHECKPOINTS[checkpoint_spec])
        item["alias"] = checkpoint_spec
        return item

    if checkpoint_spec.isdigit():
        step = int(checkpoint_spec)
        zip_path = find_backup_zip_for_step(repo_root, step)
        return {
            "alias": checkpoint_spec,
            "step": step,
            "zip": str(zip_path.relative_to(repo_root)),
            "note": "Resolved from an exact backup_model step number.",
        }

    raise ValueError(
        f"unknown checkpoint '{checkpoint_spec}'. Use --list, a known alias, or an exact numeric train step."
    )


def print_catalog(repo_root: Path) -> None:
    print("Known replay checkpoints:")
    for alias, item in CHECKPOINTS.items():
        zip_path = repo_root / item["zip"]
        status = "present" if zip_path.exists() else "missing"
        print(f"- {alias}: step={item['step']} file={zip_path} ({status})")
        print(f"  note: {item['note']}")


def main() -> int:
    args = parse_args()
    repo_root = Path(__file__).resolve().parents[1]
    config_path = repo_root / "code" / "conf" / "configure_app.toml"

    if args.list:
        print_catalog(repo_root)
        return 0

    if args.disable_preload:
        update_configure_app(config_path, preload_model=False, preload_model_id=None)
        print(f"Disabled preload_model in {config_path}")
        return 0

    if not args.checkpoint:
        raise SystemExit("checkpoint is required unless --list or --disable-preload is used")

    checkpoint = resolve_checkpoint(repo_root, args.checkpoint)
    zip_path = repo_root / checkpoint["zip"]
    if not zip_path.exists():
        raise FileNotFoundError(f"checkpoint zip does not exist: {zip_path}")

    preload_ckpt_dir = repo_root / "code" / "agent_diy" / "ckpt"
    replay_ckpt_dir = repo_root / "code" / "ckpt"

    preload_model_path = extract_checkpoint(zip_path, preload_ckpt_dir, checkpoint["step"])
    replay_model_path = extract_checkpoint(zip_path, replay_ckpt_dir, checkpoint["step"])
    replay_kaiwu_json = extract_kaiwu_metadata(zip_path, replay_ckpt_dir)
    normalize_kaiwu_metadata(replay_kaiwu_json, checkpoint["step"])

    update_configure_app(config_path, preload_model=True, preload_model_id=checkpoint["step"])

    print(f"Prepared {checkpoint['alias']} replay checkpoint")
    print(f"- zip: {zip_path}")
    print(f"- preload model: {preload_model_path}")
    print(f"- local-dev eval model: {replay_model_path}")
    print(f"- local-dev eval metadata: {replay_kaiwu_json}")
    print(f"- configure_app preload_model=true preload_model_id={checkpoint['step']}")
    print("Next step: start Kaiwu local development from this worktree and inspect exploit() behavior.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
