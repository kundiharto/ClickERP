from odoo.addons.base.models.ir_http import LazyCompiledBuilder


def _build(self, *args, **kwargs):
    """Penyusun alamat yang aman dipakai beberapa permintaan sekaligus.

    Versi intinya menghapus bahan penyusunan setelah pemakaian pertama. Bila dua permintaan pertama setelah server menyala
    datang bersamaan, yang kedua kehilangan bahannya dan halaman menjawab 500. Di sini bahannya dibiarkan:
    paling buruk pola yang sama disusun dua kali dengan hasil yang sama.
    """
    build = self._callable
    if build is None:
        build = self._compile_builder(self._append_unknown).__get__(self.rule, None)
        self._callable = build
    return build(*args, **kwargs)


LazyCompiledBuilder.__call__ = _build
