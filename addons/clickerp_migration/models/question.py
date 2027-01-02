"""Meja Konfirmasi: satu hal yang meragukan, untuk satu orang yang paling tahu."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_guide.navigation import guide_error

STATES = [('open', 'Menunggu'), ('answered', 'Dijawab')]
KINDS = [('partner', 'Kontak'), ('product', 'Produk')]
AREAS = [('sales', 'Penjualan'), ('purchase', 'Pembelian')]


class MigrationQuestion(models.Model):
    _name = 'clickerp.migration.question'
    _description = 'Pertanyaan Migrasi'
    _order = 'weight desc, id'

    migration_id = fields.Many2one('clickerp.migration', required=True, ondelete='cascade')
    code = fields.Char(required=True, help='Pengenal masalahnya, supaya tidak ditanyakan dua kali')
    kind = fields.Selection(KINDS, required=True, default='partner')
    area = fields.Selection(AREAS, required=True)
    user_id = fields.Many2one('res.users', 'Ditanyakan ke', required=True, ondelete='restrict', index=True)
    state = fields.Selection(STATES, required=True, default='open', index=True)
    weight = fields.Integer('Banyak transaksi')
    rows = fields.Json()
    same = fields.Json('Yang sama')
    answer = fields.Json()
    answered_by = fields.Many2one('res.users', 'Dijawab oleh', ondelete='set null')
    answered_at = fields.Datetime('Dijawab pada')
    passed_by = fields.Many2one('res.users', 'Diteruskan oleh', ondelete='set null')

    _code_unique = models.Constraint('unique(migration_id, code)', 'Pertanyaan ini sudah ada.')

    @api.model
    def _raise(self, migration, code, area, rows, same, weight, owner, kind='partner'):
        """Orang yang melayaninya dulu; bila sudah tidak aktif, penjawab cadangannya."""
        found = self.env['clickerp.migration.item']._map(migration, 'user', [owner]).get(owner)
        user = self.env['res.users'].sudo().browse(found or 0).exists()
        if not user or not user.active or user.share:
            user = migration.purchase_id if area == 'purchase' else migration.sales_id
        return self.sudo().create({'migration_id': migration.id, 'code': code, 'kind': kind, 'area': area, 'rows': rows, 'same': same, 'weight': weight, 'user_id': user.id})

    @api.model
    def _told(self, migration, kind):
        """Kelompok yang sudah dijawab, juga dengan nomor penggantinya bila ada yang digabung. Sebagian darinya tidak ditanyakan lagi."""
        final = self.env['clickerp.migration.worker']._final
        return [{number for row in question.rows for number in (row['id'], final(migration, row['id'], kind))} for question in self.sudo().search([('migration_id', '=', migration.id), ('kind', '=', kind), ('state', '=', 'answered')])]

    # ------------------------------------------------------------------ hak
    @api.model
    def _admin(self):
        return self.env.user.has_group('base.group_system')

    def _mine(self):
        """Pertanyaan ini, bila memang untuk orang ini atau ia administrator."""
        question = self.sudo().exists()
        if not question or question.migration_id.company_id not in self.env.companies or not (question.user_id == self.env.user or self._admin()):
            raise AccessError(self.env._('Pertanyaan ini untuk orang lain.'))
        if question.migration_id.state != 'running':
            raise UserError(self.env._('Migrasinya sudah disahkan, jadi jawabannya tidak bisa diubah lagi.'))
        return question

    @api.model
    def _available(self):
        """Ada yang perlu dijawab orang ini, atau ia administrator yang memantau."""
        domain = [('migration_id.state', '=', 'running'), ('migration_id.company_id', 'in', self.env.companies.ids)]
        return bool(self.sudo().search_count(domain if self._admin() else [*domain, ('user_id', '=', self.env.uid)], limit=1))

    # ------------------------------------------------------------------ layar
    def _show(self):
        return {'id': self.id, 'kind': self.kind, 'rows': self.rows, 'same': self.same, 'state': self.state, 'answer': (self.answer or {}).get('same', []), 'choices': (self.answer or {}).get('choices'), 'who': self.user_id.name, 'passed_by': self.passed_by.name or '',
                'by': self.answered_by.name or '', 'area': dict(AREAS)[self.area]}

    @api.model
    def desk(self):
        """Pertanyaan untuk orang ini, yang paling berpengaruh lebih dulu. Administrator bisa membuka meja orang lain lewat konteks `desk_for`."""
        if self.env.user.share:
            raise AccessError(self.env._('Halaman ini untuk karyawan.'))
        running = [('migration_id.state', '=', 'running'), ('migration_id.company_id', 'in', self.env.companies.ids)]
        chosen = self.env['res.users'].sudo().browse(self.env.context.get('desk_for') or 0).exists() if self._admin() else self.env['res.users']
        whose = chosen or self.env.user
        every = self.sudo().search([('user_id', '=', whose.id), *running])
        waiting = every.filtered(lambda question: question.state == 'open')
        people = self.env['res.users'].sudo().search([('share', '=', False), ('id', '!=', whose.id), ('company_ids', 'in', self.env.companies.ids)], order='name')
        return {'waiting': [question._show() for question in waiting], 'answered': [question._show() for question in (every - waiting).sorted('answered_at', reverse=True)[:30]], 'total': len(every), 'done': len(every - waiting),
                'people': [{'id': user.id, 'name': user.name} for user in people], 'for': {'id': whose.id, 'name': whose.name}, 'me': self.env.uid,
                'team': self._board(self.sudo().search(running, limit=1).migration_id)['people'] if self._admin() else []}

    @api.model
    def _board(self, migration):
        """Kemajuan tiap penjawab, untuk administrator."""
        rows = {}
        for user, state, count in self.sudo()._read_group([('migration_id', '=', migration.id)], ['user_id', 'state'], ['__count']):
            row = rows.setdefault(user.id, {'id': user.id, 'name': user.name, 'open': 0, 'answered': 0})
            row[state] += count
        people = sorted(rows.values(), key=lambda row: (-row['open'], row['name']))
        return {'people': people, 'open': sum(row['open'] for row in people), 'answered': sum(row['answered'] for row in people)}

    def answer_same(self, same):
        """`same`: nomor asal yang ternyata perusahaan yang sama dengan yang pertama. Kosong berarti semuanya berbeda."""
        question = self._mine()
        known = [row['id'] for row in question.rows[1:]] if question.kind in ('partner', 'product') else []
        if question.kind not in ('partner', 'product'):
            raise UserError(self.env._('Pilihannya tidak dikenali. Muat ulang halamannya.'))
        if question.state != 'open':
            raise UserError(self.env._('Pertanyaan ini sudah dijawab %s.', question.answered_by.name))
        if not isinstance(same, list) or set(same) - set(known):
            raise UserError(self.env._('Pilihannya tidak dikenali. Muat ulang halamannya.'))
        question.write({'answer': {'same': same}, 'state': 'answered', 'answered_by': self.env.uid, 'answered_at': fields.Datetime.now()})
        question._keeper()._answer_same(question)
        question.migration_id.part_ids.filtered(lambda part: part.phase in ('extra', 'done')).write({'phase': 'load', 'cursor': 0})
        question.migration_id._wake()
        return self.desk()

    def _keeper(self):
        """Pengolah jenis datanya."""
        return self.env[f'clickerp.migration.{self.kind}'].sudo()

    def pass_on(self, user_id):
        question = self._mine()
        person = self.env['res.users'].sudo().browse(user_id).exists().filtered(lambda user: user.active and not user.share and question.migration_id.company_id in user.company_ids)
        if question.state != 'open' or not person or person == question.user_id:
            raise UserError(self.env._('Pilih rekan lain yang masih aktif.'))
        question.write({'user_id': person.id, 'passed_by': self.env.uid})
        return self.desk()

    def reopen(self):
        """Jawaban boleh diubah selama datanya belum masuk. Sesudahnya lewat penggabungan kontak."""
        question = self._mine()
        items = question._keeper()._asked(question)
        if question.state != 'answered' or any(item.res_id for item in items):
            raise guide_error(self.env, self.env._('Datanya sudah masuk, jadi jawabannya tidak bisa diubah lagi. Dua data yang sama bisa digabungkan dari daftar duplikat.'),
                              *(('clickerp_product_dedupe.action_product_pairs', self.env._('Buka Duplikat Produk')) if question.kind == 'product' else ('clickerp_partner_dedupe.action_candidates', self.env._('Buka Duplikat Kontak'))), operation='read')
        items.filtered(lambda item: item.source_id in question.answer['same']).write({'merged_ref': 0})
        items.write({'status': 'asking'})
        question.write({'state': 'open', 'answer': False, 'answered_by': False, 'answered_at': False})
        return self.desk()


class IrUiMenu(models.Model):
    _inherit = 'ir.ui.menu'

    def _load_menus_blacklist(self):
        blocked = super()._load_menus_blacklist()
        desk = self.env.ref('clickerp_migration.menu_desk', raise_if_not_found=False)
        return [*blocked, desk.id] if desk and not self.env['clickerp.migration.question']._available() else blocked
