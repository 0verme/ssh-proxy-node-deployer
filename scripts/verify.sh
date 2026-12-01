#!/usr/bin/env bash
# verify.sh — read-only post-deployment checks for ssh-proxy-node-deployer.
#
# Server-side half of Workflow section 6 in SKILL.md: sing-box binary and
# configuration check (the hard gate), service health, node-port listeners,
# and a scan of recent service errors. It changes nothing. It does NOT
# replace an external client test; label its results "server-side" in the
# deployment report, exactly as SKILL.md requires.
#
# Usage: verify.sh [--config PATH] [--service NAME] [--ports "443 46690"] [--cert PATH]
set -u

CONFIG="/etc/sing-box/config.json"
SERVICE="sing-box"
PORTS="443"
CERT=""

while [ $# -gt 0 ]; do
  case "$1" in
    --config)  CONFIG="$2"; shift 2 ;;
    --service) SERVICE="$2"; shift 2 ;;
    --ports)   PORTS="$2"; shift 2 ;;
    --cert)    CERT="$2"; shift 2 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

FAILURES=0
pass() { printf 'PASS: %s\n' "$1"; }
fail() { printf 'FAIL: %s\n' "$1"; FAILURES=$((FAILURES + 1)); }
have() { command -v "$1" >/dev/null 2>&1; }

echo "== verify: $SERVICE / $CONFIG =="

if have sing-box; then
  pass "sing-box binary present ($(command -v sing-box))"
else
  fail "sing-box binary not found"
fi

if [ -r "$CONFIG" ]; then
  if have sing-box && sing-box check -c "$CONFIG" 2>&1; then
    pass "sing-box check accepted the configuration"
  else
    fail "sing-box check rejected the configuration (hard gate: do not start/restart the service)"
  fi
else
  fail "configuration not readable at $CONFIG"
fi

if have systemctl; then
  if [ "$(systemctl is-active "$SERVICE" 2>/dev/null)" = "active" ]; then
    pass "service $SERVICE is active"
  else
    fail "service $SERVICE is not active"
  fi
fi

if have ss; then
  for p in $PORTS; do
    if ss -tln  | grep -q ":$p[[:space:]]"; then pass "TCP listener on $p"; else fail "no TCP listener on $p"; fi
    if ss -uln  | grep -q ":$p[[:space:]]"; then pass "UDP listener on $p"; else fail "no UDP listener on $p"; fi
  done
fi

if have journalctl; then
  ERRORS="$(journalctl -u "$SERVICE" --no-pager -n 100 2>/dev/null | grep -Eic 'error|fatal|failed' || true)"
  printf 'INFO: recent journal lines mentioning error/fatal/failed: %s (inspect manually before judging)\n' "$ERRORS"
fi

if [ -n "$CERT" ]; then
  if have openssl && [ -r "$CERT" ]; then
    printf 'INFO: certificate expiry: %s\n' "$(openssl x509 -in "$CERT" -noout -enddate 2>/dev/null || echo unreadable)"
  else
    printf 'INFO: certificate at %s not checked (openssl missing or file unreadable)\n' "$CERT"
  fi
fi

echo "== verify complete: $FAILURES failure(s) =="
echo "reminder: these are server-side results only; an external client test is still required where possible."
[ "$FAILURES" -eq 0 ]
