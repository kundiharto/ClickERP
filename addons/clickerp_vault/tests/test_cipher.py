import base64
import os
from unittest.mock import patch

from odoo.tests import BaseCase, tagged

from ..lib.cipher import Cipher, VaultError, mask

ONE, TWO = (base64.b64encode(bytes([n]) * 32).decode() for n in (1, 2))


@tagged('post_install', '-at_install', 'clickerp_vault')
class TestCipher(BaseCase):

    def setUp(self):
        super().setUp()
        self.box = Cipher('UJI_KEY', 'uji1:')
        self.keys(f'v1:{ONE}')

    def keys(self, value):
        patcher = patch.dict(os.environ, {'UJI_KEY': value})
        patcher.start()
        self.addCleanup(patcher.stop)

    def _code(self, call, *args):
        with self.assertRaises(VaultError) as caught:
            call(*args)
        return caught.exception.code

    def test_text_and_file_round_trip(self):
        token, sealed = self.box.encrypt('1234567890', 'rekening'), self.box.encrypt_bytes(b'\x00\xffPDF', 'berkas')
        self.assertEqual((self.box.decrypt(token, 'rekening'), self.box.decrypt_bytes(sealed, 'berkas')), ('1234567890', b'\x00\xffPDF'))
        self.assertNotIn('1234567890', token)
        self.assertNotIn(b'PDF', sealed)
        self.assertNotEqual(token, self.box.encrypt('1234567890', 'rekening'), 'isi yang sama tidak terlihat sama')

    def test_purpose_and_changes_are_refused(self):
        token, sealed = self.box.encrypt('rahasia sekali', 'a'), self.box.encrypt_bytes(b'isi', 'a')
        self.assertEqual(self._code(self.box.decrypt, token, 'b'), 'unreadable')
        self.assertEqual(self._code(self.box.decrypt_bytes, sealed, 'b'), 'unreadable')
        self.assertEqual(self._code(self.box.decrypt_bytes, sealed[:-1] + bytes([sealed[-1] ^ 1]), 'a'), 'unreadable')
        self.assertEqual(self._code(self.box.decrypt_bytes, b'polos', 'a'), 'unreadable')

    def test_rotation(self):
        old, blob = self.box.encrypt('lama sekali', 'a'), self.box.encrypt_bytes(b'lama', 'a')
        self.keys(f'v2:{TWO},v1:{ONE}')
        self.assertEqual((self.box.decrypt(old, 'a'), self.box.decrypt_bytes(blob, 'a')), ('lama sekali', b'lama'))
        self.assertEqual(self.box.key_version(self.box.encrypt('baru sekali', 'a')), 'v2')
        self.keys(f'v2:{TWO}')
        self.assertEqual(self._code(self.box.decrypt, old, 'a'), 'unknown_key')

    def test_missing_or_broken_key(self):
        self.keys('')
        self.assertFalse(self.box.ready())
        self.assertEqual(self._code(self.box.encrypt_bytes, b'x', 'a'), 'missing')
        self.keys('v1:pendek')
        self.assertEqual(self._code(self.box.load_keys), 'malformed')

    def test_fingerprint(self):
        code = self.box.fingerprint('482915', 'otp')
        self.assertEqual(code, self.box.fingerprint('482915', 'otp'))
        self.assertNotEqual(code, self.box.fingerprint('482915', 'rekening'))
        self.keys(f'v1:{TWO}')
        self.assertNotEqual(code, self.box.fingerprint('482915', 'otp'), 'tanpa kunci yang sama tidak bisa ditiru')

    def test_mask(self):
        self.assertEqual((mask('1234567890'), mask('nama@contoh.com', 'email'), mask('123')), ('••••7890', '••••@contoh.com', '••••'))
