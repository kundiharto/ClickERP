from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import clean_context

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal

from .policy import MANAGER

CLAIM = {'attribution_id', 'user_id', 'kind_id', 'evidence'}


class Contribution(models.Model):
    """Siapa mengerjakan apa untuk sebuah pesanan, beserta buktinya. Mengganti PJ pelanggan atau peluang tidak menghapusnya."""
    _name = 'clickerp.contribution'
    _description = 'Kontribusi Penjualan'
    _order = 'happened_at, id'
    _rec_name = 'kind_name'

    attribution_id = fields.Many2one('clickerp.attribution', 'Pesanan', index=True, ondelete='cascade')
    project_id = fields.Many2one('clickerp.market.project', 'Proyek Pasar', readonly=True, index='btree_not_null', ondelete='cascade')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    user_id = fields.Many2one('res.users', 'Orangnya', required=True, index=True, ondelete='restrict', domain="[('share', '=', False)]")
    kind_id = fields.Many2one('clickerp.contribution.kind', 'Jenis', ondelete='set null', domain="[('company_id', '=', company_id), ('source', '=', 'manual')]")
    kind_name = fields.Char('Kontribusi', readonly=True)
    source = fields.Char(readonly=True)
    weight = fields.Integer('Bobot (%)', readonly=True)
    part = fields.Float('Bagiannya', readonly=True, default=1.0, digits=(4, 3), help='Kurang dari 1 bila jenis yang sama dikerjakan beberapa orang.')
    amount = fields.Monetary('Nilai yang Dihasilkan', readonly=True, help='Nilai pesanan sebelum pajak, dikali bobot dan bagiannya. Bukan komisi.')
    happened_at = fields.Datetime('Waktu', readonly=True, required=True, default=fields.Datetime.now)
    evidence = fields.Char('Buktinya', required=True)
    state = fields.Selection([('recorded', 'Tercatat'), ('asked', 'Menunggu Diperiksa'), ('refused', 'Tidak Diakui')], 'Status', default='recorded', required=True, readonly=True)
    claimed_by = fields.Many2one('res.users', 'Dicatat Oleh', readonly=True, help='Kosong bila dibaca sistem dari dokumennya.')
    decided_by = fields.Many2one('res.users', 'Diperiksa Oleh', readonly=True)
    can_decide = fields.Boolean(compute='_compute_can_decide')

    _once = models.UniqueIndex("(attribution_id, source, user_id, COALESCE(kind_id, 0)) WHERE attribution_id IS NOT NULL AND state != 'refused'", 'Kontribusi yang sama sudah tercatat untuk orang ini.')
    _found = models.UniqueIndex('(project_id, user_id) WHERE attribution_id IS NULL')

    @api.depends_context('uid')
    @api.depends('state', 'user_id', 'claimed_by')
    def _compute_can_decide(self):
        judge = self.env.user.has_group('clickerp_sales_attribution.group_approver')
        for rec in self:
            rec.can_decide = judge and rec.state == 'asked' and self.env.user not in rec.user_id | rec.claimed_by | rec.sudo().attribution_id._interested()

    @api.model_create_multi
    def create(self, vals_list):
        if is_internal(self.env):
            return super().create(vals_list)
        clean = []
        for vals in vals_list:
            vals = {name: vals.get(name) for name in CLAIM}
            header = self.env['clickerp.attribution'].browse(vals['attribution_id'])
            header.check_access('read')
            kind = self.env['clickerp.contribution.kind'].sudo().browse(vals['kind_id'] or [])
            if not header or kind.source != 'manual' or kind.company_id != header.sudo().company_id:
                raise UserError(self.env._('Pilih pesanannya dan jenis kontribusinya.'))
            if not (vals['evidence'] or '').strip():
                raise UserError(self.env._('Tulis buktinya, misalnya tanggal kunjungan atau nomor dokumennya.'))
            header._check_changeable()
            person = self.env['res.users'].browse(vals['user_id'] or self.env.uid)
            if person != self.env.user and not self.env.user.has_group(MANAGER):
                raise AccessError(self.env._('Anda hanya bisa mencatat kontribusi Anda sendiri.'))
            clean.append({**vals, 'user_id': person.id, 'company_id': header.sudo().company_id.id, 'kind_name': kind.name, 'source': 'manual', 'weight': kind.weight, 'state': 'asked', 'claimed_by': self.env.uid})
        made = internal(self.sudo().with_context(clean_context(self.env.context))).create(clean)
        for row in made:
            row.attribution_id._tell_judges(row)
        return made.with_env(self.env)

    def write(self, vals):
        if not is_internal(self.env):
            raise AccessError(self.env._('Kontribusi yang sudah tercatat tidak diubah. Tambahkan catatan baru bila ada yang kurang.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        if not is_internal(self.env):
            raise UserError(self.env._('Kontribusi tidak dihapus, supaya riwayatnya utuh.'))

    def _decide(self, state):
        self.ensure_one()
        if not self.can_decide:
            raise AccessError(self.env._('Kontribusi ini diperiksa penyetuju yang tidak ikut dalam pesanannya.'))
        self.attribution_id._check_changeable()
        internal(self.sudo()).write({'state': state, 'decided_by': self.env.uid})
        header = self.attribution_id.sudo()
        if not header._waiting():
            header.activity_unlink(['clickerp_sales_attribution.activity_claim'])
        if state == 'recorded' or header.state == 'recorded':      # menolak klaim tidak menggugurkan usulan yang sedang diputuskan
            header._share()

    def action_accept(self):
        self._decide('recorded')

    def action_refuse(self):
        self._decide('refused')
