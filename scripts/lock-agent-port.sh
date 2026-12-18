#!/usr/bin/env bash
# Restrict Host Agent port 8443 to localhost + Docker bridge interfaces.
# Docker reaches the agent via host.docker.internal → host-gateway.
# Tenant VM bridges (virbr*, br0, tenant nets) must not reach the agent.
set -euo pipefail

PORT="${AGENT_PORT:-8443}"
CHAIN="QI_AGENT_INPUT"

iptables -N "$CHAIN" 2>/dev/null || true
iptables -F "$CHAIN"

# Local processes / health checks
iptables -A "$CHAIN" -s 127.0.0.0/8 -j ACCEPT
iptables -A "$CHAIN" -i lo -j ACCEPT
# Docker default bridge
if ip link show docker0 >/dev/null 2>&1; then
  iptables -A "$CHAIN" -i docker0 -j ACCEPT
fi
# Docker compose / custom bridge networks (br-<id>), not host br0
while read -r iface; do
  [[ -n "$iface" ]] || continue
  iptables -A "$CHAIN" -i "$iface" -j ACCEPT
done < <(ip -o link show | awk -F': ' '$2 ~ /^br-/ {print $2}' | cut -d@ -f1)

# Drop traffic arriving on the primary public NIC (defense in depth)
PRIMARY_IF=$(ip route get 1.1.1.1 2>/dev/null | awk '{for (i=1;i<=NF;i++) if ($i=="dev") {print $(i+1); exit}}' || true)
if [[ -n "${PRIMARY_IF}" && "${PRIMARY_IF}" != "lo" ]]; then
  iptables -A "$CHAIN" -i "${PRIMARY_IF}" -j DROP
fi
# Drop everything else (public internet, VMs, tenant nets, etc.)
iptables -A "$CHAIN" -j DROP

# Ensure jump exists at the top of INPUT (idempotent)
while iptables -C INPUT -p tcp --dport "$PORT" -j "$CHAIN" 2>/dev/null; do
  iptables -D INPUT -p tcp --dport "$PORT" -j "$CHAIN" || break
done
iptables -I INPUT 1 -p tcp --dport "$PORT" -j "$CHAIN"

# IPv6: drop public/VM access to the agent port
if command -v ip6tables >/dev/null 2>&1; then
  ip6tables -N "$CHAIN" 2>/dev/null || true
  ip6tables -F "$CHAIN"
  ip6tables -A "$CHAIN" -i lo -j ACCEPT
  ip6tables -A "$CHAIN" -j DROP
  while ip6tables -C INPUT -p tcp --dport "$PORT" -j "$CHAIN" 2>/dev/null; do
    ip6tables -D INPUT -p tcp --dport "$PORT" -j "$CHAIN" || break
  done
  ip6tables -I INPUT 1 -p tcp --dport "$PORT" -j "$CHAIN"
fi

# Persist if helpers exist
if command -v netfilter-persistent >/dev/null 2>&1; then
  netfilter-persistent save >/dev/null 2>&1 || true
elif [[ -d /etc/iptables ]]; then
  mkdir -p /etc/iptables
  iptables-save > /etc/iptables/rules.v4 2>/dev/null || true
  ip6tables-save > /etc/iptables/rules.v6 2>/dev/null || true
fi

echo "Host Agent port ${PORT} locked to localhost + Docker bridge interfaces."
