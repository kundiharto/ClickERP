"""Daftar widget dashboard.

Setiap widget adalah fungsi `fn(env, ctx, **opsi)` yang HANYA membaca, memakai hak pengguna (tanpa sudo), dan
mengembalikan dict siap tampil atau None bila belum ada data. Modul lain dapat menambah widget dengan dekorator ini
tanpa mengubah modul dashboard; widget otomatis hilang bila modelnya belum terpasang atau pengguna tidak berhak."""

WIDGETS = {}


def widget(code, requires, label, source, **meta):
    """code: kode unik; requires: model yang wajib bisa dibaca; label: judul; source: kalimat sumber dan rumus angka.
    meta `when(env)`: syarat tambahan, misalnya grup tertentu. Kartu yang syaratnya tidak terpenuhi tidak ditampilkan.
    meta `fixed`: angkanya tidak mengikuti rentang waktu, jadi tidak diambil ulang saat rentangnya diganti."""
    def deco(fn):
        WIDGETS[code] = {'code': code, 'requires': requires, 'label': label, 'source': source, 'fn': fn, **meta}
        return fn
    return deco


def can_read(env, model):
    return model in env and env[model].has_access('read')


def usable(env, code):
    spec = WIDGETS.get(code)
    return bool(spec) and all(can_read(env, m) for m in spec['requires']) and (not spec.get('when') or spec['when'](env))


def act_list(name, model, domain, views=('list', 'form'), context=None):
    """Aksi daftar dengan domain yang sama persis dengan angka di dashboard, supaya angkanya dapat ditelusuri."""
    return {'type': 'ir.actions.act_window', 'name': name, 'res_model': model, 'domain': domain,
            'views': [[False, v] for v in views], 'context': context or {}}


def report_by(group, measure, mode='bar'):
    """Konteks laporan sumber: dikelompokkan dan diukur sama seperti di kartu."""
    measure = measure.split(':')[0]
    return {'graph_mode': mode, 'graph_measure': measure, 'graph_groupbys': [group],
            'pivot_measures': [measure], 'pivot_row_groupby': [group], 'pivot_column_groupby': []}


def by_date(ctx, fname, measure):
    return report_by(f'{fname}:{ctx.bucket}', measure)
