"""Mutasi impor kini dijaga unik oleh database. Bila sudah ada kembarannya, pembaruan berhenti dan menyebutkannya: menghapus mutasi adalah keputusan orang."""
from odoo.exceptions import UserError


def migrate(cr, version):
    cr.execute("""
        SELECT string_agg(id::text, ', ' ORDER BY id) FROM account_bank_statement_line
         WHERE clickerp_import_id IS NOT NULL GROUP BY journal_id, clickerp_import_id HAVING count(*) > 1 LIMIT 20""")
    twins = [ids for ids, in cr.fetchall()]
    if twins:
        raise UserError('Ada mutasi bank yang terimpor dua kali. Periksa dan hapus kembarannya lewat Temukan Transaksi Duplikat, lalu ulangi pembaruannya. '
                        'Nomor mutasinya: %s' % '; '.join(twins))
