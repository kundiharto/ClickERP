import threading
from concurrent.futures import ThreadPoolExecutor

from odoo.addons.base.models.ir_http import LazyCompiledBuilder
from odoo.tests import BaseCase, tagged


@tagged('post_install', '-at_install', 'clickerp_brand')
class TestRouting(BaseCase):

    def test_first_requests_at_the_same_time(self):
        """Dua permintaan pertama yang menyusun alamat yang sama secara bersamaan harus sama-sama berhasil."""
        barrier = threading.Barrier(2, timeout=5)

        def compile_builder(append_unknown):
            barrier.wait()      # kedua permintaan pasti sudah melewati pemeriksaan "belum disusun"
            return lambda rule, values: (rule, values, append_unknown)

        builder = LazyCompiledBuilder('aturan', compile_builder, True)
        with ThreadPoolExecutor(2) as pool:
            results = [future.result() for future in [pool.submit(builder, n) for n in (1, 2)]]
        self.assertEqual(results, [('aturan', 1, True), ('aturan', 2, True)])
        self.assertEqual(builder(3), ('aturan', 3, True), 'pemakaian berikutnya tidak menyusun ulang')
