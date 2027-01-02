from odoo import api, fields, models

from odoo.addons.hr.models.res_users import related_employee_field

from .partner_address import ADDRESS_STATUS

TRIGGER = ('street', 'street2', 'zip', 'city', 'city_id', 'state_id', 'country_id', 'clickerp_rt', 'clickerp_rw',
           'clickerp_district_id', 'clickerp_subdistrict_id', 'clickerp_address_status')


class AddressFieldsMixin(models.AbstractModel):
    """Kolom tambahan yang dibutuhkan AddressInput pada model induk (partner, lead)."""
    _name = 'clickerp.address.fields.mixin'
    _description = 'Kolom alamat tambahan untuk AddressInput'

    clickerp_rt = fields.Char('RT')
    clickerp_rw = fields.Char('RW')
    clickerp_district_id = fields.Many2one('clickerp.address.district', string='Kecamatan', domain="[('city_id', '=?', clickerp_city_ref)]")
    clickerp_subdistrict_id = fields.Many2one('clickerp.address.subdistrict', string='Kelurahan/Desa')
    clickerp_address_status = fields.Selection(ADDRESS_STATUS, string='Status alamat')
    clickerp_address_raw = fields.Text('Teks alamat asli (tempel)')
    clickerp_city_ref = fields.Many2one('res.city', compute='_compute_city_ref')

    def _compute_city_ref(self):
        for r in self:
            r.clickerp_city_ref = r.city_id if 'city_id' in r._fields else r.clickerp_city_id


class ResPartner(models.Model):
    _name = 'res.partner'
    _inherit = ['res.partner', 'clickerp.address.fields.mixin']

    clickerp_address_ids = fields.One2many('clickerp.partner.address', 'partner_id', string='Alamat',
                                           domain=[('scope', '=', 'general')])

    def _clickerp_address_vals(self):
        self.ensure_one()
        return {'street': self.street, 'street2': self.street2, 'zip': self.zip, 'city': self.city, 'city_id': self.city_id.id, 'state_id': self.state_id.id, 'country_id': self.country_id.id,
                'rt': self.clickerp_rt, 'rw': self.clickerp_rw, 'district_id': self.clickerp_district_id.id, 'subdistrict_id': self.clickerp_subdistrict_id.id}

    def _display_address(self, without_name=False, separator='\n'):
        """Faktur, surat jalan, penawaran, PO, portal, dan kartu kontak memakai format mesin alamat, jadi RT/RW, kelurahan, dan kecamatan ikut tercetak.
        Negara yang belum punya format ClickERP tetap memakai format bawaannya."""
        if not self.country_id.clickerp_address_format:
            return super()._display_address(without_name=without_name, separator=separator)
        partner = self.sudo()
        lines = [] if without_name or not partner.parent_id else [partner.commercial_company_name]
        lines += partner.env['clickerp.address.service'].format_address(partner._clickerp_address_vals()).split('\n')
        return separator.join(filter(None, lines))

    def _display_address_depends(self):
        return [*super()._display_address_depends(), 'city_id', 'clickerp_rt', 'clickerp_rw', 'clickerp_district_id', 'clickerp_subdistrict_id']

    def _clickerp_main_type(self):
        self.ensure_one()
        return self.type if self.type in ('contact', 'invoice', 'delivery', 'other') else 'other'

    def _clickerp_sync_main_address(self):
        """Cerminkan kolom alamat partner ke baris alamat utama (tanpa menimpa tipe lain). Dipanggil saat partner diubah."""
        A = self.env['clickerp.partner.address'].sudo().with_context(clickerp_addr_sync=True, tracking_disable=True)
        for p in self:
            if not (p.street or p.city or p.zip or p.city_id):
                continue
            addr = A.search([('partner_id', '=', p.id), ('scope', '=', 'general'), ('is_default', '=', True),
                             ('type', '=', p._clickerp_main_type())], limit=1)
            vals = {'street': p.street, 'street2': p.street2, 'zip': p.zip, 'city': p.city, 'city_id': p.city_id.id,
                    'state_id': p.state_id.id, 'country_id': p.country_id.id, 'rt': p.clickerp_rt, 'rw': p.clickerp_rw,
                    'district_id': p.clickerp_district_id.id, 'subdistrict_id': p.clickerp_subdistrict_id.id,
                    'raw_input': p.clickerp_address_raw}
            if p.clickerp_address_status:
                vals['status'] = p.clickerp_address_status
            if addr:
                addr.write(vals)
            else:
                A.create({**vals, 'partner_id': p.id, 'type': p._clickerp_main_type(), 'is_default': True,
                          'name': 'Alamat utama', 'legacy_source': f'res.partner:{p.id}'
                          if not A.search_count([('legacy_source', '=', f'res.partner:{p.id}')]) else False})

    @api.model_create_multi
    def create(self, vals_list):
        recs = super().create(vals_list)
        if not self.env.context.get('clickerp_addr_sync'):
            recs.filtered(lambda p: p.street or p.city or p.zip or p.city_id)._clickerp_sync_main_address()
        return recs

    def write(self, vals):
        res = super().write(vals)
        if not self.env.context.get('clickerp_addr_sync') and any(k in vals for k in TRIGGER):
            self._clickerp_sync_main_address()
        return res


