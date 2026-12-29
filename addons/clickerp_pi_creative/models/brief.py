"""Brief kreatif terstruktur dan berversi, beserta klaim yang dapat diverifikasi (UI/UX §10)."""
import re

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal, sealed

PRICE_RE = re.compile(r'\b(harga|diskon|promo|potongan|cicilan|termurah|rp\.?|idr|bonus|cashback)\b', re.I)
TERMS_RE = re.compile(r'\b(garansi|warranty|ketentuan|syarat|retur|pembayaran|masa berlaku penawaran)\b', re.I)
TECH = 'clickerp_pi_core.group_pi_technical'


class CreativeBrief(models.Model):
    _name = 'pi.creative.brief'
    _description = 'Brief Kreatif'
    _inherit = ['mail.thread']
    _order = 'request_id, revision desc'

    name = fields.Char(compute='_compute_name', store=True)
    request_id = fields.Many2one('pi.creative.request', 'Permintaan', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='request_id.company_id', store=True)
    revision = fields.Integer('Revisi Brief', readonly=True, copy=False, default=1)
    state = fields.Selection([('draft', 'Draf'), ('ready', 'Siap'), ('superseded', 'Digantikan')], 'Status', default='draft', required=True,
                             readonly=True, copy=False, tracking=True, index=True)
    audience = fields.Text('Audiens', help='Siapa yang akan melihat materi ini dan apa yang mereka butuhkan (mis. teknisi pemeliharaan pabrik).')
    key_message = fields.Text('Pesan Utama', help='Satu hingga tiga kalimat yang harus diingat penonton. Hindari menulis harga di sini kecuali materi memang memuat harga.')
    channels = fields.Char('Saluran Tujuan', help='Mis. situs web, media sosial, pameran, email penawaran.')
    format_note = fields.Char('Format / Ukuran', help='Mis. A4 lipat tiga, 1080×1350, video 60 detik.')
    prohibitions = fields.Text('Larangan', help='Hal yang tidak boleh muncul (merek pesaing, janji yang belum disetujui, dll.).')
    references = fields.Text('Referensi', help='Tautan atau deskripsi contoh yang disukai.')
    includes_price = fields.Boolean('Memuat Harga / Penawaran', help='Centang bila harga atau diskon akan tampil. Permintaan lalu menunggu harga jual disetujui dan menyematkan versi penawarannya.')
    source_asset_ids = fields.Many2many('clickerp.documents.document', 'pi_creative_brief_source_rel', 'brief_id', 'document_id',
                                        string='Aset Sumber', help='Foto atau berkas mentah yang boleh dipakai.')
    claim_ids = fields.One2many('pi.creative.claim', 'brief_id', 'Klaim', copy=True)
    autofill_ids = fields.One2many('pi.creative.autofill', 'brief_id', 'Terisi Otomatis', readonly=True, copy=False,
                                   help='Isian yang diturunkan sistem dari produk atau teks tempelan, lengkap dengan sumber dan keyakinannya. Keyakinan rendah perlu diperiksa.')
    autofill_low = fields.Integer('Perlu Diperiksa', compute='_compute_autofill_low')
    claims_unverified = fields.Integer('Klaim Belum Diverifikasi', compute='_compute_claims')
    detected_dependency = fields.Selection([('none', 'Tidak terdeteksi'), ('price', 'Harga / diskon'), ('warranty_terms', 'Garansi / ketentuan')],
                                           'Terdeteksi', compute='_compute_detected', store=True,
                                           help='Sistem membaca isi brief: kata seperti "harga", "diskon" menandai materi ber-harga; "garansi", "ketentuan" menandai ketentuan komersial.')

    @api.depends('request_id', 'revision')
    def _compute_name(self):
        for rec in self:
            rec.name = '%s · brief rev. %s' % (rec.request_id.name or '', rec.revision)

    @api.depends('autofill_ids.confidence')
    def _compute_autofill_low(self):
        for rec in self:
            rec.autofill_low = len(rec.autofill_ids.filtered(lambda a: a.confidence == 'low'))

    @api.depends('claim_ids.verified')
    def _compute_claims(self):
        for rec in self:
            rec.claims_unverified = len(rec.claim_ids.filtered(lambda c: not c.verified))

    @api.depends('audience', 'key_message', 'prohibitions', 'references', 'format_note', 'includes_price', 'claim_ids.text')
    def _compute_detected(self):
        for rec in self:
            text = ' '.join(filter(None, [rec.key_message, rec.audience, rec.format_note, ' '.join(rec.claim_ids.mapped('text'))]))
            if rec.includes_price or PRICE_RE.search(text):
                rec.detected_dependency = 'price'
            elif TERMS_RE.search(text):
                rec.detected_dependency = 'warranty_terms'
            else:
                rec.detected_dependency = 'none'

    # ------------------------------------------------------------------ kunci
    @api.model_create_multi
    def create(self, vals_list):
        model = self
        if not is_internal(self.env):
            model, vals_list = sealed(self, vals_list, {'state', 'revision', 'detected_dependency'})
        for vals in vals_list:
            request = self.env['pi.creative.request'].browse(vals.get('request_id'))
            if request.state in ('approved', 'delivered', 'cancelled'):
                raise UserError(self.env._('Permintaan %s sudah %s; brief tidak dapat ditambah. Buat permintaan baru bila perlu.',
                                           request.name, dict(request._fields['state'].selection)[request.state].lower()))
            last = self.sudo().search([('request_id', '=', request.id)], order='revision desc', limit=1)
            vals['revision'] = (last.revision + 1) if last else 1
        return super(CreativeBrief, model).create(vals_list).with_env(self.env)

    def write(self, vals):
        if not is_internal(self.env):
            if {'state', 'revision', 'request_id'} & set(vals):
                raise AccessError(self.env._('Status brief diubah lewat tombol "Brief Siap" atau "Buat Revisi Brief".'))
            locked = self.filtered(lambda r: r.state != 'draft')
            content = set(vals) - {'message_follower_ids', 'activity_ids', 'message_ids', 'message_main_attachment_id'}
            if locked and content:
                raise UserError(self.env._('Brief revisi %s sudah ditandai siap sehingga terkunci. Klik "Buat Revisi Brief" untuk mengubah isinya.',
                                           locked[0].revision))
        return super().write(vals)

    def unlink(self):
        if any(r.state != 'draft' for r in self) and not self.env.context.get('pi_cascade_request'):
            raise UserError(self.env._('Brief yang sudah ditandai siap tidak dapat dihapus; riwayatnya harus tetap ada.'))
        return super().unlink()

    # ------------------------------------------------------------------ isi otomatis (carry-over dari produk)
    def _log_autofill(self, label, value, found):
        self.env['pi.creative.autofill'].sudo().create({
            'brief_id': self.id, 'field_label': label, 'value': str(value)[:200], 'source': found['source'], 'confidence': found['confidence']})

    def _apply_derived(self, derived):
        """Isi HANYA kolom yang masih kosong (tidak menimpa ketikan pengguna); catat sumber dan keyakinan tiap butir."""
        self.ensure_one()
        brief = self.sudo()
        if brief.state != 'draft':
            return
        labels = {'audience': 'Audiens', 'key_message': 'Pesan Utama', 'references': 'Referensi'}
        vals = {}
        for name, label in labels.items():
            found = derived.get(name)
            if found and not brief[name]:
                vals[name] = found['value']
                brief._log_autofill(label, found['value'], found)
        if derived.get('source_assets') and not brief.source_asset_ids:
            vals['source_asset_ids'] = [(6, 0, derived['source_assets']['value'])]
            brief._log_autofill('Aset Sumber', '%s aset disetujui' % len(derived['source_assets']['value']), derived['source_assets'])
        if derived.get('includes_price') and not brief.includes_price:
            vals['includes_price'] = True
            brief._log_autofill('Memuat Harga', 'Ya', derived['includes_price'])
        if vals:
            brief.write(vals)
        existing = set(brief.claim_ids.mapped('text'))
        for found in derived.get('claims', []):
            data = found['value']
            if data['text'] in existing:
                continue
            claim = self.env['pi.creative.claim'].sudo()
            internal(claim).create({'brief_id': brief.id, 'text': data['text'], 'source': data['source'], 'verified': found['confidence'] == 'high',
                                    'verified_by': self.env.uid if found['confidence'] == 'high' else False})
            brief._log_autofill('Klaim', data['text'], found)

    def action_derive_from_products(self):
        """Isi kolom brief yang kosong dari dossier produk (audiens, pesan, klaim terverifikasi, aset sumber)."""
        self.check_access('write')
        for rec in self:
            if rec.state != 'draft':
                raise UserError(self.env._('Brief sudah siap/terkunci. Buat revisi brief dulu.'))
            rec._apply_derived(self.env['pi.creative.smartfill'].derive_brief(rec.request_id.product_ids))
        return True

    # ------------------------------------------------------------------ alur
    def action_mark_ready(self):
        self.check_access('write')
        for rec in self:
            if rec.state != 'draft':
                raise UserError(self.env._('Hanya brief berstatus Draf yang dapat ditandai siap.'))
            if not (rec.audience or '').strip() or not (rec.key_message or '').strip():
                raise UserError(self.env._('Isi "Audiens" dan "Pesan Utama" lebih dulu, lalu klik "Brief Siap".'))
            if not rec.request_id.product_ids and rec.request_id._needs_product():
                raise UserError(self.env._('Pilih minimal satu produk pada permintaan "%s" sebelum brief ditandai siap.', rec.request_id.name))
            old = rec.request_id.brief_ids.filtered(lambda b: b.state == 'ready' and b != rec)
            internal(old.sudo()).write({'state': 'superseded'})
            internal(rec.sudo()).write({'state': 'ready'})
            rec.request_id._on_brief_ready(rec)
        return True

    def action_new_revision(self):
        self.ensure_one()
        self.check_access('create')
        request = self.request_id
        if request.state in ('approved', 'delivered', 'cancelled'):
            raise UserError(self.env._('Permintaan sudah selesai atau dibatalkan; brief tidak dapat direvisi.'))
        draft = request.brief_ids.filtered(lambda b: b.state == 'draft')[:1]
        if not draft:
            draft = self.copy({'state': 'draft'})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': draft.id, 'view_mode': 'form'}

    def copy_data(self, default=None):
        default = dict(default or {})
        default.setdefault('state', 'draft')
        return super().copy_data(default)


