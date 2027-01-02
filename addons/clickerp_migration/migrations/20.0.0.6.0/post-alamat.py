from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Alamat asal pemasok yang sudah terlanjur masuk sebagai satu teks dipecah lagi dari data aslinya, kecuali yang sudah diubah orang."""
    env = api.Environment(cr, SUPERUSER_ID, {'lang': 'id_ID'})
    Worker, last = env['clickerp.migration.supplier'], 0
    while items := env['clickerp.migration.item'].search([('kind', '=', 'supplier'), ('status', '=', 'loaded'), ('id', '>', last), ('payload', '!=', False)], order='id', limit=1000):
        last = items[-1].id
        lines = {line.id: line for line in env['product.supplierinfo'].browse(items.mapped('res_id')).exists()}
        for item in items:
            line, written = lines.get(item.res_id), dict(item.written or {})
            before = written.pop('origin_address', None)
            if line and before and (line.origin_street or '') == ', '.join(part.strip() for part in before.split('\n') if part.strip()):
                line.write(Worker._origin(item.payload))
                written.update({name: item._plain(line, name) for name in Worker._origin({})})
            elif line and before:
                written.update(dict.fromkeys(Worker._origin({}), 'diubah orang'))      # tidak ditimpa saat data diambil ulang
            if written != (item.written or {}):
                item.written = written
        env.flush_all()
        env.invalidate_all()
