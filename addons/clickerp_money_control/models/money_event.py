"""Jejak kejadian uang masuk dan pengembalian: hanya bertambah, dan setiap catatan mengunci catatan sebelumnya lewat hash.

Pemilik database tetap bisa mematikan pemicunya lalu menulis ulang seluruh rantai. Karena itu hash terakhir dapat dikirim setiap hari ke luar
database; perubahan sesudahnya ketahuan dari perbandingannya. Rancangan ini mendeteksi perubahan, bukan membuatnya mustahil."""
import hashlib
import json

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

ACTIONS = [
    ('case_opened', 'Kasus dibuka'), ('assigned', 'Penanggung jawab atau tenggat diubah'), ('investigating', 'Mulai diselidiki'), ('asked', 'Ditanyakan'),
    ('answered', 'Dijawab'), ('owner_confirmed', 'Pemilik dikonfirmasi'), ('owner_cleared', 'Pemilik dibatalkan'), ('matched', 'Dicocokkan dari kasus'),
    ('booked', 'Dibukukan'), ('parked', 'Dipindahkan ke dana belum teridentifikasi'), ('disputed', 'Disengketakan'), ('dispute_ended', 'Sengketa selesai'),
    ('income_without_invoice', 'Dicatat sebagai pendapatan tanpa faktur'), ('line_deleted', 'Mutasi dihapus'), ('setup', 'Pengaturan diubah'),
    ('contact_added', 'Kontak portal diundang'), ('contact_waiting', 'Alamat baru menunggu dibenarkan'), ('contact_confirmed', 'Alamat baru dibenarkan'), ('contact_revoked', 'Kontak portal dicabut'),
    ('contact_scope', 'Jangkauan kontak diubah'), ('otp_sent', 'Kode verifikasi dikirim'), ('otp_unsent', 'Kode verifikasi gagal dikirim'), ('otp_failed', 'Kode verifikasi salah'),
    ('otp_locked', 'Kode verifikasi terkunci'), ('refund_submitted', 'Pengajuan dikirim'), ('refund_verified', 'Identitas dan berkas beres'), ('refund_completed', 'Pengajuan dilengkapi'),
    ('refund_revise', 'Diminta dilengkapi'), ('refund_message', 'Pesan ke pelanggan'), ('refund_linked', 'Uangnya dihubungkan'), ('refund_rejected', 'Pengajuan ditolak'),
    ('refund_cancelled', 'Pengajuan dibatalkan'), ('account_opened', 'Nomor rekening dibuka'), ('evidence_added', 'Berkas ditambahkan petugas'), ('evidence_opened', 'Berkas dibuka'), ('evidence_accepted', 'Berkas diterima'),
    ('evidence_refused', 'Berkas ditolak'), ('evidence_purged', 'Isi berkas dihapus'),
    ('refund_created', 'Pengajuan dibuatkan petugas'), ('manual_verified', 'Pelanggan dipastikan petugas'), ('amount_changed', 'Nominal diubah'), ('approval_requested', 'Persetujuan diminta'),
    ('approval_granted', 'Disetujui'), ('approval_refused', 'Ditolak penyetuju'), ('approval_withdrawn', 'Persetujuan ditarik'), ('approval_escalated', 'Diteruskan ke atasan penyetuju'),
    ('rule_changed', 'Aturan persetujuan diubah'),
    ('refund_paying', 'Mulai dibayar'), ('refund_paid', 'Dibayar'), ('refund_failed', 'Pembayaran gagal'), ('refund_matched', 'Cocok dengan mutasi bank'), ('refund_mismatch', 'Selisih dengan mutasi bank'),
    ('refund_unmatched', 'Pencocokan dibatalkan'), ('refund_received', 'Diterima pelanggan'), ('refund_not_received', 'Belum diterima pelanggan'), ('outside_request', 'Uang keluar di luar pengajuan'),
    ('bank_return', 'Dikembalikan lewat bank pengirim'), ('refund_late', 'Lewat tenggat')]


