import unittest
from scripts.diagnose_device_network import classify, error_kind


class NetworkDiagnosisTests(unittest.TestCase):
    def test_dns_failure_is_not_treated_as_no_https(self):
        row = {'identity_verified': True, 'sfa_foreground': False, 'tests': {
            'dns_monitor': {'ok': False}, 'default_network_ipify': {'ok': True}}}
        self.assertEqual(classify(row), 'https_without_sfa')
        row['error_type'] = 'ValueError'
        self.assertEqual(classify(row), 'unverified')

    def test_proxy_failure_is_separate_from_vpn_routing_failure(self):
        row = {'identity_verified': True, 'sfa_foreground': True, 'tests': {
            'default_network_ipify': {'ok': False}, 'local_socks_ipify': {'ok': False}}}
        self.assertEqual(classify(row), 'vpn_upstream_failed')
        row['tests']['local_socks_ipify']['ok'] = True
        self.assertEqual(classify(row), 'vpn_route_unverified')
        row['tests']['default_network_ipify']['ok'] = True
        self.assertEqual(classify(row), 'sfa_https_passed')

    def test_rejection_auth_dns_and_timeout_are_distinct(self):
        self.assertEqual(error_kind('socks5: request rejected, code=1'), 'proxy_rejected')
        self.assertEqual(error_kind('Invalid username/password'), 'proxy_auth_rejected')
        self.assertEqual(error_kind('ping: unknown host'), 'dns_failed')
        self.assertEqual(error_kind('context deadline exceeded'), 'timeout')
