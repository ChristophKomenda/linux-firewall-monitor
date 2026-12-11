"""Conservative summary; this is not a security certification."""
import json

BOOL_KEYS = ('firewall_active', 'firewall_autostart', 'ssh_password_login_disabled',
             'ssh_root_login_disabled', 'ssh_keyboard_interactive_disabled')
POLICY_KEYS = ('ipv4_input_policy', 'ipv6_input_policy', 'ipv4_forward_policy', 'ipv6_forward_policy')

def assess(payload):
    try:
        data = json.loads(payload)
    except (ValueError, TypeError):
        return 'unknown', ['invalid_payload']
    if not isinstance(data, dict) or data.get('collection_complete') is not True:
        return 'unknown', ['incomplete_collection']
    findings = []
    missing = []
    for key in BOOL_KEYS:
        val = data.get(key)
        if val is False: findings.append(key)
        elif val is not True: missing.append(key)
    for key in POLICY_KEYS:
        val = data.get(key)
        if val == 'ACCEPT': findings.append(key)
        elif val not in ('DROP', 'REJECT'): missing.append(key)
    for key in ('configuration_drift', 'docker_review_required'):
        val = data.get(key)
        if val is True: findings.append(key)
        elif val is not False: missing.append(key)
    val = data.get('ufw_global_allow_count')
    if type(val) is not int or val < 0: missing.append('ufw_global_allow_count')
    elif val: findings.append('ufw_global_allow_count')
    if findings: return 'review_required', findings + ['unknown:' + k for k in missing]
    if missing: return 'unknown', missing
    return 'no_findings', []
