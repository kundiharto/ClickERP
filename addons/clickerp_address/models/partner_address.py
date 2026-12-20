from odoo import api, fields, models

ADDRESS_STATUS = [('verified', 'Terverifikasi'), ('needs_review', 'Perlu ditinjau'), ('legacy', 'Lama (belum ditinjau)')]
ADDRESS_TYPES = [('contact', 'Kontak'), ('invoice', 'Penagihan'), ('delivery', 'Pengiriman'), ('other', 'Lainnya')]
# kolom yang menentukan isi alamat: perubahan di sini memicu hitung ulang status & cache
CONTENT_FIELDS = ('street', 'street2', 'rt', 'rw', 'zip', 'country_id', 'state_id', 'city_id', 'district_id', 'subdistrict_id',
                  'city', 'state_text', 'district_text', 'subdistrict_text')


class PartnerAddress(models.Model):
    _name = 'clickerp.partner.address'
    _description = 'Alamat terpadu (kontak, penagihan, pengiriman, pribadi karyawan)'
    _order = 'partner_id, is_default desc, id'
    _rec_name = 'display_name'

    partner_id = fields.Many2one('res.partner', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', related='partner_id.company_id', store=True, index=True)
    employee_id = fields.Many2one('hr.employee', index=True, ondelete='cascade')
    scope = fields.Selection([('general', 'Umum'), ('private', 'Pribadi karyawan')], default='general', required=True, index=True)
    type = fields.Selection(ADDRESS_TYPES, default='contact', required=True)
    name = fields.Char('Label')
    is_default = fields.Boolean('Utama')
    active = fields.Boolean(default=True)

    street = fields.Char('Jalan')
    street2 = fields.Char('Jalan 2')
    rt = fields.Char('RT')
    rw = fields.Char('RW')
    zip = fields.Char('Kode pos')
    country_id = fields.Many2one('res.country', index=True)
    state_id = fields.Many2one('res.country.state', domain="[('country_id', '=?', country_id)]", index=True)
    city_id = fields.Many2one('res.city', domain="[('country_id', '=?', country_id)]", index=True)
    district_id = fields.Many2one('clickerp.address.district', domain="[('city_id', '=?', city_id)]")
    subdistrict_id = fields.Many2one('clickerp.address.subdistrict', domain="[('district_id', '=?', district_id)]")
    postal_code_id = fields.Many2one('clickerp.address.postal.code')
    # kolom kompatibilitas teks (tetap terisi walau master tak ditemukan -> "isi manual")
    city = fields.Char('Kota (teks)')
    state_text = fields.Char('Provinsi (teks)')
    district_text = fields.Char('Kecamatan (teks)')
    subdistrict_text = fields.Char('Kelurahan (teks)')
    latitude = fields.Float(digits=(10, 7))
    longitude = fields.Float(digits=(10, 7))

    status = fields.Selection(ADDRESS_STATUS, default='needs_review', required=True, index=True)
    raw_input = fields.Text('Teks asli (tempel)')
    formatted_cache = fields.Text('Format cetak', compute='_compute_formatted_cache', store=True)
    legacy_source = fields.Char('Sumber lama', index=True, copy=False, help='Mis. res.partner:12 — kunci backfill idempoten.')
    _legacy_unique = models.Constraint('unique(legacy_source)', 'Alamat lama ini sudah dipindahkan (backfill idempoten).')

    # ------------------------------------------------------------ util
    def _address_vals(self):
        self.ensure_one()
        return {k: (self[k].id if self._fields[k].type == 'many2one' else self[k]) for k in CONTENT_FIELDS}

    @api.depends(*CONTENT_FIELDS, 'country_id.clickerp_address_format', 'city_id.name', 'state_id.name',
                 'district_id.name', 'subdistrict_id.name')
    def _compute_formatted_cache(self):
        svc = self.env['clickerp.address.service']
        for r in self:
            r.formatted_cache = svc.format_address(r._address_vals())

    @api.depends('name', 'type', 'formatted_cache')
    def _compute_display_name(self):
        types = dict(self._fields['type'].selection)
        for r in self:
            first = (r.formatted_cache or '').split('\n')[0]
            r.display_name = ' · '.join(x for x in [r.name or types.get(r.type), first] if x)

    def _sync_texts(self, vals):
        """Selaraskan kolom teks kompatibilitas dengan relasi master (master menang)."""
        out = dict(vals)
        for rel, txt, model in (('city_id', 'city', 'res.city'), ('state_id', 'state_text', 'res.country.state'),
                                ('district_id', 'district_text', 'clickerp.address.district'),
                                ('subdistrict_id', 'subdistrict_text', 'clickerp.address.subdistrict')):
            if out.get(rel):
                out[txt] = self.env[model].browse(out[rel]).name
        return out

    def _auto_status(self):
        svc = self.env['clickerp.address.service']
        for r in self:
            if r.status == 'legacy':
                continue
            res = svc.validate(r._address_vals(), mode='strict')
            new = 'verified' if res['ok'] and res['complete'] else 'needs_review'
            if r.status != new:
                r.status = new

    # ------------------------------------------------------------ ORM
    @api.model_create_multi
    def create(self, vals_list):
        auto = []
        for i, v in enumerate(vals_list):
            vals_list[i] = self._sync_texts(v)
            if 'status' not in v:
                auto.append(i)
        recs = super().create(vals_list)
        recs.filtered(lambda r: r.id in {recs[i].id for i in auto})._auto_status()
        recs._enforce_single_default()
        if not self.env.context.get('clickerp_addr_sync'):
            recs._push_to_partner()
        return recs

    def write(self, vals):
        touched = any(k in vals for k in CONTENT_FIELDS)
        if touched:
            vals = self._sync_texts(vals)
        res = super().write(vals)
        if touched and 'status' not in vals:
            # alamat lama yang disunting dianggap ditinjau ulang
            self.filtered(lambda r: r.status == 'legacy').with_context(clickerp_status_reset=True).write({'status': 'needs_review'})
            self._auto_status()
        if 'is_default' in vals:
            self._enforce_single_default()
        if (touched or 'is_default' in vals) and not self.env.context.get('clickerp_addr_sync'):
            self._push_to_partner()
        return res

    def _enforce_single_default(self):
        for r in self.filtered('is_default'):
            others = self.search([('partner_id', '=', r.partner_id.id), ('type', '=', r.type), ('scope', '=', r.scope),
                                  ('is_default', '=', True), ('id', '!=', r.id)])
            if others:
                others.with_context(clickerp_addr_sync=True).write({'is_default': False})

    def _push_to_partner(self):
        """Alamat utama bertipe kontak (umum) mencerminkan kolom lama res.partner agar laporan/faktur bawaan tetap benar."""
        for r in self.filtered(lambda a: a.is_default and a.type == 'contact' and a.scope == 'general'):
            r.partner_id.with_context(clickerp_addr_sync=True).write(r._partner_vals())

    def _partner_vals(self):
        self.ensure_one()
        return {
            'street': self.street or False, 'street2': self.street2 or False, 'zip': self.zip or False,
            'city': self.city or False, 'city_id': self.city_id.id or False, 'state_id': self.state_id.id or False,
            'country_id': self.country_id.id or False,
            'clickerp_rt': self.rt or False, 'clickerp_rw': self.rw or False,
            'clickerp_district_id': self.district_id.id or False, 'clickerp_subdistrict_id': self.subdistrict_id.id or False,
            'clickerp_address_status': self.status, 'clickerp_address_raw': self.raw_input or False,
        }

    def action_mark_verified(self):
        self.write({'status': 'verified'})

    def to_snapshot_dict(self):
        self.ensure_one()
        return self.env['clickerp.address.service'].snapshot_dict_from_address(self)

    # ------------------------------------------------------------ backfill
    @api.model
    def _backfill_from_partners(self, batch_size=1000):
        """Salin alamat kolom lama res.partner menjadi baris berstatus `legacy`. Idempoten, non-destruktif
        (kolom/data lama tidak diubah); dapat dijalankan berulang."""
        type_map = {'contact': 'contact', 'invoice': 'invoice', 'delivery': 'delivery'}
        total = 0
        while True:
            self.env.cr.execute("""
                SELECT p.id FROM res_partner p
                 WHERE (coalesce(p.street,'') <> '' OR coalesce(p.city,'') <> '' OR coalesce(p.zip,'') <> '' OR p.city_id IS NOT NULL)
                   AND NOT EXISTS (SELECT 1 FROM clickerp_partner_address a WHERE a.legacy_source = 'res.partner:' || p.id)
                 ORDER BY p.id LIMIT %s""", (batch_size,))
            ids = [r[0] for r in self.env.cr.fetchall()]
            if not ids:
                break
            vals_list = []
            for p in self.env['res.partner'].browse(ids):
                vals_list.append({
                    'partner_id': p.id, 'type': type_map.get(p.type, 'other'), 'is_default': True, 'status': 'legacy',
                    'legacy_source': f'res.partner:{p.id}', 'street': p.street, 'street2': p.street2, 'zip': p.zip,
                    'city': p.city, 'city_id': p.city_id.id, 'state_id': p.state_id.id, 'country_id': p.country_id.id,
                    'state_text': p.state_id.name, 'name': 'Alamat utama (dari kontak)'})
            self.with_context(clickerp_addr_sync=True, tracking_disable=True).create(vals_list)
            total += len(ids)
        return total
