"""Brosur dan katalog berfoto."""
import base64
import io
import random
import re
import time
from unittest.mock import patch

from PIL import Image
from psycopg2.extensions import TransactionRollbackError

from odoo.exceptions import AccessError, UserError
from odoo.sql_db import db_connect
from odoo.tests import tagged
from odoo.tools import mute_logger
from odoo.tools.pdf import PdfReader

from ..lib import book
from .common import CreativeCommon, picture

SYMBOLS = '±°µΩ²≤'


def noise(seed, size=(1600, 1200)):
    """Foto yang sulit dimampatkan, setara hasil kamera."""
    rnd = random.Random(seed)
    small = Image.frombytes('RGB', (320, 240), rnd.randbytes(320 * 240 * 3))
    out = io.BytesIO()
    small.resize(size, Image.Resampling.BICUBIC).save(out, 'JPEG', quality=92)
    return out.getvalue()


@tagged('post_install', '-at_install', 'clickerp_pi_creative')
class TestBrochure(CreativeCommon):

    def catalog(self, products, **vals):
        catalog = self.env['pi.catalog'].with_user(self.designer).create({'title': 'Seri Uji', 'kind': 'brochure', 'product_ids': [(6, 0, products.ids)], **vals})
        catalog.action_compile()
        return catalog

    def read(self, data):
        reader = PdfReader(io.BytesIO(data))
        return reader, '\n'.join(page.extract_text() for page in reader.pages)

    def images(self, reader):
        return [len(re.findall(rb'/\S+ Do\b', page.get_contents().get_data())) for page in reader.pages]

    def test_layout_follows_the_kind_but_can_be_chosen(self):
        Catalog = self.env['pi.catalog'].with_user(self.designer)
        made = [Catalog.create({'title': 'x', 'kind': kind}).layout for kind in ('brochure', 'catalog', 'price_list')]
        self.assertEqual(made, ['sheet', 'grid', 'list'])
        chosen = Catalog.create({'title': 'x', 'kind': 'catalog', 'layout': 'list'})
        self.assertEqual(chosen.layout, 'list')
        chosen.layout = 'grid'
        self.assertEqual(chosen.layout, 'grid')

    def test_sheet_is_one_page_per_product_with_its_photos(self):
        a, b = self.make_air_product('Anemometer Contoh', description_sale='Untuk ruang bersih.\nMudah dibaca.'), self.make_product('Tanpa Foto')
        self.spec(a, self.attr_speed, value_min=0.4, value_max=30).with_user(self.tech).action_verify()
        for color in ('red', 'green'):
            self.make_photo(a, color)
        reader, text = self.read(self.catalog(a | b)._render_pdf())
        self.assertEqual(len(reader.pages), 2)
        self.assertEqual(self.images(reader)[0] - self.images(reader)[1], 2, 'produk tanpa foto tetap punya halamannya')
        for expected in ('Anemometer Contoh', 'Untuk ruang bersih.', 'Mudah dibaca.', self.attr_speed.name, 'Tanpa Foto', self.company.name):
            self.assertIn(expected, text)

    def test_same_model_and_code_are_written_once(self):
        product = self.make_product('Alat Kode Kembar')
        product.write({'pi_model': 'KEMBAR-77', 'default_code': 'KEMBAR-77'})
        self.assertEqual(self.read(self.catalog(product, layout='sheet')._render_pdf())[1].count('KEMBAR-77'), 1)

    def test_unverified_numbers_stay_out(self):
        product = self.make_air_product()
        self.spec(product, self.attr_speed, value_min=0.4, value_max=30)
        for layout in ('sheet', 'grid', 'list'):
            text = self.read(self.catalog(product, layout=layout)._render_pdf())[1]
            self.assertNotIn(self.attr_speed.name, text)

    def test_technical_symbols_are_printed(self):
        product = self.make_product(f'Alat {SYMBOLS}', description_sale=f'Akurasi {SYMBOLS} CO₂ ⌀8 mm 25 ℃ <b>&')
        for layout in ('sheet', 'grid', 'list'):
            text = self.read(self.catalog(product, layout=layout)._render_pdf())[1]
            self.assertIn(SYMBOLS, text.replace('μ', 'µ'), layout)
        text = self.read(self.catalog(product, layout='sheet')._render_pdf())[1]
        self.assertIn('Ø8 mm 25 °C <b>&', text)

    def test_only_the_approved_version_is_printed(self):
        product = self.make_product()
        catalog = self.catalog(product)
        bare = self.images(self.read(catalog._render_pdf())[0])[0]
        asset = self.make_photo(product, approve=False)
        self.assertEqual(self.images(self.read(catalog._render_pdf())[0])[0], bare, 'foto draf tidak pernah tercetak')
        self.approve_asset(asset)
        self.assertEqual(self.images(self.read(catalog._render_pdf())[0])[0], bare + 1)

    def test_broken_photo_is_skipped_and_noted(self):
        product, fine = self.make_product('Fotonya Rusak'), self.make_product('Fotonya Baik')
        self.make_photo(product, content=picture()[:900], name='Foto rusak.jpg')
        self.make_photo(fine, 'green')
        for layout in ('sheet', 'grid', 'list'):
            catalog = self.catalog(product | fine, layout=layout)
            catalog.action_pdf_to_asset()
            self.assertEqual(catalog.asset_id.pi_creative_state, 'draft')
            catalog.invalidate_recordset()
            self.assertIn('Foto rusak.jpg', ' '.join(catalog.message_ids.mapped('body')))

    def test_broken_logo_does_not_stop_the_pdf(self):
        product = self.make_product()
        catalog = self.catalog(product)
        identity = catalog._pdf_identity()
        with patch.object(self.env.registry['pi.catalog'], '_pdf_identity', lambda rec: {**identity, 'logo': b'bukan gambar', 'color': 'merah'}):
            self.assertIn(self.company.name, self.read(catalog._render_pdf())[1])

    def test_price_only_from_the_embedded_version(self):
        product = self.make_product(list_price=777777.0)
        self.priced(product, price=123456.0)
        for layout in ('sheet', 'grid', 'list'):
            bare = self.read(self.catalog(product, layout=layout)._render_pdf())[1]
            self.assertNotRegex(bare, r'123[.,]456|777[.,]777')
            text = self.read(self.catalog(product, layout=layout, with_prices=True)._render_pdf())[1]
            self.assertRegex(text, r'Rp\s123\.456\b')
            self.assertNotIn('IDR', text)
            self.assertNotIn('123.456,00', text)
            self.assertNotRegex(text, r'777[.,]777')
            self.assertIn('berlaku sampai', text)

    def test_long_content_never_breaks_the_layout(self):
        product = self.make_air_product('Nama ' * 40, description_sale='Kalimat panjang sekali. ' * 400)
        self.spec(product, self.attr_speed, value_min=0.4, value_max=30).with_user(self.tech).action_verify()
        self.make_photo(product, 'red')
        for layout in ('sheet', 'grid', 'list'):
            self.assertTrue(self.catalog(product, layout=layout)._render_pdf().startswith(b'%PDF'))

    def test_hundred_products_stay_small_and_quick(self):
        Doc, products = self.env['clickerp.documents.document'], self.env['product.template']
        photos = [base64.b64encode(noise(seed)).decode() for seed in range(20)]
        with patch.object(self.env.registry['product.template'], '_pi_photo_mode', lambda rec, company: 'never'):
            for number in range(100):
                product = self.make_product(f'Alat Ukur {number:03d}', pi_model=f'M{number:03d}')
                products |= product
                asset = Doc
                for extra in range(3):
                    asset |= self.make_asset(product, asset_type=self.type_photo, name=f'Foto {extra}.jpg', datas=photos[(number + extra * 7) % 20])
                asset._creative_mark_approved(self.manager)
        for layout, pages in (('sheet', 100), ('grid', 12), ('list', 10)):
            catalog = self.catalog(products, kind='catalog', layout=layout)
            start = time.time()
            data = catalog._render_pdf()
            spent, size = time.time() - start, len(data) / 1048576
            found = len(PdfReader(io.BytesIO(data)).pages)
            print(f'KATALOG100 {layout}: {spent:.1f} detik, {size:.1f} MB, {found} halaman')
            self.assertLess(spent, 60)
            self.assertLess(size, 19)
            self.assertGreaterEqual(found, pages)

    def test_money_follows_its_currency(self):
        catalog = self.env['pi.catalog'].with_user(self.designer).create({'title': 'x'})
        money = lambda code, value: catalog._pdf_money(self.env['res.currency'].with_context(active_test=False).search([('name', '=', code)]), value).replace('\xa0', ' ')
        self.assertEqual([money('IDR', 4250000), money('IDR', 1250.5)], ['Rp 4.250.000', 'Rp 1.250,50'])
        self.assertRegex(money('USD', 1250), r'^\$ 1[.,]250[.,]00$')
        self.assertRegex(money('EUR', 9.5), r'^9[.,]50 €$')
        self.assertRegex(money('JPY', 1500), r'^¥ 1[.,]500$')

    # ------------------------------------------------------------------ tanda dan baris
    def test_marks_and_lines_are_tidied(self):
        text = 'Pembuka\r\n\r\n\r\n● satu\r▪ dua\n\uf0b7 tiga\n➢ empat\n✓ lima\u200d'
        self.assertEqual(book.tidy(text), 'Pembuka\n\n• satu\n• dua\n• tiga\n• empat\n√ lima')
        self.assertEqual((book.lost(text), book.lost('Pompa 漢字 😀')), ('', '漢字😀'))
        self.assertEqual(book.clip('Pompa 漢字 A', 50), 'Pompa A')
        product = self.make_product('Pompa 漢字', description_sale=text)
        fine = self.make_product('Pompa Biasa')
        catalog = self.catalog(product | fine)
        printed = self.read(catalog._render_pdf())[1]
        self.assertIn('• satu', printed)
        self.assertNotIn('?', printed)
        notes = ' '.join(catalog.message_ids.mapped('body'))
        self.assertIn('Pompa 漢字 (漢字)', notes)
        self.assertNotIn('Pompa Biasa', notes)

    # ------------------------------------------------------------------ mengunduh
    def file_of(self, action):
        return self.env['ir.attachment'].browse(int(re.search(r'/web/content/(\d+)', action['url'])[1]))

    def test_readers_can_download(self):
        catalog = self.catalog(self.make_product())
        with self.assertRaises(AccessError):
            catalog.with_user(self.sales).write({'title': 'x'})
        file = self.file_of(catalog.with_user(self.sales).action_download_pdf())
        self.assertTrue(file.with_user(self.sales).raw.content.startswith(b'%PDF'))
        plain = self.env['res.users'].create({'name': 'Karyawan Lain', 'login': 'pc_lain', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        with self.assertRaises(AccessError):
            catalog.with_user(plain).action_download_pdf()

    def test_released_catalog_downloads_the_approved_file(self):
        product = self.make_product('Nama Lama')
        catalog = self.catalog(product)
        catalog.action_pdf_to_asset()
        asset = self.approve_asset(catalog.asset_id)
        approved = asset.pi_approved_version_id.datas.content
        catalog.with_user(self.manager).action_release()
        product.name = 'Nama Baru'
        self.assertEqual(self.file_of(catalog.with_user(self.sales).action_download_pdf()).raw.content, approved)
        asset.with_user(self.designer).write({'datas': base64.b64encode(b'%PDF-draf').decode()})
        self.assertEqual(self.file_of(catalog.with_user(self.sales).action_download_pdf()).raw.content, approved, 'draf barunya tidak ikut keluar')

    def test_brochure_belongs_to_the_company_of_its_catalog(self):
        other = self.env['res.company'].create({'name': 'PT Kedua Brosur'})
        self.designer.company_ids = [(4, other.id)]
        catalog = self.env['pi.catalog'].with_user(self.designer).create({'title': 'Sebelah', 'company_id': other.id, 'product_ids': [(6, 0, self.make_product().ids)]})
        both = catalog.with_context(allowed_company_ids=[self.company.id, other.id])
        both.action_compile()
        both.action_pdf_to_asset()
        self.assertEqual(catalog.asset_id.company_id, other)

    # ------------------------------------------------------------------ jalur cepat
    def test_quick_brochure_leaves_the_work_of_designers_alone(self):
        product = self.make_product('Alat Desainer')
        quick = lambda: self.env['clickerp.documents.document'].browse(product.with_user(self.designer).action_pi_quick_brochure()['res_id'])
        manual = self.catalog(product)
        design = self.make_asset(product, name='Desain.pdf')
        manual.asset_id = design
        first = quick()
        self.assertNotEqual(first, design)
        self.assertEqual(design.version_count, 1)
        first.with_user(self.designer).write({'datas': base64.b64encode(b'%PDF-dirapikan desainer').decode()})
        second = quick()
        self.assertNotEqual(second, first, 'berkasnya sudah diganti desainer')
        self.assertEqual((first.version_count, quick()), (2, second))
        with self.assertRaises(AccessError):
            manual.write({'quick_version_id': design.version_ids.id})

    def test_quick_brochure_without_photo_says_so(self):
        bare, own = self.make_product('Polos'), self.make_product('Foto Orang', image_1920=base64.b64encode(picture()).decode())
        for product, expected in ((bare, 'belum punya foto yang disetujui'), (own, 'tab Foto')):
            asset = self.env['clickerp.documents.document'].browse(product.with_user(self.designer).action_pi_quick_brochure()['res_id'])
            self.assertIn(expected, ' '.join(asset.message_ids.mapped('body')))
        shown = self.make_product('Berfoto')
        self.make_photo(shown)
        asset = self.env['clickerp.documents.document'].browse(shown.with_user(self.designer).action_pi_quick_brochure()['res_id'])
        self.assertNotIn('foto yang disetujui', ' '.join(asset.message_ids.mapped('body')))

    def test_quick_brochure_runs_one_at_a_time(self):
        """Orang kedua menunggu, lalu membaca ulang; penyimpanan yang bersamaan diulang sendiri oleh sistem."""
        product = self.env['product.template'].with_context(active_test=False).search([('create_date', '<', self.env.cr.now())], limit=1)
        if not product:
            self.skipTest('butuh satu produk yang sudah tersimpan')
        database = db_connect(self.env.cr.dbname)
        with database.cursor() as one, database.cursor() as two:
            for cursor in (one, two):
                cursor.execute("SET LOCAL lock_timeout = '500ms'")
                cursor.execute('SELECT count(*) FROM pi_catalog')        # keduanya membaca keadaan yang sama
            product.with_env(self.env(cr=one))._pi_take_turn()
            one.commit()
            with self.assertRaises(TransactionRollbackError), mute_logger('odoo.sql_db'):
                product.with_env(self.env(cr=two))._pi_take_turn()
            two.rollback()

    def test_quick_brochure(self):
        product = self.make_product('Alat Cepat')
        self.make_photo(product)
        action = product.with_user(self.designer).action_pi_quick_brochure()
        asset = self.env['clickerp.documents.document'].browse(action['res_id'])
        self.assertEqual((action['res_model'], asset.pi_creative_state, asset.pi_product_ids, asset.pi_asset_type_id), ('clickerp.documents.document', 'draft', product, self.type_brochure))
        self.assertIn('Alat Cepat', asset.name)
        again = product.product_variant_id.with_user(self.designer).action_pi_quick_brochure()
        self.assertEqual((again['res_id'], asset.version_count), (asset.id, 2), 'yang belum diajukan diperbarui, bukan digandakan')
        asset.with_user(self.designer).action_pi_submit_asset()
        with self.assertRaisesRegex(UserError, 'ditinjau'):
            product.with_user(self.designer).action_pi_quick_brochure()
        asset.pi_approval_request_id.with_user(self.manager).action_approve()
        third = product.with_user(self.designer).action_pi_quick_brochure()
        self.assertNotEqual(third['res_id'], asset.id)
        self.assertEqual(asset.pi_creative_state, 'approved', 'brosur yang sedang dipakai tidak ikut kembali ke Draf')

    def test_quick_brochure_respects_rights_and_eligibility(self):
        with self.assertRaises(AccessError):
            self.make_product().with_user(self.sales).action_pi_quick_brochure()
        with self.assertRaisesRegex(UserError, 'Belum disetujui'):
            self.candidate().with_user(self.designer).action_pi_quick_brochure()
