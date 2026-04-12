from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from tests.smokes.steps import chart, helm, kubeconform, render, system


@dataclass
class SmokeContext:
    repo_root: Path
    workdir: Path
    chart_dir: Path
    render_dir: Path
    release_name: str
    namespace: str
    kubeconform_bin: str
    kubeconform_kubernetes_version: str
    kubeconform_schema_location: str
    kubeconform_skip_kinds: str

    @property
    def example_values(self) -> Path:
        return self.repo_root / "values.yaml.example"

    @property
    def rendering_contract_values(self) -> Path:
        return self.repo_root / "tests" / "smokes" / "fixtures" / "rendering-contract.values.yaml"

    @property
    def invalid_list_contract_values(self) -> Path:
        return self.repo_root / "tests" / "smokes" / "fixtures" / "invalid-list-contract.values.yaml"


def render_example(context: SmokeContext, output_name: str) -> tuple[Path, list[dict]]:
    helm.lint(
        context.chart_dir,
        values_file=context.example_values,
        workdir=context.workdir,
    )
    output_path = context.render_dir / output_name
    helm.template(
        context.chart_dir,
        release_name=context.release_name,
        namespace=context.namespace,
        values_file=context.example_values,
        output_path=output_path,
        workdir=context.workdir,
    )
    return output_path, render.load_documents(output_path)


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
    render.assert_doc_count(documents, 4)

    hcp_auth = render.select_document(documents, kind="HCPAuth", name="merged-hcp-auth")
    render.assert_path(hcp_auth, "apiVersion", "example.net/v1alpha1")
    render.assert_path(hcp_auth, "metadata.namespace", context.namespace)
    render.assert_path(
        hcp_auth,
        "metadata.labels[app.kubernetes.io/name]",
        "vault-platform",
    )
    render.assert_path(hcp_auth, "metadata.labels.platform", "vso")
    render.assert_path(hcp_auth, "metadata.labels.component", "hcp-auth")
    render.assert_path(hcp_auth, "metadata.labels.tier", "control")
    render.assert_path(hcp_auth, "metadata.annotations.team", "platform")
    render.assert_path(hcp_auth, "metadata.annotations.note", "external-hcp")
    render.assert_path(hcp_auth, "spec.servicePrincipal.secretRef", "hcp-sp")

    vault_auth = render.select_document(documents, kind="VaultAuth", name="merged-auth")
    render.assert_path(vault_auth, "apiVersion", "example.net/v1alpha2")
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
    render.assert_path(vault_auth, "spec.vaultConnectionRef", "merged-connection")
    render.assert_path(vault_auth, "spec.namespace", "team-merged")
    render.assert_path(vault_auth, "spec.allowedNamespaces[0]", "apps")
    render.assert_path(vault_auth, "spec.headers[x-auth-source]", "merged")
    render.assert_path(vault_auth, "spec.mount", "kubernetes_eks")
    render.assert_path(vault_auth, "spec.kubernetes.role", "merged-role")

    connection = render.select_document(
        documents, kind="VaultConnection", name="merged-connection"
    )
    render.assert_path(connection, "apiVersion", "example.net/v1alpha3")
    render.assert_path(connection, "metadata.namespace", context.namespace)
    render.assert_path(connection, "metadata.labels.component", "connection")
    render.assert_path(connection, "metadata.annotations.note", "external-connection")
    render.assert_path(connection, "spec.address", "https://vault.example.net:8200")

    secret = render.select_document(
        documents, kind="VaultStaticSecret", name="merged-secret"
    )
    render.assert_path(secret, "apiVersion", "example.net/v1alpha4")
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
    render.assert_path(secret, "spec.namespace", "team-merged")
    render.assert_path(secret, "spec.version", 7)
    render.assert_path(secret, "spec.hmacSecretData", False)
    render.assert_path(secret, "spec.destination.name", "app-secret")
    render.assert_path(secret, "spec.destination.type", "kubernetes.io/dockerconfigjson")
    render.assert_path(secret, "spec.destination.overwrite", True)
    render.assert_path(secret, "spec.destination.labels[synced-by]", "merged")
    render.assert_path(secret, "spec.destination.annotations.source", "merged")
    render.assert_path(secret, "spec.destination.transformation.excludes[0]", "password")
    render.assert_path(secret, "spec.syncConfig.instantUpdates", True)
    render.assert_path_missing(secret, "spec.destination.create")


