"""Isian awal pengeluaran: kategori dan "Dibayar oleh" dari pengeluaran terakhir karyawan yang sama, dan tanggal dari data foto struknya.

Yang terisi dari sini dicatat di `clickerp_prefill`, supaya bisa dibedakan dari isian orang: pembacaan struk boleh menggantinya, dan hilang bila karyawannya diganti.
Semuanya memakai hak pengguna sendiri dan disaring menurut karyawan, jadi kebiasaan orang lain tidak pernah terpakai."""
import io
import json
import logging
from datetime import datetime, timedelta

from PIL import Image

from odoo import api, fields, models

_logger = logging.getLogger(__name__)

EXIF_IFD = 0x8769
TAKEN_TAGS = (0x9003, 0x9004)      # DateTimeOriginal, DateTimeDigitized. Tag 0x0132 dilewati: isinya waktu foto terakhir diubah
HABIT = {'product_id': 'Kategori', 'payment_mode': 'Dibayar oleh'}


def photo_day(raw):
    """Tanggal foto diambil, atau None. Foto rusak atau tanpa data tidak pernah menggagalkan unggahan."""
    try:
        exif = Image.open(io.BytesIO(raw), formats=['JPEG']).getexif().get_ifd(EXIF_IFD)
        text = next((str(exif[tag]) for tag in TAKEN_TAGS if exif.get(tag)), '')
        return datetime.strptime(text[:10], '%Y:%m:%d').date() if text else None
    except Exception as exc:  # noqa: BLE001  (berkas dari luar: Pillow bisa menggagalkan dengan galat apa saja)
        _logger.info('Tanggal foto struk tidak terbaca: %s', type(exc).__name__)
        return None


class ResCompany(models.Model):
    _inherit = 'res.company'

    clickerp_receipt_photo_days = fields.Integer('Umur Foto Struk Paling Lama (hari)', default=90)


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    clickerp_receipt_photo_days = fields.Integer(
        related='company_id.clickerp_receipt_photo_days', readonly=False,
        help='Tanggal pengeluaran diisi dari tanggal foto struknya, kecuali fotonya lebih lama dari ini. 0 = tanggal foto tidak dipakai.')


