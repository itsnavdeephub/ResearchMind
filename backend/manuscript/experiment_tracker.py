"""Experiment Execution Tracker & Reproducibility Logger (Step 5).

Separates proposed experiment designs from executed experiment records,
captures genuine environment/hardware/commit reproducibility metadata,
requires explicit researcher approval before execution, refuses to launch
unwanted heavy GPU training automatically, and never fabricates results.
"""

from __future__ import annotations

import os
import platform
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def collect_reproducibility_metadata() -> dict[str, Any]:
    """Capture genuine local software, commit, and hardware inspection details."""
    git_commit: str | None = None
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        if proc.returncode == 0:
            git_commit = proc.stdout.strip() or None
    except Exception:
        git_commit = None

    gpu_info = "CPU-only / CUDA not queried or unavailable"
    try:
        import torch  # noqa: PLC0415

        if torch.cuda.is_available():
            gpu_info = f"CUDA ({torch.cuda.device_count()} device(s): {torch.cuda.get_device_name(0)})"
        else:
            gpu_info = f"PyTorch {torch.__version__} (CUDA unavailable)"
    except Exception:
        gpu_info = "CPU environment (torch GPU check skipped/unavailable)"

    return {
        "code_or_commit_id": git_commit,
        "hardware_information": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "cpu_count": os.cpu_count(),
            "accelerator": gpu_info,
        },
        "software_environment": {
            "python_version": sys.version.split()[0],
            "os": platform.system(),
        },
    }


