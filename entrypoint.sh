#!/bin/sh
set -eu

ROOT="${WORK_ROOT:-/work}"
SLOT="${ROOT}/short-form"
DEMO="/opt/speckit-demo/short-form"

if [ ! -d "${SLOT}/specs" ] && [ ! -d "${SLOT}/.specify" ]; then
  mkdir -p "${ROOT}"
  cp -a "${DEMO}" "${SLOT}"
fi

exec "$@"
