"""CLI: run the end-to-end multi-agent pipeline for a scope/EPIC.
Usage: python scripts/run_pipeline.py --scope "Originator profile migration" [--execute]"""
import argparse


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scope", required=True, help="EPIC / scope to generate requirements+tests for")
    ap.add_argument("--execute", action="store_true", help="run stretch execution against the simulator")
    ap.parse_args()
    # TODO: load_settings(); orchestration.run_pipeline(scope, cfg); write data/outputs/*
    raise NotImplementedError


if __name__ == "__main__":
    main()
