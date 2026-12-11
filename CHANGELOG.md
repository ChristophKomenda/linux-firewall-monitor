# Changelog

## v0.1.1 (preview)

- Permit UFW runtime locking in the systemd sandbox via `/run`.
- Use Paho MQTT callback API v2 and check publish return status.
- Reset collection errors per snapshot; report missing critical policy/SSH fields and unrecognized UFW status.
- Add isolated collector regression tests and CI.
- Document root, Docker socket, MQTT and baseline limitations.

No production upgrade performed. MQTT v2 live validation and automated install/upgrade tests remain pending.
