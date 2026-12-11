import unittest
from unittest.mock import patch
import monitor as m

class CollectorTests(unittest.TestCase):
    def snapshot(self, ufw='Status: active\n22/tcp ALLOW IN 192.168.1.0/24', docker='0.0.0.0:8080->80/tcp', ipv4=None):
        policies='-P INPUT DROP\n-P FORWARD DROP\n-N DOCKER-USER'
        values={'ufw':ufw,'ipv4':policies if ipv4 is None else ipv4,'ipv6':policies,'ssh':'passwordauthentication no\npermitrootlogin no\nkbdinteractiveauthentication no','docker':docker,'listeners':'tcp LISTEN 0 128 0.0.0.0:22 0.0.0.0:*','backend':'iptables (nf_tables)'}
        with patch.object(m,'run',side_effect=lambda name,*a,**kw:values[name]), patch.object(m.Path,'read_text',return_value='ENABLED=yes\n'):
            return m.collect()
    def test_normal(self):
        data,digest=self.snapshot(); self.assertTrue(data['firewall_active']); self.assertEqual(data['ufw_rule_count'],1); self.assertTrue(data['docker_review_required']); self.assertEqual(m.errors,[]); self.assertTrue(digest)
    def test_global_rule_and_drift_digest(self):
        _,a=self.snapshot(); data,b=self.snapshot(ufw='Status: active\n22/tcp ALLOW IN Anywhere'); self.assertEqual(data['ufw_global_allow_count'],1); self.assertNotEqual(a,b)
    def test_missing_policy(self):
        data,_=self.snapshot(ipv4='-N DOCKER-USER'); self.assertIsNone(data['ipv4_input_policy']); self.assertTrue(m.errors)
    def test_no_docker_binding(self):
        data,_=self.snapshot(docker='80/tcp'); self.assertEqual(data['docker_published_binding_count'],0); self.assertFalse(data['docker_review_required'])
    def test_unrecognized_ufw(self):
        data,_=self.snapshot(ufw='unexpected'); self.assertIsNone(data['firewall_active']); self.assertTrue(m.errors)
    def test_errors_reset(self):
        self.snapshot(ipv4=''); self.snapshot(); self.assertEqual(m.errors,[])

if __name__=='__main__': unittest.main()