class CrmLead(models.Model):
    _name = 'crm.lead'
    _inherit = ['crm.lead', 'clickerp.address.fields.mixin']

    clickerp_city_id = fields.Many2one('res.city', string='Kota (master)', domain="[('country_id', '=?', country_id)]")

    def _prepare_customer_values(self, partner_name, parent_id=False):
        res = super()._prepare_customer_values(partner_name, parent_id=parent_id)
        res.update({'city_id': self.clickerp_city_id.id or False, 'clickerp_rt': self.clickerp_rt,
                    'clickerp_rw': self.clickerp_rw, 'clickerp_district_id': self.clickerp_district_id.id or False,
                    'clickerp_subdistrict_id': self.clickerp_subdistrict_id.id or False,
                    'clickerp_address_status': self.clickerp_address_status or 'needs_review'})
        return res

    def _clickerp_lead_status(self):
        """Alamat lead boleh parsial: bila belum lengkap → needs_review (bukan galat)."""
        svc = self.env['clickerp.address.service']
        for lead in self:
            res = svc.validate({'street': lead.street, 'zip': lead.zip, 'country_id': lead.country_id.id, 'state_id': lead.state_id.id,
                                'city_id': lead.clickerp_city_id.id, 'district_id': lead.clickerp_district_id.id,
                                'subdistrict_id': lead.clickerp_subdistrict_id.id})
            status = 'verified' if res['ok'] and res['complete'] else 'needs_review'
            if lead.clickerp_address_status != status:
                lead.with_context(clickerp_lead_status=True).clickerp_address_status = status

    @api.model_create_multi
    def create(self, vals_list):
        recs = super().create(vals_list)
        for r, v in zip(recs, vals_list):
            if 'clickerp_address_status' not in v and (r.street or r.zip or r.city):
                r._clickerp_lead_status()
        return recs

    def write(self, vals):
        res = super().write(vals)
        if 'clickerp_address_status' not in vals and any(k in vals for k in (
                'street', 'zip', 'country_id', 'state_id', 'clickerp_city_id', 'clickerp_district_id', 'clickerp_subdistrict_id')):
            self._clickerp_lead_status()
        return res


class ResCompany(models.Model):
    _inherit = 'res.company'

    clickerp_rt = fields.Char(related='partner_id.clickerp_rt', readonly=False)
    clickerp_rw = fields.Char(related='partner_id.clickerp_rw', readonly=False)
    clickerp_district_id = fields.Many2one(related='partner_id.clickerp_district_id', readonly=False)
    clickerp_subdistrict_id = fields.Many2one(related='partner_id.clickerp_subdistrict_id', readonly=False)
    clickerp_address_status = fields.Selection(related='partner_id.clickerp_address_status', readonly=False)
    clickerp_address_raw = fields.Text(related='partner_id.clickerp_address_raw', readonly=False)
    clickerp_city_id = fields.Many2one(related='partner_id.city_id', readonly=False, string='Kota (master)')


