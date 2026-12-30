# Linux Firewall Monitor

**Know when your Linux security posture changes — without changing firewall rules.**

Monitor UFW, SSH settings, IPv4/IPv6 policies and Docker exposure indicators in Home Assistant. Each host publishes **19 MQTT Discovery sensors**. An optional HACS integration adds a derived security summary, not duplicate raw sensors.

[![Open in HACS / Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=ChristophKomenda&repository=linux-firewall-monitor&category=integration)

**Linux Firewall Monitor** is included in the [HACS default catalog](https://github.com/hacs/default/pull/16390). Install the Linux collector and configure Home Assistant MQTT before adding the optional native integration.

[Install collector](#1-install-the-linux-collector) · [MQTT setup](#2-configure-mqtt) · [Integration setup](#3-install-the-home-assistant-integration)

[![CI](https://github.com/ChristophKomenda/linux-firewall-monitor/actions/workflows/ci.yml/badge.svg)](https://github.com/ChristophKomenda/linux-firewall-monitor/actions/workflows/ci.yml) [![Release](https://img.shields.io/github/v/release/ChristophKomenda/linux-firewall-monitor?include_prereleases)](https://github.com/ChristophKomenda/linux-firewall-monitor/releases) [![License](https://img.shields.io/github/license/ChristophKomenda/linux-firewall-monitor)](LICENSE) [![Home Assistant](https://img.shields.io/badge/Home%20Assistant-MQTT-18BCF2)](https://www.home-assistant.io/integrations/mqtt/)
[![HACS & Hassfest](https://github.com/ChristophKomenda/linux-firewall-monitor/actions/workflows/hacs.yml/badge.svg?branch=main)](https://github.com/ChristophKomenda/linux-firewall-monitor/actions/workflows/hacs.yml)

[Security boundaries](#security-boundaries)

> **Requirements:** Home Assistant 2026.12.0 or later with MQTT configured, plus a Linux collector on each host to monitor. The native integration was runtime-validated in isolation with Home Assistant 2026.12.2 as part of [v0.2.0](https://github.com/ChristophKomenda/linux-firewall-monitor/releases/tag/v0.2.0). HACS installs the integration only, not the Linux collector.

## At a glance

| Question | Monitoring signal |
| --- | --- |
| Is my firewall active? | UFW status and startup configuration |
| Did selected settings change? | Explicit baseline comparison |
| Does Docker need review? | Published bindings and DOCKER-USER heuristic |
| Are SSH defaults hardened? | Effective default sshd settings |
| Is telemetry healthy? | Collection completion and state expiry |

**No firewall management. No remote shell from Home Assistant.** The host collector needs privileged read access; see the security boundaries below.

## Features

- UFW status and configured startup, IPv4/IPv6 iptables policies
- Effective default SSH settings, listener counts, Docker published binding review
- Explicit local configuration baseline and drift digest
- MQTT Discovery with stable machine-derived device IDs and 19 sensors per host
- Optional systemd timer; no firewall-rule modifications by the collector

## Requirements and installation

Install the host collector first, then connect it to Home Assistant. The collector and integration are versioned independently.

### 1. Install the Linux collector

On each Debian-based Linux host, install Python 3, Git, UFW, iptables, OpenSSH, iproute2 and systemd. The Docker checks require an existing Docker installation and readable Docker socket; unavailable checks can produce an unknown assessment. The MQTT publisher requires Paho MQTT 2.x or later (use your distribution package if it provides 2.x).

Clone the repository and check out the published release. Review the installer before running it: it writes files under `/opt`, `/etc` and `/var/lib` and creates a systemd service and timer. It does not enable the timer, modify firewall rules or replace a previous installation.

```sh
git clone https://github.com/ChristophKomenda/linux-firewall-monitor.git
cd linux-firewall-monitor
git checkout v0.2.1
sudo bash install.sh
```

The installer copies the bundled collector to `/opt/linux-firewall-monitor/monitor.py`. Check the local snapshot:

```sh
sudo python3 /opt/linux-firewall-monitor/monitor.py
```

If collection succeeds and you have reviewed the settings, optionally record a baseline:

```sh
sudo python3 /opt/linux-firewall-monitor/monitor.py --baseline
```

The baseline covers selected UFW, SSH, policy and Docker settings, not the complete nftables ruleset or all listeners. A missing baseline may result in an unknown summary.

### 2. Configure MQTT

Use the same broker as Home Assistant's MQTT integration. Install Paho MQTT 2.x if necessary and verify its callback API is available to the system Python:

```sh
/usr/bin/python3 -c 'from paho.mqtt.client import CallbackAPIVersion; print(CallbackAPIVersion.VERSION2)'
```

Create the credential file as root with mode 0600, without putting passwords into shell history:

```sh
sudo touch /etc/linux-firewall-monitor/mqtt.json
sudo chmod 0600 /etc/linux-firewall-monitor/mqtt.json
sudoedit /etc/linux-firewall-monitor/mqtt.json
```

The commands create the file if missing without truncating existing credentials. Keep credentials private when editing.

Example (replace placeholders locally; never commit credentials):

```json
{"host":"broker.example.invalid","port":8883,"username":"monitor","password":"REPLACE_LOCALLY","tls":true}
```

Use a dedicated broker account with topic ACLs. Plaintext MQTT requires explicit `allow_plaintext: true` and `tls: false`; TLS is recommended.

Test publication and the installed service:

```sh
sudo python3 /opt/linux-firewall-monitor/monitor.py --mqtt
sudo systemctl start linux-firewall-monitor.service
sudo journalctl -u linux-firewall-monitor.service -n 30 --no-pager
```

Verify discovery and live states in Home Assistant before enabling periodic collection:

```sh
sudo systemctl enable --now linux-firewall-monitor.timer
```

The publisher uses QoS 1; broker acknowledgment is not proof of Home Assistant processing. States expire after 300 seconds; normal polling is 120 seconds.

### 3. Install the Home Assistant integration

The optional integration adds a derived security summary; the existing MQTT Discovery sensors stay independent. No new broker credentials are required inside Home Assistant.

1. Open HACS in Home Assistant and search for **Linux Firewall Monitor**. If it is not shown in your catalog, open the HACS custom repositories menu, add `https://github.com/ChristophKomenda/linux-firewall-monitor` as category **Integration**, and select it.
2. Download the integration and restart Home Assistant.
3. On the monitored Linux host, obtain its collector ID:

   ```sh
   python3 -c "import hashlib; from pathlib import Path; print(hashlib.sha256(Path('/etc/machine-id').read_bytes().strip()).hexdigest()[:20])"
   ```

4. In Home Assistant, go to **Settings → Devices & services → Add integration → Linux Firewall Monitor**.
5. Enter a recognizable host label and the 20-character collector ID from step 3. Repeat for each monitored host, with a different collector ID.
6. Verify that the Security summary sensor receives a fresh state. If unavailable, check the collector service, MQTT broker, ACLs and collector ID. The summary ignores retained messages and becomes unavailable after 300 seconds without fresh telemetry.

The summary subscribes to `linux_firewall_monitor/<id>/state` and reports `review_required`, `unknown` or `no_findings` for selected checks. A clean summary does **not** certify security.

### Updating existing installations

HACS updates the Home Assistant integration, not the host collector. The collector is unchanged from v0.1.1 in this maintenance release; no host reinstallation is required. The installer intentionally refuses to overwrite an existing deployment. Automated collector upgrades and HACS installation/reload tests are not covered by the previous runtime validation.

## Validation

The [v0.2.0 release](https://github.com/ChristophKomenda/linux-firewall-monitor/releases/tag/v0.2.0) records 13 regression tests, successful HACS and Hassfest checks and 21 isolated runtime checks with Home Assistant 2026.12.2, including expiry and recovery with fresh MQTT data. This maintenance update changes documentation and integration version metadata only; previous runtime evidence is not a new end-to-end installation test. Actual HACS installation, collector upgrades and integration unload/reload remain outside that evidence.

## Security boundaries

The collector runs as root, can access the Docker socket (root-equivalent), and has a writable `/run` exception for UFW locking. It is read-only by application design, not an enforced privilege boundary. Do not expose it to untrusted code or networks. Docker review is a heuristic, not proof of reachability or vulnerability. SSH checks use default `sshd -T` context and do not audit all Match blocks or authorized keys. Missing data can be unknown. No firewall hardening is performed. No credentials or full rulesets are intentionally published. MQTT credentials are stored locally; restrict broker permissions per device topics. Use an appropriately secured broker.

## Development

`python3 -m unittest -v` and `bash -n install.sh`. The installer embeds the same collector source as `monitor.py`. Existing collector installations are not automatically upgraded.
