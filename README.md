# Linux Firewall Monitor

[![CI](https://github.com/ChristophKomenda/linux-firewall-monitor/actions/workflows/ci.yml/badge.svg)](https://github.com/ChristophKomenda/linux-firewall-monitor/actions/workflows/ci.yml) [![Release](https://img.shields.io/github/v/release/ChristophKomenda/linux-firewall-monitor?include_prereleases)](https://github.com/ChristophKomenda/linux-firewall-monitor/releases) [![License](https://img.shields.io/github/license/ChristophKomenda/linux-firewall-monitor)](LICENSE) [![Home Assistant](https://img.shields.io/badge/Home%20Assistant-MQTT-18BCF2)](https://www.home-assistant.io/integrations/mqtt/)

**Know when your Linux security posture changes — without changing firewall rules.**

Monitor UFW, SSH settings, IPv4/IPv6 policies and Docker exposure indicators in Home Assistant. Each host publishes **19 MQTT Discovery sensors**. An optional HACS integration adds a derived security summary, not duplicate raw sensors.

[Quick start](#requirements-and-installation) · [MQTT setup](#mqtt) · [HACS preview](#optional-hacs-integration-preview) · [Security boundaries](#security-boundaries)

> **Public preview:** v0.1.1 collector is released; the v0.2.0 HACS component is a development candidate until CI and HA runtime validation succeed. Two Debian Raspberry Pi hosts and 38 MQTT entities were validated with v0.1.0 plus a runtime fix, not the new component.

## At a glance

| Question | Monitoring signal |
| --- | --- |
| Is my firewall active? | UFW status and startup configuration |
| Did selected settings change? | Explicit baseline comparison |
| Does Docker need review? | Published bindings and DOCKER-USER heuristic |
| Are SSH defaults hardened? | Effective default sshd settings |
| Is telemetry healthy? | Collection completion and state expiry |

**No firewall management. No remote shell from Home Assistant.** The host collector needs privileged read access; see the security boundaries below.

## Optional HACS integration (preview)

The collector stays installed on each Linux host. HACS installs only the Home Assistant summary component; the existing MQTT integration and raw sensors remain supported. No new broker credentials are required inside HA.

After a validated HACS-capable release, add this repository as a custom repository of type Integration, install it, restart Home Assistant, then add Linux Firewall Monitor from Devices & services. Configure a separate entry per host using its label and collector ID. Find the ID locally on that host:

```sh
python3 -c "import hashlib; from pathlib import Path; print(hashlib.sha256(Path('/etc/machine-id').read_bytes().strip()).hexdigest()[:20])"
```

The summary listens to `linux_firewall_monitor/<id>/state`, expires after 300 seconds, and reports `review_required`, `unknown` or `no_findings` for the selected checks. A clean summary does **not** certify security. Existing MQTT Discovery entities are unchanged. The summary creates a separate device per configured host. HACS default-catalog inclusion is not yet available.

## Collector documentation

Read-only Linux security observability for Home Assistant via MQTT Discovery.

## Status

Early preview v0.1.1. The preceding v0.1.0 collector and runtime workaround were exercised on two Debian Raspberry Pi hosts with 38 registered Home Assistant entities. This version has isolated collector tests; live MQTT v2 and installation regression validation remain pending.

## Features

- UFW status and configured startup, IPv4/IPv6 iptables policies
- Effective default SSH settings, listener counts, Docker published binding review
- Explicit local configuration baseline and drift digest
- MQTT Discovery with stable machine-derived device IDs and 19 sensors per host
- Optional systemd timer; no firewall-rule modifications by the collector

## Requirements and installation

Debian-based Linux with Python 3, UFW, iptables, OpenSSH, Docker, iproute2 and systemd. For MQTT, install `python3-paho-mqtt` version 2 or later. Run `sudo bash install.sh` on a fresh installation. The installer refuses to overwrite an existing deployment. No timer is enabled automatically.

```sh
sudo python3 /opt/linux-firewall-monitor/monitor.py
sudo python3 /opt/linux-firewall-monitor/monitor.py --baseline
```

Only establish a baseline after reviewing the state; it is not a security certification. The digest covers selected UFW, SSH, policy and Docker settings, not the complete nftables ruleset or all listeners.

## MQTT

Create `/etc/linux-firewall-monitor/mqtt.json` as root with mode 0600. Example (replace placeholders locally; never commit credentials):

```json
{"host":"broker.example.invalid","port":8883,"username":"monitor","password":"REPLACE_LOCALLY","tls":true}
```

Install Paho MQTT 2.x and test using `sudo python3 /opt/linux-firewall-monitor/monitor.py --mqtt`, then `sudo systemctl start linux-firewall-monitor.service`. Verify discovery and live states in Home Assistant before enabling `sudo systemctl enable --now linux-firewall-monitor.timer`. Plaintext MQTT requires explicit `allow_plaintext: true` and `tls: false`; TLS and broker topic ACLs are recommended. The publisher uses QoS 1; broker acknowledgment is not proof of Home Assistant processing. States expire after 300 seconds; normal polling is 120 seconds.

## Security boundaries

The collector runs as root, can access the Docker socket (root-equivalent), and has a writable `/run` exception for UFW locking. It is read-only by application design, not an enforced privilege boundary. Do not expose it to untrusted code or networks. Docker review is a heuristic, not proof of reachability or vulnerability. SSH checks use default `sshd -T` context and do not audit all Match blocks or authorized keys. Missing data can be unknown. No firewall hardening is performed. No credentials or full rulesets are intentionally published. MQTT credentials are stored locally; restrict broker permissions per device topics. Use an appropriately secured broker.

## Development

`python3 -m unittest -v` and `bash -n install.sh`. The installer embeds the same collector source as `monitor.py`. Existing installations are not automatically upgraded in this preview.
