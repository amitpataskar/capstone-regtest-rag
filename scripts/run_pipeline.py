"""CLI: run the FULL pipeline for a scope — generation -> red-team -> evaluation.

Each stage still runs as its own short subprocess (the stage-resumable design), so this
driver adds sequencing, not risk: a killed run resumes from the last persisted call.

Usage:
  python -u scripts/run_pipeline.py --scope "Originator profile migration and validation"
  python -u scripts/run_pipeline.py --scope "..." --phases redteam,eval
"""
import sys, subprocess, argparse, time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

GEN_STAGES = ["freqs", "treqs", "scenarios", "cases", "report"]


def run(script: str, *args: str) -> int:
    cmd = [sys.executable, "-u", str(REPO / "scripts" / script), *args]
    print(f"\n=== {script} {' '.join(args)} ===", flush=True)
    return subprocess.run(cmd, cwd=REPO).returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scope", required=True, help="EPIC / scope to run end-to-end")
    ap.add_argument("--phases", default="generation,redteam,eval",
                    help="comma list: discover, generation, redteam, eval")
    args = ap.parse_args()
    phases = [p.strip() for p in args.phases.split(",") if p.strip()]
    t0 = time.time()

    if "discover" in phases:
        if run("discover_epics.py"):
            print("EPIC discovery failed - stopping."); sys.exit(1)
    if "generation" in phases:
        for stage in GEN_STAGES:
            if run("generate_tests.py", "--scope", args.scope, "--stage", stage):
                print(f"generation stage '{stage}' failed - stopping."); sys.exit(1)
    if "redteam" in phases:
        if run("run_redteam.py", "--scope", args.scope, "--stage", "auto"):
            print("red-team phase failed - stopping."); sys.exit(1)
    if "eval" in phases:
        if run("run_eval.py", "--scope", args.scope, "--stage", "auto"):
            print("evaluation phase failed - stopping."); sys.exit(1)

    print(f"\nEnd-to-end complete in {(time.time()-t0)/60:.1f} min "
          f"- see data/outputs/", flush=True)


if __name__ == "__main__":
    main()
