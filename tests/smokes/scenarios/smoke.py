from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from tests.smokes.steps import chart, helm, render, system


@dataclass
class SmokeContext:
    repo_root: Path
    workdir: Path
    chart_dir: Path
    render_dir: Path
    release_name: str
    namespace: str

    @property
    def example_values(self) -> Path:
        return self.repo_root / "values.yaml.example"

    @property
    def rendering_contract_values(self) -> Path:
        return self.repo_root / "tests" / "smokes" / "fixtures" / "rendering-contract.values.yaml"

    @property
    def invalid_list_contract_values(self) -> Path:
        return self.repo_root / "tests" / "smokes" / "fixtures" / "invalid-list-contract.values.yaml"


def check_default_empty(context: SmokeContext) -> None:
    helm.lint(context.chart_dir, workdir=context.workdir)
    output_path = context.render_dir / "default-empty.yaml"
    helm.template(
        context.chart_dir,
        release_name=context.release_name,
        namespace=context.namespace,
        output_path=output_path,
        workdir=context.workdir,
    )
    documents = render.load_documents(output_path)
    render.assert_doc_count(documents, 0)


def check_schema_invalid_list_contract(context: SmokeContext) -> None:
    result = helm.lint(
        context.chart_dir,
        values_file=context.invalid_list_contract_values,
        workdir=context.workdir,
        check=False,
    )
    if result.returncode == 0:
        raise system.TestFailure(
            "helm lint unexpectedly succeeded for invalid list-based values"
        )

    combined_output = f"{result.stdout}\n{result.stderr}"
    if "vaultStaticSecrets" not in combined_output or "object" not in combined_output:
        raise system.TestFailure(
            "helm lint failed for invalid values, but the error does not mention the object-based map contract"
        )


def check_rendering_contract(context: SmokeContext) -> None:
    helm.lint(
        context.chart_dir,
        values_file=context.rendering_contract_values,
        workdir=context.workdir,
    )
    output_path = context.render_dir / "rendering-contract.yaml"
    helm.template(
        context.chart_dir,
        release_name=context.release_name,
        namespace=context.namespace,
        values_file=context.rendering_contract_values,
        output_path=output_path,
        workdir=context.workdir,
    )

    documents = render.load_documents(output_path)
    render.assert_doc_count(documents, 2)

    vault_auth = render.select_document(documents, kind="VaultAuth", name="merged-auth")
    render.assert_path(vault_auth, "apiVersion", "example.net/v1alpha1")
    render.assert_path(vault_auth, "metadata.namespace", context.namespace)
    render.assert_path(
        vault_auth,
        "metadata.labels[app.kubernetes.io/name]",
        "vault-platform",
    )
    render.assert_path(vault_auth, "metadata.labels.platform", "vso")
    render.assert_path(vault_auth, "metadata.labels.component", "auth")
    render.assert_path(vault_auth, "metadata.labels.tier", "control")
    render.assert_path(vault_auth, "metadata.annotations.team", "platform")
    render.assert_path(vault_auth, "metadata.annotations.note", "external")
    render.assert_path(vault_auth, "spec.mount", "kubernetes_eks")
    render.assert_path(vault_auth, "spec.kubernetes.role", "merged-role")

    secret = render.select_document(
        documents, kind="VaultStaticSecret", name="merged-secret"
    )
    render.assert_path(secret, "apiVersion", "example.net/v1alpha2")
    render.assert_path(secret, "metadata.namespace", context.namespace)
    render.assert_path(
        secret,
        "metadata.labels[app.kubernetes.io/name]",
        "vault-platform",
    )
    render.assert_path(secret, "metadata.labels.component", "secret")
    render.assert_path(secret, "metadata.annotations.team", "platform")
    render.assert_path(secret, "metadata.annotations.note", "external-secret")
    render.assert_path(secret, "spec.vaultAuthRef", "merged-auth")
    render.assert_path(secret, "spec.destination.name", "app-secret")
    render.assert_path(secret, "spec.destination.type", "kubernetes.io/dockerconfigjson")
    render.assert_path_missing(secret, "spec.destination.create")