def check_example_render(context: SmokeContext) -> None:
    _, documents = render_example(context, "example-render.yaml")
    render.assert_doc_count(documents, 18)
    render.assert_kinds(
        documents,
        {
            "HCPAuth",
            "HCPVaultSecretsApp",
            "SecretTransformation",
            "VaultAuth",
            "VaultAuthGlobal",
            "VaultConnection",
            "VaultDynamicSecret",
            "VaultPKISecret",
            "VaultStaticSecret",
        },
    )

    app_hcp_auth = render.select_document(documents, kind="HCPAuth", name="app-hcp-auth")
    render.assert_path(app_hcp_auth, "metadata.namespace", "secrets-system")
    render.assert_path(app_hcp_auth, "spec.servicePrincipal.secretRef", "hcp-app-sp")

    jobs_hcp_auth = render.select_document(documents, kind="HCPAuth", name="jobs-hcp-auth")
    render.assert_path(jobs_hcp_auth, "metadata.namespace", "secrets-system")
    render.assert_path(jobs_hcp_auth, "spec.servicePrincipal.secretRef", "hcp-jobs-sp")

    app_hcp_app = render.select_document(
        documents, kind="HCPVaultSecretsApp", name="app-secrets-app"
    )
    render.assert_path(app_hcp_app, "metadata.namespace", "app")
    render.assert_path(app_hcp_app, "spec.destination.name", "app-hcp-config")

    jobs_transformation = render.select_document(
        documents, kind="SecretTransformation", name="jobs-transformation"
    )
    render.assert_path(jobs_transformation, "metadata.namespace", "jobs")
    render.assert_path(jobs_transformation, "spec.includes[0]", "username")

    vault_auth = render.select_document(documents, kind="VaultAuth", name="app-auth")
    render.assert_path(vault_auth, "metadata.namespace", "secrets-system")
    render.assert_path(vault_auth, "spec.vaultConnectionRef", "primary-vault")
    render.assert_path(vault_auth, "spec.vaultAuthGlobalRef.name", "shared-kubernetes-auth")
    render.assert_path(vault_auth, "spec.namespace", "team-a")
    render.assert_path(vault_auth, "spec.kubernetes.serviceAccount", "app-sa")
    render.assert_path(vault_auth, "spec.kubernetes.tokenExpirationSeconds", 900)

    jobs_auth = render.select_document(documents, kind="VaultAuth", name="jobs-auth")
    render.assert_path(jobs_auth, "metadata.namespace", "secrets-system")
    render.assert_path(jobs_auth, "spec.method", "jwt")
    render.assert_path(jobs_auth, "spec.jwt.secretRef", "jobs-jwt")
    render.assert_path(jobs_auth, "spec.storageEncryption.keyName", "jobs-auth-cache")

    shared_auth_global = render.select_document(
        documents, kind="VaultAuthGlobal", name="shared-kubernetes-auth"
    )
    render.assert_path(shared_auth_global, "spec.defaultAuthMethod", "kubernetes")
    render.assert_path(shared_auth_global, "spec.kubernetes.audiences[0]", "vault")

    primary_connection = render.select_document(
        documents, kind="VaultConnection", name="primary-vault"
    )
    render.assert_path(primary_connection, "spec.address", "https://vault.service.consul:8200")

    dynamic_secret = render.select_document(
        documents, kind="VaultDynamicSecret", name="db-creds"
    )
    render.assert_path(dynamic_secret, "spec.destination.name", "app-db-creds")
    render.assert_path(dynamic_secret, "spec.rolloutRestartTargets[0].name", "app-api")

    pki_secret = render.select_document(documents, kind="VaultPKISecret", name="api-tls")
    render.assert_path(pki_secret, "spec.role", "app")
    render.assert_path(pki_secret, "spec.commonName", "api.example.internal")

    app_config = render.select_document(
        documents, kind="VaultStaticSecret", name="app-config"
    )
    render.assert_path(app_config, "metadata.namespace", "app")
    render.assert_path(app_config, "spec.namespace", "team-a")
    render.assert_path(app_config, "spec.version", 3)
    render.assert_path(app_config, "spec.hmacSecretData", True)
    render.assert_path(app_config, "spec.destination.name", "app-config-secret")
    render.assert_path(app_config, "spec.destination.overwrite", True)
    render.assert_path(app_config, "spec.destination.labels[synced-by]", "vso")
    render.assert_path(app_config, "spec.destination.annotations[secret-source]", "vault")
    render.assert_path(
        app_config, "spec.destination.transformation.excludes[0]", "password"
    )
    render.assert_path(app_config, "spec.syncConfig.instantUpdates", True)
    render.assert_path(app_config, "spec.rolloutRestartTargets[1].kind", "StatefulSet")
    render.assert_path(app_config, "spec.rolloutRestartTargets[1].name", "app-worker")

    jobs_env = render.select_document(documents, kind="VaultStaticSecret", name="jobs-env")
    render.assert_path(jobs_env, "spec.vaultAuthRef", "jobs-auth")
    render.assert_path(jobs_env, "spec.namespace", "team-b")
    render.assert_path(jobs_env, "spec.version", 1)
    render.assert_path(jobs_env, "spec.hmacSecretData", False)
    render.assert_path(jobs_env, "spec.destination.type", "kubernetes.io/basic-auth")
    render.assert_path_missing(jobs_env, "spec.destination.create")


def check_example_kubeconform(context: SmokeContext) -> None:
    output_path, documents = render_example(context, "example-kubeconform.yaml")
    render.assert_doc_count(documents, 18)

    payload = kubeconform.validate(
        manifest_path=output_path,
        kube_version=context.kubeconform_kubernetes_version,
        kubeconform_bin=context.kubeconform_bin,
        schema_location=context.kubeconform_schema_location,
        skip_kinds=context.kubeconform_skip_kinds,
    )
    summary = payload.get("summary", {})
    valid = summary.get("valid", 0)
    skipped = summary.get("skipped", 0)
    expected = len(documents)
    if valid != expected or skipped != 0:
        raise system.TestFailure(
            "kubeconform summary did not validate every rendered example resource: "
            f"valid={valid}, skipped={skipped}, expected={expected}"
        )


SCENARIOS: list[tuple[str, Callable[[SmokeContext], None]]] = [
    ("default-empty", check_default_empty),
    ("schema-invalid-list-contract", check_schema_invalid_list_contract),
    ("rendering-contract", check_rendering_contract),
    ("example-render", check_example_render),
    ("example-kubeconform", check_example_kubeconform),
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
        kubeconform_bin=args.kubeconform_bin,
        kubeconform_kubernetes_version=args.kubeconform_kubernetes_version,
        kubeconform_schema_location=args.kubeconform_schema_location,
        kubeconform_skip_kinds=args.kubeconform_skip_kinds,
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
