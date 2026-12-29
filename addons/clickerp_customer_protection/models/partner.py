from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Domain

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_FIELDS
from odoo.addons.clickerp_ownership.models.mixin import MANAGER

from .control import APPROVER

SYSTEM_FIELDS = {'owner_refused_ids', 'owner_interim'}
WRITE_DENIED_FIELDS.setdefault('res.partner', set()).update({'user_id', *SYSTEM_FIELDS})
WRITE_DENIED_FIELDS.setdefault('sale.order', set()).add('crossed_owner_id')
WRITE_DENIED_FIELDS.setdefault('account.move', set()).add('sold_by_user_id')

# Hanya dipegang kode Python: pergantian yang sudah diputuskan tidak diperiksa dua kali.
DECIDED = object()


class OwnershipHistory(models.Model):
    _inherit = 'clickerp.ownership.history'

    kind = fields.Selection(selection_add=[('company', 'Pindah Perusahaan')], ondelete={'company': 'cascade'})


class ResPartner(models.Model):
    _inherit = 'res.partner'

    protection_ids = fields.One2many('clickerp.customer.protection', 'partner_id', 'Perlindungan', readonly=True)
    delegate_ids = fields.One2many('clickerp.customer.delegate', 'partner_id', 'Pendamping')
    owner_refused_ids = fields.Many2many('res.users', 'clickerp_partner_refused_rel', 'partner_id', 'user_id', 'Tidak Ingin Dilayani Oleh', readonly=True, copy=False,
                                         help='Diisi dari permintaan pelanggan saat meminta ganti sales.')
    owner_interim = fields.Boolean('PJ Perlu Ditinjau', readonly=True, copy=False, index='btree_not_null', help='PJ sebelumnya keluar kerja. Pilih PJ tetapnya, atau pertahankan yang sekarang.')
    is_protected = fields.Boolean('Terlindungi', compute='_compute_protection', search='_search_is_protected', compute_sudo=True)
    protection_note = fields.Char('Perlindungan', compute='_compute_protection', compute_sudo=True)
    owner_locked = fields.Boolean(compute='_compute_owner_locked')

    @api.depends_context('company')
    @api.depends('protection_ids.active_now', 'protection_ids.date_to')
    def _compute_protection(self):
        live = self.env['clickerp.customer.protection']._live_for(self, self.env.company)
        for partner in self:
            rows = live.get(partner.commercial_partner_id._origin.id)
            partner.is_protected = bool(rows)
            partner.protection_note = self.env._('Terlindungi %s', rows._text()) if rows else False

    def _search_is_protected(self, operator, value):
        if operator not in ('in', 'not in'):
            return NotImplemented
        rows = self.env['clickerp.customer.protection'].sudo()._search([('company_id', '=', self.env.company.id), ('active_now', '=', True), ('date_to', '>=', self.env.company._clickerp_local_day())])
        found = Domain('commercial_partner_id.protection_ids', 'in', rows)
        return found if (True in value) == (operator == 'in') else ~found

    @api.depends_context('uid', 'company')
    @api.depends('user_id', 'commercial_partner_id', 'customer_rank')
    def _compute_owner_locked(self):
        for partner in self:
            partner.owner_locked = bool(partner._origin) and partner._origin._owner_needs_decision()

    # ------------------------------------------------------------------ siapa yang boleh mengganti
    def _owner_needs_decision(self):
        """Pelanggan yang sudah punya PJ hanya berganti lewat “Ganti PJ”. Kontak lain dan pelanggan tanpa PJ tetap bebas."""
        self.ensure_one()
        partner, Control = self.sudo(), self.env['clickerp.sale.control'].sudo()
        return bool(partner.user_id and partner == partner.commercial_partner_id and any(Control._protection(c).owner_change == 'approval' for c in partner._owner_companies())
                    and partner._is_customer())

    def _owner_companies(self):
        """Perusahaan yang aturannya ikut menentukan. Kontak bersama dinilai di semua perusahaan yang sedang melindunginya, bukan hanya yang sedang dibuka."""
        self.ensure_one()
        if self.company_id:
            return self.company_id
        live = self.env['clickerp.customer.protection'].sudo().search([('partner_id', '=', self._origin.id), ('active_now', '=', True)]).company_id
        return live | self.env.company

    def _is_customer(self):
        """Pelanggan atau calon pelanggan yang sedang digarap. Tanda pelanggan bawaan baru muncul saat fakturnya terbit."""
        self.ensure_one()
        env, mine = self.env(su=True), [('partner_id.commercial_partner_id', '=', self._origin.id)]
        return bool(self.customer_rank > 0 or env['sale.order'].search_count([*mine, ('state', '!=', 'cancel')], limit=1)
                    or env['crm.lead'].search_count(mine, limit=1) or env['pi.inquiry'].search_count(mine, limit=1))

    def _may_judge(self, *people):
        """Penyetuju yang bukan PJ lama maupun calon PJ-nya."""
        return self.env.su or self.env.user.has_group(APPROVER) and self.env.uid not in [p.id if hasattr(p, 'id') else p for p in people]

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and any(SYSTEM_FIELDS & set(vals) for vals in vals_list):
            raise AccessError(self.env._('Penanda PJ pelanggan diisi sistem.'))
        return super().create(vals_list)

    def _check_owner_kept(self, parent):
        """Mengganti induk memindahkan pelanggan ke PJ induknya, jadi diperlakukan sama dengan mengganti PJ."""
        new = self.env['res.partner'].sudo().browse(parent or 0)
        for partner in self:
            this = partner.sudo()
            before = this.commercial_partner_id
            after = new.commercial_partner_id if new else this
            if after == before or not partner._owner_needs_decision():     # orang yang pindah kerja tetap bebas
                continue
            if before.user_id != after.user_id and not self._may_judge(before.user_id, after.user_id):
                raise AccessError(self.env._('Mengganti induk %s akan mengganti PJ-nya. Minta penyetuju pergantian PJ melakukannya, atau klik “Ganti PJ” dulu.', this.display_name))

    def _check_owner_merge(self, survivor):
        """Menggabungkan kontak tidak boleh menjadi jalan pintas mengganti PJ."""
        for partner in self - survivor:
            old, new = partner.sudo().user_id, survivor.sudo().commercial_partner_id.user_id
            if new and old != new and partner._owner_needs_decision() and not self._may_judge(old, new):
                raise AccessError(self.env._('PJ %(a)s adalah %(b)s, berbeda dengan kontak yang dipertahankan. Minta penyetuju pergantian PJ menggabungkannya.', a=partner.display_name, b=old.name))

    def write(self, vals):
        if not self.env.su:
            if SYSTEM_FIELDS & set(vals):
                raise AccessError(self.env._('Penanda PJ pelanggan diisi sistem.'))
            if 'customer_rank' in vals and any(partner.customer_rank > (vals['customer_rank'] or 0) for partner in self.sudo()):
                raise AccessError(self.env._('Tanda pelanggan tidak dapat dikurangi.'))
            if 'parent_id' in vals:
                self._check_owner_kept(vals['parent_id'])
        if 'user_id' in vals and not self.env.su and self.env.context.get('owner_decided') is not DECIDED:
            new, reason = vals['user_id'] or False, self.env.context.get('ownership_reason')
            for partner in self:
                if partner.sudo().user_id.id == new or not partner._owner_needs_decision():
                    continue
                involved = self.env.uid in (partner.sudo().user_id.id, new)
                if self.env.user.has_group(MANAGER) and self.env.user.has_group(APPROVER) and not involved and isinstance(reason, str) and reason.strip():
                    continue
                raise AccessError(self.env._('PJ %s tidak bisa diganti langsung. Klik “Ganti PJ” di kontaknya, lalu tulis alasannya.', partner.display_name))
        moved = {partner: partner.parent_id for partner in self.sudo()} if 'parent_id' in vals else {}
        owners = {partner: partner.user_id for partner in self.sudo()} if 'user_id' in vals else {}
        res = super().write(vals)
        rows = [{'res_model': self._name, 'res_id': partner.id, 'res_name': partner.name, 'kind': 'company', 'changed_by_user_id': False if self.env.user._is_superuser() else self.env.uid,
                 'is_system': self.env.su, 'summary': f'{old.name or self.env._("tanpa perusahaan")} → {partner.parent_id.name or self.env._("tanpa perusahaan")}'}
                for partner, old in moved.items() if old != partner.parent_id and (old or partner.user_id)]
        if rows:        # orangnya pindah kerja: kedua perusahaan tetap punya PJ masing-masing
            self.env['clickerp.ownership.history'].sudo().create(rows)
        changed = self.browse().union(*(p for p, old in owners.items() if p.user_id != old), *(p for p, old in moved.items() if p.parent_id != old))
        if changed:     # penawaran hanya melindungi PJ yang mengirimnya, dan perlindungannya melekat pada perusahaan utamanya
            for company in self.env['clickerp.customer.protection'].sudo().search([('partner_id', 'in', (changed | changed.commercial_partner_id).ids)]).company_id | self.env.company:
                self.env['clickerp.customer.protection']._sync(changed | self.env['res.partner'].union(*(moved.get(p) or self.browse() for p in changed)), company)
        return res

    def _set_owner(self, user, reason, with_open=True):
        """Pergantian yang sudah sah. Peluang, Inquiry, dan penawaran terbuka ikut bila diminta; pesanan, faktur, dan kontribusi lama tidak berubah."""
        for partner in self.sudo().commercial_partner_id:
            old, env = partner.user_id, self.env(su=True)
            context = {'ownership_reason': reason, 'mail_auto_subscribe_no_notify': True}
            people = env['res.partner'].with_context(active_test=False).search([('id', 'child_of', partner.id), ('user_id', '=', old.id)]) | partner
            people.with_context(**context).write({'user_id': user.id})
            partner.owner_interim = False
            env['clickerp.customer.delegate'].search([('partner_id', '=', partner.id), ('date_to', '>=', fields.Date.context_today(partner))]).action_end()
            if not with_open or not old:
                continue
            mine = [('partner_id.commercial_partner_id', '=', partner.id)]
            env['crm.lead'].search([*mine, ('user_id', '=', old.id), ('won_status', '=', 'pending')]).with_context(**context).write({'user_id': user.id})
            env['sale.order'].search([*mine, ('user_id', '=', old.id), ('state', 'in', ('draft', 'sent'))]).with_context(**context).write({'user_id': user.id})
            env['pi.inquiry'].search([*mine, ('owner_id', '=', old.id), ('state', 'not in', ('won', 'lost', 'cancelled'))]).write({'owner_id': user.id})

    # ------------------------------------------------------------------ bentrok dengan PJ
    def _owner_conflict(self, user, company):
        """None bila `user` boleh melayani pelanggan ini. Selain itu {'owner', 'mode', 'text', 'refused'}."""
        self.ensure_one()
        partner = self.sudo().commercial_partner_id
        rules = self.env['clickerp.sale.control'].sudo()._protection(company)
        if not user or not partner._origin.id or rules.protect_mode == 'off':
            return None
        owner = partner.user_id
        if user in partner.owner_refused_ids:
            return {'owner': owner, 'mode': rules.protect_mode, 'refused': True, 'text': self.env._('Pelanggan ini meminta tidak dilayani %s.', user.name)}
        if not owner or owner == user or not owner.active:
            return None
        live = self.env['clickerp.customer.protection']._live_for(partner, company).get(partner._origin.id)
        today = company._clickerp_local_day()
        if not live or self.env['clickerp.customer.delegate'].sudo().search_count([('partner_id', '=', partner._origin.id), ('company_id', '=', company.id), ('user_id', '=', user.id), ('date_to', '>=', today)], limit=1):
            return None
        return {'owner': owner, 'mode': rules.protect_mode, 'refused': False, 'text': self.env._('Pelanggan ini dipegang %(owner)s %(until)s.', owner=owner.name, until=live._text())}

    def _clickerp_assign(self, user, reason):
        """Dipanggil Insights. Aturannya sama dengan tombol Ganti PJ, jadi bisa saja menjadi pengajuan."""
        made = self.env['clickerp.customer.transfer']._start(self, user, 'management', reason)
        return self.env._('Pengajuan ganti PJ dikirim ke penyetuju') if made.filtered(lambda t: t.state == 'pending') else self.env._('PJ-nya sekarang %s', user.name)

    # ------------------------------------------------------------------ tombol
    def action_clear_refused(self):
        """Pelanggan sudah bersedia dilayani lagi oleh orang itu."""
        self.ensure_one()
        if not self._may_judge(*self.sudo().owner_refused_ids):
            raise AccessError(self.env._('Hanya penyetuju yang tidak bersangkutan yang dapat mencabutnya.'))
        names = ', '.join(self.sudo().owner_refused_ids.mapped('name'))
        self.sudo().owner_refused_ids = [(5,)]
        self.sudo()._message_log(body=self.env._('Tanda tidak ingin dilayani %(names)s dicabut oleh %(who)s.', names=names, who=self.env.user.name))

    def action_change_owner(self):
        partners = self.commercial_partner_id
        return {'type': 'ir.actions.act_window', 'name': self.env._('Ganti PJ'), 'res_model': 'clickerp.customer.owner.wizard', 'views': [(False, 'form')], 'target': 'new',
                'context': {'default_partner_ids': [(6, 0, partners.ids)],
                            # Yang meminta biasanya untuk dirinya sendiri; manajer memilih orangnya
                            'default_new_owner_id': False if self.env.user.has_group(APPROVER) or self.env.user in partners.sudo().user_id else self.env.uid}}

    def action_keep_owner(self):
        """PJ sementaranya ditetapkan menjadi PJ tetap."""
        if not self.env.user.has_group(APPROVER):
            raise AccessError(self.env._('Hanya penyetuju pergantian PJ yang dapat menetapkannya.'))
        waiting = self.sudo().filtered('owner_interim')
        idle = waiting.filtered(lambda p: not p.user_id.active)
        if idle:
            raise UserError(self.env._('PJ %s sudah tidak aktif. Klik “Ganti PJ” dan pilih penerusnya.', idle[0].display_name))
        if self.env.user in waiting.user_id:
            raise UserError(self.env._('Sebagian pelanggannya atas nama Anda sendiri. Minta penyetuju lain menetapkannya.'))
        waiting.owner_interim = False
        waiting._message_log_batch(bodies=dict.fromkeys(waiting.ids, self.env._('PJ sementara ditetapkan menjadi PJ tetap oleh %s.', self.env.user.name)))
