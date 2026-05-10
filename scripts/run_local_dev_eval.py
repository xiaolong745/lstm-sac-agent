#!/usr/bin/env python3
"""Run a stable local-development eval replay for flash-risk-v4.

This script prepares the requested checkpoint, ensures local-dev containers
share the battle/log workspace needed by `/root/tools/start_eval.sh`, hot-fixes
the running Kaiwu dev replay wiring, and launches one eval round across the
kaiwudrl and gamecore containers.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


DEFAULT_KAIWUDRL_CONTAINER = "kaiwu-dev-kaiwudrl-1"
DEFAULT_GAMECORE_CONTAINER = "kaiwu-dev-gamecore-1"
DEFAULT_PUSHGATEWAY_CONTAINER = "kaiwu-dev-prometheus-pushgateway-1"
DEFAULT_COMPOSE_PROJECT = "kaiwu-dev"
CHECKPOINT_STEPS = {
    "200k": 199537,
    "250k": 250516,
    "569k": 569396,
    "622k": 622246,
    "648k": 648689,
    "642k": 642063,
    "706k": 706777,
    "753k": 753935,
    "650721": 650721,
    "650747": 650747,
}


def run(command: list[str], cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=cwd,
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=check,
    )


def docker_exec(
    container: str,
    shell_command: str,
    *,
    detach: bool = False,
    env: dict[str, str] | None = None,
    check: bool = True,
) -> str:
    command = ["docker", "exec"]
    if detach:
        command.append("-d")
    if env:
        for key, value in env.items():
            command.extend(["-e", f"{key}={value}"])
    command.extend([container, "sh", "-c", shell_command])
    result = run(command, check=check)
    return result.stdout


def container_names() -> set[str]:
    result = run(["docker", "ps", "--format", "{{.Names}}"])
    return {line.strip() for line in result.stdout.splitlines() if line.strip()}


def inspect_mount_destinations(container: str) -> set[str]:
    result = run(["docker", "inspect", container, "--format", "{{json .Mounts}}"])
    mounts = json.loads(result.stdout.strip() or "[]")
    return {mount.get("Destination", "") for mount in mounts if isinstance(mount, dict)}


def ensure_containers(repo_root: Path, args: argparse.Namespace) -> None:
    names = container_names()
    required = {args.kaiwudrl_container, args.gamecore_container, args.pushgateway_container}
    missing = required - names
    if missing:
        if not args.recreate:
            raise RuntimeError(f"Missing dev containers: {sorted(missing)}. Re-run with --recreate.")
        recreate_containers(repo_root)
        names = container_names()
        missing = required - names
        if missing:
            raise RuntimeError(f"Dev containers still missing after recreate: {sorted(missing)}")

    kaiwudrl_mounts = inspect_mount_destinations(args.kaiwudrl_container)
    gamecore_mounts = inspect_mount_destinations(args.gamecore_container)
    needs_recreate = (
        "/workspace/log" not in kaiwudrl_mounts
        or "/workspace/battle" not in kaiwudrl_mounts
        or "/workspace/log" not in gamecore_mounts
        or "/workspace/battle" not in gamecore_mounts
    )
    if needs_recreate:
        if not args.recreate:
            raise RuntimeError(
                "Local-dev containers do not share /workspace/log and /workspace/battle yet. "
                "Re-run with --recreate after updating dev/.docker-compose.yaml."
            )
        recreate_containers(repo_root)


def recreate_containers(repo_root: Path) -> None:
    run(
        [
            "docker",
            "compose",
            "-p",
            DEFAULT_COMPOSE_PROJECT,
            "--env-file",
            "dev/.env",
            "-f",
            "dev/.docker-compose.yaml",
            "up",
            "-d",
            "--force-recreate",
            "kaiwudrl",
            "gamecore",
            "prometheus-pushgateway",
        ],
        cwd=repo_root,
    )
    time.sleep(12)


def prepare_checkpoint(repo_root: Path, checkpoint: str) -> None:
    run([sys.executable, "scripts/prepare_replay_checkpoint.py", checkpoint], cwd=repo_root)
    run([sys.executable, "scripts/fix_local_dev_replay.py", checkpoint], cwd=repo_root)


def patch_runtime_start_eval(container: str, role: str) -> None:
    if role not in {"kaiwudrl", "gamecore"}:
        raise ValueError(f"unsupported role: {role}")

    if role == "kaiwudrl":
        extra_patch = (
            "text = re.sub(r'function start_mmpve_aisrv\\(\\) \\{\\n', 'function start_mmpve_aisrv() {\\n    cd /data/projects/gorge_chase\\n', text)\n"
        )
        eval_start = "sh /data/projects/gorge_chase/tools/start.sh learner 127.0.0.1"
        aisrv_start = "sh /data/projects/gorge_chase/tools/start.sh aisrv 127.0.0.1 $game_name"
        gamecore_start = "sh /data/projects/kaiwu_arena/tools/start.sh $app eval"
    else:
        extra_patch = (
            "text = re.sub(r'function start_mmpve_gamecore\\(\\) \\{\\n', 'function start_mmpve_gamecore() {\\n    cd /data/projects/kaiwu_arena\\n', text)\n"
        )
        eval_start = "sh /data/projects/gorge_chase/tools/start.sh learner 127.0.0.1"
        aisrv_start = "sh /data/projects/gorge_chase/tools/start.sh aisrv 127.0.0.1 $game_name"
        gamecore_start = "sh /data/projects/kaiwu_arena/tools/start.sh $app eval"

    docker_exec(
        container,
        (
            "python3 - <<'PY'\n"
            "from pathlib import Path\n"
            "import re\n"
            "p = Path('/root/tools/start_eval.sh')\n"
            "text = p.read_text(encoding='utf-8')\n"
            "text = text.replace('    cd $project_dir\\n', '')\n"
            "text = re.sub(r'toml_file=.*configure_system\\.toml', 'toml_file=/data/projects/kaiwu_arena/kaiwu_env/conf/configure_system.toml', text)\n"
            f"{extra_patch}"
            "text = text.replace(\"    local host_ip\\n    host_ip=$(hostname -i | awk '{print $1}')\\n\", \"    local host_ip\\n    host_ip=$(getent hosts kaiwu-dev-gamecore-1 kaiwu-dev_gamecore_1 2>/dev/null | awk 'NR==1 { print $1}')\\n    if [ -z \\\"$host_ip\\\" ]; then\\n        host_ip=$(hostname -i | awk '{print $1}')\\n    fi\\n\")\n"
            f"text = re.sub(r'sh\\\\s+[^\\\\n]*tools/start\\\\.sh\\\\s+learner\\\\s+127\\\\.0\\\\.0\\\\.1', '{eval_start}', text)\n"
            f"text = re.sub(r'sh\\\\s+[^\\\\n]*tools/start\\\\.sh\\\\s+aisrv\\\\s+127\\\\.0\\\\.0\\\\.1\\\\s+\\\\$game_name', '{aisrv_start}', text)\n"
            f"text = re.sub(r'sh\\\\s+[^\\\\n]*tools/start\\\\.sh\\\\s+\\\\$app\\\\s+eval', '{gamecore_start}', text)\n"
            "text = text.replace('sh /root/tools/start.sh $app eval', 'sh /data/projects/kaiwu_arena/tools/start.sh $app eval')\n"
            "text = text.replace('sh /data/projects/gorge_chase/tools/start.sh $app eval', 'sh /data/projects/kaiwu_arena/tools/start.sh $app eval')\n"
            "p.write_text(text, encoding='utf-8')\n"
            "print('patched', p)\n"
            "PY"
        ),
    )


def reset_host_dirs(repo_root: Path) -> tuple[Path, Path]:
    log_dir = repo_root / "dev" / "log"
    battle_dir = repo_root / "dev" / "battle"
    log_dir.mkdir(parents=True, exist_ok=True)
    battle_dir.mkdir(parents=True, exist_ok=True)

    for path in [battle_dir / "battle.done", log_dir / "eval_game"]:
        if path.is_file():
            path.unlink()
        elif path.is_dir():
            shutil.rmtree(path)
    return log_dir, battle_dir


def stop_stale_eval_processes(args: argparse.Namespace) -> None:
    docker_exec(
        args.kaiwudrl_container,
        "pkill -f 'start_eval.sh' || true; "
        "pkill -f 'start_eval.py' || true; "
        "pkill -f 'kaiwudrl.server.aisrv.aisrv' || true; "
        "pkill -f 'kaiwudrl.server.actor.actor' || true; "
        "pkill -f 'kaiwudrl.server.learner.learner' || true; "
        "pkill -f 'modelpool' || true; exit 0",
        check=False,
    )
    docker_exec(
        args.gamecore_container,
        "pkill -f 'start_eval.sh' || true; "
        "pkill -f 'eval_game_id=' || true; "
        "if [ \"${KAIWU_EVAL_REPLAY_TAKEOVER:-0}\" = \"1\" ]; then "
        "pkill -f 'python3 kaiwu_env/run_server.py' || true; "
        "fi",
        check=False,
    )
    # Replay eval reuses fixed DuplexPosixChannel names like aisrv_<ip>_5567.
    # Clear stale shared-memory artifacts so a fresh replay does not read old frames.
    for container in [args.kaiwudrl_container, args.gamecore_container]:
        docker_exec(
            container,
            "rm -f /dev/shm/aisrv_*_5567* "
            "/dev/shm/*_5567_aisrv* "
            "/dev/shm/sem.aisrv_*_5567* "
            "/dev/shm/sem.*_5567_aisrv* "
            "2>/dev/null || true",
            check=False,
        )
    # Clear stale eval state markers before launching the next replay round.
    docker_exec(
        args.kaiwudrl_container,
        "rm -rf /workspace/log/eval_game /workspace/log/tmp/* "
        "/workspace/log/*.done /workspace/log/*.error 2>/dev/null || true",
        check=False,
    )
    time.sleep(3)


def launch_eval(args: argparse.Namespace, task_id: str) -> None:
    env = {
        "KAIWU_TASK_ID": task_id,
        "KAIWU_ASSESS_MAP_CODES": args.map_codes,
        "KAIWU_OWNER_TYPE": "ai_model",
        "KAIWU_ROUND_INDEX": "0",
        "KAIWU_ALGORITHM": "diy",
        "FLASH_RISK_DEBUG_EVAL": "1" if args.debug_eval else "0",
    }
    docker_exec(
        args.kaiwudrl_container,
        "cd /data/projects/gorge_chase && sh /root/tools/start_eval.sh aisrv >/workspace/log/start_eval_aisrv_host.log 2>&1",
        detach=True,
        env=env,
    )
    time.sleep(2)
    docker_exec(
        args.gamecore_container,
        "cd /data/projects/gorge_chase && sh /root/tools/start_eval.sh gamecore >/workspace/log/start_eval_gamecore_host.log 2>&1",
        detach=True,
        env=env,
    )


def wait_for_result(repo_root: Path, task_id: str, timeout_seconds: int) -> tuple[Path | None, Path | None]:
    battle_dir = repo_root / "dev" / "battle"
    log_dir = repo_root / "dev" / "log"
    battle_done = battle_dir / "battle.done"
    deadline = time.time() + timeout_seconds

    while time.time() < deadline:
        result_dirs = sorted(battle_dir.glob(f"{task_id}_0_1"))
        if battle_done.exists() and result_dirs:
            result_jsons = list(result_dirs[0].glob("*.result.json"))
            if result_jsons:
                return result_jsons[0], log_dir
        time.sleep(3)

    result_jsons = sorted(battle_dir.glob(f"{task_id}_0_1/*.result.json"))
    if result_jsons:
        return result_jsons[0], log_dir
    return None, log_dir


def tail_file(path: Path, line_count: int = 120) -> str:
    if not path.exists():
        return f"[missing] {path}"
    text = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(text[-line_count:])


def emit_text(text: str) -> None:
    encoding = sys.stdout.encoding or "utf-8"
    safe_text = text.encode(encoding, errors="replace").decode(encoding, errors="replace")
    print(safe_text)


def resolve_checkpoint_step(checkpoint_spec: str) -> int:
    checkpoint_spec = checkpoint_spec.strip()
    if checkpoint_spec in CHECKPOINT_STEPS:
        return CHECKPOINT_STEPS[checkpoint_spec]
    if checkpoint_spec.isdigit():
        return int(checkpoint_spec)
    raise ValueError(
        f"unknown checkpoint '{checkpoint_spec}'. Use a known alias or an exact numeric train step."
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a local-development eval replay for flash-risk-v4.")
    parser.add_argument(
        "checkpoint",
        nargs="?",
        default="200k",
        help="Checkpoint alias or raw train step to replay.",
    )
    parser.add_argument("--map-codes", default="6", help="Comma-separated map codes for eval. Default: 6")
    parser.add_argument("--timeout-seconds", type=int, default=180)
    parser.add_argument("--recreate", action="store_true", help="Recreate dev containers if required mounts are missing.")
    parser.add_argument("--debug-eval", action="store_true", default=True)
    parser.add_argument("--kaiwudrl-container", default=DEFAULT_KAIWUDRL_CONTAINER)
    parser.add_argument("--gamecore-container", default=DEFAULT_GAMECORE_CONTAINER)
    parser.add_argument("--pushgateway-container", default=DEFAULT_PUSHGATEWAY_CONTAINER)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    repo_root = Path(__file__).resolve().parents[1]
    checkpoint_tag = args.checkpoint.replace(".", "_")
    task_id = f"localeval{datetime.now().strftime('%H%M%S%f')}_{checkpoint_tag}"
    step = resolve_checkpoint_step(args.checkpoint)

    ensure_containers(repo_root, args)
    prepare_checkpoint(repo_root, args.checkpoint)
    patch_runtime_start_eval(args.kaiwudrl_container, "kaiwudrl")
    patch_runtime_start_eval(args.gamecore_container, "gamecore")
    stop_stale_eval_processes(args)
    log_dir, battle_dir = reset_host_dirs(repo_root)
    launch_eval(args, task_id)

    result_json, _ = wait_for_result(repo_root, task_id, args.timeout_seconds)

    print(f"checkpoint={args.checkpoint} step={step}")
    print(f"task_id={task_id}")
    print(f"map_codes={args.map_codes}")
    print(f"log_dir={log_dir}")
    print(f"battle_dir={battle_dir}")

    if result_json:
        print(f"result_json={result_json}")
        emit_text(result_json.read_text(encoding="utf-8", errors="replace"))
    else:
        print("result_json=NONE")
        print("---start_eval_aisrv_host.log---")
        emit_text(tail_file(log_dir / "start_eval_aisrv_host.log"))
        print("---start_eval_gamecore_host.log---")
        emit_text(tail_file(log_dir / "start_eval_gamecore_host.log"))
        print("---aisrv.log---")
        emit_text(tail_file(log_dir / "aisrv.log"))
        print("---actor.log---")
        emit_text(tail_file(log_dir / "actor.log"))
        print("---learner.log---")
        emit_text(tail_file(log_dir / "learner.log"))
        raise SystemExit(1)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
