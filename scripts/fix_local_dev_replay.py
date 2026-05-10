#!/usr/bin/env python3
"""Repair local-development replay wiring for flash-risk-v4.

This script prepares the requested replay checkpoint on the host and hot-fixes
the currently running `kaiwu-dev-kaiwudrl-1` container so local development
eval / battle replay uses the correct `agent_diy` checkpoint instead of the
default PPO/id=0 path.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


DEFAULT_CONTAINER = "kaiwu-dev-kaiwudrl-1"
CHECKPOINT_STEPS = {
    "200k": 199537,
    "250k": 250516,
    "569k": 569396,
    "622k": 622246,
    "648k": 648689,
    "650721": 650721,
    "650747": 650747,
}


def run(command: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=cwd,
        text=True,
        capture_output=True,
        check=True,
        encoding="utf-8",
        errors="replace",
    )


def docker_exec(container: str, command: str) -> str:
    result = run(["docker", "exec", container, "sh", "-c", command])
    return result.stdout


def ensure_container_running(container: str) -> None:
    result = run(["docker", "ps", "--format", "{{.Names}}"])
    names = {line.strip() for line in result.stdout.splitlines() if line.strip()}
    if container not in names:
        raise RuntimeError(f"container is not running: {container}")


def prepare_host_checkpoint(repo_root: Path, checkpoint: str) -> None:
    run([sys.executable, "scripts/prepare_replay_checkpoint.py", checkpoint], cwd=repo_root)


def patch_constant_default_algo(container: str) -> None:
    docker_exec(
        container,
        (
            "python3 - <<'PY'\n"
            "from pathlib import Path\n"
            "p = Path('/root/tools/constant.sh')\n"
            "text = p.read_text()\n"
            "old = 'algo=${KAIWU_ALGORITHM:-\"dqn\"}'\n"
            "new = 'algo=${KAIWU_ALGORITHM:-\"diy\"}'\n"
            "if old in text:\n"
            "    text = text.replace(old, new)\n"
            "p.write_text(text)\n"
            "print(p.read_text().splitlines()[0:8])\n"
            "PY"
        ),
    )


def ensure_runtime_replay_paths(container: str) -> None:
    docker_exec(
        container,
        (
            "python3 - <<'PY'\n"
            "from pathlib import Path\n"
            "import os\n"
            "target = Path('/data/projects/gorge_chase/ckpt')\n"
            "source = Path('/workspace/code/ckpt')\n"
            "if not target.exists():\n"
            "    target.parent.mkdir(parents=True, exist_ok=True)\n"
            "    os.symlink(str(source), str(target))\n"
            "print({'ckpt_exists': target.exists()})\n"
            "PY"
        ),
    )


def apply_runtime_replay_fix(container: str, step: int) -> None:
    docker_exec(container, "cd /data/projects/gorge_chase && python3 /root/tools/change_nature_algo.py diy")
    docker_exec(container, "cd /data/projects/gorge_chase && sh /root/tools/change_algorithm_all.sh diy")
    docker_exec(
        container,
        f"cd /data/projects/gorge_chase && sh tools/eval_model_dir_change.sh /data/projects/gorge_chase/ckpt {step}",
    )


def read_runtime_summary(container: str) -> str:
    return docker_exec(
        container,
        (
            "printf '%s\n' '---project_default---'; "
            "sed -n '1,120p' /root/tools/conf/project_default.toml; "
            "printf '%s\n' '---ckpt-kaiwu-json---'; "
            "if [ -f /data/projects/gorge_chase/ckpt/kaiwu.json ]; then "
            "cat /data/projects/gorge_chase/ckpt/kaiwu.json; "
            "elif [ -f /workspace/code/ckpt/kaiwu.json ]; then "
            "cat /workspace/code/ckpt/kaiwu.json; "
            "else printf '%s\n' '[missing] kaiwu.json'; fi"
        ),
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fix local-development replay wiring for flash-risk-v4.")
    parser.add_argument(
        "checkpoint",
        nargs="?",
        default="200k",
        help="Checkpoint alias or raw train step to activate for replay.",
    )
    parser.add_argument("--container", default=DEFAULT_CONTAINER)
    return parser.parse_args()


def resolve_checkpoint_step(checkpoint_spec: str) -> int:
    checkpoint_spec = checkpoint_spec.strip()
    if checkpoint_spec in CHECKPOINT_STEPS:
        return CHECKPOINT_STEPS[checkpoint_spec]
    if checkpoint_spec.isdigit():
        return int(checkpoint_spec)
    raise ValueError(
        f"unknown checkpoint '{checkpoint_spec}'. Use a known alias or an exact numeric train step."
    )


def main() -> int:
    args = parse_args()
    repo_root = Path(__file__).resolve().parents[1]
    step = resolve_checkpoint_step(args.checkpoint)

    ensure_container_running(args.container)
    prepare_host_checkpoint(repo_root, args.checkpoint)
    patch_constant_default_algo(args.container)
    ensure_runtime_replay_paths(args.container)
    apply_runtime_replay_fix(args.container, step)

    print(f"Local dev replay hot-fix applied for {args.checkpoint} (step {step})")
    print(f"- container: {args.container}")
    print(f"- replay model dir: /data/projects/gorge_chase/ckpt")
    print(f"- replay model id: {step}")
    print(read_runtime_summary(args.container).strip())
    print(
        "Note: current running container is hot-fixed immediately; future local-dev restarts will also pick diy by default because dev/.env and dev/.docker-compose.yaml were updated."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
