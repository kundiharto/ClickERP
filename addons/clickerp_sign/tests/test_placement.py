"""Yang digeser di layar harus jatuh di tempat yang sama pada PDF hasilnya, juga bila halamannya diputar atau dipotong."""
import base64
import io

from odoo.exceptions import UserError
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase
from odoo.tools.pdf import PdfReader, PdfWriter

from .test_sign import PNG


def odd_pdf():
    """Empat halaman: tegak, diputar 90, diputar 180, lalu kotak tampilnya bergeser dari pojok lembar dan diputar 270."""
    from PyPDF2.generic import RectangleObject
    writer = PdfWriter()
    for angle in (0, 90, 180, 270):
        page = writer.add_blank_page(width=300, height=400)
        if angle == 270:
            page.mediabox = RectangleObject((-50, 20, 350, 620))
            page.cropbox = RectangleObject((50, 120, 250, 520))
        if angle:
            page.rotate(angle)
    out = io.BytesIO()
    writer.write(out)
    return base64.b64encode(out.getvalue()).decode()


@tagged('post_install', '-at_install', 'clickerp_sign')
class TestPlacement(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = new_test_user(cls.env, 'sign_letak_uji', groups='base.group_user,clickerp_sign.group_sign_user')
        cls.role = cls.env.ref('clickerp_sign.role_party1')
        cls.partner = cls.env['res.partner'].create({'name': 'Penanda Tangan Uji', 'email': 'letak@example.com'})
        cls.template = cls.env['clickerp.sign.template'].with_user(cls.user).create({'name': 'Letak Uji', 'datas': odd_pdf(), 'item_ids': [
            (0, 0, {'name': f'Halaman {n}', 'type': 'text', 'role_id': cls.role.id, 'page': n, 'pos_x': 10, 'pos_y': 20, 'width': 50, 'height': 10}) for n in (1, 2, 3, 4)]})

    def signed(self):
        request = self.env['clickerp.sign.request'].with_user(self.user).create({
            'name': 'Letak Uji', 'template_id': self.template.id, 'signer_ids': [(0, 0, {'role_id': self.role.id, 'partner_id': self.partner.id})]})
        request.action_send()
        signer = request.sudo().signer_ids
        signer.submit({str(i.id): PNG if i.type == 'signature' else 'ISIAN' for i in signer._items()})
        return PdfReader(io.BytesIO(request.sudo().signed_datas.content))

    def test_the_result_lands_where_it_was_placed(self):
        """Letak teks di koordinat lembar, dihitung ulang ke yang dilihat orang: 10% dari kiri, di dalam pita 20–30% dari atas."""
        pages = self.signed().pages
        for page, angle in zip(pages, (0, 90, 180, 270), strict=True):
            spots = []
            page.extract_text(visitor_operand_before=lambda operator, args, cm, tm: spots.append(
                (tm[4] * cm[0] + tm[5] * cm[2] + cm[4], tm[4] * cm[1] + tm[5] * cm[3] + cm[5])) if operator == b'Tj' and 'ISIAN' in str(args[0]) else None)
            self.assertTrue(spots, f'halaman {angle}')
            x, y = spots[-1]
            box = page.cropbox
            left, down, wide, high = float(box.left), float(box.bottom), float(box.width), float(box.height)
            seen = {0: ((x - left) / wide, 1 - (y - down) / high), 90: ((y - down) / high, (x - left) / wide),
                    180: (1 - (x - left) / wide, (y - down) / high), 270: (1 - (y - down) / high, 1 - (x - left) / wide)}[angle]
            self.assertAlmostEqual(seen[0], 0.10, delta=0.02, msg=f'kiri, putaran {angle}')
            self.assertTrue(0.20 < seen[1] < 0.30, f'atas, putaran {angle}: {seen[1]}')

    def test_moved_fields_are_saved(self):
        """Penyunting letak menulis kolom yang sama dengan daftar angkanya."""
        form = Form(self.template)
        with form.item_ids.edit(0) as item:
            item.pos_x, item.pos_y, item.width, item.height = 33.25, 44.5, 20, 7.75
        form.save()
        item = self.template.item_ids.filtered(lambda i: i.page == 1)
        self.assertEqual((item.pos_x, item.pos_y, item.width, item.height), (33.25, 44.5, 20, 7.75))

    def test_used_template_stays_locked(self):
        self.signed()
        for write in (lambda: self.template.write({'item_ids': [(1, self.template.item_ids[0].id, {'pos_x': 1})]}), lambda: self.template.item_ids[0].write({'pos_x': 1})):
            with self.assertRaisesRegex(UserError, 'Duplikat'):
                write()

    def test_locked_by_a_request_of_somebody_else(self):
        """Permintaan milik rekan tidak terlihat pemilik templat, tetapi templatnya tetap terkunci baginya."""
        colleague = new_test_user(self.env, 'sign_rekan_uji', groups='base.group_user,clickerp_sign.group_sign_user')
        self.env['clickerp.sign.request'].with_user(colleague).create({'name': 'Milik Rekan', 'template_id': self.template.id})
        self.template.invalidate_recordset()
        self.assertTrue(self.template.used)
        with self.assertRaisesRegex(UserError, 'Duplikat'):
            self.template.write({'item_ids': [(1, self.template.item_ids[0].id, {'pos_x': 1})]})

    def test_the_editor_is_on_the_form(self):
        arch = self.env['clickerp.sign.template'].with_user(self.user).get_view(view_type='form')['arch']
        self.assertIn('clickerp_sign_placement', arch)
        self.assertIn('pos_x', arch, 'kolom angkanya tetap ada')

    def test_its_style_compiles(self):
        bundle = self.env['ir.qweb']._get_asset_bundle('web.assets_backend', css=True, js=False)
        css = bundle.preprocess_css()
        self.assertFalse(bundle.css_errors)
        self.assertIn('o_sign_color_4', css)
