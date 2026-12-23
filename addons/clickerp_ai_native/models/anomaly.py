"""Deteksi anomali yang belajar: statistik kokoh (median/MAD) + umpan balik "bukan anomali" yang membisukan kelompok
dan menaikkan ambang jenis tersebut. Pemindaian berjalan sebagai pembukuan sistem (sudo) dan hasilnya hanya dapat dibaca
analis; tindakan atas rekaman asli tetap memakai hak pengguna."""
import logging
from collections import defaultdict
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import format_date, formatLang

from ..services import stats

_logger = logging.getLogger(__name__)

KINDS = [('bill_amount', 'Nilai tagihan vendor janggal'), ('purchase_price', 'Harga beli naik tak wajar'),
         ('sale_discount', 'Diskon penjualan tak wajar'), ('expense_spike', 'Lonjakan beban akun'),
         ('duplicate_bill', 'Dugaan tagihan ganda')]
DEFAULT_Z = 3.5
MAX_THRESHOLD_BOOST = 1.5
MUTE_DAYS = 90


class AnomalyMute(models.Model):
    _name = 'clickerp.anomaly.mute'
    _description = 'Pembisuan anomali (hasil umpan balik)'

    kind = fields.Selection(KINDS, required=True, index=True)
    group_key = fields.Char(required=True, index=True)
    until = fields.Date(required=True)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)


