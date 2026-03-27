# Tests

This chart uses three complementary automated test layers:

- `tests/units/` for fast `helm-unittest` suites and backward-compatibility checks
- `tests/e2e/` for kind-based chart installation against real Vault Secrets Operator CRDs
- `tests/smokes/` for smoke scenarios that exercise full render flows

The e2e layer is kept local because it has heavier infrastructure requirements and depends on Docker, kind, outbound network access, and a reachable HashiCorp Helm repository.

## Unit Tests

Unit tests live under `tests/units/`.

They are intentionally compact and focus on chart-owned behavior rather than repeating full Vault Secrets Operator payloads field by field.

## Unit Test Layout

```text
tests/units/
├── backward_compatibility_test.sh
├── example_resources_test.yaml
├── rendering_contract_test.yaml
└── values/
    └── rendering_contract.values.yaml
```

## Covered Unit Checks

The unit layer currently covers:

1. `rendering_contract_test.yaml`
   Verifies chart-owned rendering behavior:
   - `nameOverride`
   - merged labels and annotations
   - namespace fallback for namespaced resources
   - global and per-resource `apiVersion` overrides
   - `vaultAuthRef` defaulting
   - multiple `vaultAuths` rendering
   - `vaultStaticSecrets` shorthand rendering

2. `example_resources_test.yaml`
   Uses `values.yaml.example` as a representative fixture and checks that:
   - all expected documents are rendered
   - both supported kinds have stable smoke-level assertions
   - the example stays aligned with the chart contract

3. `backward_compatibility_test.sh`
   Renders the current chart with `values.yaml` from previous stable git tags and verifies that:
   - old values files still pass `helm lint`
   - old values files still render with `helm template`
   - missing previous major, minor, or patch tags are treated as skip conditions rather than hard failures

## Running Unit Tests

Run all Helm unit suites:

```bash
helm unittest -f 'tests/units/*_test.yaml' .
```

Run the backward-compatibility script:

```bash
sh tests/units/backward_compatibility_test.sh
```

Notes:

- value file paths inside the unit suites are resolved relative to `tests/units/`
- the backward-compatibility script requires git tags to be available locally

## E2E Tests

End-to-end tests live under `tests/e2e/`.

This layer uses a shell runner around `kind`, Helm, and `kubectl` to validate that the chart can be installed into a real cluster after Vault Secrets Operator CRDs are bootstrapped by the official operator chart.

## E2E Layout

```text
tests/e2e/
├── kind.yaml
├── test-e2e.sh
└── values/
    └── install.values.yaml
```

## What the E2E Runner Does

`tests/e2e/test-e2e.sh` performs the following steps:

1. Starts a disposable kind cluster from `tests/e2e/kind.yaml`.
2. Installs Vault Secrets Operator from the official HashiCorp Helm repository.
3. Waits for `VaultAuth` and `VaultStaticSecret` CRDs to become established.
4. Runs `helm upgrade --install` against the chart root with `tests/e2e/values/install.values.yaml`.
5. Verifies the installed `VaultAuth` and `VaultStaticSecret` objects with `kubectl get`.
6. Cleans up the kind cluster on exit.

## Running E2E Tests

Run the default end-to-end flow:

```bash
bash tests/e2e/test-e2e.sh
```

Pass additional arguments through to `helm upgrade --install`:

```bash
bash tests/e2e/test-e2e.sh --debug
```

The repository also includes a local convenience [Makefile](../Makefile) for these flows:

```bash
make test-e2e
make test-e2e-debug
make test-e2e-help
```

## E2E Prerequisites

- `kubectl`
- `helm`
- outbound access to fetch the HashiCorp Helm repository and container images

For local disposable-cluster runs only:

- `docker`
- `kind`

Optional environment overrides:

- `CLUSTER_NAME`
- `K8S_VERSION`
- `VSO_VERSION`
- `VSO_NAMESPACE`
- `VSO_RELEASE_NAME`
- `E2E_NAMESPACE`
- `RELEASE_NAME`

## Smoke Tests

This chart includes smoke tests under `tests/smokes/`.

The structure is intentionally split into small reusable layers:

- `run/` contains the entry point
- `scenarios/` orchestrates complete smoke flows
- `steps/` contains reusable operations
- `fixtures/` contains dedicated smoke-test values files

## Directory Layout

```text
tests/smokes/
├── helpers/
│   └── argparser.py
├── fixtures/
│   ├── invalid-list-contract.values.yaml
│   └── rendering-contract.values.yaml
├── run/
│   └── smoke.py
├── schemas/
│   ├── vaultauth-secrets.hashicorp.com-v1beta1.json
│   └── vaultstaticsecret-secrets.hashicorp.com-v1beta1.json
├── scenarios/
│   └── smoke.py
├── steps/
│   ├── chart.py
│   ├── helm.py
│   ├── kubeconform.py
│   ├── render.py
│   └── system.py
└── requirements.txt
```

## Covered Scenarios

The smoke suite currently covers:

1. `default-empty`
   Verifies that the chart renders no manifests with default values.

2. `schema-invalid-list-contract`
   Verifies that `values.schema.json` is active and rejects invalid list-based values for `vaultStaticSecrets`.

3. `rendering-contract`
   Verifies chart-owned behavior:
   - `nameOverride`
   - merged labels and annotations
   - namespace fallback for namespaced resources
   - global and per-resource `apiVersion` override behavior

4. `example-render`
   Renders `values.yaml.example` and verifies that multiple `VaultAuth` and `VaultStaticSecret` resources are produced from the example configuration.

5. `example-kubeconform`
   Renders `values.yaml.example` and validates all rendered example resources with `kubeconform` against local smoke-level schemas for the Vault Secrets Operator CRDs.

## Prerequisites

- `python3`
- `helm`
- `kubeconform`
- `PyYAML`

Install Python dependency:

```bash
pip3 install -r tests/smokes/requirements.txt
```

## How the Suite Works

The smoke runner does not execute Helm directly in the repository root.
It stages a temporary copy of the chart files needed for rendering, runs Helm commands inside that staged directory, and then performs focused assertions against the produced manifests.

This keeps smoke execution isolated from unrelated local files and makes it easier to validate the chart as a self-contained package.

The `example-kubeconform` scenario uses the local schemas under `tests/smokes/schemas/` so it can validate custom resources without relying on outbound network access.
