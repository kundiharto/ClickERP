from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Domain
from odoo.tools.misc import clean_context

from ..lib.matching import EXACT, score
from .project import MANAGER, OPEN

LEVELS = [('exact', 'Pasti'), ('high', 'Sangat mungkin'), ('possible', 'Mungkin')]
RANK = ('exact', 'high', 'possible')
SIDES = {'pi.inquiry': 'inquiry_id', 'crm.lead': 'lead_id', 'clickerp.market.project': 'twin_id'}


class MarketMatch(models.Model):
    """Dugaan yang selalu diputuskan orang: permintaan mana yang termasuk sebuah proyek, dan proyek mana yang tercatat dua kali."""
    _name = 'clickerp.market.match'
    _description = 'Kecocokan Proyek'
    _order = 'state desc, id desc'

    project_id = fields.Many2one('clickerp.market.project', 'Proyek', required=True, readonly=True, index=True, ondelete='cascade')
    project_name = fields.Char('Nama Proyek', compute='_compute_names')
    holder_id = fields.Many2one(related='project_id.user_id', string='PJ Proyek', related_sudo=True, store=True, index=True)
    company_id = fields.Many2one(related='project_id.company_id', store=True)
    kind = fields.Selection([('inquiry', 'Inquiry'), ('lead', 'Peluang'), ('twin', 'Proyek ganda')], 'Jenis', required=True, readonly=True)
    inquiry_id = fields.Many2one('pi.inquiry', 'Inquiry', readonly=True, ondelete='cascade', index='btree_not_null')
    lead_id = fields.Many2one('crm.lead', 'Peluang', readonly=True, ondelete='cascade', index='btree_not_null')
    twin_id = fields.Many2one('clickerp.market.project', 'Proyek Lain', readonly=True, ondelete='cascade', index='btree_not_null')
    twin_name = fields.Char('Nama Proyek Lain', compute='_compute_names')
    asker_id = fields.Many2one('res.users', 'Dipegang', compute='_compute_asker_id', store=True, compute_sudo=True, index=True)
    level = fields.Selection(LEVELS, 'Tingkat', required=True, readonly=True)
    reasons = fields.Char('Sebabnya', readonly=True)
    state = fields.Selection([('open', 'Belum Diputuskan'), ('linked', 'Termasuk Proyek Ini'), ('other', 'Bukan Proyek Ini')], 'Keputusan', default='open', required=True, readonly=True, index=True)
    decided_by = fields.Many2one('res.users', 'Diputuskan Oleh', readonly=True)

    _once = models.UniqueIndex('(project_id, COALESCE(inquiry_id, 0), COALESCE(lead_id, 0), COALESCE(twin_id, 0))')

    @api.depends('inquiry_id.owner_id', 'lead_id.user_id', 'twin_id.user_id')
    def _compute_asker_id(self):
        """Selalu pemegangnya yang sekarang, bukan yang dulu menerimanya."""
        for rec in self:
            rec.asker_id = rec.inquiry_id.owner_id or rec.lead_id.user_id or rec.twin_id.user_id

    @api.depends('project_id.name', 'twin_id.name')
    @api.depends_context('uid')
    def _compute_names(self):
        for rec in self:
            project, twin = rec.sudo().project_id, rec.sudo().twin_id
            rec.project_name = project._shown_name() or project.code
            rec.twin_name = (twin._shown_name() or twin.code) if twin else False

    @api.depends('project_id', 'level')
    @api.depends_context('uid')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f'{rec.project_name} · {dict(LEVELS).get(rec.level, "")}'

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(self.env._('Kecocokan dihitung sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            raise AccessError(self.env._('Putuskan lewat tombolnya.'))
        return super().write(vals)

    # ------------------------------------------------------------------ mencari
    @api.model
    def _look(self, asks, projects=None, tell=True):
        """`asks` = [(dokumen, isian)]. Proyek yang cocok dicatat; yang sudah pernah ditanyakan tidak ditanyakan lagi."""
        self = self.sudo().with_context(clean_context(self.env.context))
        if not asks:
            return self.browse()
        Project = self.env['clickerp.market.project']
        side = SIDES[asks[0][0]._name]
        records = asks[0][0].browse([record.id for record, _ask in asks])
        if projects is None:
            companies = records.sudo().company_id | self.env.company
            projects = Project.search(Domain('company_id', 'in', companies.ids) & Domain('stage', 'in', OPEN))
        ready = [(project, project._facts()) for project in projects]
        if not ready:
            return self.browse()
        known = {(row.project_id.id, row[side].id) for row in self.search([(side, 'in', records.ids)])}
        if side == 'twin_id':
            known |= {(row.twin_id.id, row.project_id.id) for row in self.search([('project_id', 'in', records.ids), ('twin_id', '!=', False)])}
        vals_list = []
        for record, ask in asks:
            company = record.sudo().company_id or self.env.company
            found = {project: result for project, facts in ready if project.company_id == company and (result := score(facts, ask))[0]}
            parents = {project.parent_id for project, (level, _why) in found.items() if project.parent_id and level == EXACT} | set(found)
            for project, (level, reasons) in found.items():
                if project.parent_id in parents:        # beberapa paket cocok: arahkan ke induknya, orang yang memilih paketnya
                    project = project.parent_id
                if (project.id, record.id) in known or project.stage not in OPEN:
                    continue
                known.add((project.id, record.id))
                vals_list.append({'project_id': project.id, side: record.id, 'kind': {'inquiry_id': 'inquiry', 'lead_id': 'lead', 'twin_id': 'twin'}[side], 'level': level, 'reasons': ', '.join(reasons)})
        rows = self.create(vals_list)
        if tell and not self.env.context.get('import_file'):
            for row in rows.filtered(lambda r: r.level != 'possible' and r.holder_id != r.asker_id):
                who = row.asker_id.name or '-'
                row.project_id.message_post(partner_ids=row.holder_id.partner_id.ids, body=self.env._('Mungkin sama dengan proyek yang didaftarkan %(who)s (%(why)s).', who=who, why=row.reasons) if side == 'twin_id'
                                            else self.env._('Mungkin terkait proyek ini: permintaan yang dipegang %(who)s (%(why)s). Pelayanannya tetap jalan; bantu pastikan kecocokannya.', who=who, why=row.reasons))
        return rows

    # ------------------------------------------------------------------ memutuskan
    def _decider(self):
        self.ensure_one()
        rec, manager = self.sudo(), self.env.user.has_group(MANAGER)
        if rec.kind == 'twin':
            if not manager or self.env.user in rec.project_id._involved() | rec.twin_id._involved():
                raise AccessError(self.env._('Dugaan proyek ganda diputuskan Manajer Penjualan yang tidak terlibat di kedua proyeknya.'))
        elif not manager and self.env.user not in rec.asker_id | rec.project_id.user_id | rec.project_id.member_ids:
            raise AccessError(self.env._('Diputuskan oleh PJ proyeknya, pemegang permintaannya, atau Manajer Penjualan.'))
        rec.lock_for_update()
        rec.invalidate_recordset(['state'])
        if rec.state != 'open':
            raise UserError(self.env._('Kecocokan ini sudah diputuskan.'))
        return rec

    def action_link(self):
        """Menautkan tidak mengganti siapa yang melayani pelanggannya."""
        rec = self._decider()
        rec.write({'state': 'linked', 'decided_by': self.env.uid})
        if rec.kind == 'twin':
            # Yang sudah terverifikasi dipertahankan; bila sama, yang lebih dulu dicatat.
            keep = (rec.project_id | rec.twin_id).sorted(lambda p: (p.verify_state != 'verified', p.create_date, p.id))[0]
            keep._absorb((rec.project_id | rec.twin_id) - keep)
            return
        project, target = rec.project_id, rec.inquiry_id or rec.lead_id
        target.market_project_id = project
        partner = target.partner_id.commercial_partner_id
        if partner and partner not in project.party_ids.partner_id.commercial_partner_id and partner != project.end_user_id.commercial_partner_id:
            self.env['clickerp.market.party'].sudo().with_context(clean_context(self.env.context)).create({'project_id': project.id, 'partner_id': partner.id, 'role': 'participant', 'source': self.env._('Permintaan yang masuk')})
        (rec.inquiry_id.market_match_ids | rec.lead_id.market_match_ids).filtered(lambda m: m.state == 'open').write({'state': 'other', 'decided_by': self.env.uid})
        project._touch()
        project.message_post(body=self.env._('%(doc)s ditautkan oleh %(u)s. PJ pelanggannya tetap %(o)s, dan penemunya tetap %(f)s.', doc=target.display_name, u=self.env.user.name, o=rec.asker_id.name or '-', f=project.first_touch_user_id.name or '-'),
                             partner_ids=(project.user_id | project.first_touch_user_id - self.env.user).partner_id.ids)

    def action_other(self):
        self._decider().write({'state': 'other', 'decided_by': self.env.uid})


class MarketProject(models.Model):
    _inherit = 'clickerp.market.project'

    def _absorb(self, other):
        """Dua pendaftaran menjadi satu. Yang dipertahankan `self`; pendaftar lainnya tidak hilang."""
        self.ensure_one()
        self, other = self.sudo(), other.sudo()
        rule = self.env['clickerp.market.rule']._for(self.company_id)
        for handover in self.env['clickerp.market.handover'].sudo().search([('project_id', '=', other.id), ('state', '=', 'pending')]):
            handover.approval_request_id.action_cancel()
        for name in ('lead_ids', 'inquiry_ids', 'order_ids'):
            other[name].market_project_id = self
        other.evidence_ids.project_id = self
        taken = {(p.partner_id, p.role) for p in self.party_ids}
        moving = other.party_ids.filtered(lambda p: (p.partner_id, p.role) not in taken)
        moving.write({'project_id': self.id, **({} if other.confirmed else {'cleared': False})})
        packages, blank = other.package_ids, {name: other[name].id if other._fields[name].relational else other[name] for name in ('tender_no', 'tender_system', 'value', 'need', 'end_user_id', 'end_user_name', 'city', 'fiscal_year', 'milestone', 'milestone_on') if other[name] and not self[name]}
        asked = self.env['clickerp.market.match'].sudo().search([('project_id', '=', self.id)])
        for row in other.match_ids:
            if row.kind == 'twin' or (row.inquiry_id and row.inquiry_id in asked.inquiry_id) or (row.lead_id and row.lead_id in asked.lead_id):
                continue
            row.project_id = self
        other._match_rows().filtered(lambda m: m.state == 'open').unlink()
        other._close_merged(self)
        other.flush_recordset()     # nomor pengadaannya sudah lepas sebelum dipakai yang dipertahankan
        packages.parent_id = self
        vals = {**blank, 'aliases': '\n'.join(dict.fromkeys(part for part in [*(self.aliases or '').split('\n'), other.name, *(other.aliases or '').split('\n')] if part)),
                'member_ids': [(4, u.id) for u in other.user_id | other.first_touch_user_id | other.member_ids]}
        if rule.finder_rule == 'both':
            vals['co_finder_ids'] = [(4, u.id) for u in (other.first_touch_user_id | other.co_finder_ids) - self.first_touch_user_id]
        self.write(vals)
        self.message_post(body=self.env._('%(o)s yang didaftarkan %(u)s digabung ke sini.', o=other.display_name, u=other.first_touch_user_id.name or '-'))
