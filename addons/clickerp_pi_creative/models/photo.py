"""Foto produk: aset Foto Produk yang disetujui menjadi foto utama produknya, dan galerinya dibaca langsung dari Pustaka Aset.

Yang disimpan di produk hanya asal foto utamanya (aset dan versinya) serta urutan galerinya. Foto yang dipasang orang tidak punya asal, jadi selalu bisa dibedakan."""
import base64
import binascii
import logging
import mimetypes
import time

from psycopg2.extensions import TransactionRollbackError

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Domain
from odoo.tools.binary import BinaryBytes

from odoo.addons.clickerp_ai.models.ai_tools import WRITE_DENIED_FIELDS
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal, sealed

from ..lib.photo import FORMATS, BadPhoto, same, shrink
from .asset import CREATIVE, FINISHED_REQUEST

_logger = logging.getLogger(__name__)

PI_USER = 'clickerp_pi_core.group_pi_user'
PHOTO_MODES = [('empty', 'Isi bila masih kosong'), ('always', 'Selalu ganti dengan yang terbaru'), ('never', 'Jangan diisi otomatis')]
PHOTO_FIELDS = {'pi_photo_asset_id', 'pi_photo_version_id', 'pi_photo_order'}       # ditulis sistem
DRAFTS = ('draft', 'in_review', 'rejected')
MAX_UPLOAD = 25 * 1024 * 1024
FILL_SECONDS = 45       # sekali klik; sisanya dilanjutkan dengan klik berikutnya
WRITE_DENIED_FIELDS.setdefault('product.template', set()).update(PHOTO_FIELDS)
WRITE_DENIED_FIELDS.setdefault('product.product', set()).update(PHOTO_FIELDS)


class Document(models.Model):
    _inherit = 'clickerp.documents.document'

    pi_is_photo = fields.Boolean(compute='_compute_pi_is_photo')
    pi_main_product_ids = fields.One2many('product.template', 'pi_photo_asset_id', 'Foto Utama Untuk', readonly=True, groups=PI_USER)

    @api.depends('pi_asset_type_id.code')
    def _compute_pi_is_photo(self):
        for rec in self:
            rec.pi_is_photo = rec.sudo().pi_asset_type_id.code == 'photo'

    def _pi_photo_problem(self):
        """Alasan foto ini tidak boleh dipakai, atau ''."""
        self.ensure_one()
        rec = self.sudo()
        file = rec.pi_approved_version_id.datas
        if not rec.pi_is_photo:
            return self.env._('jenis asetnya bukan Foto Produk')
        if not rec.active:
            return self.env._('asetnya ada di tempat sampah')
        if rec.pi_creative_state != 'approved':
            return self.env._('asetnya belum disetujui')
        if rec.pi_usage_until and rec.pi_usage_until < fields.Date.context_today(self):
            return self.env._('hak gunanya sudah berakhir')
        if not file:
            return self.env._('asetnya tidak punya berkas')
        return '' if file.mimetype in FORMATS.values() else self.env._('berkasnya bukan gambar JPG, PNG, WebP, atau GIF')

    def _pi_photo_to_products(self):
        """Dipanggil sesudah asetnya sah disetujui, untuk semua aset yang disetujui bersamaan. Kegagalannya dicatat dan tidak pernah membatalkan persetujuannya."""
        photos, small = self.sudo().filtered('pi_is_photo').sorted('id'), {}
        for product in photos.pi_product_ids:
            mine = photos.filtered(lambda d, p=product: p in d.pi_product_ids and p._pi_photo_fits(d))
            for asset in (mine & product.pi_photo_asset_id) or mine:
                if not product._pi_wants_photo(asset):
                    continue
                try:
                    with self.env.cr.savepoint():
                        product._pi_put_photo(asset, small)
                    break
                except TransactionRollbackError:
                    raise
                except UserError as error:
                    reason = str(error)
                except Exception:  # noqa: BLE001 - persetujuannya sudah sah; foto produk hanya akibatnya
                    _logger.exception('Foto utama produk %s gagal diisi dari aset %s', product.id, asset.id)
                    reason = self.env._('terjadi galat; coba “Jadikan Foto Utama”')
                asset._message_log(body=self.env._('Foto utama %(p)s belum terisi: %(r)s.', p=product.name, r=reason))

    def _pi_note_orphan_photos(self):
        """Aset ditarik: fotonya tetap di produknya, tetapi orangnya diberi tahu."""
        for rec in self.sudo():
            if rec.pi_main_product_ids:
                rec._message_log(body=self.env._('Fotonya masih menjadi foto utama %s. Pilih foto lain di produknya bila tidak boleh dipakai lagi.', ', '.join(rec.pi_main_product_ids.mapped('name'))))

    def action_pi_make_main_photo(self):
        """Pilihan orang, jadi foto yang sudah ada diganti."""
        if not (self.env.su or self.env.user.has_group(CREATIVE)):
            raise AccessError(self.env._('Hanya tim Kreatif yang dapat mengganti foto utama produk.'))
        self.check_access('read')
        done, small = [], {}
        for rec in self:
            products = rec.pi_product_ids._filtered_access('read').filtered(lambda p, d=rec: p._pi_photo_fits(d))
            if not products:
                raise UserError(self.env._('Pilih dulu produk yang ditampilkan “%s”.', rec.name))
            for product in products:
                product._pi_choose_photo(rec, small)
            done += products.mapped('name')
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'success', 'message': self.env._('Foto utama diganti: %s.', ', '.join(done)), 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}


