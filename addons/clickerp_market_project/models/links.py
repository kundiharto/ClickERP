from html import unescape

from odoo import api, fields, models, tools
from odoo.exceptions import UserError
from odoo.tools import html2plaintext
from odoo.tools.misc import clean_context

from ..lib.matching import number_key
from .match import RANK

RUNNING = ('qualified', 'development', 'procurement', 'awarded', 'execution')


class MarketAsker(models.AbstractModel):
    """Permintaan yang mungkin termasuk sebuah proyek: peluang dan Inquiry."""
    _name = 'clickerp.market.asker'
    _description = 'Permintaan yang Dicocokkan dengan Proyek'

    market_project_id = fields.Many2one('clickerp.market.project', 'Proyek Pasar', index='btree_not_null', ondelete='set null', domain="[('stage', 'not in', ('closed', 'cancelled'))]")
    market_note = fields.Char(compute='_compute_market_note')

    def _market_open(self):
        self.ensure_one()
        return self.sudo().market_match_ids.filtered(lambda m: m.state == 'open').sorted(lambda m: RANK.index(m.level))[:1]

    @api.depends('market_project_id')
    @api.depends_context('uid')
    def _compute_market_note(self):
        for rec in self:
            row = rec._market_open() if rec._origin.id and not rec.sudo().market_project_id else None
            if not row:
                rec.market_note = False
                continue
            name = row.project_id._shown_name()
            who = row.holder_id.name
            rec.market_note = self.env._('Mungkin termasuk proyek “%(p)s” yang dipegang %(u)s: %(why)s.', p=name, u=who, why=row.reasons) if name else \
                self.env._('Mungkin termasuk proyek yang dipegang %(u)s: %(why)s.', u=who, why=row.reasons)

    def action_market_link(self):
        self._market_open().with_env(self.env).action_link()

    def action_market_other(self):
        self._market_open().with_env(self.env).action_other()


class CrmLead(models.Model):
    _name = 'crm.lead'
    _inherit = ['crm.lead', 'clickerp.market.asker']

    market_match_ids = fields.One2many('clickerp.market.match', 'lead_id', 'Kecocokan Proyek')
    market_readable = fields.Boolean(compute='_compute_market_readable')

    @api.depends('market_match_ids.state')
    def _compute_market_note(self):
        super()._compute_market_note()

    @api.depends('market_project_id')
    @api.depends_context('uid')
    def _compute_market_readable(self):
        for lead in self:
            project = lead.sudo().market_project_id
            lead.market_readable = not project or project.sudo(False).has_access('read')

    def _market_ask(self):
        """Kota peluang tidak dipakai: isinya kota kantor pelanggan, bukan lokasi proyeknya."""
        self.ensure_one()
        lead = self.sudo()
        text = unescape(' '.join(part for part in (lead.name, html2plaintext(lead.description or ''), lead.partner_name, lead.partner_id.name) if part))
        return {'text': text, 'need': lead.name or '', 'number': '', 'partner': lead.partner_id.commercial_partner_id.id}

    def _market_look(self):
        if self.env.context.get('market_later'):
            return
        leads = self.sudo().filtered(lambda l: not l.market_project_id and l.won_status == 'pending' and (l.description or l.partner_id))
        self.env['clickerp.market.match']._look([(lead, lead._market_ask()) for lead in leads])

    @api.model_create_multi
    def create(self, vals_list):
        leads = super().create(vals_list)
        leads._market_look()
        return leads

    def _merge_get_fields(self):
        return [*super()._merge_get_fields(), 'market_project_id']

    def _merge_opportunity(self, *args, **kwargs):
        if len(self.sudo().market_project_id) > 1:
            raise UserError(self.env._('Peluang ini dari dua proyek yang berbeda, jadi tidak digabung. Betulkan dulu proyeknya bila keliru.'))
        return super()._merge_opportunity(*args, **kwargs)

    def write(self, vals):
        before = {lead: lead.sudo().market_project_id for lead in self} if 'market_project_id' in vals else {}
        res = super().write(vals)
        for lead, old in before.items():
            project = lead.sudo().market_project_id
            if project != old:
                lead.sudo().order_ids.filtered(lambda o, p=old: o.state != 'cancel' and o.market_project_id in (p, p.browse())).market_project_id = project
                project._touch()
        if {'name', 'description', 'partner_id'} & set(vals):
            self._market_look()
        return res

    def action_make_project(self):
        """Peluang yang ternyata proyek: isiannya terbawa, dan pencatat peluangnya menjadi penemunya."""
        self.ensure_one()
        self.check_access('write')
        if self.sudo().market_project_id:
            return self.market_project_id._open_form()
        lead = self.sudo()
        project = self.env['clickerp.market.project'].with_context(clean_context(self.env.context)).create({
            'name': lead.name, 'end_user_id': lead.partner_id.commercial_partner_id.id, 'end_user_name': False if lead.partner_id else lead.partner_name, 'city': lead.city or lead.partner_id.city,
            'need': html2plaintext(lead.description or '') or lead.name, 'value': lead.expected_revenue, 'milestone': self.env._('Perkiraan keputusan') if lead.date_deadline else False, 'milestone_on': lead.date_deadline,
            'user_id': (lead.user_id if lead.user_id.active else self.env.user).id, 'member_ids': [(4, self.env.uid)]})
        if lead.first_touch_user_id and lead.first_touch_user_id != project.first_touch_user_id:
            from odoo.addons.clickerp_ownership.models.mixin import CORRECTION
            project.sudo().with_context(ownership_correction=CORRECTION, ownership_reason=self.env._('Dari peluang yang dicatatnya')).first_touch_user_id = lead.first_touch_user_id
        self.market_project_id = project
        return project._open_form()


