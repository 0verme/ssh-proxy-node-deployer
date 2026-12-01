#!/usr/bin/env bash
# read-only Linux host audit. The standalone engine also accepts streamed input over SSH.
# The collector reports incomplete evidence as UNKNOWN.
set -u
if ! command -v python3 >/dev/null 2>&1; then
  printf '%s\n' 'UNKNOWN overall: Python 3 unavailable'
  exit 2
fi
case ${BASH_SOURCE[0]} in
  */*) helper_dir=${BASH_SOURCE[0]%/*} ;;
  *) helper_dir=. ;;
esac
if [[ ! -r "$helper_dir/host_checks.py" ]]; then
  printf '%s\n' 'UNKNOWN overall: host_checks.py unavailable'
  exit 2
fi
exec python3 -IB "$helper_dir/host_checks.py" audit "$@"