class AssetType(models.Model):
    _inherit = 'pi.asset.type'

    @api.model
    def _photo_types(self):
        """Dibaca sebagai sistem: gudang juga melihat galeri, tetapi tidak punya hak atas daftar jenis aset."""
        return self.sudo().with_context(active_test=False).search([('code', '=', 'photo')]).ids


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    pi_photo_asset_id = fields.Many2one('clickerp.documents.document', 'Asal Foto Utama', readonly=True, copy=False, ondelete='set null', index='btree_not_null', groups=PI_USER,
                                        help='Aset yang menjadi foto utama produk ini. Kosong berarti fotonya dipasang langsung di produk.')
    pi_photo_version_id = fields.Many2one('clickerp.documents.version', 'Versi Foto Utama', readonly=True, copy=False, ondelete='set null', index='btree_not_null', groups=PI_USER)
    pi_photo_order = fields.Json('Urutan Galeri', readonly=True, copy=False, groups=PI_USER)
    pi_has_photo = fields.Boolean('Punya Foto Utama', compute='_compute_pi_has_photo', search='_search_pi_has_photo')

    @api.depends('image_1920')
    def _compute_pi_has_photo(self):
        for rec in self:
            rec.pi_has_photo = bool(rec.image_1920)

    def _search_pi_has_photo(self, operator, value):
        """Saringannya diwarisi layar varian dan laporan stok, sedangkan foto varian sendiri tidak bisa dicari."""
        if operator != 'in':
            return NotImplemented
        return Domain.OR([Domain('image_1920', '!=' if wanted else '=', False) for wanted in set(map(bool, value))])

    @api.model_create_multi
    def create(self, vals_list):
        if is_internal(self.env):
            return super().create(vals_list)
        model, vals_list = sealed(self, vals_list, PHOTO_FIELDS)
        return super(ProductTemplate, model).create(vals_list).with_env(self.env)

    def copy_data(self, default=None):
        """Foto dari aset milik produk asalnya. Salinannya diisi lagi oleh aset yang memang menampilkannya, jadi tidak ikut dan tidak disangka foto buatan orang."""
        found = super().copy_data(default)
        for rec, vals in zip(self, found):
            if rec.sudo().pi_photo_asset_id and 'image_1920' not in (default or {}):
                vals['image_1920'] = False
        return found

    def write(self, vals):
        if PHOTO_FIELDS & set(vals) and not is_internal(self.env):
            raise AccessError(self.env._('Asal dan urutan foto dicatat sistem. Ubah lewat galeri di tab Foto.'))
        res = super().write(vals)
        if 'image_1920' in vals and 'pi_photo_asset_id' not in vals:        # dipasang atau dihapus orang: bukan lagi dari aset
            internal(self.sudo().filtered('pi_photo_asset_id')).write({'pi_photo_asset_id': False, 'pi_photo_version_id': False})
        return res

    def _pi_take_turn(self):
        """Dua klik bersamaan pada produk yang sama dikerjakan bergiliran. Barisnya benar-benar ditulis, supaya orang kedua yang terlanjur membaca keadaan lama
        ditolak basis data, lalu diulang sistem dengan keadaan terbaru."""
        self.env.cr.execute('UPDATE product_template SET write_date = write_date WHERE id = %s', [self.id])

    # ------------------------------------------------------------------ foto utama
    def _pi_photo_mode(self, company):
        """Kait: kapan foto yang disetujui mengisi foto utama. Pilihannya diatur di Pengaturan ClickPublish."""
        return 'empty'

    def _pi_photo_fits(self, asset):
        """Produk dan asetnya boleh bertemu: salah satunya milik bersama, atau perusahaannya sama."""
        mine, theirs = self.sudo().company_id, asset.sudo().company_id
        return not mine or not theirs or mine == theirs

    def _pi_photo_is_theirs(self, asset):
        """Produk bersama yang fotonya mungkin dipakai perusahaan lain. Penggantinya dipilih orang, bukan otomatis."""
        rec = self.sudo()
        owner = rec.pi_photo_asset_id.company_id
        if rec.company_id or not rec.image_1920 or not asset.company_id:
            return False
        if rec.pi_photo_asset_id:
            return bool(owner) and owner != asset.company_id
        return self.env['res.company'].sudo().search_count([], limit=2) > 1        # dipasang orang: perusahaannya tidak diketahui

    def _pi_same_photo(self, asset):
        """Foto yang dipasang orang ternyata berkas yang sama dengan aset ini, misalnya diajukan dari galeri. Gambarnya tidak berubah, hanya asalnya yang dicatat."""
        rec = self.sudo()
        return not rec.pi_photo_asset_id and same(rec.image_1920, asset.sudo().pi_approved_version_id.datas)

    def _pi_wants_photo(self, asset):
        rec = self.sudo()
        if rec._pi_same_photo(asset):
            return True
        mode = rec._pi_photo_mode(asset.company_id or rec.company_id or self.env.company)
        if mode == 'never' or rec._pi_photo_is_theirs(asset):
            return False
        if rec.pi_photo_asset_id == asset:
            return rec.pi_photo_version_id != asset.pi_approved_version_id
        return mode == 'always' or not rec.image_1920 or rec.pi_photo_asset_id.pi_creative_state == 'retired'

    def _pi_put_photo(self, asset, small=None):
        """Pasang versi yang disetujui sebagai foto utama. Ditulis sistem; haknya sudah diperiksa di asetnya. `small`: {versi: foto kecilnya}, supaya satu aset cukup dikecilkan sekali."""
        self.ensure_one()
        problem = asset._pi_photo_problem()
        if problem:
            raise UserError(problem)
        version, product, small = asset.sudo().pi_approved_version_id, self.sudo(), {} if small is None else small
        origin, files = {'pi_photo_asset_id': asset.id, 'pi_photo_version_id': version.id}, self.env['ir.attachment']
        number = asset.sudo().version_ids.sorted('id').ids.index(version.id) + 1
        body = self.env._('Foto utama diisi dari aset “%(a)s” (V%(v)s).', a=asset.name, v=number)
        if product._pi_same_photo(asset):
            internal(product).write(origin)
            return
        if version.id not in small:
            try:
                small[version.id] = BinaryBytes(shrink(version.datas.content)[0])
            except BadPhoto as error:
                raise UserError(self._pi_photo_reason(error)) from error
        if product.image_1920 and not product.pi_photo_asset_id:        # dipasang orang, jadi tidak ada salinannya di Pustaka Aset. Hanya lampiran pesan, bukan Lampiran Penjualan
            files = files.sudo().with_context(disable_product_documents_creation=True).create({'name': self._pi_photo_name(product.image_1920), 'raw': product.image_1920.content, 'res_model': product._name, 'res_id': product.id})
            body += ' ' + self.env._('Foto sebelumnya terlampir di sini.')
        internal(product).write({'image_1920': small[version.id], **origin})
        product._message_log(body=body, attachment_ids=[(4, file.id) for file in files])

    def _pi_photo_name(self, file):
        return f"{self.env._('Foto %s', self.name).replace('/', '-')}{mimetypes.guess_extension(file.mimetype) or ''}"

    def _pi_choose_photo(self, asset, small=None):
        """Dipilih orang: alasan gagalnya disebutkan."""
        try:
            self._pi_put_photo(asset, small)
        except UserError as error:
            raise UserError(self.env._('“%(a)s” belum bisa menjadi foto utama: %(r)s.', a=asset.name, r=error)) from error

    @api.model
    def _pi_photo_reason(self, error):
        return {'format': self.env._('berkasnya bukan gambar JPG, PNG, WebP, atau GIF'), 'large': self.env._('gambarnya lebih dari 50 megapiksel, kecilkan dulu'),
                'broken': self.env._('berkasnya rusak, unggah ulang')}[error.code]

    @api.model
    def _pi_photo_waiting(self, company):
        """Produk yang belum berfoto, padahal fotonya sudah disetujui dan masih boleh dipakai."""
        assets = self.env['clickerp.documents.document'].sudo().search([
            ('pi_asset_type_id', 'in', self.env['pi.asset.type']._photo_types()), ('pi_creative_state', '=', 'approved'), ('pi_product_ids', '!=', False), ('company_id', 'in', (False, company.id))])
        assets = assets.filtered(lambda a: not a._pi_photo_problem())
        products = assets.pi_product_ids.filtered(lambda p: p.active and p.company_id.id in (False, company.id))
        shown = {res_id for (res_id,) in self.env['ir.attachment'].sudo()._read_group(
            [('res_model', '=', 'product.template'), ('res_field', '=', 'image_1920'), ('res_id', 'in', products.ids)], ['res_id'])}
        return products.filtered(lambda p: p.id not in shown)

    def _pi_fill_photos(self, company):
        """→ (yang terisi, {yang gagal: alasannya}). Berhenti sendiri bila terlalu lama; sisanya tetap menunggu."""
        filled, failed, small, stop = self.browse(), {}, {}, time.monotonic() + FILL_SECONDS
        for product in self:
            if time.monotonic() > stop:
                break
            reason = self.env._('fotonya sudah tidak bisa dipakai')
            for version in product._publish_photos(company):
                try:
                    with self.env.cr.savepoint():
                        product._pi_put_photo(version.document_id, small)
                    filled |= product
                    break
                except UserError as error:
                    reason = str(error)
            else:
                failed[product] = reason
        return filled, failed

    # ------------------------------------------------------------------ galeri
    def _pi_gallery_sort(self, assets):
        """Foto utama di depan, lalu menurut urutan yang disimpan, lalu yang baru di belakang."""
        rec = self.sudo()
        place = {asset_id: number for number, asset_id in enumerate(rec.pi_photo_order or [])}
        return assets.sorted(lambda a: (a.id != rec.pi_photo_asset_id.id, place.get(a.id, len(place)), a.id))

    def _publish_photos(self, company=None):
        """Berkas foto yang boleh keluar dari ClickERP, menurut urutan galeri dan yang utama di depan: versi yang disetujui, hak gunanya masih berlaku, dan benar gambar.

        Dipakai brosur, katalog, dan modul pengiriman ke website. → `clickerp.documents.version` sebagai sistem; pemanggil memeriksa hak pembacanya sendiri.
        Isinya bisa saja rusak, jadi pemakainya tetap harus siap melewatinya."""
        self.ensure_one()
        company = company or self.sudo().company_id or self.env.company
        assets = self.env['clickerp.documents.document'].sudo().search([
            ('pi_product_ids', 'in', self.ids), ('pi_asset_type_id', 'in', self.env['pi.asset.type']._photo_types()), ('pi_creative_state', '=', 'approved'), ('company_id', 'in', (False, company.id))])
        return self._pi_gallery_sort(assets.filtered(lambda a: not a._pi_photo_problem())).pi_approved_version_id

    def _pi_gallery_assets(self):
        """Yang boleh dilihat pengguna ini. Draf hanya untuk tim Kreatif."""
        states = ('approved', *DRAFTS) if self.env.user.has_group(CREATIVE) else ('approved',)
        assets = self.env['clickerp.documents.document'].search([('pi_product_ids', 'in', self.ids), ('pi_asset_type_id', 'in', self.env['pi.asset.type']._photo_types()), ('pi_creative_state', 'in', states)])
        approved = assets.filtered(lambda a: a.pi_creative_state == 'approved')
        return self._pi_gallery_sort(approved) + (assets - approved).sorted('id')

    def _pi_gallery_submittable(self, assets):
        """Draf yang diajukan sendiri. Yang ditolak harus diperbaiki dulu di asetnya, dan yang masih bagian dari permintaan berjalan dikirim lewat permintaannya."""
        return assets.filtered(lambda a: a.pi_creative_state == 'draft' and (not a.pi_request_id or a.sudo().pi_request_id.state in FINISHED_REQUEST))

    def _pi_main_photo_note(self):
        """→ (asal, tingkat, keterangan) foto utamanya."""
        rec = self.sudo()
        asset = rec.with_context(active_test=False).pi_photo_asset_id
        if not rec.image_1920:
            return 'none', 'info', self.env._('Belum ada foto utama.')
        if not asset:
            return 'person', 'info', self.env._('Foto utama dipasang langsung di produk, bukan dari Pustaka Aset.')
        if not asset.active:
            return 'asset', 'warning', self.env._('Aset “%s” yang menjadi foto utama ada di tempat sampah. Pulihkan asetnya, atau pilih foto lain di sini.', asset.name)
        if asset.pi_creative_state == 'retired':
            return 'asset', 'warning', self.env._('Foto utama berasal dari aset “%s” yang sudah ditarik. Pilih foto lain di sini.', asset.name)
        if rec not in asset.pi_product_ids:
            return 'asset', 'warning', self.env._('Foto utama berasal dari aset “%s” yang tidak lagi menampilkan produk ini.', asset.name)
        if asset.pi_usage_until and asset.pi_usage_until < fields.Date.context_today(self):
            return 'asset', 'warning', self.env._('Hak guna “%s” sudah berakhir, jadi tidak ikut ke brosur dan website. Perbarui hak gunanya, atau pilih foto lain di sini.', asset.name)
        if asset.pi_creative_state != 'approved':
            return 'asset', 'info', self.env._('Aset “%s” sedang diperbarui. Fotonya berganti setelah versi barunya disetujui.', asset.name)
        if asset.pi_approved_version_id != rec.pi_photo_version_id:
            return 'asset', 'warning', self.env._('Versi baru “%s” sudah disetujui, tetapi foto utamanya masih versi lama.', asset.name)
        return 'asset', '', ''

    def action_pi_gallery(self):
        """Isi galeri untuk layar Produk dan varian."""
        self.ensure_one()
        self.check_access('read')
        assets, editor = self._pi_gallery_assets(), self.env.user.has_group(CREATIVE)
        labels = dict(assets._fields['pi_creative_state']._description_selection(self.env))
        source, level, note = self._pi_main_photo_note()
        main, product = self.sudo().pi_photo_asset_id, self.sudo()
        src = f'/web/image/product.template/{self.id}/image_256?unique={int(product.write_date.timestamp())}' if source == 'person' else ''
        return {
            'can_edit': editor, 'drafts': len(self._pi_gallery_submittable(assets)) if editor else 0, 'main': {'source': source, 'level': level, 'note': note, 'src': src, 'adoptable': editor and source == 'person' and not self._pi_photo_twin()},
            'photos': [{'id': a.id, 'name': a.name, 'state': a.pi_creative_state, 'label': labels[a.pi_creative_state], 'main': a == main,
                        'problem': a._pi_photo_problem() if a.pi_creative_state == 'approved' else '',
                        'src': f'/web/image/clickerp.documents.document/{a.id}/datas/256x256?unique={a.sudo().version_ids[:1].id}' if a.datas else ''} for a in assets]}

    def _pi_gallery_editor(self):
        self.ensure_one()
        self.check_access('read')
        if not (self.env.su or self.env.user.has_group(CREATIVE)):
            raise AccessError(self.env._('Hanya tim Kreatif yang dapat mengubah galeri produk.'))

    def action_pi_gallery_sort(self, asset_ids):
        """Simpan urutannya. Foto yang tidak terlihat pengguna ini, misalnya milik perusahaan lain, tetap di tempatnya di belakang."""
        self._pi_gallery_editor()
        seen = self._pi_gallery_assets().ids
        chosen = [asset_id for asset_id in dict.fromkeys(asset_ids) if asset_id in seen]
        kept = [asset_id for asset_id in self.sudo().pi_photo_order or [] if asset_id not in chosen]
        internal(self.sudo()).write({'pi_photo_order': chosen + kept})
        return True

    def action_pi_gallery_main(self, asset_id):
        self._pi_gallery_editor()
        asset = self._pi_gallery_assets().filtered(lambda a: a.id == asset_id)
        if not asset:
            raise UserError(self.env._('Foto itu sudah tidak ada di galeri produk ini. Muat ulang halamannya.'))
        self._pi_choose_photo(asset)
        return True

    def action_pi_gallery_upload(self, files):
        """Foto baru selalu menjadi aset Draf untuk produk ini. Tayangnya tetap menunggu persetujuan."""
        self._pi_gallery_editor()
        ready = []
        for item in files:
            name = str(item.get('name') or self.env._('Foto')).replace('/', '-')
            try:
                content = base64.b64decode(item.get('data') or '', validate=True)
            except (binascii.Error, ValueError) as error:
                raise UserError(self.env._('“%s” gagal terbaca. Coba unggah lagi.', name)) from error
            if len(content) > MAX_UPLOAD:
                raise UserError(self.env._('“%s” lebih besar dari 25 MB. Kecilkan dulu.', name))
            try:
                shrink(content, side=64)
            except BadPhoto as error:
                raise UserError(self.env._('“%(n)s” tidak bisa dipakai: %(r)s.', n=name, r=self._pi_photo_reason(error))) from error
            file = BinaryBytes(content)
            if mimetypes.guess_type(name)[0] != file.mimetype:
                name += mimetypes.guess_extension(file.mimetype) or ''
            ready.append((name, file))
        return self._pi_add_photos(ready).ids

    def _pi_photo_twin(self):
        """Aset produk ini yang berkasnya sama dengan foto utama yang dipasang orang."""
        photo = self.sudo().image_1920
        assets = self.env['clickerp.documents.document'].sudo().search([('pi_product_ids', 'in', self.ids), ('pi_asset_type_id', 'in', self.env['pi.asset.type']._photo_types()), ('pi_creative_state', '!=', 'retired')])
        return assets.filtered(lambda a: same(a.datas, photo))[:1]

    def action_pi_gallery_adopt(self):
        """Foto yang dipasang langsung di produk menjadi aset Draf, supaya setelah disetujui bisa tampil di brosur dan website."""
        self._pi_gallery_editor()
        self._pi_take_turn()
        photo = self.sudo().image_1920
        if not photo or self.sudo().pi_photo_asset_id or self._pi_photo_twin():
            raise UserError(self.env._('Foto utama produk ini sudah ada di galeri, atau memang belum ada. Muat ulang halamannya.'))
        return self._pi_add_photos([(self._pi_photo_name(photo), BinaryBytes(photo.content))]).id

    def _pi_add_photos(self, files):
        self.ensure_one()
        return self.env['clickerp.documents.document'].create([{
            'name': name, 'folder_id': self.env.ref('clickerp_pi_creative.folder_pi_creative').id, 'datas': file, 'pi_asset_type_id': self.env.ref('clickerp_pi_creative.asset_type_photo').id,
            'pi_product_ids': [(6, 0, self.ids)], 'company_id': (self.company_id or self.env.company).id} for name, file in files])

    def action_pi_gallery_submit(self):
        """Ajukan semua drafnya sekaligus."""
        self._pi_gallery_editor()
        drafts = self._pi_gallery_submittable(self._pi_gallery_assets())
        if not drafts:
            raise UserError(self.env._('Belum ada foto draf yang bisa diajukan.'))
        drafts.action_pi_submit_asset()
        return len(drafts)

    # ------------------------------------------------------------------ penggabungan produk
    def _pi_merged_gallery(self, loser):
        """Urutan galeri setelah digabung, dihitung sebelum asetnya berpindah: miliknya sendiri dulu, lalu milik produk yang diarsipkan."""
        Doc = self.env['clickerp.documents.document'].sudo().with_context(active_test=False)
        return [asset_id for product in (self, loser) for asset_id in product._pi_gallery_sort(Doc.search([('pi_product_ids', 'in', product.ids), ('pi_asset_type_id', 'in', self.env['pi.asset.type']._photo_types())])).ids]

    def _pi_take_gallery(self, loser, order, took_photo):
        """`took_photo`: foto utamanya baru saja diisi dari produk yang diarsipkan, jadi asalnya ikut."""
        vals = {'pi_photo_order': list(dict.fromkeys(order))}
        if took_photo:
            vals |= {'pi_photo_asset_id': loser.sudo().pi_photo_asset_id.id, 'pi_photo_version_id': loser.sudo().pi_photo_version_id.id}
        internal(self.sudo()).write(vals)
