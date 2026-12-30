"""Kesiapan produk untuk tampil di website: dihitung dari sumbernya, tidak pernah diketik.

Ini daftar syarat, bukan skor. Skor kelengkapannya tetap milik dossier dan hanya ditampilkan di sampingnya. Hasilnya disimpan terpisah dari produk
supaya menyimpan produk tetap ringan: perubahan hanya menambah satu tanda, lalu pekerjaan terjadwal yang menghitung ulang."""
import logging
from datetime import timedelta

from psycopg2.extensions import TransactionRollbackError

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Domain

from odoo.addons.clickerp_guide.navigation import guide_error
from odoo.addons.clickerp_pi_content.models.sources import PUBLISHABLE_PRODUCT_STATES

_logger = logging.getLogger(__name__)

BATCH = 200
WAKE = 'clickerp_publish.wake'
FRESH_HOURS = 20        # diperiksa lagi setiap hari, karena masa berlaku dokumen bisa habis tanpa ada yang mengubah apa pun
P = 'clickerp_pi_core.group_pi_'
# syarat: (nama singkat, yang melengkapinya, grupnya)
LACKS = {
    'status': ('Status produk', 'Admin Produk', P + 'product_admin'),
    'photo': ('Foto', 'Kreatif (Markom)', P + 'creative'),
    'spec': ('Isi angka teknis', 'Purchasing', P + 'purchasing'),
    'verify': ('Verifikasi angka', 'Verifikator Teknis', P + 'technical'),
    'description': ('Deskripsi penjualan', 'Admin Produk', P + 'product_admin'),
    'datasheet': ('Datasheet', 'Purchasing', P + 'purchasing'),
}


class ReadinessMark(models.Model):
    """Tanda bahwa data sebuah produk berubah. Selalu ditambah, tidak pernah diubah.

    Pekerjaan terjadwal hanya menghapus tanda yang sudah dilihatnya sebelum menghitung, jadi perubahan yang masuk saat ia bekerja tetap tersisa untuk putaran berikutnya,
    dan orang yang menyimpan produk tidak pernah berebut baris dengannya."""
    _name = 'clickerp.product.readiness.mark'
    _description = 'Tanda Perubahan Kesiapan Produk'
    _log_access = False

    product_tmpl_id = fields.Many2one('product.template', ondelete='cascade', index=True)
    company_id = fields.Many2one('res.company', ondelete='cascade')         # tanpa produk: seluruh produk perusahaan ini
    at = fields.Datetime(default=lambda s: s.env.cr.now(), required=True)


