# Changelog

## v0.2.1 — HACS review documentation

- Provide step-by-step host collector, MQTT, HACS and collector-ID installation instructions.
- Replace outdated development status with the published v0.2.0 runtime evidence and its limitations.
- Keep collector code, MQTT state topics, discovery IDs and the Home Assistant summary behavior unchanged.

## v0.2.0 — Native Home Assistant integration

- Optional HACS security summary, one config entry per collector.
- MQTT reuse, stale-state expiry, conservative findings and unknown states.
- English/German config flow, HACS/Hassfest workflows and brand assets.
- Existing collector and discovery protocol unchanged.
- See the [v0.2.0 release](https://github.com/ChristophKomenda/linux-firewall-monitor/releases/tag/v0.2.0) for isolated runtime evidence and outstanding validation.

## v0.1.1 (preview)

- Permit UFW runtime locking in the systemd sandbox via `/run`.
- Use Paho MQTT callback API v2 and check publish return status.
- Reset collection errors per snapshot; report missing critical policy/SSH fields and unrecognized UFW status.
- Add isolated collector regression tests and CI.
- Document root, Docker socket, MQTT and baseline limitations.

No production upgrade performed. MQTT v2 live validation and automated install/upgrade tests remain pending.
