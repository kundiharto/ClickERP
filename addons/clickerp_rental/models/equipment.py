"""Alat yang disewakan: tarifnya, tanggal yang sudah terpakai, dan tanggal kosong terdekat."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.tools import format_date

RATES = {'rental_ok', 'rental_day_price', 'rental_week_price', 'rental_deposit'}
LIVE = ('reserved', 'out')


def rupiah(amount, currency):
    """Selalu bergaya Indonesia, karena dicetak di surat untuk pelanggan apa pun bahasa layar pembuatnya."""
    digits = 0 if float(amount).is_integer() else currency.decimal_places
    text = f'{amount:,.{digits}f}'.translate(str.maketrans(',.', '.,'))
    return f'{currency.symbol} {text}'


def day_text(env, day):
    return format_date(env, day, lang_code='id_ID', date_format='d MMM y')


class Equipment(models.Model):
    _inherit = 'maintenance.equipment'

    rental_ok = fields.Boolean('Disewakan', tracking=True, help='Alat ini bisa dipilih di “Tambah Sewa”.')
    rental_currency_id = fields.Many2one('res.currency', compute='_compute_rental_currency_id')
    rental_day_price = fields.Monetary('Tarif per Hari', currency_field='rental_currency_id', tracking=True)
    rental_week_price = fields.Monetary('Tarif per Minggu', currency_field='rental_currency_id', tracking=True, help='Boleh kosong. Bila diisi, setiap tujuh hari memakai tarif ini, dan sisa harinya tidak pernah lebih mahal daripada seminggu.')
    rental_deposit = fields.Monetary('Deposit', currency_field='rental_currency_id', tracking=True, help='Uang titipan yang dikembalikan setelah alatnya diperiksa. Boleh kosong.')
    rental_ids = fields.One2many('clickerp.rental', 'equipment_id', 'Sewa')
    rental_count = fields.Integer('Jumlah Sewa', compute='_compute_rental_count')
    rental_seq = fields.Integer(readonly=True, copy=False)      # naik setiap kali dipesan, supaya dua konfirmasi bersamaan tidak sama-sama lolos

    @api.depends('company_id')
    @api.depends_context('company')
    def _compute_rental_currency_id(self):
        for tool in self:
            tool.rental_currency_id = (tool.company_id or self.env.company).currency_id

    @api.depends('rental_ids')
    def _compute_rental_count(self):
        counts = dict(self.env['clickerp.rental']._read_group([('equipment_id', 'in', self.ids), ('state', '!=', 'cancelled')], ['equipment_id'], ['__count'])) if self.env['clickerp.rental'].has_access('read') else {}
        for tool in self:
            tool.rental_count = counts.get(tool._origin, 0)

    @api.onchange('rental_day_price')
    def _onchange_rental_day_price(self):
        """Mengisi tarif pertama kali sudah berarti alatnya disewakan."""
        if self.rental_day_price and not self._origin.rental_day_price:
            self.rental_ok = True

    @api.constrains('rental_ok', 'rental_day_price', 'rental_week_price', 'rental_deposit')
    def _check_rental_rates(self):
        for tool in self:
            if min(tool.rental_day_price, tool.rental_week_price, tool.rental_deposit) < 0:
                raise ValidationError(self.env._('Tarif dan deposit tidak boleh negatif.'))
            if tool.rental_ok and not tool.rental_day_price:
                raise ValidationError(self.env._('Isi dulu tarif per hari untuk %s, supaya harganya bisa terisi di penawaran.', tool.name))

    def write(self, vals):
        # Manajer Penjualan hanya mengatur tarifnya; isi lain tetap milik pengelola perawatan.
        if not self.env.su and set(vals) - RATES and not self.env.user.has_group('maintenance.group_equipment_manager'):
            raise AccessError(self.env._('Anda hanya dapat mengubah tarif sewa pada alat ini.'))
        return super().write(vals)

    def action_open_rentals(self):
        self.ensure_one()
        return {**self.env['ir.actions.act_window']._for_xml_id('clickerp_rental.action_rental'), 'name': self.env._('Sewa %s', self.name), 'domain': [('equipment_id', '=', self.id)], 'context': {}}

    # ------------------------------------------------------------------ harga
    def _rental_split(self, days):
        """(minggu, sisa hari); minggu nol bila tidak ada tarif mingguan."""
        return divmod(days, 7) if self.rental_week_price else (0, days)

    def _rental_price(self, start, end, company):
        self.ensure_one()
        tool = self.sudo()
        weeks, rest = tool._rental_split(self.env['clickerp.rental.rule']._for(company)._days(start, end))
        tail = rest * tool.rental_day_price
        return weeks * tool.rental_week_price + (min(tail, tool.rental_week_price) if tool.rental_week_price else tail)

    def _rental_text(self, start, end, deposit, company, currency):
        """Uraian di penawaran, pesanan, dan faktur."""
        self.ensure_one()
        tool, _ = self.sudo(), self.env._
        days = self.env['clickerp.rental.rule']._for(company)._days(start, end)
        rows = [f'{tool.name} ({tool.serial_no})' if tool.serial_no else tool.name,
                _('%(start)s sampai %(end)s, %(days)s hari', start=day_text(self.env, start), end=day_text(self.env, end), days=days)]
        if deposit:
            rows.append(_('Deposit %s dibayar terpisah, dikembalikan setelah alat kembali', rupiah(deposit, currency)))
        return '\n'.join(rows)

    # ------------------------------------------------------------------ jadwal
    def _rental_busy(self, but=None):
        """[(mulai, selesai)] yang sudah terpakai, di perusahaan mana pun. Alat yang belum kembali dianggap terpakai sampai hari ini."""
        self.ensure_one()
        found = self.env['clickerp.rental'].sudo().search([('equipment_id', '=', self.id), ('state', 'in', LIVE)]) - (but or self.env['clickerp.rental'])
        return sorted((rental.date_out, max(rental.date_back, rental.company_id._clickerp_local_day()) if rental.state == 'out' else rental.date_back) for rental in found)

    def _rental_clash(self, start, end, company, but=None):
        """Jadwal pertama yang bertabrakan, atau None."""
        gap = timedelta(days=self.env['clickerp.rental.rule']._for(company).gap_days)
        return next((busy for busy in self._rental_busy(but) if start <= busy[1] + gap and busy[0] <= end + gap), None)

    def _rental_free(self, start, end, company):
        """Tanggal keluar terdekat yang muat untuk lama sewa yang sama."""
        gap, length = self.env['clickerp.rental.rule']._for(company).gap_days, end - start
        while clash := self._rental_clash(start, start + length, company):
            start = clash[1] + timedelta(days=gap + 1)
        return start

    def _rental_clash_text(self, clash):
        return self.env._('%(tool)s sudah dipesan %(start)s sampai %(end)s.', tool=self.sudo().name, start=day_text(self.env, clash[0]), end=day_text(self.env, clash[1]))

    def _rental_calibration_text(self, start, end):
        """Peringatan bila kalibrasinya habis sebelum alatnya kembali."""
        self.ensure_one()
        tool = self.sudo()
        if tool.needs_calibration and tool.calibration_due and start <= tool.calibration_due <= end:
            return self.env._('Jadwal kalibrasi alat ini %s, saat masih disewa. Kalibrasikan dulu, atau pilih tanggal lain.', day_text(self.env, tool.calibration_due))
        return tool._calibration_warning()

    def _rental_claim(self):
        """Dipanggil sebelum memesan. Dua konfirmasi bersamaan untuk alat yang sama membuat salah satunya diulang dari awal, lalu melihat bentroknya."""
        self.env.cr.execute('UPDATE maintenance_equipment SET rental_seq = COALESCE(rental_seq, 0) + 1 WHERE id IN %s', [tuple(self.ids)])