def _digest(previous, payload):
    return hashlib.sha256(f'{previous}\n{payload}'.encode()).hexdigest()


class MoneyEvent(models.Model):
    _name = 'clickerp.money.event'
    _description = 'Jejak Uang Masuk'
    _order = 'id desc'
    _rec_name = 'summary'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, ondelete='restrict')
    sequence = fields.Integer('Urutan', required=True, readonly=True)
    happened_at = fields.Datetime('Waktu', required=True, readonly=True)
    user_id = fields.Many2one('res.users', 'Pelaku', required=True, readonly=True, ondelete='restrict')
    action = fields.Selection(ACTIONS, 'Kejadian', required=True, readonly=True)
    res_model = fields.Char('Model', readonly=True)
    res_id = fields.Many2oneReference('Dokumen', model_field='res_model', readonly=True)
    document = fields.Char('Nomor', readonly=True)
    summary = fields.Char('Uraian', readonly=True)
    payload = fields.Text('Isi yang Dikunci', required=True, readonly=True)
    previous_hash = fields.Char('Hash Sebelumnya', readonly=True)
    hash = fields.Char('Hash', required=True, readonly=True)

    _once = models.Constraint('unique(company_id, sequence)', 'Urutan jejak ini sudah terpakai.')
    _document_idx = models.Index('(res_model, res_id)')

    def init(self):
        self.env.cr.execute("""
            CREATE OR REPLACE FUNCTION clickerp_money_event_guard() RETURNS trigger AS $$
            BEGIN RAISE EXCEPTION 'Jejak uang masuk hanya bertambah' USING ERRCODE = 'check_violation'; END $$ LANGUAGE plpgsql;
            DROP TRIGGER IF EXISTS clickerp_money_event_append_only ON clickerp_money_event;
            CREATE TRIGGER clickerp_money_event_append_only BEFORE UPDATE OR DELETE ON clickerp_money_event FOR EACH ROW EXECUTE FUNCTION clickerp_money_event_guard();
            DROP TRIGGER IF EXISTS clickerp_money_event_no_truncate ON clickerp_money_event;
            CREATE TRIGGER clickerp_money_event_no_truncate BEFORE TRUNCATE ON clickerp_money_event FOR EACH STATEMENT EXECUTE FUNCTION clickerp_money_event_guard()""")

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError(self.env._('Jejak kejadian hanya ditulis oleh sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        raise UserError(self.env._('Jejak kejadian tidak dapat diubah.'))

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._('Jejak kejadian tidak dapat dihapus.'))

    @api.model
    def _record(self, record, action, summary, company=None, **details):
        """Catat satu kejadian. Baris kepala rantai diperbarui lebih dulu, jadi dua kejadian bersamaan tidak bisa memakai urutan yang sama."""
        company = company or record.company_id
        self.env.cr.execute("""
            INSERT INTO clickerp_money_chain (company_id, last_sequence, last_hash) VALUES (%s, 1, '')
            ON CONFLICT (company_id) DO UPDATE SET last_sequence = clickerp_money_chain.last_sequence + 1 RETURNING last_sequence, last_hash""", [company.id])
        sequence, previous = self.env.cr.fetchone()
        now = fields.Datetime.now()
        values = {'company_id': company.id, 'sequence': sequence, 'user_id': self.env.uid, 'action': action, 'res_model': record._name, 'res_id': record.id or 0,
                  'document': record.sudo().display_name or '', 'summary': summary}
        payload = json.dumps({**values, 'happened_at': fields.Datetime.to_string(now), 'details': details}, sort_keys=True, ensure_ascii=False, default=str)
        event = self.sudo().create({**values, 'happened_at': now, 'payload': payload, 'previous_hash': previous, 'hash': _digest(previous, payload)})
        self.env.cr.execute('UPDATE clickerp_money_chain SET last_hash = %s WHERE company_id = %s', [event.hash, company.id])
        return event

    # ------------------------------------------------------------------ pemeriksaan
    @api.model
    def _verify(self, company):
        """Uraian kerusakan pertama, atau '' bila seluruh rantai utuh."""
        self.env.cr.execute('SELECT last_sequence, last_hash FROM clickerp_money_chain WHERE company_id = %s', [company.id])
        last_sequence, last_hash = self.env.cr.fetchone() or (0, '')
        self.flush_model()
        self.env.cr.execute("""SELECT sequence, user_id, action, res_model, res_id, document, summary, happened_at, payload, previous_hash, hash
                                 FROM clickerp_money_event WHERE company_id = %s ORDER BY sequence""", [company.id])
        previous, expected = '', 1
        for row in self.env.cr.dictfetchall():
            if row['sequence'] != expected:
                return self.env._('Catatan nomor %s hilang.', expected)
            try:
                locked = json.loads(row['payload'])
            except ValueError:
                locked = {}
            shown = {**{name: row[name] for name in ('sequence', 'user_id', 'action', 'res_model', 'res_id', 'document', 'summary')},
                     'happened_at': fields.Datetime.to_string(row['happened_at'])}
            if row['previous_hash'] != previous or row['hash'] != _digest(previous, row['payload']) or any((locked.get(name) or '') != (value or '') for name, value in shown.items()):
                return self.env._('Isi catatan nomor %s berubah.', expected)
            previous, expected = row['hash'], expected + 1
        if (expected - 1, previous) != (last_sequence, last_hash):
            return self.env._('Catatan terakhir hilang: seharusnya ada %(a)s, yang tersisa %(b)s.', a=last_sequence, b=expected - 1)
        return ''

    def action_verify(self):
        company = self.env.company
        if not self.env.user.has_group('account.group_account_readonly'):
            raise AccessError(self.env._('Pemeriksaan ini untuk Keuangan.'))
        problem = self.sudo()._verify(company)
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'type': 'danger' if problem else 'success', 'sticky': bool(problem), 'title': self.env._('Keutuhan Jejak'),
            'message': problem or self.env._('Semua catatan utuh dan berurutan.')}}

    def action_open_document(self):
        self.ensure_one()
        record = self.env[self.res_model].browse(self.res_id).exists() if self.res_model in self.env else None
        if not record:
            raise UserError(self.env._('Dokumennya sudah tidak ada. Isinya saat itu tersimpan di catatan ini.'))
        return {'type': 'ir.actions.act_window', 'res_model': record._name, 'res_id': record.id, 'view_mode': 'form', 'views': [(False, 'form')]}

    @api.model
    def _cron_verify(self):
        """Tiap malam: periksa rantainya, kabari Manajer Keuangan bila rusak, dan kirim hash terakhir ke luar database bila alamatnya diisi."""
        for company in self.env['res.company'].sudo().search([]):
            problem = self._verify(company)
            if problem:
                managers = self.env['res.users'].sudo().search([('all_group_ids', 'in', self.env.ref('account.group_account_manager').id), ('company_ids', 'in', company.id), ('share', '=', False)])
                self.env['mail.thread'].message_notify(partner_ids=managers.partner_id.ids, subject=self.env._('Jejak uang masuk %s tidak utuh', company.name), body=problem)
                continue
            last = self.sudo().search([('company_id', '=', company.id)], limit=1)
            if last and company.money_anchor_email:
                self.env.ref('clickerp_money_control.mail_template_anchor').clickerp_send(last, company.money_anchor_email)


class MoneyChain(models.Model):
    """Kepala rantai tiap perusahaan. Dibaca dan ditulis lewat SQL oleh `_record`, dan tidak terbuka bagi siapa pun."""
    _name = 'clickerp.money.chain'
    _description = 'Kepala Jejak Uang Masuk'
    _log_access = False

    company_id = fields.Many2one('res.company', required=True, ondelete='restrict')
    last_sequence = fields.Integer(required=True)
    last_hash = fields.Char()

    _company = models.Constraint('unique(company_id)', 'Satu rantai per perusahaan.')