class ProductReadiness(models.Model):
    _name = 'clickerp.product.readiness'
    _description = 'Kesiapan Produk'
    _order = 'missing_count, product_tmpl_id'
    _rec_name = 'product_tmpl_id'

    product_tmpl_id = fields.Many2one('product.template', 'Produk', required=True, readonly=True, ondelete='cascade', index=True)
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, ondelete='cascade', index=True)
    default_code = fields.Char(related='product_tmpl_id.default_code')
    categ_id = fields.Many2one('product.category', 'Kategori', readonly=True, ondelete='set null', index=True)
    score = fields.Float(related='product_tmpl_id.pi_dossier_score', string='Kelengkapan Dossier (%)')
    ready = fields.Boolean('Siap Tampil', readonly=True, index=True)
    missing_count = fields.Integer('Yang Kurang', readonly=True)
    missing = fields.Char('Belum Ada', compute='_compute_missing')
    lack_status = fields.Boolean('Kurang: status produk', readonly=True)
    lack_photo = fields.Boolean('Kurang: foto', readonly=True)
    lack_spec = fields.Boolean('Kurang: angka teknis', readonly=True)
    lack_verify = fields.Boolean('Kurang: verifikasi', readonly=True)
    lack_description = fields.Boolean('Kurang: deskripsi', readonly=True)
    lack_datasheet = fields.Boolean('Kurang: datasheet', readonly=True)
    status_note = fields.Char('Sebabnya', readonly=True)
    spec_note = fields.Char('Yang belum diisi', readonly=True)
    verify_note = fields.Char('Yang belum diverifikasi', readonly=True)
    dirty = fields.Boolean('Menunggu Dihitung', compute='_compute_dirty')
    checked_at = fields.Datetime('Dihitung Pada', readonly=True, index=True, help='Kosong berarti menunggu dihitung.')

    _pair_unique = models.Constraint('unique(product_tmpl_id, company_id)', 'Kesiapan produk ini sudah tercatat.')

    @api.depends(*(f'lack_{code}' for code in LACKS))
    def _compute_missing(self):
        for rec in self:
            rec.missing = ', '.join(label for code, (label, _who, _group) in LACKS.items() if rec[f'lack_{code}']) or False

    def _compute_dirty(self):
        latest = dict(self.env['clickerp.product.readiness.mark'].sudo()._read_group([('product_tmpl_id', 'in', self.product_tmpl_id.ids)], ['product_tmpl_id'], ['at:max']))
        for rec in self:
            changed = latest.get(rec.sudo().product_tmpl_id)
            rec.dirty = not rec.checked_at or bool(changed and changed > rec.checked_at)

    # ------------------------------------------------------------------ menghitung
    @api.model
    def _product_domain(self, company):
        """Barang yang ditawarkan, dan kandidatnya. Jasa punya halamannya sendiri, jadi tidak dinilai di sini."""
        return Domain('active', '=', True) & Domain('type', '!=', 'service') & Domain('company_id', 'in', (False, company.id)) & (Domain('sale_ok', '=', True) | Domain('pi_state', 'in', ('candidate', 'under_review')))

    @api.model
    def _evaluate(self, products, company):
        """{id produk: nilai kolom}. Aturan spesifikasi inti dan keabsahan dokumen memakai layanan dossier yang sudah ada."""
        products, policy = products.sudo(), self.env['clickerp.publish.policy']._for(company)
        Attachment, Doc, Dossier = self.env['ir.attachment'].sudo(), self.env['clickerp.documents.document'].sudo(), self.env['pi.dossier.service']
        states = dict(products._fields['pi_state']._description_selection(self.env))
        # Foto yang dipasang orang dihitung apa adanya. Foto dari aset hanya selama asetnya masih boleh terbit, sama dengan `_publish_photos`.
        own = products.filtered(lambda p: not p.pi_photo_asset_id)
        with_photo = {res_id for (res_id,) in Attachment._read_group([('res_model', '=', 'product.template'), ('res_field', '=', 'image_1920'), ('res_id', 'in', own.ids)], ['res_id'])}
        with_photo |= set(Doc.search([('pi_product_ids', 'in', products.ids), ('pi_creative_state', '=', 'approved'), ('pi_asset_type_id', 'in', self.env['pi.asset.type']._photo_types()),
                                      ('company_id', 'in', (False, company.id))]).filtered(lambda d: not d._pi_photo_problem()).pi_product_ids.ids)
        with_sheet = set(Doc.search([('res_model', '=', 'product.template'), ('res_id', 'in', products.ids), ('pi_document_type_id.group', '=', 'datasheet')]).mapped('res_id'))
        needs, core, out = {}, {}, {}
        for product in products:
            category = product.categ_id
            if category not in needs:
                needs[category] = policy._needs(category)
                core[category] = self.env['pi.spec.attribute'].with_company(company)._applicable(product).filtered('required')
            need, lack, notes = needs[category], dict.fromkeys(LACKS, False), {'status_note': False, 'spec_note': False, 'verify_note': False}
            if product.pi_blocked:
                lack['status'], notes['status_note'] = True, self.env._('Diblokir')
            elif not product.active or product.pi_state not in PUBLISHABLE_PRODUCT_STATES:
                lack['status'], notes['status_note'] = True, self.env._('Masih berstatus %s', states.get(product.pi_state)) if product.active else self.env._('Diarsipkan')
            lack['photo'] = need['need_photo'] and product.id not in with_photo
            if need['need_spec']:
                filled = product.pi_spec_ids.filtered('filled')
                wanted = core[category]
                if wanted:
                    empty = wanted - filled.attribute_id
                    unverified = filled.filtered(lambda s: s.attribute_id in wanted and not s.verified).attribute_id
                else:       # kategori tanpa spesifikasi inti: cukup satu angka yang terverifikasi
                    empty = wanted
                    unverified = filled.attribute_id if not any(filled.mapped('verified')) else wanted
                lack['spec'], lack['verify'] = bool(empty) or not wanted and not filled, bool(unverified)
                notes['spec_note'] = ', '.join(empty.mapped('name')) or lack['spec'] and self.env._('Belum ada satu pun spesifikasi')
                notes['verify_note'] = ', '.join(unverified[:5].mapped('name')) + (self.env._(' dan %s lainnya', len(unverified) - 5) if len(unverified) > 5 else '') or False
            lack['description'] = need['need_description'] and not (product.description_sale or '').strip()
            if need['need_datasheet']:
                rows = Dossier.document_rows(product)[0] if product.id in with_sheet else ()
                lack['datasheet'] = not any(row['usable'] and row['type'].group == 'datasheet' for row in rows)
            count = sum(map(bool, lack.values()))
            out[product.id] = {**{f'lack_{code}': bool(value) for code, value in lack.items()}, **notes, 'categ_id': category.id, 'missing_count': count, 'ready': not count}
        return out

    def _recompute(self):
        """Hitung ulang baris-baris ini. Yang tidak berubah hanya diperbarui waktunya."""
        now = self.env.cr.now()
        for company, rows in self.sudo().grouped('company_id').items():
            results = self._evaluate(rows.product_tmpl_id, company)
            for row in rows:
                values = results[row.product_tmpl_id.id]
                row.write({name: value for name, value in values.items() if (row[name].id if name == 'categ_id' else row[name]) != value})
            rows.write({'checked_at': now})
            rows._close_met_reminders()

    def _close_met_reminders(self):
        """Aktivitas "Lengkapi untuk website" selesai sendiri begitu syaratnya terpenuhi."""
        for activity in self.env['mail.activity'].sudo().search([('readiness_id', 'in', self.ids)]):
            if not activity.readiness_id[f'lack_{activity.readiness_lack}']:
                activity.action_feedback(feedback=self.env._('Sudah lengkap.'))

    @api.model
    def _for(self, product, company=None):
        """Baris satu produk, dibuat dan dihitung saat itu juga."""
        company = company or self.env.company
        row = self.sudo().search([('product_tmpl_id', '=', product.id), ('company_id', '=', company.id)]) or self.sudo().create({'product_tmpl_id': product.id, 'company_id': company.id})
        row._recompute()
        return row

    # ------------------------------------------------------------------ menandai
    @api.model
    def _mark(self, products):
        self._add_marks([{'product_tmpl_id': product_id} for product_id in products.ids])

    @api.model
    def _mark_company(self, companies):
        self._add_marks([{'company_id': company_id} for company_id in companies.ids])

    @api.model
    def _add_marks(self, marks):
        if not marks:
            return
        self.env['clickerp.product.readiness.mark'].sudo().create(marks)
        hooks = self.env.cr.precommit
        if not hooks.data.get(WAKE):        # sekali per penyimpanan, berapa pun produknya
            hooks.data[WAKE] = True
            hooks.add(self.sudo()._wake)

    @api.model
    def _wake(self):
        cron = self.env.ref('clickerp_publish.cron_readiness', raise_if_not_found=False)
        if cron:
            cron._trigger(coalesce=1)

    @api.model
    def _take_marks(self):
        """Pindahkan tanda yang sudah ada menjadi "belum dihitung" di barisnya. Tanda yang datang sesudah ini belum terlihat, jadi tidak ikut terhapus."""
        marks = self.env['clickerp.product.readiness.mark'].sudo().search([])
        if marks:
            self.sudo().search(['|', ('product_tmpl_id', 'in', marks.product_tmpl_id.ids), ('company_id', 'in', marks.company_id.ids), ('checked_at', '!=', False)]).write({'checked_at': False})
            marks.unlink()

    # ------------------------------------------------------------------ pekerjaan terjadwal
    @api.model
    def _cron_refresh(self):
        self._take_marks()
        self._progress()(0)
        for company in self.env['res.company'].sudo().search([]):
            if not self.with_company(company)._refresh_company(company):
                return

    @api.model
    def _refresh_company(self, company):
        """Samakan daftarnya, lalu hitung yang menunggu, sedikit demi sedikit. False bila waktunya habis."""
        progress, Row, held = self._progress(), self.sudo(), set()
        mine = Domain('company_id', '=', company.id)
        if not self.env['clickerp.publish.policy']._for(company).track_readiness:
            Row.search(mine).unlink()
            return True
        products = self.env['product.template'].sudo().with_context(active_test=True)
        wanted = products.search(self._product_domain(company))
        known = Row.search(mine)
        known.filtered(lambda r: r.product_tmpl_id not in wanted).unlink()
        Row.create([{'product_tmpl_id': product.id, 'company_id': company.id} for product in wanted - known.exists().product_tmpl_id])
        due = mine & (Domain('checked_at', '=', False) | Domain('checked_at', '<', fields.Datetime.now() - timedelta(hours=FRESH_HOURS)))
        while rows := Row.search(due & Domain('id', 'not in', list(held)), limit=BATCH, order='checked_at NULLS FIRST, id'):
            try:
                with self.env.cr.savepoint():
                    rows._recompute()
            except Exception:  # noqa: BLE001 - satu produk bermasalah tidak menahan yang lain
                held |= self._recompute_one_by_one(rows)
            if not progress(len(rows), remaining=Row.search_count(due)):
                return False
        return True

    @api.model
    def _progress(self):
        return self.env['ir.cron']._commit_progress if self.env.context.get('cron_id') else lambda *args, **kwargs: 1

    @api.model
    def _recompute_one_by_one(self, rows):
        """→ baris yang dilewati putaran ini. Yang sedang dipakai orang lain tetap menunggu; yang datanya bermasalah dicoba lagi besok."""
        held = set()
        for row in rows:
            try:
                with self.env.cr.savepoint():
                    row._recompute()
            except TransactionRollbackError:
                held.add(row.id)
            except Exception:  # noqa: BLE001
                _logger.exception('Kesiapan produk %s gagal dihitung', row.product_tmpl_id.id)
                held.add(row.id)
                row.write({'checked_at': fields.Datetime.now()})
        return held

    # ------------------------------------------------------------------ tombol
    def action_recompute(self):
        self.check_access('read')
        self.sudo()._recompute()
        return True

    def action_open_product(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'product.template', 'res_id': self.product_tmpl_id.id, 'views': [(False, 'form')]}

    def action_open_specs(self):
        self.ensure_one()
        return self.product_tmpl_id.action_pi_open_specs()

    def action_open_documents(self):
        self.ensure_one()
        return self.product_tmpl_id.action_pi_open_documents()

    def action_request_photo(self):
        self.ensure_one()
        return self.product_tmpl_id.with_context(service_code='product_photo').action_request_service()

    def _responsible(self, code):
        """Penanggung jawab produknya bila ia memang berwenang, lalu orang lain di peran itu. Administrator hanya bila tidak ada yang lain."""
        self.ensure_one()
        group, company = LACKS[code][2], self.company_id
        owner = self.product_tmpl_id.sudo().pi_owner_id
        if owner.active and owner.has_group(group) and company in owner.company_ids:
            return owner
        people = self.env.ref(group).sudo().all_user_ids.filtered(lambda u: u.active and not u.share and not u._is_superuser() and company in u.company_ids)
        return people.sorted(lambda u: (u.has_group('base.group_system'), u.id))[:1]

    def action_ask(self):
        """Minta satu syarat dilengkapi: aktivitas di produknya untuk orang yang berwenang, sekali saja."""
        self.ensure_one()
        self.check_access('read')
        code = self.env.context.get('lack')
        if code not in LACKS:
            raise UserError(self.env._('Pilih syarat yang mau diminta.'))
        if not self.env.user._is_internal():
            raise AccessError(self.env._('Halaman ini hanya untuk karyawan.'))
        label, role, _group = LACKS[code]
        person = self._responsible(code)
        if not person:
            raise guide_error(self.env, self.env._('Belum ada pengguna berperan %s. Tambahkan orangnya di Pengaturan ▸ ClickERP ▸ Pengguna & Peran.', role),
                              'base.action_res_users', self.env._('Buka Pengguna & Peran'))
        product, summary = self.product_tmpl_id.sudo(), self.env._('Lengkapi untuk website: %s', label)
        note = {'status': self.status_note, 'spec': self.spec_note, 'verify': self.verify_note}.get(code)
        if not product.activity_ids.filtered(lambda a: a.readiness_id == self and a.readiness_lack == code and a.user_id == person):
            product.activity_schedule('mail.mail_activity_data_todo', user_id=person.id, summary=summary, date_deadline=fields.Date.context_today(self) + timedelta(days=3), readiness_id=self.id, readiness_lack=code,
                                      note=self.env._('Diminta %(u)s. %(n)s', u=self.env.user.name, n=note or ''))
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'type': 'success', 'message': self.env._('%s sudah diminta melengkapinya.', person.name)}}


class MailActivity(models.Model):
    _inherit = 'mail.activity'

    readiness_id = fields.Many2one('clickerp.product.readiness', readonly=True, ondelete='set null', index='btree_not_null')
    readiness_lack = fields.Char(readonly=True)
