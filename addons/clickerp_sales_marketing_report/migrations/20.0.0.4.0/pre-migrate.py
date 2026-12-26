"""Simpanan layar per pengguna diganti rekapan bersama (`clickerp.sales.report.ready`). Isinya hanya hasil sementara, jadi tabelnya dibuang."""


def migrate(cr, version):
    cr.execute('DROP TABLE IF EXISTS clickerp_sales_report_cache')
