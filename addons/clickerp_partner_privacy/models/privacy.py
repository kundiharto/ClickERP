"""Siapa yang melihat nomor lengkap. Satu pengaturan per perusahaan, dengan daftar terpisah untuk rekening dan NPWP."""
import re

from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.api import ormcache

from odoo.addons.clickerp_vault.lib.cipher import DOT, mask

READERS = ('role_accountant', 'role_finance_manager', 'role_auditor', 'role_director', 'role_supply', 'role_supply_manager')
ROLES = "[('id', 'in', role_ids)]"
SECRETS = {'res.partner': 'npwp', 'res.partner.bank': 'bank'}
LINE = re.compile(r'(<br\s*/?>|</?div>)')


class PartnerPrivacy(models.Model):
    _name = 'clickerp.partner.privacy'
    _description = 'Privasi Kontak'
    _inherit = ['mail.thread']

    def _starting(self):
        return self.env['res.groups'].browse([group.id for name in READERS if (group := self.env.ref(f'clickerp_roles.{name}', raise_if_not_found=False))])

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, ondelete='cascade')
    mask_bank = fields.Boolean('Samarkan', default=True, tracking=True)
    bank_group_ids = fields.Many2many('res.groups', 'clickerp_privacy_bank_group', string='Yang Melihat Lengkap', default=_starting, tracking=True, domain=ROLES,
                                      help='Peran yang bertugas membayar, menagih, atau memeriksanya.')
    mask_npwp = fields.Boolean('Samarkan NPWP', default=True, tracking=True)
    npwp_group_ids = fields.Many2many('res.groups', 'clickerp_privacy_npwp_group', string='Yang Melihat NPWP Lengkap', default=_starting, tracking=True, domain=ROLES)
    role_ids = fields.Many2many('res.groups', compute='_compute_role_ids')

    _company_unique = models.Constraint('unique(company_id)', 'Pengaturan privasi perusahaan ini sudah ada.')

    def _compute_role_ids(self):
        self.role_ids = self.env['res.groups'].search([('privilege_id', '=', self.env.ref('clickerp_roles.privilege_roles').id)]) - self.env.ref('clickerp_roles.role_admin')

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('Privasi Kontak')

    @api.model
    def _for(self, company):
        return self.sudo().search([('company_id', '=', company.id)], limit=1) or self.sudo().create({'company_id': company.id})

    @api.model
    def _open(self):
        return {'type': 'ir.actions.act_window', 'name': self.env._('Privasi Kontak'), 'res_model': self._name, 'res_id': self._for(self.env.company).id, 'views': [(False, 'form')]}

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        self._refresh()
        return records

    def write(self, vals):
        res = super().write(vals)
        self._refresh()
        return res

    def _refresh(self):
        self.env.flush_all()
        self.env.transaction.invalidate_ormcache()
        self.env.invalidate_all()       # nama rekening yang sudah tersamar ikut dihitung ulang

    # ------------------------------------------------------------------ siapa melihat apa
    @api.model
    def _sees(self, kind):
        """Pengguna ini melihat nomor lengkap?"""
        return self.env.su or self._sees_as(self.env.uid, self.env.company.id, kind)

    @api.model
    @ormcache('uid', 'company_id', 'kind')
    def _sees_as(self, uid, company_id, kind):
        user = self.env['res.users'].sudo().browse(uid)
        if user.share or user.has_group('base.group_system'):       # tamu portal hanya bisa membuka datanya sendiri
            return True
        policy = self.sudo().search([('company_id', '=', company_id)], limit=1)
        if policy and not policy[f'mask_{kind}']:
            return True
        return bool((policy[f'{kind}_group_ids'] if policy else self._starting()) & user.all_group_ids)

    @api.model
    @ormcache()
    def _own_partners(self):
        """Nomor milik perusahaan sendiri bukan rahasia: sales menyebutkannya ke pelanggan."""
        return frozenset(self.env['res.company'].sudo().with_context(active_test=False).search([]).partner_id.ids)

    # ------------------------------------------------------------------ riwayat lama
    @api.model
    def _mask_history(self):
        """Nomor yang pernah tercatat di riwayat perubahan ikut disamarkan, karena riwayat dibaca siapa pun yang boleh membuka kontaknya.
        Isi lengkapnya tetap ada di Log Perubahan, yang hanya dibaca administrator dan auditor."""
        endings, languages = set(), [code for code, _name in self.env['res.lang'].get_installed()]
        for model in SECRETS:
            for name in self.env[model]._secret_fields():
                endings |= {f'<i>({escape(label)})</i>' for lang in {*languages, 'en_US'} if (label := self.env[model].with_context(lang=lang)._fields[name]._description_string(self.env(context={'lang': lang})))}
        changed = 0
        for message in self.env['mail.message'].sudo().search([('message_type', '=', 'tracking'), ('model', 'in', list(SECRETS))]):
            parts, touched = LINE.split(str(message.body or '')), False
            for i, part in enumerate(parts):
                if DOT not in part and any(part.rstrip().endswith(ending) for ending in endings):
                    parts[i], touched = re.sub(r'[0-9][0-9 .\-]{5,}[0-9]', lambda found: mask(re.sub(r'\D', '', found[0])), part), True
            if touched:
                message.body = Markup(''.join(parts))
                changed += 1
        return changed
