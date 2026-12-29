"""Creative Request: permintaan materi pemasaran dengan ketergantungan komersial otomatis, papan kanban, putaran revisi terbatas
dan persetujuan kreatif (Workflow Tahap H, Data Architecture §4.15)."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.clickerp_pi_core.models.util import internal, is_internal, sealed

from .approval import MANAGER

TYPES = [('graphic', 'Desain Grafis'), ('photo', 'Fotografi Produk'), ('video', 'Produksi Video'),
         ('brochure_catalog', 'Brosur & Katalog'), ('copy', 'Copy / Teks'), ('illustration', 'Ilustrasi')]
STATES = [('new', 'Baru'), ('brief_ready', 'Brief Siap'), ('in_production', 'Produksi'), ('review', 'Review'), ('revision', 'Revisi'),
          ('approved', 'Disetujui'), ('delivered', 'Terkirim'), ('cancelled', 'Dibatalkan')]
DEPENDENCIES = [('none', 'Tanpa (foto/video produk)'), ('technical_only', 'Persetujuan teknis produk'),
                ('price', 'Harga jual disetujui'), ('warranty_terms', 'Garansi & ketentuan komersial')]
RANK = {'none': 0, 'technical_only': 1, 'price': 2, 'warranty_terms': 3}
SYSTEM_FIELDS = {'state', 'name', 'revision_count', 'escalated', 'approval_request_id', 'submitter_id', 'approved_by', 'approved_at',
                 'offer_version_ids', 'commercial_dependency', 'detected_dependency', 'brief_id'}
READY_PRODUCT_STATES = ('approved', 'active')
PARAM_MAX_REVISIONS = 'clickerp_pi_creative.max_revisions'


class CreativeRequest(models.Model):
    _name = 'pi.creative.request'
    _description = 'Permintaan Kreatif'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'priority desc, due_date, id desc'

    name = fields.Char('Nomor', readonly=True, copy=False, default='Baru', index=True)
    title = fields.Char('Judul Permintaan', required=True, tracking=True, help='Ringkas apa yang dibutuhkan, mis. "Brosur seri anemometer".')
    type = fields.Selection(TYPES, 'Jenis Materi', required=True, default='graphic', tracking=True,
                            help='Menentukan alur kerja: foto/video produk boleh dimulai saat produk disetujui; brosur dan desain menunggu persetujuan teknis; materi ber-harga menunggu harga jual disetujui.')
    product_ids = fields.Many2many('product.template', 'pi_creative_request_product_rel', 'request_id', 'product_tmpl_id', string='Produk',
                                   help='Satu permintaan dapat mencakup banyak produk (mis. brosur seri), dan satu produk dapat muncul di banyak permintaan.')
    state = fields.Selection(STATES, 'Status', default='new', required=True, readonly=True, copy=False, tracking=True, index=True,
                             group_expand='_read_group_state')
    requester_id = fields.Many2one('res.users', 'Pemohon', default=lambda s: s.env.user, required=True, domain=[('share', '=', False)], tracking=True)
    assignee_id = fields.Many2one('res.users', 'Pelaksana', domain=[('share', '=', False)], tracking=True,
                                  help='Orang yang mengerjakan materi. Pelaksana tidak boleh menjadi penyetuju hasilnya.')
    due_date = fields.Date('Tenggat', tracking=True)
    priority = fields.Selection([('0', 'Normal'), ('1', 'Penting'), ('2', 'Mendesak')], 'Prioritas', default='0')
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    color = fields.Integer('Warna')

    # --- brief
    brief_ids = fields.One2many('pi.creative.brief', 'request_id', 'Brief')
    brief_id = fields.Many2one('pi.creative.brief', 'Brief Terkini', compute='_compute_brief', store=True)
    brief_state = fields.Selection(related='brief_id.state', string='Status Brief')

    # --- ketergantungan komersial
    dependency_manual = fields.Selection(DEPENDENCIES, 'Ketergantungan Tambahan', default='none',
                                         help='Naikkan bila Anda tahu materi memuat harga atau garansi padahal brief belum menyebutkannya. Tidak dapat menurunkan hasil deteksi otomatis.')
    detected_dependency = fields.Selection(DEPENDENCIES, 'Terdeteksi', compute='_compute_dependency', store=True)
    commercial_dependency = fields.Selection(DEPENDENCIES, 'Ketergantungan Komersial', compute='_compute_dependency', store=True,
                                             help='Gabungan jenis materi, isi brief (kata "harga", "diskon", "garansi"), dan ketergantungan tambahan. Menentukan kapan produksi boleh dimulai dan dirilis.')
    sample_available = fields.Boolean('Sampel Fisik Tersedia', help='Untuk foto/video produk: boleh mulai walau produk belum disetujui bila sampel tersedia.')
    blocker = fields.Text('Penghalang', compute='_compute_blocker')
    offer_version_ids = fields.Many2many('pi.offer.version', 'pi_creative_request_offer_rel', 'request_id', 'version_id', string='Versi Penawaran Tersemat',
                                         readonly=True, copy=False, help='Versi harga yang dipakai materi. Disematkan saat produksi dimulai; materi hanya boleh dirilis selama versi ini masih aktif.')

    # --- revisi, review
    revision_count = fields.Integer('Putaran Revisi', readonly=True, copy=False)
    max_revisions = fields.Integer('Batas Putaran', compute='_compute_max_revisions')
    escalated = fields.Boolean('Dieskalasi ke Manajer', readonly=True, copy=False, tracking=True,
                               help='Putaran revisi melewati batas. Manajer Kreatif harus memutuskan: izinkan putaran tambahan, setujui, atau batalkan.')
    approval_request_id = fields.Many2one('clickerp.approval.request', 'Permintaan Persetujuan', readonly=True, copy=False, ondelete='restrict')
    submitter_id = fields.Many2one('res.users', 'Dikirim ke Review Oleh', readonly=True, copy=False)
    approved_by = fields.Many2one('res.users', 'Disetujui Oleh', readonly=True, copy=False)
    approved_at = fields.Datetime('Disetujui Pada', readonly=True, copy=False)
    claims_unverified = fields.Integer(related='brief_id.claims_unverified', string='Klaim Belum Diverifikasi')

    asset_ids = fields.One2many('clickerp.documents.document', 'pi_request_id', 'Aset Hasil')
    asset_count = fields.Integer(compute='_compute_asset_count')
    catalog_ids = fields.One2many('pi.catalog', 'request_id', 'Katalog / Brosur')
    catalog_count = fields.Integer(compute='_compute_asset_count')
    can_manage = fields.Boolean(compute='_compute_can_manage')

    # ------------------------------------------------------------------ compute
    @api.depends('brief_ids.revision')
    def _compute_brief(self):
        for rec in self:
            rec.brief_id = rec.brief_ids.sorted('revision')[-1:]

    @api.depends('type', 'dependency_manual', 'brief_id.detected_dependency')
    def _compute_dependency(self):
        for rec in self:
            base = 'none' if rec.type in ('photo', 'video') else 'technical_only'
            detected = rec.brief_id.detected_dependency
            candidates = [base, rec.dependency_manual or 'none', detected if detected and detected != 'none' else 'none']
            rec.detected_dependency = detected if detected and detected != 'none' else base
            rec.commercial_dependency = max(candidates, key=RANK.get)

    def _compute_max_revisions(self):
        limit = self.env['ir.config_parameter'].sudo().get_int(PARAM_MAX_REVISIONS) or 3
        for rec in self:
            rec.max_revisions = limit

    def _compute_asset_count(self):
        for rec in self:
            rec.asset_count = len(rec.asset_ids)
            rec.catalog_count = len(rec.catalog_ids)

    @api.depends_context('uid')
    def _compute_can_manage(self):
        manager = self.env.user.has_group(MANAGER)
        for rec in self:
            rec.can_manage = manager

    @api.depends('state', 'product_ids', 'commercial_dependency', 'sample_available', 'offer_version_ids.state', 'brief_id.state',
                 'product_ids.pi_state', 'product_ids.pi_blocked')
    def _compute_blocker(self):
        for rec in self:
            lines = []
            if rec.state in ('new', 'brief_ready'):
                if rec.state == 'new' and rec.brief_id.state != 'ready':
                    lines.append(self.env._('Brief belum ditandai siap.'))
                lines += rec._start_blockers()
            elif rec.state in ('approved', 'in_production', 'review', 'revision') and rec.commercial_dependency in ('price', 'warranty_terms'):
                lines += rec._release_blockers()
            rec.blocker = '\n'.join(lines)

    def _needs_product(self):
        """Kait: apakah permintaan ini wajib menyebut produk. Layanan seperti spanduk boleh tanpa produk."""
        self.ensure_one()
        return True

    def _start_blockers(self):
        """Alasan produksi belum boleh dimulai (Workflow Tahap H — syarat mulai)."""
        self.ensure_one()
        out = []
        products = self.product_ids.sudo()
        if not products:
            return [self.env._('Pilih minimal satu produk.')] if self._needs_product() else []
        dep = self.commercial_dependency
        service = self.env['pi.commercial.service']
        for product in products:
            if product.pi_blocked:
                out.append(self.env._('%s diblokir (%s).', product.display_name, product.pi_block_reason or ''))
                continue
            approved = product.pi_state in READY_PRODUCT_STATES
            if dep == 'none' and not (approved or self.sample_available):
                out.append(self.env._('%s belum disetujui dan sampel fisik belum dicentang tersedia.', product.display_name))
            elif dep != 'none' and not approved:
                out.append(self.env._('%s belum lulus persetujuan teknis (status: %s).', product.display_name,
                                      dict(product._fields['pi_state'].selection)[product.pi_state]))
            if dep in ('price', 'warranty_terms') and approved and not self._active_version(product, service):
                out.append(self.env._('Menunggu harga disetujui untuk %s (belum ada versi penawaran aktif).', product.display_name))
            elif dep == 'warranty_terms' and approved:
                version = self._active_version(product, service)
                if version and not (version.warranty_months or version.warranty_terms):
                    out.append(self.env._('Versi penawaran %s belum memuat garansi/ketentuan; lengkapi di versi penawaran.', version.display_name))
        return out

    def _release_blockers(self):
        """Alasan materi ber-harga belum boleh dirilis: versi tersemat tidak lagi aktif."""
        self.ensure_one()
        out = []
        if not self.offer_version_ids:
            return out
        for version in self.offer_version_ids.sudo():
            if version.state != 'active' or version.offer_id.status not in ('active', 'expiring'):
                out.append(self.env._('Versi penawaran %s sudah tidak aktif. Materi memuat harga lama: perbarui materi lalu sematkan ulang versi terbaru.',
                                      version.display_name))
        return out

    @api.model
    def _active_version(self, product, service=None):
        service = service or self.env['pi.commercial.service']
        version = service.sudo().get_offer_version(product)
        if version and version.sudo().state == 'active' and version.sudo().offer_id.status in ('active', 'expiring'):
            return version.sudo()
        return None

    # ------------------------------------------------------------------ CRUD & kunci
    @api.model_create_multi
    def create(self, vals_list):
        model = self
        if not is_internal(self.env):
            model, vals_list = sealed(self, vals_list, SYSTEM_FIELDS)
        for vals in vals_list:
            if not vals.get('name') or vals.get('name') == 'Baru':
                vals['name'] = self.env['ir.sequence'].next_by_code('pi.creative.request') or 'Baru'
        records = super(CreativeRequest, model).create(vals_list).with_env(self.env)
        for rec in records:
            if not rec.brief_ids:
                brief = self.env['pi.creative.brief'].create({'request_id': rec.id})
                if rec.product_ids and not self.env.context.get('pi_no_derive'):
                    brief._apply_derived(self.env['pi.creative.smartfill'].derive_brief(rec.product_ids))
            if rec.assignee_id:
                rec._notify_assignee()
        return records

    def write(self, vals):
        if not is_internal(self.env):
            if SYSTEM_FIELDS & set(vals):
                raise AccessError(self.env._('Status dan jejak persetujuan diubah lewat tombol alur, bukan diedit langsung.'))
            closed = self.filtered(lambda r: r.state in ('approved', 'delivered', 'cancelled'))
            if closed and {'type', 'product_ids', 'dependency_manual', 'sample_available', 'assignee_id'} & set(vals):
                raise UserError(self.env._('Permintaan %s sudah %s; jenis, produk, dan pelaksananya tidak dapat diubah.',
                                           closed[0].name, dict(STATES)[closed[0].state].lower()))
            reviewing = self.filtered(lambda r: r.state == 'review')
            if reviewing and {'type', 'product_ids', 'dependency_manual'} & set(vals):
                raise UserError(self.env._('Permintaan sedang di-review. Tunggu keputusan dulu sebelum mengubah jenis atau produk.'))
        old_assignee = {r.id: r.assignee_id for r in self}
        res = super().write(vals)
        if 'assignee_id' in vals:
            for rec in self.filtered(lambda r: r.assignee_id and r.assignee_id != old_assignee[r.id]):
                rec._notify_assignee()
        return res

    def unlink(self):
        if any(r.state not in ('new', 'cancelled') for r in self):
            raise UserError(self.env._('Permintaan yang sudah berjalan tidak dapat dihapus; batalkan saja supaya riwayatnya tetap ada.'))
        return super().unlink()

    def _notify_assignee(self):
        self.ensure_one()
        if self.assignee_id and self.assignee_id != self.env.user:
            self.sudo().activity_schedule('mail.mail_activity_data_todo', user_id=self.assignee_id.id, date_deadline=self.due_date or fields.Date.context_today(self),
                                          summary=self.env._('Kerjakan permintaan kreatif %s', self.name))

    @api.model
    def _read_group_state(self, states, domain):
        return [s for s, _label in STATES if s != 'cancelled']

    # ------------------------------------------------------------------ alur
    def _set_state(self, state, note=None):
        for rec in self.sudo():
            old = rec.state
            internal(rec).write({'state': state})
            rec.message_post(body=self.env._('Status: %(a)s → %(b)s. %(n)s', a=dict(STATES)[old], b=dict(STATES)[state], n=note or ''))

    def _on_brief_ready(self, brief):
        if self.state == 'new':
            self._set_state('brief_ready', self.env._('Brief revisi %s siap.', brief.revision))
        self._raise_blocker_tasks()

    def _raise_blocker_tasks(self):
        """Penghalang lintas departemen → tugas ke departemen yang bisa menyelesaikannya (Admin Produk / Penyetuju Harga)."""
        self.ensure_one()
        tasks = self.env['pi.creative.tasks']
        service = self.env['pi.commercial.service']
        for product in self.product_ids.sudo():
            if product.pi_blocked:
                continue
            approved = product.pi_state in READY_PRODUCT_STATES
            if not approved and not (self.commercial_dependency == 'none' and self.sample_available):
                tasks.create_for('creative.request.need_product_approval', self, product=product, key=str(product.id), requester=self.requester_id)
            elif approved and self.commercial_dependency in ('price', 'warranty_terms') and not self._active_version(product, service):
                tasks.create_for('creative.request.need_price', self, product=product, key=str(product.id), requester=self.requester_id)

    def action_start(self):
        """Mulai produksi. Syarat mulai bergantung pada ketergantungan komersial; versi penawaran disematkan untuk materi ber-harga."""
        self.check_access('write')
        service = self.env['pi.commercial.service']
        for rec in self:
            if rec.state != 'brief_ready':
                raise UserError(self.env._('Produksi hanya dapat dimulai dari status "Brief Siap". Tandai brief siap dulu.'))
            blockers = rec._start_blockers()
            if blockers:
                raise UserError(self.env._('Permintaan %(n)s belum boleh dimulai:\n- %(why)s', n=rec.name, why='\n- '.join(blockers)))
            if not rec.assignee_id:
                rec.sudo().write({'assignee_id': self.env.uid})
            if rec.commercial_dependency in ('price', 'warranty_terms'):
                versions = self.env['pi.offer.version']
                for product in rec.product_ids.sudo():
                    versions |= rec._active_version(product, service)
                internal(rec.sudo()).write({'offer_version_ids': [(6, 0, versions.ids)]})
            rec._set_state('in_production', self.env._('Versi penawaran tersemat: %s.', ', '.join(rec.offer_version_ids.mapped('display_name')))
                           if rec.offer_version_ids else None)
        return True

    def action_submit_review(self):
        """Kirim hasil ke review kreatif (persetujuan Manajer Kreatif)."""
        self.check_access('write')
        approval = self.env['pi.creative.approval']
        for rec in self:
            if rec.state not in ('in_production', 'revision'):
                raise UserError(self.env._('Hanya permintaan berstatus Produksi atau Revisi yang dapat dikirim ke review.'))
            if rec.escalated:
                raise UserError(self.env._('Putaran revisi sudah melewati batas (%s). Manajer Kreatif harus memutuskan dulu ("Izinkan Putaran Tambahan").', rec.max_revisions))
            assets = rec.asset_ids.filtered(lambda a: a.pi_creative_state in ('draft', 'rejected'))
            if not rec.asset_ids:
                raise UserError(self.env._('Belum ada aset hasil. Unggah hasil lewat tombol "Aset" (Unggah Aset), lalu kirim ke review.'))
            if not assets:
                raise UserError(self.env._('Semua aset sudah ditinjau. Unggah versi baru atau aset baru sebelum kirim ke review.'))
            blockers = rec._release_blockers() if rec.commercial_dependency in ('price', 'warranty_terms') else []
            if blockers:
                raise UserError('\n'.join(blockers))
            request = approval.submit(rec, rec.assignee_id)
            internal(rec.sudo()).write({'state': 'review', 'approval_request_id': request.id, 'submitter_id': self.env.uid})
            internal(assets.sudo()).write({'pi_creative_state': 'in_review'})
            rec.message_post(body=self.env._('Dikirim ke review: %s aset menunggu keputusan Manajer Kreatif.', len(assets)))
            blank = assets.filtered(lambda a: not a.pi_product_ids)
            if blank and rec.product_ids:
                rec.message_post(body=self.env._('Belum ada produk yang dipilih di: %s. Pilih produk yang ditampilkannya sebelum disetujui; '
                                                 'memilihnya sesudah itu mengembalikan aset ke Draf.', ', '.join(blank.mapped('name'))))
            if rec.brief_id.claims_unverified:
                rec.message_post(body=self.env._('Perhatian: %s klaim pada brief belum diverifikasi. Ini hanya peringatan; verifikasi klaim tidak diwajibkan.',
                                                 rec.brief_id.claims_unverified))
        return True

    def _clickerp_on_approval(self, request, state):
        rec = self.sudo()
        if rec.state != 'review' or rec.approval_request_id != request.sudo():
            return
        actor = self.env.user
        self.env['pi.creative.approval'].valid_decision(request, state, rec.submitter_id | rec.assignee_id)
        in_review = rec.asset_ids.filtered(lambda a: a.pi_creative_state == 'in_review')
        if state == 'approved':
            internal(rec).write({'state': 'approved', 'approved_by': actor.id, 'approved_at': self.env.cr.now()})
            in_review._creative_mark_approved(actor)
            self.env['pi.decision']._log('creative_approval', rec, 'approved', self.env._('%s disetujui', rec.display_name), approval=request, user=actor,
                                         evidence={'assets': in_review.ids, 'products': rec.product_ids.ids, 'dependency': rec.commercial_dependency,
                                                   'offer_versions': rec.offer_version_ids.ids})
            rec.message_post(body=self.env._('Disetujui oleh %s. Hasil siap dikirim.', actor.name))
        else:
            rec._refuse(request, actor, in_review)

    def _refuse(self, request, actor, in_review):
        """Review menolak = satu putaran revisi. Melewati batas → eskalasi ke Manajer Kreatif."""
        self.ensure_one()
        count = self.revision_count + 1
        escalate = count >= self.max_revisions
        internal(self).write({'state': 'revision', 'revision_count': count, 'approval_request_id': False, 'escalated': escalate})
        internal(in_review).write({'pi_creative_state': 'rejected'})
        self.env['pi.decision']._log('creative_approval', self, 'refused', self.env._('%(r)s ditolak (putaran %(c)s)', r=self.display_name, c=count),
                                     approval=request, user=actor)
        self.message_post(body=self.env._('Review meminta revisi (putaran %(c)s dari %(m)s) oleh %(u)s.', c=count, m=self.max_revisions, u=actor.name))
        if escalate:
            self._escalate()

    def _escalate(self):
        self.ensure_one()
        self.env['pi.creative.tasks'].create_for('creative.request.escalated', self, key=str(self.revision_count))
        self.message_post(body=self.env._('Putaran revisi melewati batas (%s). Dieskalasi ke Manajer Kreatif.', self.max_revisions))
        self.env['clickerp.domain.event']._emit('pi.creative.escalated', self, {}, key=f'pi.creative.escalated:{self.id}:{self.revision_count}')

    def _creative_on_cancelled(self, request):
        if self.state == 'review' and self.approval_request_id == request:
            internal(self).write({'state': 'revision' if self.revision_count else 'in_production', 'approval_request_id': False})
            internal(self.asset_ids.filtered(lambda a: a.pi_creative_state == 'in_review')).write({'pi_creative_state': 'draft'})

    def action_allow_more_revisions(self):
        """Manajer Kreatif mengizinkan putaran tambahan setelah eskalasi."""
        if not self.env.user.has_group(MANAGER):
            raise AccessError(self.env._('Hanya Manajer Kreatif yang dapat mengizinkan putaran revisi tambahan.'))
        for rec in self.sudo():
            if not rec.escalated:
                raise UserError(self.env._('Permintaan ini belum dieskalasi.'))
            internal(rec).write({'escalated': False, 'revision_count': 0})
            rec.message_post(body=self.env._('%s mengizinkan putaran revisi tambahan (hitungan dimulai ulang).', self.env.user.name))
            self.env['pi.decision']._log('creative_approval', rec, 'extra_rounds', self.env._('%s: putaran tambahan diizinkan', rec.display_name))
        return True

    def action_deliver(self):
        """Serahkan hasil. Materi ber-harga diperiksa ulang: versi penawaran tersemat harus masih aktif (cek versi saat rilis)."""
        self.check_access('write')
        for rec in self:
            if rec.state != 'approved':
                raise UserError(self.env._('Hanya permintaan berstatus Disetujui yang dapat diserahkan.'))
            blockers = rec._release_blockers()
            if blockers:
                raise UserError(self.env._('Belum dapat dirilis:\n- %s', '\n- '.join(blockers)))
            rec._set_state('delivered')
            self.env['clickerp.domain.event']._emit('pi.creative.delivered', rec, {}, key=f'pi.creative.delivered:{rec.id}')
        return True

    def action_cancel(self):
        self.check_access('write')
        for rec in self:
            if rec.state in ('delivered', 'cancelled'):
                raise UserError(self.env._('Permintaan yang sudah terkirim atau dibatalkan tidak dapat dibatalkan lagi.'))
            if rec.state == 'review' and rec.approval_request_id:
                rec.approval_request_id.sudo().action_cancel()
            internal(rec.sudo()).write({'approval_request_id': False})
            rec._set_state('cancelled')
        return True

    def action_reopen(self):
        self.check_access('write')
        for rec in self:
            if rec.state != 'cancelled':
                raise UserError(self.env._('Hanya permintaan yang dibatalkan yang dapat dibuka kembali.'))
            rec._set_state('brief_ready' if rec.brief_id.state == 'ready' else 'new')
        return True

    def action_new_brief(self):
        self.ensure_one()
        draft = self.brief_ids.filtered(lambda b: b.state == 'draft')[:1]
        if not draft:
            last = self.brief_id
            draft = last.copy({'request_id': self.id, 'state': 'draft'}) if last else self.env['pi.creative.brief'].create({'request_id': self.id})
        return {'type': 'ir.actions.act_window', 'res_model': 'pi.creative.brief', 'res_id': draft.id, 'view_mode': 'form'}

    def action_duplicate(self):
        """Duplikat & Ubah: salinan permintaan beserta isi brief terkini (tanpa status, aset, dan persetujuan)."""
        self.ensure_one()
        self.check_access('create')
        new = self.with_context(pi_no_derive=True).copy({'title': self.env._('Salinan: %s', self.title), 'name': 'Baru'})
        src = self.brief_id
        if src:
            vals = {k: src[k] for k in ('audience', 'key_message', 'channels', 'format_note', 'prohibitions', 'references', 'includes_price')}
            vals['source_asset_ids'] = [(6, 0, src.source_asset_ids.ids)]
            vals['claim_ids'] = [(0, 0, {'text': c.text, 'source': c.source}) for c in src.claim_ids]
            new.brief_id.write(vals)
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': new.id, 'view_mode': 'form'}

    def action_open_assets(self):
        self.ensure_one()
        context = {'default_pi_request_id': self.id, 'default_folder_id': self.env.ref('clickerp_pi_creative.folder_pi_creative').id}
        if len(self.product_ids) == 1:     # banyak produk: tiap aset belum tentu menampilkan semuanya, jadi pembuatnya yang memilih
            context['default_pi_product_ids'] = [(6, 0, self.product_ids.ids)]
        return {'type': 'ir.actions.act_window', 'name': self.env._('Aset: %s', self.name), 'res_model': 'clickerp.documents.document',
                'view_mode': 'kanban,list,form', 'domain': [('pi_request_id', '=', self.id)], 'context': context}

    def action_open_catalogs(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Katalog & Brosur: %s', self.name), 'res_model': 'pi.catalog',
                'view_mode': 'list,form', 'domain': [('request_id', '=', self.id)],
                'context': {'default_request_id': self.id, 'default_product_ids': [(6, 0, self.product_ids.ids)]}}