class Inquiry(models.Model):
    _name = 'pi.inquiry'
    _inherit = ['pi.inquiry', 'clickerp.market.asker']

    market_match_ids = fields.One2many('clickerp.market.match', 'inquiry_id', 'Kecocokan Proyek')

    @api.depends('market_match_ids.state')
    def _compute_market_note(self):
        super()._compute_market_note()

    def _market_ask(self):
        self.ensure_one()
        rec = self.sudo()
        need = ' '.join(rec.line_ids.mapped(lambda l: l.name or ''))
        text = ' '.join(part for part in (rec.customer_name, rec.partner_id.name, rec.note, rec.purpose_text, rec.channel_ref, rec.location, need, rec.lead_id.name, html2plaintext(rec.lead_id.description or '')) if part)
        return {'text': text, 'need': need, 'number': number_key(rec.channel_ref), 'place': rec.location or '', 'partner': rec.partner_id.commercial_partner_id.id}

    def _market_look(self):
        records = self.sudo().filtered(lambda r: r.origin == 'customer' and not r.market_project_id and r.state not in ('won', 'lost', 'cancelled'))
        self.env['clickerp.market.match']._look([(rec, rec._market_ask()) for rec in records])

    @api.model_create_multi
    def create(self, vals_list):
        # Peluang yang dibuat untuk Inquiry ini tidak ditanyakan sendiri; Inquiry-nya yang ditanyakan.
        records = super(Inquiry, self.with_context(market_later=True)).create(vals_list).with_env(self.env)
        for rec in records.filtered(lambda r: not r.sudo().market_project_id and r.sudo().lead_id.market_project_id):
            rec.sudo().market_project_id = rec.sudo().lead_id.market_project_id
        records._market_look()
        return records

    def write(self, vals):
        res = super().write(vals)
        if 'market_project_id' in vals:
            for lead in self.sudo().lead_id.filtered(lambda l: l.market_project_id.id != vals['market_project_id']):
                lead.market_project_id = vals['market_project_id']
        elif {'partner_id', 'note', 'line_ids', 'location'} & set(vals):
            self._market_look()
        return res


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    market_project_id = fields.Many2one('clickerp.market.project', 'Proyek Pasar', compute='_compute_market_project_id', store=True, readonly=False, index='btree_not_null', ondelete='set null',
                                        domain="[('stage', 'not in', ('closed', 'cancelled'))]")

    @api.depends('opportunity_id')
    def _compute_market_project_id(self):
        for order in self:
            order.market_project_id = order.sudo().opportunity_id.market_project_id or order.market_project_id

    def _market_cleared(self):
        """Penjualnya memang memegang proyek yang masih berjalan, dan pelanggan ini pihak proyek itu yang sudah disetujui manajer."""
        self.ensure_one()
        project, partner = self.sudo().market_project_id, self.sudo().partner_id.commercial_partner_id
        both = project | project.parent_id
        parties = both.party_ids.filtered('cleared').partner_id.commercial_partner_id | both.end_user_id.commercial_partner_id
        return project.confirmed and project.stage in RUNNING and self.user_id in both.user_id | both.member_ids and partner in parties

    def _owner_conflict(self):
        """Penawaran untuk proyeknya sendiri tidak ditahan dan tidak diberi pita, tetapi tetap tercatat. Permintaan pelanggan untuk tidak dilayani seseorang tetap berlaku."""
        conflict = super()._owner_conflict()
        if conflict and not conflict['refused'] and conflict['mode'] in ('warn', 'hold') and self._market_cleared():
            return {**conflict, 'mode': 'note'}
        return conflict

    @api.depends('market_project_id')
    def _compute_owner_note(self):
        super()._compute_owner_note()

    def write(self, vals):
        old = self.sudo().market_project_id if 'market_project_id' in vals else self.env['clickerp.market.project'].sudo()
        res = super().write(vals)
        if {'state', 'market_project_id'} & set(vals):
            projects = self.sudo().market_project_id | old
            (projects | projects.parent_id)._follow_orders(dropped=vals.get('state') == 'cancel' or bool(old))
        return res


class MarketProjectOpen(models.Model):
    _inherit = 'clickerp.market.project'

    def _open_form(self):
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id, 'views': [(False, 'form')]}


class MarketBoard(models.Model):
    """Yang boleh diketahui semua sales: ada proyek apa, sampai mana, dan siapa pemegangnya. Isinya tidak ikut."""
    _name = 'clickerp.market.board'
    _description = 'Daftar Proyek Perusahaan'
    _auto = False
    _order = 'id desc'

    name = fields.Char('Proyek', readonly=True)
    segment = fields.Selection([('b2g', 'Pemerintah'), ('b2b', 'Swasta')], 'Jenis', readonly=True)
    city = fields.Char('Kota', readonly=True)
    fiscal_year = fields.Char('Tahun Anggaran', readonly=True)
    stage = fields.Selection(lambda self: self.env['clickerp.market.project']._fields['stage'].selection, 'Tahap', readonly=True)
    user_id = fields.Many2one('res.users', 'PJ', readonly=True)
    company_id = fields.Many2one('res.company', readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""CREATE VIEW clickerp_market_board AS
            SELECT p.id, p.name, p.segment, p.city, p.fiscal_year, p.stage, p.user_id, p.company_id FROM clickerp_market_project p
              LEFT JOIN clickerp_market_rule r ON r.company_id = p.company_id
             WHERE p.parent_id IS NULL AND p.stage NOT IN ('closed', 'cancelled') AND COALESCE(r.visibility, 'name') != 'closed'""")