class HrExpense(models.Model):
    _inherit = 'hr.expense'

    clickerp_prefill = fields.Text(copy=False)      # {field: nilai} yang diisi sendiri, belum tentu masih sama
    clickerp_prefill_hint = fields.Char('Terisi Otomatis', compute='_compute_clickerp_prefill_hint')

    @api.depends('clickerp_prefill', 'state', 'date', *HABIT)
    def _compute_clickerp_prefill_hint(self):
        for expense in self:
            habit = [label for name, label in HABIT.items() if expense.state == 'draft' and expense._clickerp_is_prefilled(name)]
            parts = [self.env._('%s dari pengeluaran terakhir', self.env._(' dan ').join(habit))] if habit else []
            if expense.state == 'draft' and expense._clickerp_is_prefilled('date'):
                parts.append(self.env._('Tanggal dari foto'))
            expense.clickerp_prefill_hint = ', '.join(parts) or False

    # ------------------------------------------------------------------ penanda
    def _clickerp_first_value(self, name):
        value = self[name]
        return value._origin.id if self._fields[name].type == 'many2one' else str(value or '')

    def _clickerp_is_prefilled(self, name):
        """Terisi sendiri dan belum diubah orang."""
        info = json.loads(self.clickerp_prefill or '{}')
        return name in info and info[name] == self._clickerp_first_value(name)

    def _clickerp_prefill_set(self, vals):
        """`vals` diisikan dan dicatat. Di formulir baru berupa isian sementara, di rekaman tersimpan ditulis sekaligus."""
        if not vals:
            return
        marks = {name: str(value) if isinstance(value, str) or name == 'date' else value for name, value in vals.items()}
        self.with_context(mail_notrack=True).update({**vals, 'clickerp_prefill': json.dumps({**json.loads(self.clickerp_prefill or '{}'), **marks})})

    def _clickerp_auto_name(self):
        """Nama yang hanya salinan nama kategori terisi sendiri, jadi boleh diganti."""
        return bool(self.name) and self._clickerp_is_prefilled('product_id') and self.name == self.product_id.display_name

    # ------------------------------------------------------------------ kebiasaan karyawan
    def _clickerp_habit(self):
        """Kategori dan cara bayar dari pengeluaran terakhir karyawan ini. Kategori bertarif tetap dilewati: totalnya dihitung dari tarif, bukan dari struk."""
        self.ensure_one()
        employee = self.employee_id._origin
        if not employee:
            return {}
        company = self.company_id._origin or self.env.company
        last = self.env['hr.expense'].search([
            ('employee_id', '=', employee.id), ('company_id', '=', company.id), ('id', 'not in', self._origin.ids),
            ('product_id', '!=', False), ('state', '!=', 'refused')], order='id desc', limit=1)
        vals, product = {}, last.product_id
        if product.active and product.can_be_expensed and company.currency_id.is_zero(product.sudo().with_company(company).standard_price):
            vals['product_id'] = product.id
        if last.payment_mode == 'company_account' and (self.selectable_payment_method_line_ids or not self._origin):
            vals['payment_mode'] = last.payment_mode
        return vals

    def _clickerp_fill_habit(self):
        for expense in self:
            vals = expense._clickerp_habit()
            if expense.product_id:
                vals.pop('product_id', None)
            if expense.payment_mode != 'own_account' or 'default_payment_mode' in self.env.context:
                vals.pop('payment_mode', None)
            expense._clickerp_prefill_set(vals)

    @api.onchange('employee_id')
    def _onchange_clickerp_habit(self):
        """Berjalan saat formulir baru dibuka dan saat karyawannya diganti."""
        if self.state not in (False, 'draft') or (self._origin and self.employee_id._origin == self._origin.employee_id and not self.clickerp_prefill):
            return
        if self._clickerp_auto_name():
            self.name = False
        if self._clickerp_is_prefilled('product_id'):
            self.product_id = False
        if self._clickerp_is_prefilled('payment_mode'):
            self.payment_mode = 'own_account'
        if self.clickerp_prefill:
            info = json.loads(self.clickerp_prefill)
            self.clickerp_prefill = json.dumps({name: value for name, value in info.items() if name not in HABIT}) if set(info) - set(HABIT) else False
        if not self._origin:
            self._clickerp_fill_habit()

    # ------------------------------------------------------------------ tanggal foto
    def _clickerp_fill_photo_date(self, attachments):
        """Tanggal foto pertama yang masuk akal, selama tanggalnya masih bawaan (hari unggah)."""
        for expense in self.filtered(lambda e: e.state == 'draft' and e.is_editable):
            today = fields.Date.context_today(expense)
            limit = expense.company_id.sudo().clickerp_receipt_photo_days
            untouched = not expense.date or expense.date in (today, fields.Date.to_date(expense.create_date))
            read = 'date' in json.loads(expense.clickerp_receipt_info or '{}')
            if limit <= 0 or not untouched or read or 'date' in json.loads(expense.clickerp_prefill or '{}'):
                continue
            days = [a.clickerp_photo_day for a in attachments.filtered(lambda a: a.res_id == expense.id).sorted('id')]
            day = next((d for d in days if d and today - timedelta(days=limit) <= d <= today), False)
            if day and day != expense.date:
                expense._clickerp_prefill_set({'date': day})

    @api.model
    def create_expense_from_attachments(self, attachment_ids=None, view_type='list'):
        ids = super().create_expense_from_attachments(attachment_ids, view_type)
        expenses = self.browse(ids)
        habit = expenses[:1]._clickerp_habit() if expenses else {}
        for expense in expenses:
            if not expense.product_id:
                expense._clickerp_prefill_set(habit)
        expenses._clickerp_fill_photo_date(self.env['ir.attachment'].browse(attachment_ids))
        return ids


class IrAttachment(models.Model):
    _inherit = 'ir.attachment'

    clickerp_photo_day = fields.Date('Tanggal Foto', copy=False, readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        # Dibaca sebelum disimpan: foto besar dikecilkan saat disimpan, dan data fotonya ikut terbuang.
        for vals in vals_list:
            if vals.get('res_model') == 'hr.expense' and not vals.get('res_field') and vals.get('raw') and 'clickerp_photo_day' not in vals:
                raw = vals['raw']
                vals['clickerp_photo_day'] = photo_day(raw.encode() if isinstance(raw, str) else bytes(raw))
        attachments = super().create(vals_list)
        attachments._clickerp_date_expenses()
        return attachments

    def _upload_file(self, file, create_vals):
        """Unggahan dari peramban langsung ke berkas tanpa lewat `raw`, jadi tanggalnya dibaca sesudah tersimpan."""
        attachment = super()._upload_file(file, create_vals)
        if attachment.res_model == 'hr.expense' and not attachment.clickerp_photo_day and (attachment.mimetype or '').startswith('image/'):
            attachment.clickerp_photo_day = photo_day(bytes(attachment.raw or b''))
            attachment._clickerp_date_expenses()
        return attachment

    def _clickerp_date_expenses(self):
        dated = self.filtered(lambda a: a.res_model == 'hr.expense' and a.res_id and not a.res_field and a.clickerp_photo_day)
        if dated:
            self.env['hr.expense'].browse(dated.mapped('res_id')).exists()._clickerp_fill_photo_date(dated)
