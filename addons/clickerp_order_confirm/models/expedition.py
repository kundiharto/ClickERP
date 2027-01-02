import re

from odoo import api, fields, models
from odoo.exceptions import ValidationError

# Kode yang lazim dipakai layanan cek ongkir, beserta sebutan yang biasa ditulis orang.
KNOWN = {'jne': 'jne', 'jnt': 'j&t|jnt|j n t', 'tiki': 'tiki', 'pos': 'pos indonesia|pos', 'sicepat': 'sicepat|si cepat', 'anteraja': 'anteraja|antaraja|anter aja', 'lion': 'lion parcel|lion',
         'spx': 'spx|shopee express', 'ninja': 'ninja xpress|ninja', 'wahana': 'wahana', 'sap': 'sap express', 'idexpress': 'id express|idexpress', 'kai': 'kai logistik|kai-logistik|kai', 'dhl': 'dhl',
         'fedex': 'fedex', 'ups': 'ups', 'tnt': 'tnt', 'ems': 'ems', 'gosend': 'gosend|go-send', 'grab': 'grabexpress|grab', 'lalamove': 'lalamove'}
KINDS = [('courier', 'Kurir'), ('cargo', 'Kargo atau Forwarder'), ('pickup', 'Diambil Sendiri'), ('other', 'Lainnya')]


class Expedition(models.Model):
    _name = 'clickerp.expedition'
    _description = 'Kurir dan Ekspedisi'
    _order = 'name'

    name = fields.Char('Nama', required=True, help='Seperti yang dibaca pelanggan di penawaran dan surat jalan.')
    kind = fields.Selection(KINDS, 'Jenis', compute='_compute_kind', store=True, readonly=False, required=True, precompute=True)
    code = fields.Char('Kode Kurir', compute='_compute_code', store=True, readonly=False, precompute=True, index='btree_not_null',
                       help='Kode yang dipakai layanan cek ongkir, misalnya jne atau tiki. Terisi sendiri untuk kurir yang dikenal.')
    service = fields.Char('Layanan', compute='_compute_service', store=True, readonly=False, precompute=True, help='Misalnya REG, OKE, atau YES. Kosong bila kurirnya dipakai tanpa memilih layanan.')
    active = fields.Boolean('Aktif', default=True)

    _name_unique = models.UniqueIndex('(lower(name))', 'Kurir ini sudah ada.')

    # Tiap isian dihitung sendiri: yang diketik orang dipakai apa adanya, sisanya diusulkan dari namanya.
    @api.depends('name')
    def _compute_kind(self):
        for rec in self:
            rec.kind = rec.kind or self._guess(rec.name)[0]

    @api.depends('name')
    def _compute_code(self):
        for rec in self:
            rec.code = rec.code or self._guess(rec.name)[1]

    @api.depends('name')
    def _compute_service(self):
        for rec in self:
            rec.service = rec.service or self._guess(rec.name)[2]

    @api.model
    def _guess(self, name):
        """(jenis, kode, layanan) dari nama seperti "JNE - Oke"."""
        text = ' '.join((name or '').split())
        head, _dash, tail = (part.strip() for part in re.sub(r'\s+-\s+', '\x00', text, count=1).partition('\x00'))
        for code, words in KNOWN.items():
            if found := re.match(rf'(?:{words})(?:\s+(?:express|ekspres|expres))?(?:\s+(.*))?$', head, re.I):
                service = (tail or found[1] or '').upper()
                return 'courier', code, service if service and service != 'COD' else False      # COD itu cara bayar, bukan layanan
        low = text.casefold()
        if re.search(r'pick ?up|ambil sendiri|diambil', low):
            return 'pickup', False, False
        if re.search(r'cargo|kargo|freight|forwarder|truck', low):
            return 'cargo', False, False
        return ('other' if re.search(r'^cod$|free deliver|gratis ongkir', low) else 'courier'), False, False

    @api.constrains('code')
    def _check_code(self):
        for rec in self:
            if rec.code and not re.fullmatch(r'[a-z0-9_]+', rec.code):
                raise ValidationError(self.env._('Kode kurir hanya huruf kecil dan angka, misalnya jne.'))
