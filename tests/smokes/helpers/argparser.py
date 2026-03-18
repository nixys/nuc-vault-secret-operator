import argparse
from pathlib import Path


SCENARIO_CHOICES = [
    "all",
    "default-empty",
    "schema-invalid-list-contract",
    "rendering-contract",
    "example-render",
]


def build_parser() -> argparse.ArgumentParser:
    repo_root = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(
        description="Run smoke tests for the nuc-vault-secret-operator chart."
    )
    parser.add_argument(
        "--chart-dir",
        default=str(repo_root),
        help="Path to the chart repository root.",
    )
    parser.add_argument(
        "--release-name",
        default="smoke",
        help="Release name used for rendered manifests.",
    )
    parser.add_argument(
        "--namespace",
        default="smoke",
        help="Namespace used for rendered namespaced resources.",
    )
    parser.add_argument(
        "--scenario",
        action="append",
        choices=SCENARIO_CHOICES,
        help="Scenario to run. May be specified multiple times. Defaults to all.",
    )
    parser.add_argument(
        "--workdir",
        default=None,
        help="Optional existing directory for staged chart and rendered manifests.",
    )
    parser.add_argument(
        "--keep-workdir",
        action="store_true",
        help="Keep the staged work directory after the run.",
    )
    return parser
