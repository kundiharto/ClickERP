"""Satu mesin masa berlaku (Spec §2–§4).

`valid_from` inklusif, `valid_until` eksklusif, UTC. Status selalu dihitung dari waktu; kolom `status` hanya cache untuk filter."""
import logging
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import format_date

from .util import (internal, is_internal, local_end_of_day_inclusive, local_start_of_day, pi_timezone, utc_to_local)

_logger = logging.getLogger(__name__)

KINDS = [('supplier_quotation', 'Kutipan Pemasok'), ('purchase_cost', 'Biaya Beli'), ('selling_price', 'Harga Jual'),
         ('product_offer', 'Penawaran Produk'), ('document', 'Dokumen / Sertifikat'), ('availability', 'Ketersediaan Stok'),
         ('lead_time', 'Waktu Kirim / Mulai Layanan'), ('special_terms', 'Ketentuan Khusus')]
STATUSES = [('scheduled', 'Belum Mulai'), ('valid', 'Berlaku'), ('expiring', 'Segera Berakhir'), ('expired', 'Berakhir'),
            ('revoked', 'Dicabut'), ('renewed', 'Diperbarui')]
DEFAULT_SCHEDULE = '30,14,7,1'
# Jenis non-harga: boleh dikonfirmasi/diperbarui tanpa versi penawaran baru (Spec §8). Harga selalu lewat versi baru.
RENEWABLE = ('availability', 'lead_time', 'document')


def parse_schedule(text):
    try:
        days = sorted({int(x) for x in (text or DEFAULT_SCHEDULE).split(',') if x.strip()}, reverse=True)
    except ValueError:
        return [30, 14, 7, 1]
    return [d for d in days if d > 0]


def status_at(valid_from, valid_until, at, reminder_days=30):
    """Fungsi murni: status berdasarkan waktu saja."""
    if at < valid_from:
        return 'scheduled'
    if at >= valid_until:
        return 'expired'
    if valid_until - at <= timedelta(days=reminder_days):
        return 'expiring'
    return 'valid'


