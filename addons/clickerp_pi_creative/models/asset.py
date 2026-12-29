"""Digital Asset Management: perluasan `clickerp.documents.document` menjadi aset kreatif berversi, banyak produk, dengan status kreatif,
hak guna (opsional, DK-16) dan penyematan versi penawaran bagi aset ber-harga. Versi file memakai `clickerp.documents.version` yang sudah ada."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal, sealed

from .approval import MANAGER

CREATIVE = 'clickerp_pi_core.group_pi_creative'
ASSET_STATES = [('draft', 'Draf'), ('in_review', 'Ditinjau'), ('approved', 'Disetujui'), ('rejected', 'Ditolak'), ('retired', 'Dipensiunkan')]
# diubah hanya oleh alur/sistem
SYSTEM_FIELDS = {'pi_creative_state', 'pi_approval_request_id', 'pi_submitter_id', 'pi_approved_version_id', 'pi_approved_by', 'pi_approved_at',
                 'pi_retired_reason', 'pi_retired_at', 'pi_spec_stale', 'pi_spec_stale_revision'}
# hanya tim Kreatif yang boleh mengisi
ASSET_FIELDS = {'pi_asset_type_id', 'pi_product_ids', 'pi_request_id', 'pi_usage_rights', 'pi_usage_until', 'pi_usage_note',
                'pi_offer_version_ids', 'pi_claims_text', 'pi_claims_checked'}
LOCKED_WHEN_REVIEWED = {'pi_asset_type_id', 'pi_offer_version_ids'}
FINISHED_REQUEST = ('approved', 'delivered', 'cancelled')   # permintaannya selesai: asetnya diajukan sendiri bila diperbarui


def _pi_value_filled(value):
    """Apakah nilai benar-benar terisi? Perintah x2many kosong (mis. [(6, 0, [])] dari Duplikat) dianggap kosong."""
    if isinstance(value, (list, tuple)) and value and all(isinstance(c, (list, tuple)) for c in value):
        for cmd in value:
            if cmd[0] == 6 and not cmd[2]:
                continue
            if cmd[0] in (5, 3, 2, 1, 5):
                continue
            return True
        return False
    return bool(value)


class Document(models.Model):
    _inherit = 'clickerp.documents.document'

    pi_asset_type_id = fields.Many2one('pi.asset.type', 'Jenis Aset', index=True, ondelete='restrict',
                                       help='Isi untuk menjadikan dokumen ini aset kreatif (foto, brosur, video, dst.) di Pustaka Aset.')
    pi_is_asset = fields.Boolean('Aset Kreatif', compute='_compute_pi_is_asset', store=True, index=True)
    pi_product_ids = fields.Many2many('product.template', 'pi_asset_product_rel', 'document_id', 'product_tmpl_id', string='Produk Ditampilkan',
                                      help='Satu aset dapat menampilkan banyak produk (mis. brosur seri), dan satu produk punya banyak aset.')
    pi_request_id = fields.Many2one('pi.creative.request', 'Permintaan Kreatif', index=True, ondelete='set null')
    pi_request_state = fields.Selection(related='pi_request_id.state', string='Status Permintaan')
    pi_creative_state = fields.Selection(ASSET_STATES, 'Status Kreatif', default='draft', readonly=True, copy=False, index=True, tracking=True,
                                         help='Draf → Ditinjau → Disetujui. Aset ber-harga otomatis Dipensiunkan saat versi penawarannya berakhir atau diganti.')
    pi_approval_request_id = fields.Many2one('clickerp.approval.request', 'Permintaan Persetujuan', readonly=True, copy=False, ondelete='set null')
    pi_submitter_id = fields.Many2one('res.users', 'Diajukan Oleh', readonly=True, copy=False)
    pi_approved_version_id = fields.Many2one('clickerp.documents.version', 'Versi File yang Disetujui', readonly=True, copy=False, ondelete='set null')
    pi_approved_by = fields.Many2one('res.users', 'Disetujui Oleh', readonly=True, copy=False)
    pi_approved_at = fields.Datetime('Disetujui Pada', readonly=True, copy=False)
    pi_retired_reason = fields.Char('Alasan Dipensiunkan', readonly=True, copy=False)
    pi_retired_at = fields.Datetime('Dipensiunkan Pada', readonly=True, copy=False)
    pi_usage_rights = fields.Selection([('own', 'Milik sendiri'), ('supplier_license', 'Lisensi dari pemasok/produsen'), ('stock', 'Foto/ilustrasi stok berlisensi')],
                                       'Hak Guna', help='Opsional (keputusan pemilik): mencatat dari mana aset ini boleh dipakai. Tidak diwajibkan, tetapi bila kosong layar menampilkan peringatan informatif.')
    pi_usage_until = fields.Date('Hak Guna Sampai', help='Isi bila lisensi berbatas waktu.')
    pi_usage_note = fields.Char('Catatan Hak Guna')
    pi_rights_warning = fields.Char('Peringatan Hak Guna', compute='_compute_pi_rights_warning')
    pi_offer_version_ids = fields.Many2many('pi.offer.version', 'pi_asset_offer_version_rel', 'document_id', 'version_id', string='Versi Penawaran Tersemat',
                                            help='Isi bila aset memuat harga atau ketentuan komersial. Aset otomatis dipensiunkan ketika salah satu versi ini berakhir, diganti, atau ditarik.')
    pi_priced = fields.Boolean('Ber-harga', compute='_compute_pi_priced', store=True, index=True)
    pi_priced_label = fields.Char('Bergantung pada', compute='_compute_pi_priced_label')
    pi_claims_text = fields.Text('Klaim pada Aset', help='Salin klaim (performa, sertifikasi) yang tampil di aset ini supaya dapat diperiksa.')
    pi_claims_checked = fields.Boolean('Klaim Sudah Diperiksa', help='Tidak diwajibkan. Bila ada klaim dan belum dicentang, Insight menandai aset ini.')
    pi_spec_stale = fields.Boolean('Spesifikasi Berubah', readonly=True, copy=False, index=True,
                                   help='Spesifikasi produk direvisi sesudah aset dibuat. Periksa isi aset, perbarui bila perlu, lalu klik "Tandai Sudah Diperiksa".')
    pi_spec_stale_revision = fields.Integer('Revisi Spesifikasi Penyebab', readonly=True, copy=False)
    pi_version_label = fields.Char('Versi Berkas', compute='_compute_pi_version_label')

    # ------------------------------------------------------------------ compute
    @api.depends('pi_asset_type_id')
    def _compute_pi_is_asset(self):
        for rec in self:
            rec.pi_is_asset = bool(rec.pi_asset_type_id)

    @api.depends('pi_offer_version_ids')
    def _compute_pi_priced(self):
        for rec in self:
            rec.pi_priced = bool(rec.pi_offer_version_ids)

    @api.depends('pi_offer_version_ids')
    def _compute_pi_priced_label(self):
        for rec in self:
            rec.pi_priced_label = ', '.join('%s V%s' % (v.product_tmpl_id.name, v.version_no) for v in rec.pi_offer_version_ids.sudo()) or False

    @api.depends('pi_usage_rights', 'pi_usage_until', 'pi_asset_type_id')
    def _compute_pi_rights_warning(self):
        today = fields.Date.context_today(self)
        for rec in self:
            warning = False
            if rec.pi_asset_type_id:
                if rec.pi_usage_until and rec.pi_usage_until < today:
                    warning = self.env._('Hak guna berakhir pada %s. Pastikan aset masih boleh dipakai.', rec.pi_usage_until)
                elif not rec.pi_usage_rights:
                    warning = self.env._('Hak guna belum dicatat (tidak diwajibkan). Catat bila aset berasal dari pihak lain.')
            rec.pi_rights_warning = warning

    @api.depends('version_ids', 'pi_approved_version_id', 'pi_creative_state')
    def _compute_pi_version_label(self):
        for rec in self:
            versions = rec.sudo().version_ids.sorted('id')
            label = 'V%s' % len(versions) if versions else False
            if label and rec.pi_creative_state == 'approved' and rec.pi_approved_version_id in versions:
                label += ' (disetujui: V%s)' % (versions.ids.index(rec.pi_approved_version_id.id) + 1)
            rec.pi_version_label = label

    # ------------------------------------------------------------------ CRUD & kunci
    def _pi_can_create(self):
        return self.env.su or is_internal(self.env) or self.env.user.has_group(CREATIVE)

    def copy_data(self, default=None):
        """Duplikat dokumen biasa tidak boleh membawa kolom aset kreatif (mencegah galat hak akses
        untuk pengguna non-Kreatif); duplikat aset sungguhan tetap membawanya."""
        res = super().copy_data(default)
        for rec, vals in zip(self, res):
            if not rec.pi_is_asset:
                for key in ASSET_FIELDS:
                    vals.pop(key, None)
        return res

    @api.model_create_multi
    def create(self, vals_list):
        model = self
        if not is_internal(self.env):
            model, vals_list = sealed(self, vals_list, SYSTEM_FIELDS)
            if not self._pi_can_create() and any(_pi_value_filled(vals.get(k)) for vals in vals_list for k in ASSET_FIELDS):
                raise AccessError(self.env._('Hanya tim Kreatif (Markom) yang dapat membuat aset kreatif.'))
        records = super(Document, model).create(vals_list).with_env(self.env)
        records.filtered('pi_request_id')._pi_fill_products()
        return records

    def _pi_fill_products(self):
        """Produk dari permintaannya, hanya bila pasti: permintaannya satu produk, dan spesifikasinya tidak direvisi sesudah berkasnya dibuat.
        Daftar ini menentukan brosur yang terkirim ke pelanggan, jadi selebihnya dipilih orang. Mengembalikan yang terisi."""
        filled = self.browse()
        for rec in self.sudo().with_context(active_test=False):
            product = rec.pi_request_id.product_ids
            if rec.pi_product_ids or len(product) != 1:
                continue
            made = rec.version_ids.sorted('id')[-1:].create_date or rec.create_date
            if (rec.pi_asset_type_id.spec_sensitive or not rec.pi_asset_type_id) and self.env['clickerp.domain.event'].sudo().search_count(
                    [('code', '=', 'pi.spec.changed'), ('res_model', '=', product._name), ('res_id', '=', product.id), ('occurred_at', '>', made)], limit=1):
                continue
            internal(rec).write({'pi_product_ids': [(6, 0, product.ids)]})
            filled |= rec
        return filled.with_env(self.env)

    def write(self, vals):
        if is_internal(self.env):
            return super().write(vals)
        keys = set(vals)
        if SYSTEM_FIELDS & keys:
            raise AccessError(self.env._('Status kreatif diubah lewat tombol (Ajukan, Pensiunkan, Tandai Sudah Diperiksa), bukan diedit langsung.'))
        assets = self.filtered('pi_is_asset')
        if (ASSET_FIELDS & keys or ({'datas', 'url'} & keys and assets)) and not (self.env.su or self.env.user.has_group(CREATIVE)):
            raise AccessError(self.env._('Hanya tim Kreatif (Markom) yang dapat mengubah aset kreatif. Hubungi Manajer Kreatif.'))
        moved = assets.filtered(lambda r: 'url' in keys and (vals['url'] or '') != (r.url or ''))     # aset tautan: alamatnya adalah isinya
        products = {rec: rec.pi_product_ids for rec in assets.filtered(lambda r: r.pi_creative_state in ('in_review', 'approved'))} \
            if 'pi_product_ids' in keys else {}
        for rec in assets:
            if rec.pi_creative_state in ('in_review', 'approved') and LOCKED_WHEN_REVIEWED & keys:
                raise UserError(self.env._('Aset "%s" sedang ditinjau atau sudah disetujui sehingga jenis dan versi penawarannya terkunci. '
                                           'Unggah versi baru lebih dulu agar statusnya kembali ke Draf.', rec.name))
            if ('datas' in keys or rec in moved) and rec.pi_creative_state == 'in_review':
                raise UserError(self.env._('Aset "%s" sedang ditinjau. Tunggu keputusan, atau minta pembatalan review, sebelum menggantinya.', rec.name))
            if ('datas' in keys or rec in moved) and rec.pi_creative_state == 'retired':
                raise UserError(self.env._('Aset "%s" sudah dipensiunkan (%s). Klik "Buka Kembali sebagai Draf" dulu, baru unggah versi baru.',
                                           rec.name, rec.pi_retired_reason or ''))
        reset = assets.filtered(lambda r: ('datas' in keys or r in moved) and r.pi_creative_state in ('approved', 'rejected'))
        res = super().write(vals)
        fresh = (self - assets).filtered(lambda r: r.pi_is_asset and r.pi_creative_state != 'draft')
        if fresh:    # dokumen biasa yang baru dijadikan aset selalu mulai dari Draf
            internal(fresh.sudo()).write({'pi_creative_state': 'draft', 'pi_approved_version_id': False, 'pi_approved_by': False, 'pi_approved_at': False})
        relisted = assets.browse()
        for rec, before in products.items():
            if rec.pi_product_ids == before or (self.env.su and not before):    # sistem boleh melengkapi daftar yang masih kosong
                continue
            if rec.pi_creative_state == 'in_review':
                raise UserError(self.env._('Aset "%s" sedang ditinjau, jadi daftar produknya terkunci. Tunggu keputusannya.', rec.name))
            relisted |= rec - reset
        reset |= relisted
        if reset:
            internal(reset.sudo()).write({'pi_creative_state': 'draft', 'pi_approved_version_id': False, 'pi_approved_by': False,
                                          'pi_approved_at': False})
            for rec in reset:
                rec.message_post(body=self.env._('Daftar produknya diubah. Status kembali ke Draf dan perlu disetujui ulang.') if rec in relisted else
                                 self.env._('Tautannya diganti. Status kembali ke Draf dan perlu disetujui ulang.') if rec in moved else
                                 self.env._('File diperbarui (versi baru). Status kembali ke Draf dan perlu disetujui ulang.'))
        stale = assets.filtered(lambda r: 'datas' in keys and r.pi_spec_stale)
        if stale:
            stale._pi_resolve_spec_impacts(self.env._('File diperbarui'))
        return res

    def unlink(self):
        """Menghapus dokumennya ikut menghapus versi yang disetujui, padahal versi itu buktinya. Pembersihan sampah melewatinya."""
        proof = self if is_internal(self.env) else self.sudo().filtered(lambda d: any(d.version_ids.mapped('pi_approved')))
        if is_internal(self.env) or not proof:
            return super().unlink()
        if not self.env.su:
            raise UserError(self.env._('Aset "%s" pernah disetujui, jadi tidak dapat dihapus. Klik "Pensiunkan" supaya tidak dipakai lagi.', proof[0].name))
        return super(Document, self - proof).unlink()

    def _pi_approved_mark(self):
        """Penanda berkas atau tautan yang disetujui. Berubah begitu asetnya diganti."""
        self.ensure_one()
        return [self.sudo().pi_approved_version_id.id or 0, self.url or '']

    # ------------------------------------------------------------------ alur persetujuan aset mandiri
    def _pi_check_asset(self):
        self.ensure_one()
        if not self.pi_is_asset:
            raise UserError(self.env._('Dokumen "%s" belum berjenis aset. Isi "Jenis Aset" pada tab Aset Kreatif.', self.name))

    def _pi_stale_versions(self):
        self.ensure_one()
        return self.pi_offer_version_ids.sudo().filtered(lambda v: v.state != 'active' or v.offer_id.status not in ('active', 'expiring'))

    def action_pi_embed_active_versions(self):
        """Sematkan versi penawaran aktif dari tiap produk pada aset (aset menjadi ber-harga)."""
        service = self.env['pi.commercial.service']
        for rec in self:
            rec._pi_check_asset()
            if rec.pi_creative_state in ('in_review', 'approved'):
                raise UserError(self.env._('Aset ditinjau atau sudah disetujui; unggah versi baru dulu agar dapat diubah.'))
            versions = self.env['pi.offer.version']
            missing = []
            for product in rec.pi_product_ids.sudo():
                version = self.env['pi.creative.request']._active_version(product, service)
                if version:
                    versions |= version
                else:
                    missing.append(product.display_name)
            if not rec.pi_product_ids:
                raise UserError(self.env._('Pilih produk yang ditampilkan lebih dulu.'))
            if missing:
                raise UserError(self.env._('Belum ada versi penawaran aktif untuk: %s. Minta Purchasing/Penyetuju Harga mengaktifkan harga lebih dulu.', ', '.join(missing)))
            rec.write({'pi_offer_version_ids': [(6, 0, versions.ids)]})
        return True

    def action_pi_submit_asset(self):
        """Ajukan aset mandiri (tanpa permintaan kreatif) ke persetujuan Manajer Kreatif."""
        approval = self.env['pi.creative.approval']
        for rec in self:
            rec._pi_check_asset()
            if rec.pi_request_id and rec.sudo().pi_request_id.state not in FINISHED_REQUEST:
                raise UserError(self.env._('Aset ini bagian dari permintaan %s. Kirim ke review lewat permintaannya.', rec.pi_request_id.name))
            if rec.pi_creative_state not in ('draft', 'rejected'):
                raise UserError(self.env._('Hanya aset berstatus Draf atau Ditolak yang dapat diajukan.'))
            if not rec.datas and not rec.url:
                raise UserError(self.env._('Unggah file (atau isi tautan) aset lebih dulu.'))
            if not rec.pi_product_ids and (not rec.pi_request_id or rec.sudo().pi_request_id._needs_product()):
                raise UserError(self.env._('Pilih minimal satu produk yang ditampilkan aset ini.'))
            stale = rec._pi_stale_versions()
            if stale:
                raise UserError(self.env._('Versi penawaran %s sudah tidak aktif. Klik "Sematkan Versi Aktif" untuk memperbarui, atau kosongkan bila aset tidak memuat harga.',
                                           ', '.join(stale.mapped('display_name'))))
            request = approval.submit(rec, rec.owner_id)
            internal(rec.sudo()).write({'pi_creative_state': 'in_review', 'pi_approval_request_id': request.id, 'pi_submitter_id': self.env.uid})
            rec.message_post(body=self.env._('Diajukan untuk persetujuan kreatif.'))
        return True

    def _clickerp_on_approval(self, request, state):
        rec = self.sudo()
        if rec.pi_creative_state != 'in_review' or rec.pi_approval_request_id != request.sudo():
            return
        actor = self.env.user
        self.env['pi.creative.approval'].valid_decision(request, state, rec.pi_submitter_id | rec.owner_id)
        if state == 'approved':
            rec._creative_mark_approved(actor, request)
        else:
            internal(rec).write({'pi_creative_state': 'rejected', 'pi_approval_request_id': False})
            self.env['pi.decision']._log('creative_approval', rec, 'refused', self.env._('Aset %s ditolak', rec.name), approval=request, user=actor)
            rec.message_post(body=self.env._('Aset ditolak oleh %s. Perbaiki, unggah versi baru, lalu ajukan lagi.', actor.name))

    def _creative_on_cancelled(self, request):
        if self.pi_creative_state == 'in_review' and self.pi_approval_request_id == request:
            internal(self).write({'pi_creative_state': 'draft', 'pi_approval_request_id': False})

    def _creative_mark_approved(self, actor, request=None):
        """Dipanggil setelah persetujuan sah (oleh permintaan kreatif atau aset mandiri)."""
        for rec in self.sudo():
            stale = rec._pi_stale_versions()
            if stale:
                raise UserError(self.env._('Aset "%(a)s" memuat harga versi %(v)s yang sudah tidak aktif. Perbarui aset dan sematkan versi yang aktif.',
                                           a=rec.name, v=', '.join(stale.mapped('display_name'))))
            version = rec.version_ids.sorted('id')[-1:]
            internal(rec).write({'pi_creative_state': 'approved', 'pi_approved_version_id': version.id, 'pi_approved_by': actor.id,
                                 'pi_approved_at': self.env.cr.now(), 'pi_approval_request_id': False})
            internal(version).write({'pi_approved': True})
            if request:
                self.env['pi.decision']._log('creative_approval', rec, 'approved', self.env._('Aset %s disetujui', rec.name), approval=request, user=actor,
                                             evidence={'version': version.id, 'products': rec.pi_product_ids.ids, 'offer_versions': rec.pi_offer_version_ids.ids})
            rec.message_post(body=self.env._('Aset disetujui oleh %s.', actor.name))
            self.env['clickerp.domain.event']._emit('pi.asset.approved', rec, {'products': rec.pi_product_ids.ids}, 
                                                    key=f'pi.asset.approved:{rec.id}:{(request or rec.pi_request_id.approval_request_id).id}:{version.id or 0}')
        self._pi_photo_to_products()

    def action_pi_retire(self):
        if not self.env.user.has_group(MANAGER):
            raise AccessError(self.env._('Hanya Manajer Kreatif yang dapat memensiunkan aset.'))
        for rec in self:
            rec._pi_check_asset()
            rec._creative_retire(self.env._('Dipensiunkan manual oleh %s', self.env.user.name))
        return True

    def _creative_retire(self, reason):
        for rec in self.sudo().filtered(lambda r: r.pi_creative_state != 'retired'):
            internal(rec).write({'pi_creative_state': 'retired', 'pi_retired_reason': reason, 'pi_retired_at': self.env.cr.now()})
            self.env['pi.decision']._log('asset_retired', rec, 'retired', self.env._('Aset %s dipensiunkan', rec.name), reason=reason)
            rec.message_post(body=self.env._('Aset dipensiunkan: %s', reason))
            self.env['clickerp.domain.event']._emit('pi.asset.retired', rec, {'reason': reason}, key=f'pi.asset.retired:{rec.id}')
            owner = rec.owner_id if rec.owner_id and not rec.owner_id.share else rec.pi_request_id.assignee_id
            self.env['pi.creative.tasks'].create_for('creative.asset.retired', rec, owner=owner, product=rec.pi_product_ids[:1])
            rec._pi_note_orphan_photos()

    def action_pi_reopen(self):
        """Aset dipensiunkan dibuka kembali sebagai Draf supaya dapat diperbarui lalu disetujui ulang."""
        for rec in self:
            rec._pi_check_asset()
            if rec.pi_creative_state != 'retired':
                raise UserError(self.env._('Hanya aset berstatus Dipensiunkan yang dapat dibuka kembali.'))
            if not (self.env.su or self.env.user.has_group(CREATIVE)):
                raise AccessError(self.env._('Hanya tim Kreatif yang dapat membuka kembali aset.'))
            internal(rec.sudo()).write({'pi_creative_state': 'draft', 'pi_retired_reason': False, 'pi_retired_at': False,
                                        'pi_approved_version_id': False, 'pi_approved_by': False, 'pi_approved_at': False})
            if rec._pi_stale_versions():
                rec.sudo().write({'pi_offer_version_ids': [(5, 0, 0)]})
            rec.message_post(body=self.env._('Dibuka kembali sebagai Draf oleh %s. Perbarui isi, sematkan versi penawaran aktif bila memuat harga, lalu ajukan.', self.env.user.name))
        return True

    # ------------------------------------------------------------------ kedaluwarsa terhadap spesifikasi
    def _pi_resolve_spec_impacts(self, note=None):
        impacts = self.env['pi.spec.impact'].sudo().search([('res_model', '=', self._name), ('res_id', 'in', self.ids), ('state', '=', 'open')])
        impacts.action_done()
        internal(self.sudo()).write({'pi_spec_stale': False})

    def action_pi_spec_reviewed(self):
        """Isi aset sudah dicocokkan dengan spesifikasi terbaru."""
        if not (self.env.su or self.env.user.has_group(CREATIVE)):
            raise AccessError(self.env._('Hanya tim Kreatif yang dapat menandai aset sudah diperiksa.'))
        for rec in self:
            if not rec.pi_spec_stale:
                raise UserError(self.env._('Aset ini tidak sedang ditandai kedaluwarsa.'))
            rec._pi_resolve_spec_impacts()
            rec.message_post(body=self.env._('%s menandai aset sudah dicocokkan dengan spesifikasi terbaru.', self.env.user.name))
        return True


class DocumentVersion(models.Model):
    _inherit = 'clickerp.documents.version'

    pi_approved = fields.Boolean('Pernah Disetujui', readonly=True, copy=False, help='Bukti persetujuan aset. Versi ini tidak bisa diubah atau dihapus.')

    def _pi_ensure_not_proof(self):
        proof = self.sudo().filtered('pi_approved') if not is_internal(self.env) else self.browse()
        if proof:
            raise UserError(self.env._('Versi berkas "%s" sudah disetujui, jadi tidak dapat diubah atau dihapus. Unggah versi baru di asetnya.', proof[0].name or ''))

    @api.model_create_multi
    def create(self, vals_list):
        if is_internal(self.env):
            return super().create(vals_list)
        model, vals_list = sealed(self, vals_list, {'pi_approved'})
        return super(DocumentVersion, model).create(vals_list).with_env(self.env)

    def write(self, vals):
        self._pi_ensure_not_proof()
        if 'pi_approved' in vals and not is_internal(self.env):
            raise AccessError(self.env._('Tanda persetujuan diisi oleh alur persetujuan, bukan diedit langsung.'))
        return super().write(vals)

    def unlink(self):
        self._pi_ensure_not_proof()
        return super().unlink()