class CreativeClaim(models.Model):
    _name = 'pi.creative.claim'
    _description = 'Klaim pada Brief Kreatif'
    _order = 'brief_id, sequence, id'

    brief_id = fields.Many2one('pi.creative.brief', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='brief_id.company_id', store=True)
    sequence = fields.Integer(default=10)
    text = fields.Char('Klaim', required=True, help='Pernyataan yang akan tampil di materi, mis. "Akurasi ±0,1 °C".')
    source = fields.Char('Sumber', help='Dari mana klaim ini dapat dibuktikan (datasheet, sertifikat, hasil uji).')
    verified = fields.Boolean('Sudah Diverifikasi', readonly=True, copy=False,
                              help='Ditetapkan Verifikator Teknis. Verifikasi klaim tidak diwajibkan untuk persetujuan (keputusan pemilik), tetapi klaim tanpa verifikasi diberi peringatan.')
    verified_by = fields.Many2one('res.users', 'Diverifikasi Oleh', readonly=True, copy=False)
    verified_at = fields.Datetime('Diverifikasi Pada', readonly=True, copy=False)

    def _check_editable(self, briefs):
        if not is_internal(self.env) and briefs.filtered(lambda b: b.state != 'draft'):
            raise UserError(self.env._('Klaim pada brief yang sudah siap terkunci. Buat revisi brief untuk mengubahnya.'))

    @api.model_create_multi
    def create(self, vals_list):
        model = self
        if not is_internal(self.env):
            model, vals_list = sealed(self, vals_list, {'verified', 'verified_by', 'verified_at'})
            self._check_editable(self.env['pi.creative.brief'].browse([v['brief_id'] for v in vals_list if v.get('brief_id')]))
        return super(CreativeClaim, model).create(vals_list).with_env(self.env)

    def write(self, vals):
        if not is_internal(self.env):
            if {'verified', 'verified_by', 'verified_at', 'brief_id'} & set(vals):
                raise AccessError(self.env._('Verifikasi klaim ditetapkan lewat tombol "Verifikasi".'))
            self._check_editable(self.brief_id)
        return super().write(vals)

    def unlink(self):
        self._check_editable(self.brief_id)
        return super().unlink()

    def action_verify(self):
        if not (self.env.user.has_group(TECH) or self.env.su):
            raise AccessError(self.env._('Hanya Verifikator Teknis yang dapat memverifikasi klaim.'))
        for rec in self.sudo():
            internal(rec).write({'verified': True, 'verified_by': self.env.uid, 'verified_at': self.env.cr.now()})
        return True

    def action_unverify(self):
        if not (self.env.user.has_group(TECH) or self.env.su):
            raise AccessError(self.env._('Hanya Verifikator Teknis yang dapat membatalkan verifikasi klaim.'))
        for rec in self.sudo():
            internal(rec).write({'verified': False, 'verified_by': False, 'verified_at': False})
        return True