class Validity(models.Model):
    _name = 'pi.validity'
    _description = 'Masa Berlaku'
    _order = 'valid_until, id'

    kind = fields.Selection(KINDS, 'Jenis', required=True, index=True)
    target_model = fields.Char('Model Objek', required=True, index=True, readonly=True)
    target_id = fields.Many2oneReference('Objek', model_field='target_model', required=True, index=True, readonly=True)
    target_name = fields.Char('Berlaku untuk', compute='_compute_target_name')
    product_tmpl_id = fields.Many2one('product.template', 'Produk', compute='_compute_product', store=True, index=True)
    valid_from = fields.Datetime('Berlaku Mulai (UTC)', default=lambda s: s.env.cr.now())
    valid_until = fields.Datetime('Berakhir Sebelum (UTC)', help='Batas eksklusif: tepat pada waktu ini data sudah tidak berlaku.')
    start_date = fields.Date('Mulai Tanggal', compute='_compute_dates', inverse='_inverse_start_date')
    end_date = fields.Date('Berlaku Sampai', compute='_compute_dates', inverse='_inverse_end_date',
                           help='Mode "Akhir hari": berlaku sampai pukul 23:59 tanggal ini menurut zona waktu perusahaan.')
    end_mode = fields.Selection([('end_of_day_inclusive', 'Akhir hari (inklusif)'), ('exact', 'Jam tertentu')],
                                'Cara Berakhir', default='end_of_day_inclusive', required=True,
                                help='Akhir hari: isi tanggal saja. Jam tertentu: untuk promo yang berakhir pada jam tertentu.')
    period_label = fields.Char('Periode', compute='_compute_period_label')
    source = fields.Char('Sumber', help='Dari mana masa berlaku ini berasal, mis. "Kutipan pemasok Q-123".')
    status = fields.Selection(STATUSES, 'Status', readonly=True, default='valid', index=True)
    renewal_rule = fields.Selection([('manual', 'Manual'), ('task', 'Buat tugas saat akan berakhir')], 'Cara Perpanjangan',
                                    default='task', required=True)
    responsible_id = fields.Many2one('res.users', 'Penanggung Jawab', domain=[('share', '=', False)])
    reminder_schedule = fields.Char('Pengingat (hari sebelum)', default=DEFAULT_SCHEDULE,
                                    help='Daftar hari dipisah koma, mis. 30,14,7,1.')
    reminded = fields.Char(readonly=True, copy=False)
    expired_notified = fields.Boolean(readonly=True, copy=False)
    is_current = fields.Boolean('Catatan Aktif', default=True, readonly=True, copy=False)
    superseded_by_id = fields.Many2one('pi.validity', 'Digantikan Oleh', readonly=True, copy=False)
    revoked_at = fields.Datetime('Dicabut Pada', readonly=True, copy=False)
    revoke_reason = fields.Char('Alasan Pencabutan', readonly=True, copy=False)
    company_id = fields.Many2one('res.company', 'Perusahaan', default=lambda s: s.env.company, readonly=True)

    _current_unique = models.UniqueIndex('(target_model, target_id, kind) WHERE is_current',
                                         'Sudah ada masa berlaku aktif sejenis untuk objek ini. Gunakan "Perbarui" pada catatan lama.')

    # ------------------------------------------------------------------ compute
    @api.depends('target_model', 'target_id')
    def _compute_target_name(self):
        for rec in self:
            target = rec._target()
            rec.target_name = target.sudo().display_name if target else False

    @api.depends('target_model', 'target_id')
    def _compute_product(self):
        for rec in self:
            target = rec._target()
            product = False
            if target:
                target = target.sudo()
                if target._name == 'product.template':
                    product = target
                elif 'product_tmpl_id' in target._fields:
                    product = target.product_tmpl_id
                elif target._name == 'clickerp.documents.document' and target.res_model == 'product.template':
                    product = self.env['product.template'].browse(target.res_id).exists()
            rec.product_tmpl_id = product

    def _target(self):
        self.ensure_one()
        if self.target_model and self.target_model in self.env and self.target_id:
            return self.env[self.target_model].browse(self.target_id).exists()
        return None

    @api.depends('valid_from', 'valid_until', 'end_mode')
    def _compute_dates(self):
        for rec in self:
            tz = pi_timezone(self.env, rec.company_id)
            rec.start_date = utc_to_local(rec.valid_from, tz).date() if rec.valid_from else False
            rec.end_date = utc_to_local(rec.valid_until - timedelta(seconds=1), tz).date() if rec.valid_until else False

    def _inverse_start_date(self):
        for rec in self:
            if rec.start_date:
                rec.valid_from = local_start_of_day(rec.start_date, pi_timezone(self.env, rec.company_id))

    def _inverse_end_date(self):
        for rec in self:
            if rec.end_date and rec.end_mode == 'end_of_day_inclusive':
                rec.valid_until = local_end_of_day_inclusive(rec.end_date, pi_timezone(self.env, rec.company_id))

    @api.depends('valid_from', 'valid_until', 'end_mode')
    def _compute_period_label(self):
        for rec in self:
            if not rec.valid_until:
                rec.period_label = False
                continue
            tz = pi_timezone(self.env, rec.company_id)
            last = utc_to_local(rec.valid_until - timedelta(seconds=1 if rec.end_mode == 'end_of_day_inclusive' else 0), tz)
            time = '23:59' if rec.end_mode == 'end_of_day_inclusive' else last.strftime('%H:%M')
            rec.period_label = 'sampai %s %s %s' % (format_date(self.env, last.date(), date_format='d MMM yyyy'), time, last.tzname())

    # ------------------------------------------------------------------ CRUD & kunci
    def _locked_target(self, target_model, target_id, kind=None):
        """Masa berlaku harga milik versi penawaran yang sudah diajukan tidak dapat diubah.
        Jenis non-harga boleh ditambahkan sebagai catatan baru (konfirmasi stok/waktu kirim)."""
        if target_model != 'pi.offer.version' or not target_id or kind in RENEWABLE:
            return False
        version = self.env['pi.offer.version'].sudo().browse(target_id).exists()
        return bool(version) and version.state != 'draft'

    def _check_unlocked(self):
        if is_internal(self.env):
            return
        for rec in self:
            if self._locked_target(rec.target_model, rec.target_id):  # ubah/hapus selalu terkunci, apa pun jenisnya
                raise UserError(self.env._('Masa berlaku versi penawaran yang sudah diajukan tidak dapat diubah. '
                                           'Buat versi penawaran baru dari penawaran tersebut.'))

    def _convert_date_vals(self, vals, company):
        tz = pi_timezone(self.env, company)
        start, end = vals.pop('start_date', None), vals.pop('end_date', None)
        if start:
            vals['valid_from'] = local_start_of_day(fields.Date.to_date(start), tz)
        if end and vals.get('end_mode', 'end_of_day_inclusive') == 'end_of_day_inclusive':
            vals['valid_until'] = local_end_of_day_inclusive(fields.Date.to_date(end), tz)
        return vals

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            company = self.env['res.company'].browse(vals.get('company_id') or self.env.company.id)
            self._convert_date_vals(vals, company)
            if not is_internal(self.env):
                for protected in ('status', 'reminded', 'expired_notified', 'is_current', 'superseded_by_id', 'revoked_at', 'revoke_reason'):
                    vals.pop(protected, None)
                if self._locked_target(vals.get('target_model') or self.env.context.get('default_target_model'),
                                       vals.get('target_id') or self.env.context.get('default_target_id'), vals.get('kind')):
                    raise UserError(self.env._('Versi penawaran ini sudah diajukan; masa berlakunya terkunci. Buat versi baru.'))
        records = super().create(vals_list)
        records._sync_status()
        return records

    def write(self, vals):
        self._check_unlocked()
        if not is_internal(self.env):
            protected = {'status', 'reminded', 'expired_notified', 'is_current', 'superseded_by_id', 'revoked_at', 'revoke_reason'}
            if protected & set(vals):
                raise AccessError(self.env._('Kolom sistem pada masa berlaku hanya diubah lewat tombol "Cabut" atau "Perbarui".'))
        if len(self) == 1:
            vals = self._convert_date_vals(dict(vals), self.company_id)
        res = super().write(vals)
        if {'valid_from', 'valid_until', 'reminder_schedule'} & set(vals):
            internal(self).write({'reminded': False, 'expired_notified': False})
            self._sync_status()
        return res

    def unlink(self):
        self._check_unlocked()
        return super().unlink()

    @api.constrains('valid_from', 'valid_until')
    def _check_period(self):
        for rec in self:
            if not rec.valid_until or not rec.valid_from:
                raise ValidationError(self.env._('Isi tanggal mulai dan tanggal "Berlaku Sampai".'))
            if rec.valid_until <= rec.valid_from:
                raise ValidationError(self.env._('Tanggal berakhir harus setelah tanggal mulai.'))

    # ------------------------------------------------------------------ status
    def _status_at(self, at):
        self.ensure_one()
        if self.revoked_at and at >= self.revoked_at:
            return 'revoked'
        if not self.is_current:
            return 'renewed'
        days = parse_schedule(self.reminder_schedule)
        return status_at(self.valid_from, self.valid_until, at, days[0] if days else 30)

    def _is_usable(self, at):
        return self._status_at(at) in ('valid', 'expiring')

    def _sync_status(self, at=None):
        at = at or self.env.cr.now()
        for rec in self:
            status = rec._status_at(at)
            if rec.status != status:
                internal(rec.sudo()).write({'status': status})

    # ------------------------------------------------------------------ tindakan
    def action_revoke(self):
        """Cabut lebih awal (mis. pemasok menarik kutipan)."""
        self.check_access('write')
        if not (self.env.user.has_group('clickerp_pi_core.group_pi_pricing_approver')
                or self.env.user.has_group('clickerp_pi_core.group_pi_purchasing')):
            raise AccessError(self.env._('Hanya Purchasing atau Penyetuju Harga yang dapat mencabut masa berlaku.'))
        for rec in self:
            if rec.revoked_at:
                raise UserError(self.env._('Sudah dicabut.'))
            internal(rec.sudo()).write({'revoked_at': self.env.cr.now(),
                                        'revoke_reason': self.env.context.get('revoke_reason') or self.env._('Dicabut oleh %s', self.env.user.name)})
            rec._sync_status()
            self.env['pi.decision']._log('validity', rec, 'revoked', self.env._('Masa berlaku %s dicabut', rec.display_name))
            self.env['clickerp.domain.event']._emit('pi.validity.expired', rec, {'validity_id': rec.id, 'revoked': True},
                                                    key=f'pi.validity.expired:pi.validity:{rec.id}')
        self._refresh_products()
        return True

    def _renew(self, **vals):
        """Catatan baru menggantikan catatan ini (rantai perpanjangan)."""
        self.ensure_one()
        if self.kind not in RENEWABLE:
            self._check_unlocked()
        internal(self.sudo()).write({'is_current': False, 'status': 'renewed'})
        self.sudo().flush_recordset()
        new = self.create({'kind': self.kind, 'target_model': self.target_model, 'target_id': self.target_id,
                           'source': self.source, 'responsible_id': self.responsible_id.id, 'end_mode': self.end_mode,
                           'reminder_schedule': self.reminder_schedule, 'company_id': self.company_id.id, **vals})
        internal(self.sudo()).write({'superseded_by_id': new.id})
        return new

    def action_open_renew(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Perbarui Masa Berlaku'), 'res_model': 'pi.validity.renew',
                'view_mode': 'form', 'target': 'new', 'context': {'default_validity_id': self.id}}

    def _refresh_products(self):
        self.sudo().product_tmpl_id._pi_refresh_eligibility()

    @api.depends('kind', 'target_model', 'target_id')
    def _compute_display_name(self):
        labels = dict(KINDS)
        for rec in self:
            rec.display_name = f'{labels.get(rec.kind, rec.kind)} — {rec.target_name or ""}'

    # ------------------------------------------------------------------ cron
    @api.model
    def _cron_tick(self, at=None):
        """Selaraskan cache status, terbitkan pengingat H-30/14/7/1 dan peristiwa berakhir, aktifkan/kedaluwarsakan versi.
        Penegakan kelayakan TIDAK bergantung pada cron ini."""
        now = at or self.env.cr.now()
        Event = self.env['clickerp.domain.event']
        horizon = now + timedelta(days=400)
        records = self.sudo().search([('is_current', '=', True), ('revoked_at', '=', False),
                                      '|', ('expired_notified', '=', False), ('valid_until', '>', now)])
        touched = self.browse()
        for rec in records.filtered(lambda r: r.valid_until <= horizon or r.status != 'valid'):
            try:
                with self.env.cr.savepoint():
                    status = rec._status_at(now)
                    if status != rec.status:
                        internal(rec).write({'status': status})
                        touched |= rec
                    if status == 'expired':
                        if not rec.expired_notified:
                            Event._emit('pi.validity.expired', rec, {'validity_id': rec.id},
                                        key=f'pi.validity.expired:pi.validity:{rec.id}')
                            internal(rec).write({'expired_notified': True})
                            touched |= rec
                    elif status != 'scheduled':
                        left = rec.valid_until - now
                        crossed = [d for d in parse_schedule(rec.reminder_schedule) if left <= timedelta(days=d)]
                        sent = {int(x) for x in (rec.reminded or '').split(',') if x}
                        new = [d for d in crossed if d not in sent]
                        if new:
                            threshold = min(new)
                            Event._emit('pi.validity.expiring', rec, {'validity_id': rec.id, 'days': threshold},
                                        key=f'pi.validity.expiring:pi.validity:{rec.id}:{threshold}:{fields.Datetime.to_string(rec.valid_until)}')
                            internal(rec).write({'reminded': ','.join(str(d) for d in sorted(sent | set(crossed)))})
            except Exception:  # noqa: BLE001
                _logger.exception('Pemeriksaan masa berlaku %s gagal', rec.id)
        self.env['pi.offer.version']._sync_lifecycle(now)
        touched._refresh_products()
        Event._cron_process()


class ValidityRenew(models.TransientModel):
    _name = 'pi.validity.renew'
    _description = 'Perbarui Masa Berlaku'

    validity_id = fields.Many2one('pi.validity', 'Catatan', required=True, readonly=True)
    end_date = fields.Date('Berlaku Sampai (baru)', required=True)
    source = fields.Char('Sumber', help='Mis. nomor konfirmasi pemasok.')

    def action_renew(self):
        self.ensure_one()
        old = self.validity_id
        old.check_access('write')
        if old.kind not in RENEWABLE:
            raise UserError(self.env._('Harga dan penawaran tidak boleh diperpanjang langsung. Buat revisi versi penawaran.'))
        if old.revoked_at or not old.is_current:
            raise UserError(self.env._('Hanya catatan aktif yang dapat diperbarui.'))
        tz = pi_timezone(self.env, old.company_id)
        new = old._renew(valid_from=self.env.cr.now(), valid_until=local_end_of_day_inclusive(self.end_date, tz),
                         end_mode='end_of_day_inclusive', **({'source': self.source} if self.source else {}))
        new._refresh_products()
        return {'type': 'ir.actions.act_window_close'}
