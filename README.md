# Linux Firewall Monitor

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
