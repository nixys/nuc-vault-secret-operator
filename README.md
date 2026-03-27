# NUC Vault Secret Operator

[![Artifact Hub](https://img.shields.io/endpoint?url=https://artifacthub.io/badge/repository/nuc-vault-secret-operator)](https://artifacthub.io/packages/search?repo=nuc-vault-secret-operator)

Helm chart for rendering HashiCorp Vault Secret Operator resources from declarative values.

The chart does not install Vault Secret Operator CRDs or the operator itself. It renders `VaultAuth` and `VaultStaticSecret` resources expected to be supported by the target cluster.

## Quick Start

Add the Nixys chart repository:

```bash
helm repo add nixys https://registry.nixys.io/chartrepo/public
# or
helm repo add nixys https://registry.nixys.ru/chartrepo/public
```

Install the chart:

```bash
helm install nuc-vault-secret-operator . \
  --namespace secrets-system \
  --create-namespace \
  -f values.yaml.example
```

Install the local README generator hook:

```bash
pre-commit install
pre-commit install-hooks
```

## Supported Resources

- `VaultAuth`
- `VaultStaticSecret`

## Values Model

The chart exposes a `vaultAuths` map keyed by resource name, a backward-compatible legacy `vaultAuth` object, and a `vaultStaticSecrets` map keyed by resource name.

Global controls:

- `nameOverride`
- `releasePrefix`
- `commonLabels`
- `commonAnnotations`
- `global`
- `apiVersions.*`

The values contract is validated by [values.schema.json](values.schema.json).

## Helm Values

This section is generated from [values.yaml](values.yaml) by `helm-docs`. Edit [values.yaml](values.yaml) comments or [docs/README.md.gotmpl](docs/README.md.gotmpl), then run `pre-commit run helm-docs --all-files` or `make docs`.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| apiVersions.vaultAuth | string | `"secrets.hashicorp.com/v1beta1"` | Default apiVersion for VaultAuth resources. |
| apiVersions.vaultStaticSecret | string | `"secrets.hashicorp.com/v1beta1"` | Default apiVersion for VaultStaticSecret resources. |
| commonAnnotations | object | `{}` | Extra annotations applied to every rendered resource in addition to Helm hook annotations. |
| commonLabels | object | `{}` | Extra labels applied to every rendered resource. |
| enabled | bool | `true` |  |
| global | object | `{}` | Arbitrary global values available to tpl-rendered strings. |
| nameOverride | string | `""` | Override the generated base name if needed. |
| releasePrefix | string | `""` | Optional release prefix used for generated names. |
| vaultAuth | object | {} | Deprecated single VaultAuth resource configuration kept for backward compatibility. |
| vaultAuths | object | `{"__helm_docs_example__":{"annotations":{},"apiVersion":"secrets.hashicorp.com/v1beta1","labels":{},"method":"kubernetes","mount":"kubernetes_esxi","namespace":"documentation-placeholder","role":"app-role","serviceAccount":"default","spec":{}}}` | VaultAuth resources keyed by resource name. |
| vaultAuths.__helm_docs_example__.annotations | object | `{}` | Resource-specific annotations. |
| vaultAuths.__helm_docs_example__.apiVersion | string | `"secrets.hashicorp.com/v1beta1"` | Per-resource apiVersion override. |
| vaultAuths.__helm_docs_example__.labels | object | `{}` | Resource-specific labels. |
| vaultAuths.__helm_docs_example__.method | string | `"kubernetes"` | Vault auth method. |
| vaultAuths.__helm_docs_example__.mount | string | `"kubernetes_esxi"` | Vault auth mount. |
| vaultAuths.__helm_docs_example__.namespace | string | `"documentation-placeholder"` | Namespace for the VaultAuth resource. Defaults to the Helm release namespace. |
| vaultAuths.__helm_docs_example__.role | string | `"app-role"` | Vault role. |
| vaultAuths.__helm_docs_example__.serviceAccount | string | `"default"` | Kubernetes ServiceAccount used by VSO. |
| vaultAuths.__helm_docs_example__.spec | object | `{}` | Optional raw spec rendered as-is. When set, shorthand fields above are ignored. |
| vaultStaticSecrets | object | `{"__helm_docs_example__":{"annotations":{},"apiVersion":"secrets.hashicorp.com/v1beta1","create":true,"destSec":"app-secret","destinationType":"","labels":{},"mount":"develop","namespace":"documentation-placeholder","path":"application/dev/envs","refreshAfter":"1m","restartTargets":[],"spec":{},"type":"Opaque","vaultAuthRef":"documentation-placeholder","vaultType":"kv-v2"}}` | VaultStaticSecret resources keyed by resource name. |
| vaultStaticSecrets.__helm_docs_example__.annotations | object | `{}` | Resource-specific annotations. |
| vaultStaticSecrets.__helm_docs_example__.apiVersion | string | `"secrets.hashicorp.com/v1beta1"` | Per-resource apiVersion override. |
| vaultStaticSecrets.__helm_docs_example__.create | bool | `true` | Whether VSO should create the destination Secret. |
| vaultStaticSecrets.__helm_docs_example__.destSec | string | `"app-secret"` | Destination Kubernetes Secret name. Defaults to the map key. |
| vaultStaticSecrets.__helm_docs_example__.destinationType | string | `""` | Optional explicit destination Secret type. |
| vaultStaticSecrets.__helm_docs_example__.labels | object | `{}` | Resource-specific labels. |
| vaultStaticSecrets.__helm_docs_example__.mount | string | `"develop"` | Vault mount. |
| vaultStaticSecrets.__helm_docs_example__.namespace | string | `"documentation-placeholder"` | Namespace for the VaultStaticSecret resource. Defaults to the Helm release namespace. |
| vaultStaticSecrets.__helm_docs_example__.path | string | `"application/dev/envs"` | Vault path. |
| vaultStaticSecrets.__helm_docs_example__.refreshAfter | string | `"1m"` | Secret refresh interval. |
| vaultStaticSecrets.__helm_docs_example__.restartTargets | list | `[]` | Optional rollout restart targets. |
| vaultStaticSecrets.__helm_docs_example__.spec | object | `{}` | Optional raw spec rendered as-is. When set, shorthand fields above are ignored. |
| vaultStaticSecrets.__helm_docs_example__.type | string | `"Opaque"` | Destination Kubernetes Secret type. Kept compatible with the previous chart format. |
| vaultStaticSecrets.__helm_docs_example__.vaultAuthRef | string | `"documentation-placeholder"` | VaultAuth reference. Defaults to `global.project`, the sole `vaultAuths` key, legacy `vaultAuth.name`, or the generated chart fullname for legacy `vaultAuth`. |
| vaultStaticSecrets.__helm_docs_example__.vaultType | string | `"kv-v2"` | Secret engine type for VSO. |

## Included Values Files

- [values.yaml](values.yaml): minimal defaults that render no resources.
- [values.yaml.example](values.yaml.example): complete example covering both supported resource types.

## Testing

Representative local commands:

```bash
helm lint . -f values.yaml.example
helm template nuc-vault-secret-operator . -f values.yaml.example
helm unittest -f 'tests/units/*_test.yaml' .
sh tests/units/backward_compatibility_test.sh
python3 tests/smokes/run/smoke.py
make test-smoke-fast
```
