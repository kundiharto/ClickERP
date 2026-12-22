from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools import BinaryBytes

NO_AI = 'odoo.addons.clickerp_ai.models.ai_core.AiConversation._get_provider'


@tagged('post_install', '-at_install', 'clickerp_documents', 'zf1')
class TestDocumentsZeroFriction(TransactionCase):
    """Rapikan tanpa AI dan tandai berkas yang sama (ZF-032)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        F = cls.env['clickerp.documents.folder']
        cls.src = F.create({'name': 'Masuk ZF', 'access_internal': 'edit'})
        cls.legal = F.create({'name': 'Perizinan ZFX', 'access_internal': 'edit'})

    def _doc(self, name, data=b'isi'):
        return self.env['clickerp.documents.document'].create({'name': name, 'folder_id': self.src.id, 'datas': BinaryBytes(data, name)})

    def test_sort_without_ai(self):
        hit, miss = self._doc('dokumen perizinan zfx 2031.txt', b'a'), self._doc('qwerty.txt', b'b')
        with patch(NO_AI, lambda s: None):
            self.src.action_ai_sort()
        self.assertEqual((hit.folder_id, miss.folder_id), (self.legal, self.src))

    def test_duplicate_file_flagged(self):
        a, b, c = self._doc('a.txt', b'sama persis zf'), self._doc('b.txt', b'sama persis zf'), self._doc('c.txt', b'beda zf')
        self.assertIn('a.txt', b.duplicate_names)
        self.assertIn('b.txt', a.duplicate_names)
        self.assertFalse(c.duplicate_names)
