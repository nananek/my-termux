#!/data/data/com.termux/files/usr/bin/bash
# Termux を初期状態から Ansible が動く状態にし、site.yml を適用する。
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ANSIBLE_CORE_VERSION="2.22.1"
VENV="${HOME}/.local/share/ansible-venv"

log() {
  printf '==> %s\n' "$*" >&2
}

if [ -z "${PREFIX:-}" ] || [ ! -d "${PREFIX}/bin" ]; then
  echo "Termux の bash で実行してください（PREFIX が見つかりません）" >&2
  exit 1
fi

log "パッケージ一覧を更新"
pkg update -y

log "Ansible 実行に必要なパッケージを導入"
pkg install -y \
  bash-completion \
  git \
  openssh \
  okc-agents \
  procps \
  termux-tools \
  python \
  python-pip \
  python-cryptography

# Termux の Python は Android 向けビルドで manylinux の wheel を使えない。
# cryptography は pkg 版を --system-site-packages で共有し、pip には触らせない。
if [ ! -x "${VENV}/bin/python" ]; then
  log "venv を作成: ${VENV}"
  mkdir -p "$(dirname "${VENV}")"
  python -m venv --system-site-packages "${VENV}"
fi

log "ansible-core ${ANSIBLE_CORE_VERSION} を導入"
"${VENV}/bin/python" -m pip install --quiet --upgrade pip
"${VENV}/bin/python" -m pip install --quiet "ansible-core==${ANSIBLE_CORE_VERSION}"

log "playbook を適用"
cd "${REPO_DIR}"
exec "${VENV}/bin/ansible-playbook" -i inventory/hosts.yml site.yml "$@"