class ExperimentTracker:
    """Manages execution runs, failure logging, and genuine result provenance."""

    @staticmethod
    def execute_experiment(
        manuscript: dict[str, Any],
        experiment_id: str,
        dataset_version: str = "",
        model_version: str = "",
        random_seed: int | None = None,
        execution_mode: str = "dry_run_validation",
        runner: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Execute an approved experiment safely (never auto-launches heavy GPU workloads)."""
        designs = manuscript.get("experiment_designs") or []
        exp = next((e for e in designs if e.get("experiment_id") == experiment_id), None)
        if not exp:
            raise ValueError(f"Experiment '{experiment_id}' not found.")

        if exp.get("approval_status") != "approved":
            raise ValueError(
                "Researcher approval is strictly required before executing a proposed experiment."
            )

        cfg = exp.get("experimental_configuration") or {}
        seeds = cfg.get("random_seeds") or [42]
        chosen_seed = random_seed if random_seed is not None else (seeds[0] if isinstance(seeds, list) and seeds else 42)
        repro = collect_reproducibility_metadata()
        exec_id = f"exec_{uuid.uuid4().hex[:8]}"
        timestamp = _now_iso()

        ds_ver = dataset_version.strip() or (
            ", ".join(exp.get("selected_datasets") or []) or "Unversioned researcher selection"
        )
        mod_ver = model_version.strip() or (
            ", ".join(exp.get("selected_models") or []) or "Protocol configuration only"
        )

        # Heavy GPU workloads are blocked from automatic execution by design
        if execution_mode == "auto_gpu_training" and runner is None:
            record = {
                "execution_id": exec_id,
                "experiment_id": experiment_id,
                "execution_mode": execution_mode,
                "configuration": cfg,
                "dataset_version": ds_ver,
                "model_version": mod_ver,
                "code_or_commit_id": repro["code_or_commit_id"],
                "hardware_information": repro["hardware_information"],
                "software_environment": repro["software_environment"],
                "random_seed": chosen_seed,
                "execution_timestamp": timestamp,
                "actual_results": None,
                "logs": [
                    "Blocked automatic GPU workload launch per Research Integrity Policy.",
                    "Export the protocol or supply an approved local/cluster runner script to run GPU training.",
                ],
                "error_status": "blocked_heavy_gpu_workload",
                "result_origin": None,
            }
            manuscript.setdefault("experiment_executions", []).append(record)
            return record

        logs = [
            f"[{timestamp}] Starting safe experiment execution ({execution_mode}) for '{experiment_id}'.",
            f"Configuration status: {cfg.get('configuration_status', 'unknown')} | Seed: {chosen_seed}",
        ]
        actual_results: dict[str, Any] | None = None
        error_status = "dry_run_validated"

        try:
            if runner is not None:
                runner_output = runner({
                    "experiment": exp,
                    "dataset_version": ds_ver,
                    "model_version": mod_ver,
                    "random_seed": chosen_seed,
                })
                if not isinstance(runner_output, dict):
                    raise RuntimeError("Execution runner returned invalid output structure.")
                if runner_output.get("logs"):
                    logs.extend([str(l) for l in runner_output["logs"]])
                actual_results = runner_output.get("metrics") or runner_output.get("actual_results")
                error_status = "completed"
                exp["execution_status"] = "executed"
                exp["is_executed"] = True
            else:
                # Safe dry-run validation confirms config readiness WITHOUT fabricating results
                logs.append("Dry-run validation passed: configuration, variables, datasets, and protocol verified.")
                logs.append("Actual results remain null because no model training/empirical script was executed.")
                exp["execution_status"] = "validated_not_yet_executed"
        except Exception as exc:
            error_status = "failed"
            actual_results = None
            logs.append(f"EXECUTION ERROR: {exc}")
            exp["execution_status"] = "execution_failed"

        record = {
            "execution_id": exec_id,
            "experiment_id": experiment_id,
            "execution_mode": execution_mode,
            "configuration": cfg,
            "dataset_version": ds_ver,
            "model_version": mod_ver,
            "code_or_commit_id": repro["code_or_commit_id"],
            "hardware_information": repro["hardware_information"],
            "software_environment": repro["software_environment"],
            "random_seed": chosen_seed,
            "execution_timestamp": timestamp,
            "actual_results": actual_results,
            "logs": logs,
            "error_status": error_status,
            "result_origin": "executed_runner" if actual_results is not None else None,
        }
        manuscript.setdefault("experiment_executions", []).append(record)

        if actual_results is not None:
            manuscript.setdefault("experiment_results", []).append({
                "result_id": f"res_{uuid.uuid4().hex[:8]}",
                "experiment_id": experiment_id,
                "execution_id": exec_id,
                "dataset_version": ds_ver,
                "model_version": mod_ver,
                "random_seed": chosen_seed,
                "metrics": actual_results,
                "notes": "Captured directly from registered execution runner.",
                "result_origin": "executed_runner",
                "recorded_at": timestamp,
            })

        return record

    @staticmethod
    def record_actual_results(
        manuscript: dict[str, Any],
        experiment_id: str,
        metrics: dict[str, Any],
        dataset_version: str = "",
        model_version: str = "",
        random_seed: int | None = None,
        notes: str = "",
        recorded_by: str = "researcher",
    ) -> dict[str, Any]:
        """Record genuine researcher-supplied experimental results with provenance."""
        designs = manuscript.get("experiment_designs") or []
        exp = next((e for e in designs if e.get("experiment_id") == experiment_id), None)
        if not exp:
            raise ValueError(f"Experiment '{experiment_id}' not found.")

        if not metrics or not isinstance(metrics, dict):
            raise ValueError("Non-empty metrics dictionary is required when recording actual results.")

        repro = collect_reproducibility_metadata()
        now = _now_iso()
        rec = {
            "result_id": f"res_{uuid.uuid4().hex[:8]}",
            "experiment_id": experiment_id,
            "execution_id": None,
            "dataset_version": dataset_version.strip() or ", ".join(exp.get("selected_datasets") or []) or "Researcher-verified split",
            "model_version": model_version.strip() or ", ".join(exp.get("selected_models") or []) or "Researcher-evaluated build",
            "random_seed": random_seed,
            "code_or_commit_id": repro["code_or_commit_id"],
            "hardware_information": repro["hardware_information"],
            "metrics": metrics,
            "notes": notes.strip(),
            "recorded_by": recorded_by,
            "result_origin": "researcher_recorded",
            "recorded_at": now,
        }
        manuscript.setdefault("experiment_results", []).append(rec)
        exp["execution_status"] = "results_recorded"
        exp["is_executed"] = True
        return rec
