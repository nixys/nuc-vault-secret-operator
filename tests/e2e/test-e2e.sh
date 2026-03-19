#!/usr/bin/env bash

set -o errexit
set -o nounset
set -o pipefail

ROOT_DIR="$(git rev-parse --show-toplevel)"
SCRIPT_DIR="${ROOT_DIR}/tests/e2e"
CLUSTER_CREATED=false
CLUSTER_NAME="${CLUSTER_NAME:-$(mktemp -u "nuc-vault-secret-operator-e2e-XXXXXXXXXX" | tr "[:upper:]" "[:lower:]")}"
# kindest/node images are published on kind's cadence, not for every Kubernetes patch release.
K8S_VERSION="${K8S_VERSION:-v1.35.0}"
VSO_VERSION="${VSO_VERSION:-0.10.0}"
VSO_NAMESPACE="${VSO_NAMESPACE:-vault-secrets-operator}"
VSO_RELEASE_NAME="${VSO_RELEASE_NAME:-vault-secrets-operator}"
E2E_NAMESPACE="${E2E_NAMESPACE:-nuc-vault-secret-operator-e2e}"
RELEASE_NAME="${RELEASE_NAME:-nuc-vault-secret-operator-e2e}"
VALUES_FILE="tests/e2e/values/install.values.yaml"

RED='\033[0;31m'
YELLOW='\033[0;33m'
RESET='\033[0m'

log_error() { echo -e "${RED}Error:${RESET} $1" >&2; }
log_info() { echo -e "$1"; }
log_warn() { echo -e "${YELLOW}Warning:${RESET} $1" >&2; }

show_help() {
  echo "Usage: $(basename "$0") [helm upgrade/install options]"
  echo ""
  echo "Create a kind cluster, install Vault Secrets Operator via the official HashiCorp Helm chart, and run Helm install/upgrade against the root chart."
  echo "Unknown arguments are passed through to 'helm upgrade --install'."
  echo ""
  echo "Environment overrides:"
  echo "  CLUSTER_NAME       Kind cluster name"
  echo "  K8S_VERSION        kindest/node tag"
  echo "  VSO_VERSION        Vault Secrets Operator Helm chart version"
  echo "  VSO_NAMESPACE      Namespace for the VSO installation"
  echo "  VSO_RELEASE_NAME   Helm release name for the VSO installation"
  echo "  E2E_NAMESPACE      Namespace used for this chart install"
  echo "  RELEASE_NAME       Helm release name for this chart install"
  echo ""
}

verify_prerequisites() {
  for bin in docker kind kubectl helm; do
    if ! command -v "${bin}" >/dev/null 2>&1; then
      log_error "${bin} is not installed"
      exit 1
    fi
  done
}

cleanup() {
  local exit_code=$?

  if [ "${exit_code}" -ne 0 ] && [ "${CLUSTER_CREATED}" = true ]; then
    dump_cluster_state || true
  fi

  log_info "Cleaning up resources"

  if [ "${CLUSTER_CREATED}" = true ]; then
    log_info "Removing kind cluster ${CLUSTER_NAME}"
    if kind get clusters | grep -q "${CLUSTER_NAME}"; then
      kind delete cluster --name="${CLUSTER_NAME}"
    else
      log_warn "kind cluster ${CLUSTER_NAME} not found"
    fi
  fi

  exit "${exit_code}"
}

dump_cluster_state() {
  log_warn "Dumping Vault Secret Operator resources from ${CLUSTER_NAME}"
  kubectl get crd vaultauths.secrets.hashicorp.com vaultstaticsecrets.secrets.hashicorp.com || true
  kubectl get vaultauths.secrets.hashicorp.com,vaultstaticsecrets.secrets.hashicorp.com -A || true
  kubectl get pods -A || true
}

create_kind_cluster() {
  log_info "Creating kind cluster ${CLUSTER_NAME}"

  if kind get clusters | grep -q "${CLUSTER_NAME}"; then
    log_error "kind cluster ${CLUSTER_NAME} already exists"
    exit 1
  fi

  kind create cluster \
    --name="${CLUSTER_NAME}" \
    --config="${SCRIPT_DIR}/kind.yaml" \
    --image="kindest/node:${K8S_VERSION}" \
    --wait=60s

  CLUSTER_CREATED=true
  echo
}

install_vso() {
  log_info "Installing Vault Secrets Operator ${VSO_VERSION}"
  helm repo add hashicorp https://helm.releases.hashicorp.com --force-update
  helm repo update

  kubectl get namespace "${VSO_NAMESPACE}" >/dev/null 2>&1 || kubectl create namespace "${VSO_NAMESPACE}"

  helm upgrade --install \
    "${VSO_RELEASE_NAME}" \
    hashicorp/vault-secrets-operator \
    --version "${VSO_VERSION}" \
    --namespace "${VSO_NAMESPACE}" \
    --wait \
    --timeout 300s

  kubectl wait --for=condition=Established --timeout=120s crd/vaultauths.secrets.hashicorp.com
  kubectl wait --for=condition=Established --timeout=120s crd/vaultstaticsecrets.secrets.hashicorp.com
  echo
}

ensure_namespace() {
  log_info "Ensuring namespace ${E2E_NAMESPACE} exists"
  kubectl get namespace "${E2E_NAMESPACE}" >/dev/null 2>&1 || kubectl create namespace "${E2E_NAMESPACE}"
  echo
}

install_chart() {
  local helm_args=(
    upgrade
    --install
    "${RELEASE_NAME}"
    "${ROOT_DIR}"
    --namespace "${E2E_NAMESPACE}"
    -f "${ROOT_DIR}/${VALUES_FILE}"
    --wait
    --timeout 300s
  )

  if [ "$#" -gt 0 ]; then
    helm_args+=("$@")
  fi

  log_info "Installing chart with Helm"
  helm "${helm_args[@]}"
  echo
}

verify_release_resources() {
  log_info "Verifying installed Vault Secret Operator resources"
  kubectl -n "${E2E_NAMESPACE}" get vaultauth e2e-auth
  kubectl -n "${E2E_NAMESPACE}" get vaultstaticsecret e2e-config
  kubectl -n "${E2E_NAMESPACE}" get vaultstaticsecret e2e-env
  echo
}

parse_args() {
  for arg in "$@"; do
    case "${arg}" in
      -h|--help)
        show_help
        exit 0
        ;;
    esac
  done
}

main() {
  parse_args "$@"
  verify_prerequisites

  trap cleanup EXIT

  create_kind_cluster
  install_vso
  ensure_namespace
  install_chart "$@"
  verify_release_resources

  log_info "End-to-end checks completed successfully"
}

main "$@"
