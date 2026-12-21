#!/usr/bin/env bash
# Install a systemd service so a node starts by itself at boot.
# Usage: ./scripts/install_services.sh sender      (on the sensor Pi)
#        ./scripts/install_services.sh receiver    (on the dashboard Pi)
set -euo pipefail

ROLE="${1:-}"
case "${ROLE}" in sender|receiver) ;; *) echo "Usage: $0 sender|receiver" >&2; exit 1;; esac

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_USER="$(id -un)"
UNIT="cockpit-${ROLE}.service"

if [ ! -x "${REPO_DIR}/.venv/bin/python" ]; then
    echo "No virtual environment found at ${REPO_DIR}/.venv. Create it first (see README, step 4)." >&2
    exit 1
fi

sed -e "s#@REPO_DIR@#${REPO_DIR}#g" -e "s#@RUN_USER@#${RUN_USER}#g" \
    "${REPO_DIR}/systemd/${UNIT}" | sudo tee "/etc/systemd/system/${UNIT}" > /dev/null

sudo systemctl daemon-reload
sudo systemctl enable --now "${UNIT}"
echo "Installed and started ${UNIT}. Watch it with: journalctl -u ${UNIT} -f"
