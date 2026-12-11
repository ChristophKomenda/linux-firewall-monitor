import importlib.util
import json
import unittest
from pathlib import Path
spec = importlib.util.spec_from_file_location('assessment', Path(__file__).parent / 'custom_components/linux_firewall_monitor/assessment.py')
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)
class SummaryTests(unittest.TestCase):
    def setUp(self):
        self.data = {**dict.fromkeys(a.BOOL_KEYS, True), **dict.fromkeys(a.POLICY_KEYS, 'DROP'), 'collection_complete': True, 'configuration_drift': False, 'docker_review_required': False, 'ufw_global_allow_count': 0}
    def status(self): return a.assess(json.dumps(self.data))[0]
    def test_clear(self): self.assertEqual(self.status(), 'no_findings')
    def test_docker(self):
        self.data['docker_review_required'] = True
        self.assertEqual(self.status(), 'review_required')
    def test_disabled(self):
        self.data['firewall_active'] = False
        self.assertEqual(self.status(), 'review_required')
    def test_missing(self):
        del self.data['configuration_drift']
        self.assertEqual(self.status(), 'unknown')
    def test_incomplete(self):
        self.data['collection_complete'] = False
        self.assertEqual(self.status(), 'unknown')
    def test_invalid(self): self.assertEqual(a.assess('not json')[0], 'unknown')
    def test_wrong_type(self):
        self.data['firewall_active'] = 'true'
        self.assertEqual(self.status(), 'unknown')