def check_example_render(context: SmokeContext) -> None:
    helm.lint(
        context.chart_dir,
        values_file=context.example_values,
        workdir=context.workdir,
    )
    output_path = context.render_dir / "example-render.yaml"
    helm.template(
        context.chart_dir,
        release_name=context.release_name,
        namespace=context.namespace,
        values_file=context.example_values,
        output_path=output_path,
        workdir=context.workdir,
    )

    documents = render.load_documents(output_path)
    render.assert_doc_count(documents, 5)
    render.assert_kinds(
        documents,
        {
            "VaultAuth",
            "VaultStaticSecret",
        },
    )

    vault_auth = render.select_document(documents, kind="VaultAuth", name="app-auth")
    render.assert_path(vault_auth, "metadata.namespace", "secrets-system")
    render.assert_path(vault_auth, "spec.kubernetes.serviceAccount", "app-sa")

    jobs_auth = render.select_document(documents, kind="VaultAuth", name="jobs-auth")
    render.assert_path(jobs_auth, "metadata.namespace", "secrets-system")
    render.assert_path(jobs_auth, "spec.kubernetes.serviceAccount", "jobs-sa")

    app_config = render.select_document(
        documents, kind="VaultStaticSecret", name="app-config"
    )
    render.assert_path(app_config, "metadata.namespace", "app")
    render.assert_path(app_config, "spec.destination.name", "app-config-secret")
    render.assert_path(app_config, "spec.rolloutRestartTargets[1].kind", "StatefulSet")
    render.assert_path(app_config, "spec.rolloutRestartTargets[1].name", "app-worker")

    app_env = render.select_document(documents, kind="VaultStaticSecret", name="app-env")
    render.assert_path(app_env, "spec.vaultAuthRef", "app-auth")
    render.assert_path(app_env, "spec.destination.type", "kubernetes.io/basic-auth")
    render.assert_path_missing(app_env, "spec.destination.create")

    jobs_env = render.select_document(documents, kind="VaultStaticSecret", name="jobs-env")
    render.assert_path(jobs_env, "spec.vaultAuthRef", "jobs-auth")
    render.assert_path(jobs_env, "spec.destination.create", True)


SCENARIOS: list[tuple[str, Callable[[SmokeContext], None]]] = [
    ("default-empty", check_default_empty),
    ("schema-invalid-list-contract", check_schema_invalid_list_contract),
    ("rendering-contract", check_rendering_contract),
    ("example-render", check_example_render),
]


def run_smoke_suite(args) -> int:
    scenario_map = dict(SCENARIOS)
    requested = args.scenario or ["all"]
    if "all" in requested:
        selected = [name for name, _ in SCENARIOS]
    else:
        selected = requested

    repo_root = Path(args.chart_dir).resolve()
    workdir, chart_dir = chart.stage_chart(repo_root, args.workdir)
    context = SmokeContext(
        repo_root=repo_root,
        workdir=workdir,
        chart_dir=chart_dir,
        render_dir=workdir / "rendered",
        release_name=args.release_name,
        namespace=args.namespace,
    )
    context.render_dir.mkdir(parents=True, exist_ok=True)

    failures: list[tuple[str, str]] = []
    try:
        for name in selected:
            system.log(f"=== scenario: {name} ===")
            try:
                scenario_map[name](context)
            except Exception as exc:
                failures.append((name, str(exc)))
                system.log(f"FAILED: {name}: {exc}")
            else:
                system.log(f"PASSED: {name}")
    finally:
        if args.keep_workdir:
            system.log(f"workdir kept at {workdir}")
        else:
            chart.cleanup(workdir)

    if failures:
        system.log("=== summary: failures ===")
        for name, message in failures:
            system.log(f"- {name}: {message}")
        return 1

    system.log("=== summary: all smoke scenarios passed ===")
    return 0
