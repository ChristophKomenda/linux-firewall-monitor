#!/usr/bin/env bash
set -euo pipefail
umask 077
if [[ $EUID != 0 ]]; then echo 'Run with sudo bash linux-firewall-monitor-install.sh'; exit 1; fi
command -v python3 >/dev/null
command -v systemctl >/dev/null
D=/opt/linux-firewall-monitor
C=/etc/linux-firewall-monitor
S=/var/lib/linux-firewall-monitor
if [[ -e "$D/monitor.py" || -e /etc/systemd/system/linux-firewall-monitor.service || -e /etc/systemd/system/linux-firewall-monitor.timer ]]; then echo 'Existing installation detected; refusing overwrite.'; exit 1; fi
for p in "$D" "$C" "$S"; do install -d -m 0700 "$p"; done
cat > "$D/monitor.py" <<'PY'
#!/usr/bin/env python3
import argparse, hashlib, json, os, re, socket, subprocess, tempfile
from pathlib import Path
VERSION='0.1.1'
STATE=Path('/var/lib/linux-firewall-monitor/baseline.json')
CONFIG=Path('/etc/linux-firewall-monitor/mqtt.json')
errors=[]

def run(name, *args, ok=(0,)):
    try:
        p=subprocess.run(args, capture_output=True, text=True, timeout=12, env={**os.environ,'LC_ALL':'C'})
        if p.returncode in ok: return p.stdout.strip()
        errors.append(name+': exit '+str(p.returncode))
    except (OSError, subprocess.TimeoutExpired) as e: errors.append(name+': '+type(e).__name__)
    return None

def count_lines(s, prefix):
    return None if s is None else sum(x.startswith(prefix) for x in s.splitlines())

def atomic_json(path, data):
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as f:
        name=f.name; json.dump(data,f); f.write('\n')
    os.chmod(name,0o600); os.replace(name,path)

def collect():
    errors.clear()
    u=run('ufw','/usr/sbin/ufw','status','verbose')
    active=None if u is None else u.startswith('Status: active')
    enabled=None
    try:
        m=re.search(r'^ENABLED=(yes|no)\s*$',Path('/etc/ufw/ufw.conf').read_text(),re.M)
        enabled=m.group(1)=='yes' if m else None
        if m is None: errors.append('ufw ENABLED setting unavailable')
    except OSError: errors.append('ufw config unavailable')
    rules=[x.strip() for x in u.splitlines() if re.search(r'\b(?:ALLOW|DENY|REJECT|LIMIT)\s+(?:IN|OUT|FWD)\b',x)] if active else []
    global_allow=sum(bool(re.search(r'\b(?:ALLOW|LIMIT)\s+IN\s+Anywhere(?:\s|$)',x)) for x in rules) if active else None
    a=run('ipv4','/usr/sbin/iptables','-S'); b=run('ipv6','/usr/sbin/ip6tables','-S')
    def policy(s,chain):
        m=re.search(r'^-P '+chain+r' (\w+)$',s or '',re.M); return m.group(1) if m else None
    ssh=run('ssh','/usr/sbin/sshd','-T'); opts=dict(x.split(None,1) for x in (ssh or '').splitlines() if ' ' in x)
    docker=run('docker','/usr/bin/docker','ps','--format','{{.Ports}}')
    # Count distinct published bindings by protocol, host address and port; not exposed-only ports.
    pubs=sorted(set(x.strip() for line in (docker or '').splitlines() for x in line.split(',') if '->' in x))
    d4=count_lines(a,'-A DOCKER-USER ' ) if a and '-N DOCKER-USER' in a else None
    d6=count_lines(b,'-A DOCKER-USER ' ) if b and '-N DOCKER-USER' in b else None
    listeners=run('listeners','/usr/bin/ss','-H','-lntu')
    endpoints=sorted(set((x.split()[0],x.split()[4]) for x in (listeners or '').splitlines() if len(x.split())>=5))
    backend=run('backend','/usr/sbin/iptables','--version')
    data={'firewall_active':active,'firewall_autostart':enabled,'firewall_backend':backend,'ipv4_input_policy':policy(a,'INPUT'),'ipv6_input_policy':policy(b,'INPUT'),'ipv4_forward_policy':policy(a,'FORWARD'),'ipv6_forward_policy':policy(b,'FORWARD'),'ssh_password_login_disabled':opts.get('passwordauthentication')=='no' if 'passwordauthentication' in opts else None,'ssh_root_login_disabled':opts.get('permitrootlogin')=='no' if 'permitrootlogin' in opts else None,'ssh_keyboard_interactive_disabled':opts.get('kbdinteractiveauthentication')=='no' if 'kbdinteractiveauthentication' in opts else None,'ufw_rule_count':len(rules) if active else None,'ufw_global_allow_count':global_allow,'docker_published_binding_count':len(pubs) if docker is not None else None,'docker_user_ipv4_rules':d4,'docker_user_ipv6_rules':d6,'docker_review_required':bool(pubs) and (d4 in (0,None) or d6 in (0,None)) if docker is not None else None,'listener_count':len(endpoints) if listeners is not None else None}
    for key in ('ipv4_input_policy','ipv6_input_policy','ipv4_forward_policy','ipv6_forward_policy','ssh_password_login_disabled','ssh_root_login_disabled','ssh_keyboard_interactive_disabled'):
        if data[key] is None: errors.append(key+': unavailable')
    if u is not None and not u.startswith(('Status: active','Status: inactive')):
        data['firewall_active']=None; errors.append('ufw status unrecognized')
    # Exclude counters, ephemeral sockets, transient Docker rules and credentials from baseline.
    snapshot={'ufw':u,'ssh':{k:opts.get(k) for k in ('passwordauthentication','permitrootlogin','kbdinteractiveauthentication','pubkeyauthentication','authenticationmethods')},'autostart':enabled,'policies':[data[k] for k in ('ipv4_input_policy','ipv6_input_policy','ipv4_forward_policy','ipv6_forward_policy')],'published_bindings':pubs,'docker_user':[[x for x in (z or '').splitlines() if x.startswith('-A DOCKER-USER ')] for z in (a,b)]}
    digest=None if any(x is None for x in (u,a,b,ssh,docker,enabled)) else hashlib.sha256(json.dumps(snapshot,sort_keys=True).encode()).hexdigest()
    return data,digest

