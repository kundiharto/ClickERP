"""Perintah CLI: odoo-bin seed_addresses -d <db> --source-dir <dir> [opsi]"""
import json
import logging
import optparse
import sys

import odoo
import odoo.tools.config
from odoo import api
from odoo.cli import Command
from odoo.modules.registry import Registry

_logger = logging.getLogger('clickerp_address.seed')


class Seed_addresses(Command):
    """Seed master wilayah ClickERP (idempoten, UPSERT). Berkas sumber dibaca lokal; unduhan hanya dengan --download."""

    def run(self, args):
        parser = odoo.tools.config.parser
        parser.prog = self.prog
        g = optparse.OptionGroup(parser, 'seed_addresses', 'Seed master wilayah ke database pada -d.')
        g.add_option('--source-dir', dest='source_dir', help='Folder berisi dr5hn/, wilayah/, geonames/')
        g.add_option('--countries', dest='seed_countries', default='ID,SG,MY,US,GB,AU,JP,CN,DE,NL', help='Kode negara dipisah koma')
        g.add_option('--only', dest='seed_only', default='', help='dr5hn,kemendagri,geonames,backfill (pisah koma; kosong = semua)')
        g.add_option('--dry-run', dest='dry_run', action='store_true', default=False, help='Hitung ringkasan tanpa menyimpan')
        g.add_option('--download', dest='download', action='store_true', default=False, help='Unduh berkas yang belum ada (BAWAAN MATI)')
        g.add_option('--batch-size', dest='batch_size', type='int', default=1000)
        parser.add_option_group(g)
        opt = odoo.tools.config.parse_config(args, setup_logging=True)
        dbs = odoo.tools.config['db_name']
        if len(dbs) != 1:
            sys.exit('Berikan tepat satu database dengan -d.')
        if not opt.source_dir:
            sys.exit('--source-dir wajib diisi.')
        registry = Registry(dbs[0])
        with registry.cursor() as cr:
            env = api.Environment(cr, api.SUPERUSER_ID, {})
            stats = env['clickerp.address.seeder'].run(
                opt.source_dir, countries=opt.seed_countries.split(','), only=[o for o in opt.seed_only.split(',') if o] or None,
                dry_run=opt.dry_run, download=opt.download, batch_size=opt.batch_size)
            if not opt.dry_run:
                cr.commit()
        print(json.dumps(stats, indent=2, ensure_ascii=False))  # noqa: T201
        return 0