class Anomaly(models.Model):
    _name = 'clickerp.anomaly'
    _description = 'Anomali terdeteksi'
    _order = 'score desc, id desc'

    name = fields.Char('Ringkasan', required=True)
    kind = fields.Selection(KINDS, 'Jenis', required=True, index=True)
    res_model = fields.Char(index=True)
    res_id = fields.Integer(index=True)
    partner_id = fields.Many2one('res.partner', 'Mitra')
    score = fields.Float('Skor', help='Skor-z kokoh; makin tinggi makin janggal.')
    expected = fields.Float('Nilai Wajar')
    actual = fields.Float('Nilai Aktual')
    explanation = fields.Text('Penjelasan')
    state = fields.Selection([('open', 'Terbuka'), ('confirmed', 'Dikonfirmasi'), ('false_positive', 'Bukan anomali')],
                             default='open', required=True, index=True, string='Status')
    reviewed_by = fields.Many2one('res.users', readonly=True)
    reviewed_at = fields.Datetime(readonly=True)
    detected_at = fields.Datetime('Terdeteksi', default=fields.Datetime.now, readonly=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda s: s.env.company, index=True)
    key = fields.Char(required=True, index=True, readonly=True)
    group_key = fields.Char(index=True, readonly=True)

    _key_unique = models.Constraint('unique(key, company_id)', 'Anomali yang sama tidak dicatat dua kali.')

    # ------------------------------------------------------------------ umpan balik
    def _check_analyst(self):
        if not self.env.user.has_group('clickerp_ai_native.group_analyst'):
            raise AccessError(self.env._('Hanya analis yang dapat meninjau anomali.'))

    def action_confirm(self):
        self._check_analyst()
        self.write({'state': 'confirmed', 'reviewed_by': self.env.uid, 'reviewed_at': fields.Datetime.now()})
        return True

    def action_false_positive(self):
        """Tandai bukan anomali: bisukan kelompoknya 90 hari dan naikkan ambang jenis ini (belajar)."""
        self._check_analyst()
        today = fields.Date.context_today(self)
        for rec in self:
            if rec.group_key:
                self.env['clickerp.anomaly.mute'].sudo().create({
                    'kind': rec.kind, 'group_key': rec.group_key, 'until': today + timedelta(days=MUTE_DAYS), 'company_id': rec.company_id.id})
        self.write({'state': 'false_positive', 'reviewed_by': self.env.uid, 'reviewed_at': fields.Datetime.now()})
        return True

    def action_reopen(self):
        self._check_analyst()
        self.write({'state': 'open', 'reviewed_by': False, 'reviewed_at': False})
        return True

    def action_open_record(self):
        self.ensure_one()
        if not self.res_model or self.res_model not in self.env:
            raise UserError(self.env._('Rekaman sumber tidak tersedia.'))
        return {'type': 'ir.actions.act_window', 'res_model': self.res_model, 'res_id': self.res_id, 'view_mode': 'form'}

    def action_ask_ai(self):
        self.ensure_one()
        prompt = self.env._('Jelaskan anomali ini dan rekomendasikan tindakan: %(n)s. Rekaman: %(m)s id %(i)s.',
                            n=self.name, m=self.res_model, i=self.res_id)
        return {'type': 'ir.actions.client', 'tag': 'clickerp_ai.ask', 'target': 'new', 'params': {'prompt': prompt}}

    # ------------------------------------------------------------------ ambang yang belajar
    @api.model
    def _threshold(self, kind):
        icp = self.env['ir.config_parameter'].sudo()
        base = float(icp.get_str('clickerp_ai_native.z_threshold') or DEFAULT_Z)
        since = fields.Datetime.now() - timedelta(days=MUTE_DAYS)
        fp = self.sudo().search_count([('kind', '=', kind), ('state', '=', 'false_positive'), ('reviewed_at', '>=', since)])
        confirmed = self.sudo().search_count([('kind', '=', kind), ('state', '=', 'confirmed'), ('reviewed_at', '>=', since)])
        boost = min(0.25 * max(fp - confirmed, 0), MAX_THRESHOLD_BOOST)
        return base + boost

    @api.model
    def _muted(self, kind):
        today = fields.Date.context_today(self)
        return set(self.env['clickerp.anomaly.mute'].sudo().search([('kind', '=', kind), ('until', '>=', today)]).mapped('group_key'))

    # ------------------------------------------------------------------ pemindaian
    @api.model
    def _recent_days(self):
        return int(self.env['ir.config_parameter'].sudo().get_str('clickerp_ai_native.recent_days') or 30)

    @api.model
    def _cron_scan(self):
        return self.run_scan()

    @api.model
    def run_scan(self):
        """Jalankan semua detektor; mengembalikan jumlah anomali baru."""
        env = self.sudo()
        new = 0
        for kind, _label in KINDS:
            detector = getattr(env, f'_detect_{kind}', None)
            if not detector:
                continue
            try:
                with self.env.cr.savepoint():
                    new += env._store(kind, detector())
            except Exception:  # pylint: disable=broad-except
                _logger.exception('Detektor anomali %s gagal', kind)
        return new

    @api.model
    def _store(self, kind, candidates):
        muted = self._muted(kind)
        created = 0
        for c in candidates:
            if c.get('group_key') in muted:
                continue
            existing = self.search([('key', '=', c['key']), ('company_id', '=', c['company_id'])], limit=1)
            if existing:
                continue
            self.create({'kind': kind, **c})
            created += 1
        return created

    # ---- detektor (setiap detektor memakai riwayat SEBELUM tanggal rekaman yang diuji)
    @api.model
    def _detect_bill_amount(self):
        today = fields.Date.context_today(self)
        z_limit = self._threshold('bill_amount')
        recent_from = today - timedelta(days=self._recent_days())
        bills = self.env['account.move'].search([
            ('move_type', '=', 'in_invoice'), ('state', '=', 'posted'), ('invoice_date', '>=', today - timedelta(days=500))],
            order='invoice_date, id')
        by_partner = defaultdict(list)
        for b in bills:
            by_partner[(b.partner_id.id, b.company_id.id)].append(b)
        out = []
        for (pid, cid), rows in by_partner.items():
            for i, bill in enumerate(rows):
                if bill.invoice_date < recent_from:
                    continue
                history = [abs(x.amount_total_signed) for x in rows[max(0, i - 24):i]]
                actual = abs(bill.amount_total_signed)
                z = stats.robust_z(actual, history)
                if z is not None and z >= z_limit and actual > stats.median(history) * 1.2:
                    exp = stats.median(history)
                    out.append({
                        'name': self.env._('Tagihan %(b)s dari %(p)s jauh di atas kebiasaan', b=bill.name, p=bill.partner_id.display_name),
                        'key': f'bill_amount:{bill.id}', 'res_model': 'account.move', 'res_id': bill.id, 'partner_id': pid or False,
                        'score': round(z, 2), 'expected': exp, 'actual': actual, 'company_id': cid, 'group_key': f'partner:{pid}',
                        'explanation': self.env._('Nilai %(a).0f vs median %(e).0f dari %(n)s tagihan sebelumnya.', a=actual, e=exp, n=len(history))})
        return out

    @api.model
    def _detect_purchase_price(self):
        today = fields.Date.context_today(self)
        z_limit = self._threshold('purchase_price')
        recent_from = fields.Datetime.to_datetime(today - timedelta(days=self._recent_days()))
        lines = self.env['purchase.order.line'].search([
            ('order_id.state', 'in', ('purchase', 'done')), ('display_type', '=', False), ('price_unit', '>', 0),
            ('order_id.date_order', '>=', fields.Datetime.to_datetime(today - timedelta(days=500)))], order='id')
        lines = lines.sorted(key=lambda l: (l.order_id.date_order, l.id))
        by_product = defaultdict(list)
        for ln in lines:
            by_product[(ln.product_id.id, ln.currency_id.id)].append(ln)
        out = []
        for (prod, _cur), rows in by_product.items():
            for i, ln in enumerate(rows):
                if ln.order_id.date_order < recent_from:
                    continue
                history = [x.price_unit for x in rows[max(0, i - 20):i]]
                z = stats.robust_z(ln.price_unit, history)
                med = stats.median(history) if history else 0
                if z is not None and z >= z_limit and med and ln.price_unit >= med * 1.1:
                    out.append({
                        'name': self.env._('Harga beli %(p)s di %(o)s naik %(pct).0f%% dari kebiasaan', p=ln.product_id.display_name, o=ln.order_id.name,
                                           pct=(ln.price_unit / med - 1) * 100),
                        'key': f'purchase_price:{ln.id}', 'res_model': 'purchase.order', 'res_id': ln.order_id.id,
                        'partner_id': ln.order_id.partner_id.id, 'score': round(z, 2), 'expected': med, 'actual': ln.price_unit,
                        'company_id': ln.company_id.id, 'group_key': f'product:{prod}',
                        'explanation': self.env._('Harga %(a).2f vs median %(e).2f dari %(n)s pembelian sebelumnya.', a=ln.price_unit, e=med, n=len(history))})
        return out

    @api.model
    def _detect_sale_discount(self):
        today = fields.Date.context_today(self)
        z_limit = self._threshold('sale_discount')
        recent_from = fields.Datetime.to_datetime(today - timedelta(days=self._recent_days()))
        lines = self.env['sale.order.line'].search([
            ('order_id.state', 'in', ('sale', 'done')), ('display_type', '=', False),
            ('order_id.date_order', '>=', fields.Datetime.to_datetime(today - timedelta(days=500)))])
        lines = lines.sorted(key=lambda l: (l.order_id.date_order, l.id))
        by_product = defaultdict(list)
        for ln in lines:
            by_product[ln.product_id.id].append(ln)
        out = []
        for prod, rows in by_product.items():
            for i, ln in enumerate(rows):
                if ln.order_id.date_order < recent_from or ln.discount < 5:
                    continue
                history = [x.discount for x in rows[max(0, i - 30):i]]
                z = stats.robust_z(ln.discount, history)
                if z is not None and z >= z_limit:
                    med = stats.median(history)
                    out.append({
                        'name': self.env._('Diskon %(d).0f%% pada %(p)s di %(o)s di luar kebiasaan', d=ln.discount, p=ln.product_id.display_name, o=ln.order_id.name),
                        'key': f'sale_discount:{ln.id}', 'res_model': 'sale.order', 'res_id': ln.order_id.id,
                        'partner_id': ln.order_id.partner_id.id, 'score': round(z, 2), 'expected': med, 'actual': ln.discount,
                        'company_id': ln.company_id.id, 'group_key': f'product:{prod}',
                        'explanation': self.env._('Diskon %(a).1f%% vs median %(e).1f%% dari %(n)s baris sebelumnya.', a=ln.discount, e=med, n=len(history))})
        return out

    @api.model
    def _detect_expense_spike(self):
        today = fields.Date.context_today(self)
        z_limit = self._threshold('expense_spike')
        first_this = today.replace(day=1)
        last_month = (first_this - timedelta(days=1)).replace(day=1)
        rows = self.env['account.move.line']._read_group(
            [('parent_state', '=', 'posted'), ('account_id.account_type', 'in', ('expense', 'expense_direct_cost')),
             ('date', '>=', first_this - timedelta(days=400)), ('date', '<', first_this)],
            ['account_id', 'company_id', 'date:month'], ['balance:sum'])
        series = defaultdict(dict)
        for account, company, month, total in rows:
            series[(account.id, company.id)][fields.Date.to_date(month)] = total
        out = []
        for (acc, cid), data in series.items():
            if last_month not in data:
                continue
            history = [v for m, v in sorted(data.items()) if m < last_month][-12:]
            actual = data[last_month]
            z = stats.robust_z(actual, history)
            med = stats.median(history) if history else 0
            if z is not None and z >= z_limit and med > 0 and actual >= med * 1.3:
                account = self.env['account.account'].browse(acc)
                out.append({
                    'name': self.env._('Beban %(a)s bulan %(m)s melonjak %(pct).0f%%', a=account.display_name, m=format_date(self.env, last_month, date_format='MMMM yyyy'),
                                       pct=(actual / med - 1) * 100),
                    'key': f'expense_spike:{acc}:{last_month}', 'res_model': 'account.account', 'res_id': acc, 'score': round(z, 2),
                    'expected': med, 'actual': actual, 'company_id': cid, 'group_key': f'account:{acc}',
                    'explanation': self.env._('Total %(a)s dibanding median %(e)s dari %(n)s bulan sebelumnya.', a=formatLang(self.env, actual, digits=0), e=formatLang(self.env, med, digits=0), n=len(history))})
        return out

    @api.model
    def _detect_duplicate_bill(self):
        today = fields.Date.context_today(self)
        bills = self.env['account.move'].search([
            ('move_type', '=', 'in_invoice'), ('state', '=', 'posted'), ('invoice_date', '>=', today - timedelta(days=self._recent_days() + 7))],
            order='invoice_date, id')
        seen = {}
        out = []
        for b in bills:
            key = (b.partner_id.id, b.company_id.id, round(b.amount_total, 2))
            prev = seen.get(key)
            if prev and abs((b.invoice_date - prev.invoice_date).days) <= 7:
                out.append({
                    'name': self.env._('Tagihan %(b)s mirip %(p)s (mitra dan nilai sama)', b=b.name, p=prev.name),
                    'key': f'duplicate_bill:{b.id}', 'res_model': 'account.move', 'res_id': b.id, 'partner_id': b.partner_id.id,
                    'score': 10.0, 'expected': 0.0, 'actual': b.amount_total, 'company_id': b.company_id.id, 'group_key': f'partner:{b.partner_id.id}',
                    'explanation': self.env._('Mitra, nilai, dan jarak tanggal ≤ 7 hari sama dengan %s.', prev.name)})
            seen[key] = b
        return out