def publish(data):
    import paho.mqtt.client as mqtt
    cfg=json.loads(CONFIG.read_text()); host=cfg['host']; port=int(cfg.get('port',1883)); tls=bool(cfg.get('tls',False))
    if not tls and not cfg.get('allow_plaintext',False): raise ValueError('TLS required unless allow_plaintext explicitly true')
    ident=hashlib.sha256(Path('/etc/machine-id').read_bytes().strip()).hexdigest()[:20]
    base='linux_firewall_monitor/'+ident
    client=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='lfm-'+ident)
    if cfg.get('username'): client.username_pw_set(cfg['username'],cfg.get('password'))
    if tls: client.tls_set(ca_certs=cfg.get('ca_certs'))
    import threading
    ready=threading.Event(); result=[]
    def connected(c,u,flags,rc,properties): result.append(rc); ready.set()
    client.on_connect=connected
    client.connect(host,port,keepalive=30); client.loop_start()
    try:
        if not ready.wait(8) or result[0]!=0: raise RuntimeError('MQTT connection rejected or timed out')
        def send(topic,payload,retain):
            info=client.publish(topic,payload,qos=1,retain=retain); info.wait_for_publish(timeout=8)
            if info.rc != mqtt.MQTT_ERR_SUCCESS or not info.is_published(): raise RuntimeError('MQTT publish timeout')
        device={'identifiers':['lfm_'+ident],'name':'Firewall '+socket.gethostname(),'manufacturer':'Linux Firewall Monitor','model':'Read-only collector','sw_version':VERSION}
        for key in data:
            if key=='errors': continue
            # Use sensors consistently, including booleans; unknown is explicit rather than false.
            discovery={'name':key.replace('_',' ').capitalize(),'unique_id':'lfm_'+ident+'_'+key,'state_topic':base+'/state','value_template':'{{ value_json.'+key+' }}','device':device,'expire_after':300}
            send('homeassistant/sensor/lfm_'+ident+'/'+key+'/config',json.dumps(discovery),True)
        state={k:('unknown' if v is None else v) for k,v in data.items() if k!='errors'}
        send(base+'/state',json.dumps(state),False)
    finally: client.disconnect(); client.loop_stop()

def main():
    p=argparse.ArgumentParser(); p.add_argument('--baseline',action='store_true'); p.add_argument('--mqtt',action='store_true'); args=p.parse_args()
    data,digest=collect()
    if args.baseline:
        if digest is None or errors: raise SystemExit('Baseline refused: incomplete collection: '+', '.join(errors))
        atomic_json(STATE,{'sha256':digest})
    try: old=json.loads(STATE.read_text())['sha256']
    except FileNotFoundError: old=None
    data['configuration_drift']=None if not old or not digest else old!=digest
    data['collection_complete']=not errors
    data['errors']=errors
    print(json.dumps(data,indent=2,sort_keys=True))
    if args.mqtt: publish(data)
    return 0 if not errors else 2
if __name__=='__main__': raise SystemExit(main())
PY
chmod 0700 "$D/monitor.py"
python3 -m py_compile "$D/monitor.py"
cat > /etc/systemd/system/linux-firewall-monitor.service <<'UNIT'
[Unit]
Description=Linux Firewall Monitor read-only snapshot
After=network-online.target docker.service
ConditionPathExists=/etc/linux-firewall-monitor/mqtt.json
[Service]
Type=oneshot
User=root
UMask=0077
ExecStart=/usr/bin/python3 /opt/linux-firewall-monitor/monitor.py --mqtt
NoNewPrivileges=yes
ProtectSystem=strict
ReadWritePaths=/run
ProtectHome=yes
PrivateTmp=yes
TimeoutStartSec=240
UNIT
cat > /etc/systemd/system/linux-firewall-monitor.timer <<'UNIT'
[Unit]
Description=Collect Linux firewall state every two minutes
[Timer]
OnBootSec=45s
OnUnitInactiveSec=120s
Unit=linux-firewall-monitor.service
[Install]
WantedBy=timers.target
UNIT
chmod 0644 /etc/systemd/system/linux-firewall-monitor.{service,timer}
systemctl daemon-reload
printf '\n=== LOCAL SNAPSHOT ===\n'
if python3 "$D/monitor.py"; then echo 'Collection successful.'; else echo 'Review incomplete collection before creating baseline.'; fi
printf '\nInstalled %s. MQTT and timer NOT enabled.\n' "$D"
