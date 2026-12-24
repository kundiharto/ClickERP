"""odoo-bin seed_catalog_master -d NAMA_DATABASE — melengkapi master katalog. Aman dijalankan berulang."""
from odoo import SUPERUSER_ID
from odoo.api import Environment
from odoo.cli.command import Command
from odoo.modules.registry import Registry
from odoo.tools import config


class SeedCatalogMaster(Command):
    """ Lengkapi master katalog instrumen: kategori, parameter, satuan, industri, material, aplikasi, standar, dan preset.
    Yang sudah ada tidak diubah, jadi aman dijalankan berulang. """
    name = 'seed_catalog_master'

    def run(self, cmdargs):
        self.parser.add_argument('-c', '--config', help='berkas konfigurasi server')
        self.parser.add_argument('-d', '--database', dest='db_name', required=True, help='nama database')
        self.parser.add_argument('-n', '--dry-run', action='store_true', help='hitung saja, tanpa menyimpan')
        args, connection = self.parser.parse_known_args(cmdargs)
        config.parse_config(['--no-http', '-d', args.db_name, *(['-c', args.config] if args.config else []), *connection], setup_logging=True)
        with Registry(args.db_name).cursor() as cr:
            env = Environment(cr, SUPERUSER_ID, {})
            if 'pi.catalog.seed' not in env:
                self.parser.error('Modul clickerp_pi_measure belum terpasang di database ini.')
            report = env['pi.catalog.seed']._run()
            if args.dry_run:
                cr.rollback()
        print('Uji coba, tidak ada yang disimpan.' if args.dry_run else 'Selesai.')  # noqa: T201
        for label, count in report.items():
            print(f"{label:24} dibuat {count['created']:4}   dilengkapi {count['filled']:4}   tetap {count['unchanged']:4}")  # noqa: T201
