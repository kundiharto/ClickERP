from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'clickerp_partner_dedupe', 'zf3')
class TestCandidateContract(TransactionCase):
    """Kandidat duplikat memakai kontrak asal dan keyakinan yang sama dengan modul lain (ZF-003)."""

    def _hit(self, partner, payload):
        found = self.env['partner.dedupe.service'].find_candidates(payload)
        return next(c for c in found if c['partner_id'] == partner.id)

    def test_confidence_follows_the_match(self):
        p = self.env['res.partner'].create({'name': 'Zulkifli Hamdanzf', 'phone': '0812-3333-4455', 'email': 'zul@zf3-contoh.co.id'})
        weak = self._hit(p, {'name': 'Zulkifli Hamdnzf', 'is_company': False})
        self.assertEqual((weak['source'], weak['confidence']), ('lookup', 'low'))
        strong = self._hit(p, {'name': 'Zulkifli Hamdanzf', 'phone': '+62 812 3333 4455', 'email': 'zul@zf3-contoh.co.id'})
        self.assertEqual((strong['match_level'], strong['confidence']), ('high', 'high'))
