from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, new_test_user, tagged
from odoo.tests.common import TransactionCase
from odoo.tools import mute_logger


@tagged('post_install', '-at_install', 'clickerp_quotation')
class TestSalesTemplate(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={**cls.env.context, 'tracking_disable': True, 'no_reset_password': True})
        base = 'base.group_user,sales_team.group_sale_salesman_all_leads'
        cls.sales = new_test_user(cls.env, 'tpl_sales', groups=base, name='Sales Satu', email='satu@example.com')
        cls.other = new_test_user(cls.env, 'tpl_other', groups=base, name='Sales Dua', email='dua@example.com')
        cls.picker = new_test_user(cls.env, 'tpl_picker', groups=f'{base},clickerp_quotation.group_pick_salesperson', name='Admin Sales', email='admin.sales@example.com')
        cls.partner = cls.env['res.partner'].create({'name': 'PT <b>Uji</b> & Rekan', 'email': 'uji@example.com', 'phone': '081234567890'})
        cls.product = cls.env['product.product'].create({'name': 'Alat Uji', 'type': 'consu', 'list_price': 1000000, 'taxes_id': [(5,)]})
        cls.profile = cls._profile(cls.sales, phone='0811-000', website='https://satu.example.com')
        cls.profile_other = cls._profile(cls.other)

    @classmethod
    def _profile(cls, user, **vals):
        return cls.env['clickerp.sales.profile'].create({'user_id': user.id, **vals})

    def _tpl(self, profile, channel='email', **vals):
        return self.env['clickerp.sales.template'].create({'profile_id': profile.id, 'channel': channel, 'name': 'Pribadi', **vals})

    def _order(self, salesperson, **vals):
        return self.env['sale.order'].create({'partner_id': self.partner.id, 'user_id': salesperson.id,
                                              'order_line': [(0, 0, {'product_id': self.product.id})], **vals})

    def _mail(self, order, user, **context):
        action = order.with_user(user).with_context(**context).action_quotation_send()
        return Form(self.env['mail.compose.message'].with_user(user).with_context(action['context']))

    def _wa(self, order, user):
        action = self.env['clickerp.wa.composer'].with_user(user).action_open('sale.order', order.id)
        return self.env['clickerp.wa.composer'].with_user(user).browse(action['res_id'])

    # ------------------------------------------------------------------ email
    def test_00_email_window_opens_outside_sales(self):
        """Pembelian, Gudang, HR, dan Finance memakai jendela email yang sama, tetapi tidak punya hak atas templat sales."""
        staff = new_test_user(self.env, 'tpl_staff', groups='base.group_user,base.group_partner_manager', name='Staf Lain', email='staf@example.com')
        form = Form(self.env['mail.compose.message'].with_user(staff).with_context(
            default_model='res.partner', default_res_ids=self.partner.ids, default_composition_mode='comment', default_partner_ids=self.partner.ids))
        form.subject, form.body = 'Kabar', '<p>Halo</p>'
        composer = form.save()
        with mute_logger('odoo.addons.mail.models.mail_mail'):
            composer.action_send_mail()
        self.assertIn('Halo', ' '.join(self.partner.message_ids.mapped('body')))

    def test_01_own_email_template_is_used(self):
        self._tpl(self.profile, subject='Penawaran {{nomor}} khusus {{nama}}', body_html='<p>Halo {{nama}}, dari {{salesperson}} {{telepon_sales}} {{website_sales}}</p>')
        order = self._order(self.sales)
        form = self._mail(order, self.sales)
        self.assertEqual(form.subject, f'Penawaran {order.name} khusus {self.partner.name}')
        self.assertIn('Sales Satu 0811-000', form.body)
        self.assertIn('&lt;b&gt;Uji&lt;/b&gt; &amp; Rekan', form.body, 'nama pelanggan tidak boleh menjadi HTML')
        self.assertIn('href="https://satu.example.com"', form.body)
        composer = form.save()
        self.assertTrue(composer.template_id, 'penerima dan PDF tetap dari templat umum')
        with mute_logger('odoo.addons.mail.models.mail_mail'):
            composer.action_send_mail()
        self.assertEqual(order.state, 'sent')
        self.assertIn('Sales Satu 0811-000', order.message_ids.filtered(lambda m: 'khusus' in (m.subject or '')).body)

    def test_02_without_personal_template_nothing_changes(self):
        order = self._order(self.sales)
        form = self._mail(order, self.sales)
        self.assertFalse(form.sales_template_id)
        self.assertIn(order.name, form.body)

    def test_03_clearing_returns_to_the_general_text(self):
        self._tpl(self.profile, body_html='<p>TEKS PRIBADI</p>')
        form = self._mail(self._order(self.sales), self.sales)
        self.assertIn('TEKS PRIBADI', form.body)
        form.sales_template_id = self.env['clickerp.sales.template']
        self.assertNotIn('TEKS PRIBADI', form.body)

    def test_04_first_in_order_wins_and_can_be_changed(self):
        second = self._tpl(self.profile, name='Kedua', sequence=20, body_html='<p>KEDUA</p>')
        self._tpl(self.profile, name='Pertama', sequence=5, body_html='<p>PERTAMA</p>')
        form = self._mail(self._order(self.sales), self.sales)
        self.assertIn('PERTAMA', form.body)
        form.sales_template_id = second
        self.assertIn('KEDUA', form.body)

    def test_05_picker_gets_the_chosen_salesperson_template(self):
        self._tpl(self.profile, body_html='<p>MILIK SATU</p>')
        self._tpl(self.profile_other, body_html='<p>MILIK DUA</p>')
        order = self._order(self.sales)
        self.assertIn('MILIK SATU', self._mail(order, self.picker).body)
        order.with_user(self.picker).user_id = self.other
        self.assertIn('MILIK DUA', self._mail(order, self.picker).body)

    def test_06_ordinary_sales_never_gets_someone_elses_template(self):
        theirs = self._tpl(self.profile, body_html='<p>MILIK SATU</p>')
        order = self._order(self.sales)
        form = self._mail(order, self.other)
        self.assertFalse(form.sales_template_id)
        self.assertNotIn('MILIK SATU', form.body)
        composer = form.save()
        composer.sudo().sales_template_id = theirs
        self.assertIsNone(composer._sales_text(), 'dijaga di server, bukan hanya disembunyikan')

    def test_07_confirmed_and_proforma_use_the_general_template(self):
        self._tpl(self.profile, body_html='<p>TEKS PRIBADI</p>')
        order = self._order(self.sales)
        self.assertNotIn('TEKS PRIBADI', self._mail(order, self.sales, proforma=True).body or '')
        order.action_confirm()
        self.assertNotIn('TEKS PRIBADI', self._mail(order, self.sales).body or '')

    # ------------------------------------------------------------------ WhatsApp
    def test_10_whatsapp_uses_the_personal_template(self):
        template = self._tpl(self.profile, 'whatsapp', body='Halo {{nama}}, {{nomor}} {{total}} dari {{salesperson}}')
        order = self._order(self.sales)
        wizard = self._wa(order, self.sales)
        self.assertEqual(wizard.template_id, template.wa_template_id)
        self.assertIn(order.name, wizard.body)
        self.assertTrue(wizard.body.endswith('dari Sales Satu'))
        self.assertEqual(self._wa(order, self.picker).template_id, template.wa_template_id)

    def test_11_whatsapp_blocks_someone_elses_template(self):
        template = self._tpl(self.profile, 'whatsapp')
        wizard = self._wa(self._order(self.sales), self.other)
        self.assertFalse(wizard.template_id.owner_user_id)
        self.assertNotIn(template.wa_template_id, wizard.candidate_template_ids)
        wizard.template_id = template.wa_template_id
        self.assertIn('milik sales lain', wizard.lint)
        with self.assertRaises(UserError):
            wizard.action_send()

    def test_12_whatsapp_copy_follows_changes(self):
        template = self._tpl(self.profile, 'whatsapp')
        copy = template.wa_template_id
        self.assertEqual((copy.owner_user_id, copy.smart_link_scope), (self.sales, 'portal'))
        template.with_user(self.sales).write({'body': 'Tanpa tautan {{nomor}}', 'name': 'Baru'})
        self.assertEqual((copy.name, copy.body, copy.smart_link_scope), ('Baru', 'Tanpa tautan {{nomor}}', 'none'))
        template.with_user(self.sales).unlink()
        self.assertFalse(copy.exists())

    def test_13_confirmed_order_uses_the_general_whatsapp_template(self):
        self._tpl(self.profile, 'whatsapp')
        order = self._order(self.sales)
        order.action_confirm()
        self.assertFalse(self._wa(order, self.sales).template_id.owner_user_id)

    # ------------------------------------------------------------------ hak dan isi
    def test_20_sales_manages_only_their_own(self):
        Template = self.env['clickerp.sales.template'].with_user(self.sales)
        mine = Template.create({'profile_id': self.profile.id, 'channel': 'whatsapp'})
        self.assertTrue(mine.sudo().wa_template_id)
        with self.assertRaises(AccessError):
            Template.create({'profile_id': self.profile_other.id})
        with self.assertRaises(AccessError):
            mine.profile_id = self.profile_other
        theirs = self._tpl(self.profile_other)
        with self.assertRaises(AccessError):
            theirs.with_user(self.sales).name = 'Diambil'
        with self.assertRaises(AccessError):
            theirs.with_user(self.picker).name = 'Diambil'

    def test_23_personal_text_is_not_readable_by_other_sales(self):
        template = self._tpl(self.profile, 'whatsapp')
        for model, record in (('clickerp.sales.template', template), ('clickerp.wa.template', template.wa_template_id)):
            self.assertFalse(self.env[model].with_user(self.other).search([('id', '=', record.id)]), model)
            self.assertTrue(self.env[model].with_user(self.picker).search([('id', '=', record.id)]), model)

    def test_21_wrong_variables_are_refused(self):
        for vals in ({'subject': 'Halo {{namaa}}'}, {'body_html': '<p>{{ Nama }}</p>'}, {'body_html': '<p><br/></p>'}):
            with self.assertRaises(ValidationError):
                self._tpl(self.profile, **vals)
        with self.assertRaises(ValidationError):
            self._tpl(self.profile, 'whatsapp', body='Harga beli {{biaya}}')

    def test_22_profile_form_offers_ready_text(self):
        with Form(self.profile.with_user(self.sales)) as form:
            with form.email_template_ids.new() as line:
                self.assertIn('{{nomor}}', line.subject)
                self.assertIn('PT Contoh Sejahtera', line.preview)
            with form.wa_template_ids.new() as line:
                self.assertIn('{{tautan}}', line.body)
        self.assertEqual((len(self.profile.email_template_ids), len(self.profile.wa_template_ids)), (1, 1))
        self.assertTrue(self.profile.wa_template_ids.wa_template_id)
