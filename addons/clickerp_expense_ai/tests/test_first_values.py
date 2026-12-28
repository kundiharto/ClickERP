import io
from datetime import datetime, timedelta

from PIL import Image

from odoo.tests import Form, tagged

from .test_receipt import ReceiptCase

EXIF_IFD, TAKEN, CHANGED = 0x8769, 0x9003, 0x0132


def snapshot(day, size=(60, 90), tag=TAKEN, text=None):
    image, out, exif = Image.new('RGB', size, 'white'), io.BytesIO(), Image.Exif()
    value = text or f'{day:%Y:%m:%d} 10:11:12'
    if tag == CHANGED:
        exif[CHANGED] = value
    else:
        exif[EXIF_IFD] = {tag: value}
    image.save(out, 'JPEG', exif=exif)
    return out.getvalue()


@tagged('post_install', '-at_install', 'clickerp_expense_ai', 'clickerp_expense_first')
class TestFirstValues(ReceiptCase):
    """Isian awal pengeluaran: kebiasaan karyawan itu sendiri dan tanggal foto (EXP-01)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.meal = cls.fuel.copy({'name': 'Makan Uji Struk', 'standard_price': 0})

    def _upload(self, *photos, user=None):
        user = user or self.user
        env = self.env(user=user)
        files = env['ir.attachment'].union([
            env['ir.attachment']._upload_file(io.BytesIO(raw), {'name': 'struk.jpg', 'mimetype': 'image/jpeg', 'res_model': 'hr.expense', 'res_id': 0}) for raw in photos])
        return env['hr.expense'].browse(env['hr.expense'].create_expense_from_attachments(files.ids))

    # ------------------------------------------------------------------ kebiasaan
    def test_second_draft_uses_the_last_category_of_the_same_employee(self):
        self._expense(product_id=self.fuel.id, attach=False)
        self._expense(product_id=self.fuel.id, payment_mode='company_account', attach=False)
        self._expense(user=self.other, product_id=self.meal.id, attach=False)      # lebih baru, tetapi milik orang lain
        second = self._upload(snapshot(self.today))
        self.assertEqual((second.product_id, second.payment_mode), (self.fuel, 'company_account'))
        self.assertIn('Kategori dan Dibayar oleh', second.clickerp_prefill_hint)
        self.assertEqual(self._upload(snapshot(self.today), user=self.other).product_id, self.meal)

    def test_first_expense_of_an_employee_stays_empty(self):
        self._expense(user=self.other, product_id=self.meal.id, payment_mode='company_account', attach=False)
        first = self._upload(snapshot(self.today))
        self.assertFalse(first.product_id or first.clickerp_prefill_hint)
        self.assertEqual(first.payment_mode, 'own_account')

    def test_new_form_starts_with_the_habit_and_follows_the_employee(self):
        self._expense(product_id=self.fuel.id, payment_mode='company_account', attach=False)
        self._expense(user=self.other, product_id=self.meal.id, attach=False)
        with Form(self.env['hr.expense'].with_user(self.user)) as form:
            self.assertEqual((form.product_id, form.payment_mode), (self.fuel, 'company_account'))
            form.product_id = self.meal
            form.total_amount_currency = 1000
        self.assertEqual(form.save().product_id, self.meal)
        boss = self.env.ref('base.user_admin')
        boss.group_ids |= self.env.ref('hr_expense.group_hr_expense_manager')
        mine = self.env['hr.employee'].search([('user_id', 'in', (self.user | self.other).ids)])
        with Form(self.env['hr.expense'].with_user(boss)) as form:
            form.employee_id = mine.filtered(lambda e: e.user_id == self.other)
            self.assertEqual((form.product_id, form.payment_mode, form.name), (self.meal, 'own_account', self.meal.display_name))
            form.employee_id = self.env['hr.employee'].create({'name': 'Karyawan Baru Uji'})
            self.assertFalse(form.product_id, 'kebiasaan orang sebelumnya tidak boleh tertinggal')
            self.assertFalse(form.name)
            form.product_id = self.fuel
            form.employee_id = mine.filtered(lambda e: e.user_id == self.other)
            self.assertEqual(form.product_id, self.fuel, 'yang dipilih orang tidak ditimpa')

    def test_unusable_categories_are_not_repeated(self):
        for change in ({'active': False}, {'can_be_expensed': False}):
            with self.subTest(change=change):
                product = self.fuel.copy({'name': 'Pernah Dipakai', 'standard_price': 0})
                self._expense(product_id=product.id, attach=False)
                product.write(change)
                self.assertFalse(self._upload(snapshot(self.today)).product_id)
        self._expense(product_id=self.per_km.id, attach=False)
        self.assertFalse(self._upload(snapshot(self.today)).product_id, 'tarif tetap akan mengisi total yang bukan dari struknya')

    def test_reading_the_receipt_still_wins(self):
        """Kebiasaan hanya isian awal: kategori, tanggal, dan nama dari struk tetap dipakai."""
        self._expense(product_id=self.meal.id, attach=False)
        expense = self._upload(snapshot(self.today - timedelta(days=1)))
        self.assertEqual((expense.product_id, expense.date), (self.meal, self.today - timedelta(days=1)))
        self._read(expense)
        self.assertEqual((expense.product_id, expense.date, expense.name), (self.fuel, self.day, 'Bensin Pertalite · SPBU Uji Struk'))
        self.assertFalse(expense.clickerp_receipt_note or expense.clickerp_prefill_hint)
        self._attach(expense, raw=snapshot(self.today - timedelta(days=9)))
        self.assertEqual(expense.date, self.day, 'tanggal hasil baca tidak ditimpa tanggal foto')

    def test_changed_category_is_not_replaced_by_the_reader(self):
        self._expense(product_id=self.fuel.id, attach=False)
        expense = self._upload(snapshot(self.today))
        expense.product_id = self.meal
        self._read(expense)
        self.assertEqual(expense.product_id, self.meal)

    # ------------------------------------------------------------------ tanggal foto
    def test_date_comes_from_the_photo(self):
        taken = self.today - timedelta(days=12)
        big, small = self._upload(snapshot(taken, size=(3000, 4000)), snapshot(taken + timedelta(days=1)))
        self.assertEqual((big.date, small.date), (taken, taken + timedelta(days=1)))
        self.assertIn('Tanggal', big.clickerp_prefill_hint)
        attached = self._expense(attach=False)
        self._attach(attached, raw=snapshot(taken, size=(3000, 4000)))      # dikecilkan saat disimpan, tanggalnya tetap terbaca
        self.assertEqual(attached.date, taken)
        self._attach(attached, raw=snapshot(taken - timedelta(days=5)))
        self.assertEqual(attached.date, taken, 'foto pertama yang menentukan')

    def test_typed_date_is_kept(self):
        typed = self.today - timedelta(days=4)
        expense = self._expense(date=typed, attach=False)
        self._attach(expense, raw=snapshot(self.today - timedelta(days=12)))
        self.assertEqual(expense.date, typed)

    def test_impossible_photo_dates_are_ignored(self):
        old = self.today - timedelta(days=self.company.clickerp_receipt_photo_days + 1)
        photos = [snapshot(self.today + timedelta(days=2)), snapshot(old), snapshot(datetime(1970, 1, 1)), snapshot(None, text='0000:00:00 00:00:00'),
                  snapshot(None, text='kemarin'), snapshot(self.today - timedelta(days=3), tag=CHANGED)]
        self.assertEqual(set(self._upload(*photos).mapped('date')), {self.today})
        self.company.clickerp_receipt_photo_days = 0
        self.assertEqual(self._upload(snapshot(self.today - timedelta(days=3))).date, self.today, '0 berarti tanggal foto tidak dipakai')

    def test_broken_photo_never_blocks_the_upload(self):
        good = snapshot(self.today - timedelta(days=3))
        for raw in (good[:40], b'\xff\xd8\xff\xe1rusak', good[:25] + b'\x00' * 60, b'bukan gambar'):
            with self.subTest(raw=raw[:12]):
                expense = self._upload(raw)
                self.assertEqual((len(expense), expense.nb_attachment, expense.date), (1, 1, self.today))