class StockWarehouse(models.Model):
    _inherit = 'stock.warehouse'

    clickerp_street = fields.Char(related='partner_id.street', readonly=False)
    clickerp_street2 = fields.Char(related='partner_id.street2', readonly=False)
    clickerp_zip = fields.Char(related='partner_id.zip', readonly=False)
    clickerp_city = fields.Char(related='partner_id.city', readonly=False)
    clickerp_city_id = fields.Many2one(related='partner_id.city_id', readonly=False)
    clickerp_state_id = fields.Many2one(related='partner_id.state_id', readonly=False)
    clickerp_country_id = fields.Many2one(related='partner_id.country_id', readonly=False)
    clickerp_rt = fields.Char(related='partner_id.clickerp_rt', readonly=False)
    clickerp_rw = fields.Char(related='partner_id.clickerp_rw', readonly=False)
    clickerp_district_id = fields.Many2one(related='partner_id.clickerp_district_id', readonly=False)
    clickerp_subdistrict_id = fields.Many2one(related='partner_id.clickerp_subdistrict_id', readonly=False)
    clickerp_address_status = fields.Selection(related='partner_id.clickerp_address_status', readonly=False)
    clickerp_address_raw = fields.Text(related='partner_id.clickerp_address_raw', readonly=False)


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    # alamat pribadi: hanya Petugas SDM (grup field) + aturan rekaman; alamat kerja tetap `address_id` (kontak biasa)
    clickerp_private_address_ids = fields.One2many('clickerp.partner.address', 'employee_id', string='Alamat pribadi',
                                                   domain=[('scope', '=', 'private')], groups='hr.group_hr_user')

    def _clickerp_add_private_address(self, **vals):
        self.ensure_one()
        partner = self.work_contact_id or self.user_id.partner_id
        return self.env['clickerp.partner.address'].create({
            'partner_id': partner.id, 'employee_id': self.id, 'scope': 'private', 'type': 'other', 'name': 'Alamat pribadi', **vals})


class HrVersion(models.Model):
    _inherit = 'hr.version'

    # kolom bantu AddressInput untuk alamat pribadi (bawaan: private_*). RBAC: hanya Petugas SDM, sama seperti private_*.
    clickerp_private_city_id = fields.Many2one('res.city', string='Kota pribadi (master)', groups='hr.group_hr_user')
    clickerp_private_district_id = fields.Many2one('clickerp.address.district', string='Kecamatan pribadi', groups='hr.group_hr_user')
    clickerp_private_subdistrict_id = fields.Many2one('clickerp.address.subdistrict', string='Kelurahan pribadi', groups='hr.group_hr_user')
    clickerp_private_rt = fields.Char('RT pribadi', groups='hr.group_hr_user')
    clickerp_private_rw = fields.Char('RW pribadi', groups='hr.group_hr_user')
    clickerp_private_address_status = fields.Selection(ADDRESS_STATUS, string='Status alamat pribadi', groups='hr.group_hr_user')
    clickerp_private_address_raw = fields.Text('Teks alamat pribadi asli', groups='hr.group_hr_user')


class ResUsers(models.Model):
    _inherit = 'res.users'

    # "Profil Saya": karyawan menyunting alamat pribadinya sendiri lewat AddressInput (pola related_employee_field bawaan HR)
    clickerp_private_city_id = fields.Many2one('res.city', **related_employee_field('clickerp_private_city_id'), user_writeable=True)
    clickerp_private_district_id = fields.Many2one('clickerp.address.district', **related_employee_field('clickerp_private_district_id'), user_writeable=True)
    clickerp_private_subdistrict_id = fields.Many2one('clickerp.address.subdistrict', **related_employee_field('clickerp_private_subdistrict_id'), user_writeable=True)
    clickerp_private_rt = fields.Char(**related_employee_field('clickerp_private_rt'), user_writeable=True)
    clickerp_private_rw = fields.Char(**related_employee_field('clickerp_private_rw'), user_writeable=True)
    clickerp_private_address_status = fields.Selection(ADDRESS_STATUS, **related_employee_field('clickerp_private_address_status'), user_writeable=True)
    clickerp_private_address_raw = fields.Text(**related_employee_field('clickerp_private_address_raw'), user_writeable=True)
