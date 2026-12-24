from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..lib import match

MANAGER = 'clickerp_product_dedupe.group_product_dedupe_manager'
SCAN_NOW_LIMIT = 5000   # sampai sebanyak ini "Pindai Sekarang" selesai di layar; lebih dari itu dikerjakan di latar belakang
STATUS = [('pending', 'Perlu Ditinjau'), ('merged', 'Sudah Digabung'), ('ignored', 'Bukan Duplikat'), ('resolved', 'Sudah Tidak Sama')]


class DuplicatePairMixin(models.AbstractModel):
    """Pasangan data yang diduga ganda. Model turunannya mengisi `_item`, `a_id`, `b_id`, `_kind`, dan `_scan_pairs`."""
    _name = 'clickerp.duplicate.pair.mixin'
    _description = 'Pasangan yang diduga ganda'
    _order = 'status, id desc'
    _item = None
    _kind = None

    status = fields.Selection(STATUS, 'Status', default='pending', required=True, readonly=True, index=True)
    match_label = fields.Char('Yang Sama', readonly=True)
    reviewed_by = fields.Many2one('res.users', 'Ditinjau Oleh', readonly=True)
    reviewed_at = fields.Datetime('Ditinjau Pada', readonly=True)
    merge_blocker = fields.Text('Kenapa Belum Bisa Digabung', compute='_compute_merge_blocker')

    @api.depends('a_id', 'b_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.a_id.name or "-"} ↔ {rec.b_id.name or "-"}'

    @api.depends('a_id', 'b_id', 'status')
    def _compute_merge_blocker(self):
        for rec in self:
            service = self.env[rec._merge_service()].sudo()
            winner, loser = service._suggest(rec.a_id, rec.b_id)
            rec.merge_blocker = rec.status == 'pending' and '\n'.join(service._blockers(winner, loser)) or False

    def _merge_service(self):
        return f'clickerp.{self._kind}.merge'

    def _reason_label(self, reason, value):
        labels = {'part': self.env._('Nomor part'), 'model': self.env._('Merek dan model'), 'code': self.env._('Kode'),
                  'name': self.env._('Nama'), 'typo': self.env._('Nama hampir sama')}
        return f'{labels[reason]}: {value}' if value else labels[reason]

    # ------------------------------------------------------------------ pemindaian
    @api.model
    def _scan_pairs(self):
        """{(id_a, id_b): [(alasan, nilai)]} dari data yang aktif."""
        raise NotImplementedError

    @api.model
    def _scan(self):
        """Cocokkan ulang semuanya. Yang pernah ditandai bukan duplikat tidak muncul lagi; yang sudah diperbaiki keluar dari antrean."""
        records = self.sudo()
        pairs = self._scan_pairs()
        known = {(p.a_id.id, p.b_id.id): p for p in records.search([])}
        fresh = []
        for key, reasons in pairs.items():
            label = ' · '.join(self._reason_label(*reason) for reason in reasons)
            pair = known.get(key)
            if not pair:
                fresh.append({'a_id': key[0], 'b_id': key[1], 'match_label': label})
            elif pair.status in ('pending', 'resolved') and (pair.status == 'resolved' or pair.match_label != label):
                pair.write({'status': 'pending', 'match_label': label})
        records.create(fresh)
        records.browse([p.id for key, p in known.items() if p.status == 'pending' and key not in pairs]).write({'status': 'resolved'})
        return len(fresh)

    @api.model
    def _cron_scan(self):
        for model in ('product.duplicate.pair', 'product.category.duplicate.pair'):
            self.env[model]._scan()

    def action_scan_now(self):
        self._check_manager()
        if self.env[self._item].sudo().search_count([], limit=SCAN_NOW_LIMIT + 1) > SCAN_NOW_LIMIT:
            self.env.ref('clickerp_product_dedupe.cron_scan').sudo()._trigger()
            message = self.env._('Datanya banyak, jadi pemindaian berjalan di latar belakang. Buka lagi halaman ini beberapa menit lagi.')
        else:
            self._scan()
            waiting = self.search_count([('status', '=', 'pending')])
            message = self.env._('%s pasang perlu ditinjau.', waiting) if waiting else self.env._('Tidak ada yang diduga ganda.')
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': self.env._('Pemindaian duplikat'), 'message': message, 'type': 'success',
                           'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    # ------------------------------------------------------------------ tinjauan
    def _check_manager(self):
        if not self.env.user.has_group(MANAGER):
            raise AccessError(self.env._('Hanya Manajer Duplikat Produk yang boleh meninjau dan menggabungkan data.'))

    def _review(self, status):
        self._check_manager()
        self.sudo().write({'status': status, 'reviewed_by': self.env.user.id if status != 'pending' else False,
                           'reviewed_at': fields.Datetime.now() if status != 'pending' else False})

    def action_not_duplicate(self):
        self._review('ignored')

    def action_reopen(self):
        self.filtered(lambda p: p.status == 'ignored')._review('pending')

    def action_merge(self):
        self.ensure_one()
        if self.status != 'pending':
            raise UserError(self.env._('Pasangan ini sudah selesai ditinjau.'))
        return self._open_wizard(self.a_id, self.b_id)

    @api.model
    def _open_wizard(self, a, b):
        self._check_manager()
        winner, _loser = self.env[self._merge_service()].sudo()._suggest(a, b)
        wizard = self.env['clickerp.merge.wizard'].create({
            'kind': self._kind, f'{self._kind}_a_id': a.id, f'{self._kind}_b_id': b.id, 'keep': 'a' if winner == a else 'b'})
        return {'type': 'ir.actions.act_window', 'name': self.env._('Bandingkan & Gabung'), 'res_model': wizard._name, 'res_id': wizard.id,
                'view_mode': 'form', 'target': 'new'}

    @api.model
    def _open_for_selection(self, records):
        """Menu Tindakan di daftar: tepat dua data yang dipilih."""
        if len(records) != 2:
            raise UserError(self.env._('Pilih tepat dua data yang sama, lalu jalankan lagi.'))
        return self._open_wizard(*records.sorted('id'))

    @api.model
    def _record_merge(self, winner, loser):
        """Setelah digabung: pasangan lain yang memuat data lama tidak berlaku lagi."""
        pairs = self.sudo().search(['|', ('a_id', '=', loser.id), ('b_id', '=', loser.id)])
        done = pairs.filtered(lambda p: winner in (p.a_id | p.b_id))
        (pairs - done).filtered(lambda p: p.status == 'pending').write({'status': 'resolved'})
        if not done:
            first, second = (winner | loser).sorted('id')
            done = self.sudo().create({'a_id': first.id, 'b_id': second.id, 'match_label': self.env._('Dipilih sendiri')})
        done.write({'status': 'merged', 'reviewed_by': self.env.user.id, 'reviewed_at': fields.Datetime.now()})


class ProductDuplicatePair(models.Model):
    _name = 'product.duplicate.pair'
    _inherit = 'clickerp.duplicate.pair.mixin'
    _description = 'Produk yang diduga ganda'
    _item = 'product.template'
    _kind = 'product'

    a_id = fields.Many2one('product.template', 'Produk A', required=True, readonly=True, index=True, ondelete='cascade')
    b_id = fields.Many2one('product.template', 'Produk B', required=True, readonly=True, index=True, ondelete='cascade')

    _pair_unique = models.Constraint('unique(a_id, b_id)', 'Pasangan ini sudah tercatat.')
    _pair_order = models.Constraint('CHECK(a_id < b_id)', 'Pasangan harus berurutan.')

    @api.model
    def _scan_pairs(self):
        promo = self.env['clickerp.product.merge'].sudo()._promo_products().ids
        rows = self.env['product.template'].sudo().with_context(active_test=True, prefetch_fields=False).search_read(
            [('id', 'not in', promo)], ['name', 'default_code', 'pi_part_number', 'pi_brand', 'pi_model', 'pi_duplicate_reason', 'company_id'], load=None)
        return match.product_pairs([{
            'id': r['id'], 'name': r['name'], 'code': r['default_code'], 'part': r['pi_part_number'], 'brand': r['pi_brand'], 'model': r['pi_model'],
            'distinct': bool((r['pi_duplicate_reason'] or '').strip()), 'company': r['company_id']} for r in rows])


class CategoryDuplicatePair(models.Model):
    _name = 'product.category.duplicate.pair'
    _inherit = 'clickerp.duplicate.pair.mixin'
    _description = 'Kategori produk yang diduga ganda'
    _item = 'product.category'
    _kind = 'category'

    a_id = fields.Many2one('product.category', 'Kategori A', required=True, readonly=True, index=True, ondelete='cascade')
    b_id = fields.Many2one('product.category', 'Kategori B', required=True, readonly=True, index=True, ondelete='cascade')

    _pair_unique = models.Constraint('unique(a_id, b_id)', 'Pasangan ini sudah tercatat.')
    _pair_order = models.Constraint('CHECK(a_id < b_id)', 'Pasangan harus berurutan.')

    @api.model
    def _scan_pairs(self):
        rows = self.env['product.category'].sudo().search_read([], ['name', 'parent_id', 'company_id'], load=None)
        return match.category_pairs([{'id': r['id'], 'name': r['name'], 'parent': r['parent_id'], 'company': r['company_id']} for r in rows])
