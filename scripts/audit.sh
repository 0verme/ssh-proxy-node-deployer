#!/usr/bin/env bash
# audit.sh — read-only host audit for the ssh-proxy-node-deployer skill.
#
# Collects, in one SSH session, exactly the items Workflow section 1 of
# SKILL.md requires before any change: identity, OS, resources, network,
# listeners, firewalls, sshd configuration sources, and any existing
# sing-box installation. It writes nothing, installs nothing, restarts
# nothing, and makes no network requests. Some sections need root to be
# complete (process owners, sshd -T, nft rules); run it as the deployment
# administrator with sudo where the skill's plan calls for it, and treat
# "permission denied" lines as data, not failure.
set -u

section() { printf '\n===== %s =====\n' "$1"; }
have() { command -v "$1" >/dev/null 2>&1; }

section "identity"
printf 'date: '; date -Is 2>/dev/null || date
printf 'whoami: '; whoami
printf 'hostname: '; hostname

section "os and resources"
[ -r /etc/os-release ] && cat /etc/os-release
uname -a
have nproc && printf 'cpus: %s\n' "$(nproc)"
have free && free -h
have df && df -h /

section "network addresses and routes"
if have ip; then
  ip -brief address
  printf '%s\n' '-- default routes --'
  ip route show default
  ip -6 route show default
else
  echo "iproute2 not available"
fi

section "listeners (tcp/udp)"
if have ss; then
  ss -tuln
  printf '%s\n' '-- focus: 80, 443, 46690, 46691 --'
  ss -tuln | grep -E ':(80|443|46690|46691)[[:space:]]' || echo "none of the focus ports are listening"
else
  echo "ss not available"
fi

section "sing-box presence"
if have sing-box; then
  printf 'binary: %s\n' "$(command -v sing-box)"
  sing-box version 2>/dev/null | head -3
else
  echo "sing-box binary: not found"
fi
for f in /etc/sing-box/config.json /usr/local/etc/sing-box/config.json; do
  if [ -e "$f" ]; then printf 'config exists: %s\n' "$f"; else printf 'config absent: %s\n' "$f"; fi
done
if have systemctl; then
  printf 'sing-box service: %s\n' "$(systemctl is-active sing-box 2>/dev/null || echo unknown)"
fi

section "sshd effective configuration and sources"
if have sshd; then
  /usr/sbin/sshd -T 2>/dev/null | grep -Ei '^(port|permitrootlogin|passwordauthentication|pubkeyauthentication|authenticationmethods) ' || echo "sshd -T unavailable (needs root or sshd not installed at the standard path)"
fi
printf '%s\n' '-- /etc/ssh/sshd_config.d/ --'
ls -la /etc/ssh/sshd_config.d/ 2>/dev/null || echo "directory absent"
printf '%s\n' '-- non-default auth directives in /etc/ssh/sshd_config --'
grep -Ev '^[[:space:]]*(#|$)' /etc/ssh/sshd_config 2>/dev/null | grep -Ei 'port|permitroot|password|pubkey|auth' || echo "none found"

section "host firewall"
if have ufw; then ufw status 2>/dev/null || echo "ufw present, status needs root"; fi
if have firewall-cmd; then printf 'firewalld: %s\n' "$(firewall-cmd --state 2>/dev/null || echo unknown)"; fi
if have nft; then nft list ruleset 2>/dev/null | head -50 || echo "nft ruleset needs root"; fi
echo "note: provider panel / cloud security-group rules are NOT visible from here; check them in the provider console (see references/troubleshooting.md)."

section "audit end"
echo "read-only collection complete; nothing was changed."
