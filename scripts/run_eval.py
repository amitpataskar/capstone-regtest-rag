"""CLI: evaluate generated artifacts (Ragas/TruLens + judge + traceability).
Usage: python scripts/run_eval.py"""
import argparse


def main():
    argparse.ArgumentParser().parse_args()
    # TODO: load data/outputs/*.json; evaluation.ragas_evaluate(); llm_judge();
    #       traceability_accuracy(); write data/outputs/eval_report.{csv,md}
    raise NotImplementedError


if __name__ == "__main__":
    main()
