"""D. Penguncian periode dan snapshot.

Satu laporan terkunci berisi hasil untuk perusahaan, setiap tim, dan setiap sales, dibuat dalam satu transaksi database.
Baris terkunci dijaga pemicu PostgreSQL, jadi perubahan transaksi atau kode lain tidak mengubah angkanya. Koreksi = revisi baru dengan alasan."""
from odoo import api, fields, models
from odoo.addons.clickerp_pi_core.models.util import internal, is_internal
from odoo.addons.clickerp_performance.models.scorecard import STATUS
from odoo.exceptions import AccessError, UserError

from ..lib.periods import KINDS, Period, local_date
from .engine import ENGINE_VERSION

FROZEN = ('company_id', 'kind', 'year', 'part', 'date_from', 'date_to', 'status', 'revision', 'reason', 'locked_at', 'locked_by_id', 'policy', 'policy_version', 'engine_version')


class SalesReport(models.Model):
    _name = 'clickerp.sales.report'
    _description = 'Laporan Penjualan Terkunci'
    _inherit = ['mail.thread']
    _order = 'date_from desc, kind, revision desc'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, default=lambda s: s.env.company, index=True, ondelete='restrict')
    kind = fields.Selection(KINDS, 'Jenis', required=True, readonly=True, default='month')
    year = fields.Integer('Tahun', required=True, readonly=True, aggregator=None)
    part = fields.Integer('Urutan Periode', required=True, readonly=True, default=1, aggregator=None)
    date_from = fields.Date('Mulai', readonly=True)
    date_to = fields.Date('Sampai', readonly=True)
    status = fields.Selection(STATUS, 'Status', default='open_rolling', required=True, readonly=True, tracking=True)
    revision = fields.Integer('Revisi', readonly=True, default=0, aggregator=None)
    reason = fields.Char('Alasan Revisi', tracking=True)
    is_latest = fields.Boolean('Versi Terbaru', compute='_compute_is_latest')
    company_code = fields.Char('Kode Perusahaan', compute='_compute_company_code', readonly=False, store=True, help='Tercetak di nomor laporan. Diisi sekali, lalu diingat.')
    number = fields.Char('Nomor', compute='_compute_number')
    locked_at = fields.Datetime('Dikunci Pada', readonly=True)
    locked_by_id = fields.Many2one('res.users', 'Dikunci Oleh', readonly=True, ondelete='restrict')
    policy = fields.Json(readonly=True)
    policy_version = fields.Integer('Versi Pengaturan', readonly=True, aggregator=None)
    engine_version = fields.Char('Versi Perhitungan', readonly=True)
    snapshot_ids = fields.One2many('clickerp.sales.snapshot', 'report_id', 'Isi Laporan', readonly=True)

    _once = models.UniqueIndex('(company_id, kind, year, part, revision)', 'Laporan periode ini sudah ada.')

    def init(self):
        changed = ' OR '.join(f'NEW.{name}::text IS DISTINCT FROM OLD.{name}::text' for name in FROZEN)
        self.env.cr.execute(f"""
            CREATE OR REPLACE FUNCTION clickerp_sales_report_guard() RETURNS trigger AS $$
            BEGIN
                IF TG_OP = 'DELETE' THEN
                    IF OLD.status = 'closed_locked' THEN RAISE EXCEPTION 'Laporan terkunci tidak dapat dihapus' USING ERRCODE = 'check_violation'; END IF;
                    RETURN OLD;
                END IF;
                IF OLD.status = 'closed_locked' AND ({changed}) THEN RAISE EXCEPTION 'Laporan terkunci tidak dapat diubah' USING ERRCODE = 'check_violation'; END IF;
                RETURN NEW;
            END $$ LANGUAGE plpgsql;
            DROP TRIGGER IF EXISTS clickerp_sales_report_locked ON clickerp_sales_report;
            CREATE TRIGGER clickerp_sales_report_locked BEFORE UPDATE OR DELETE ON clickerp_sales_report FOR EACH ROW EXECUTE FUNCTION clickerp_sales_report_guard()""")  # noqa: S608 - nama kolom dari kode

    # ------------------------------------------------------------------ tampilan
    @api.depends('kind', 'year', 'part', 'revision')
    def _compute_display_name(self):
        for rec in self:
            label = rec._period().label if rec.year else ''
            rec.display_name = self.env._('%(p)s, revisi %(r)s', p=label, r=rec.revision) if rec.revision else label

    @api.depends('kind', 'year', 'part', 'revision', 'status')
    def _compute_is_latest(self):
        for rec in self:
            rec.is_latest = not self.sudo().search_count([*rec._same_period(), ('status', '=', 'closed_locked'), ('revision', '>', rec.revision)], limit=1)

    @api.depends('company_id')
    def _compute_company_code(self):
        for rec in self:
            rec.company_code = rec.company_code or self.env['clickerp.sales.report.policy'].sudo().search([('company_id', '=', rec.company_id.id)], limit=1).company_code

    def _compute_number(self):
        for rec in self:
            rec.number = rec.sudo().snapshot_ids.filtered(lambda s: s.scope_type == 'org').number

    def _period(self):
        self.ensure_one()
        return Period(self.kind, self.year, self.part)

    def _same_period(self):
        self.ensure_one()
        return [('company_id', '=', self.company_id.id), ('kind', '=', self.kind), ('year', '=', self.year), ('part', '=', self.part)]

    @api.model
    def _covers(self, company, start, end):
        """Apakah rentang ini sudah masuk laporan bulanan, kuartal, atau tahunan yang terkunci."""
        return bool(self.search_count([('company_id', '=', company.id), ('status', '=', 'closed_locked'), ('date_from', '<=', end), ('date_to', '>=', start)], limit=1))

    # ------------------------------------------------------------------ penjagaan
    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Laporan dibuat lewat tombol “Kunci Periode”.'))
        return super().create(vals_list)

    def write(self, vals):
        real = {k for k in vals if not k.startswith(('message_', 'activity_'))}
        if real and not is_internal(self.env):
            self._check_lock_right()
            if real - {'reason', 'company_code'} or any(r.status == 'closed_locked' for r in self):
                raise AccessError(self.env._('Laporan terkunci tidak dapat diubah. Buat revisi dengan alasannya.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_open(self):
        if any(r.status == 'closed_locked' for r in self):
            raise UserError(self.env._('Laporan terkunci tidak dapat dihapus.'))

    def _check_lock_right(self):
        self.env['clickerp.sales.report.access']._check_group('lock', self.env._('Anda belum punya hak mengunci periode. Mintalah ke admin.'))

    # ------------------------------------------------------------------ mengunci
    @api.model
    def _prepare(self, period, revise=False):
        """Rancangan laporan untuk periode ini. Rancangan yang belum dikunci dipakai lagi."""
        self._check_lock_right()
        self.env['clickerp.sales.report.access']._check('org')
        company, today = self.env.company, local_date(fields.Datetime.now())
        if today < period.end:
            raise UserError(self.env._('%s belum berakhir. Periode bisa dikunci mulai hari pertama periode berikutnya.', period.label))
        existing = self.sudo().search([('company_id', '=', company.id), ('kind', '=', period.kind), ('year', '=', period.year), ('part', '=', period.number)], order='revision desc')
        if existing[:1].status == 'open_rolling':
            return existing[:1].sudo(False)
        if existing and not revise:
            raise UserError(self.env._('%s sudah dikunci. Pakai “Buat Revisi” bila ada yang perlu dikoreksi.', period.label))
        if revise and not existing:
            raise UserError(self.env._('%s belum pernah dikunci.', period.label))
        return internal(self.sudo()).create({'company_id': company.id, 'kind': period.kind, 'year': period.year, 'part': period.number, 'date_from': period.start, 'date_to': period.last_day,
                                             'revision': existing[:1].revision + 1 if existing else 0}).with_env(self.env)

    def action_lock(self):
        """Hitung dan simpan semua cakupan sekaligus. Gagal di satu cakupan = tidak ada yang tersimpan."""
        self.ensure_one()
        self._check_lock_right()
        self.env['clickerp.sales.report.access']._check('org')
        if self.company_id != self.env.company:
            raise UserError(self.env._('Pindah dulu ke perusahaan %s.', self.company_id.name))
        if hasattr(self, '_approval_check'):
            self._approval_check()
        report = internal(self.sudo())
        policy = self.env['clickerp.sales.report.policy']._for(self.company_id)
        # Mengunci kebijakan juga mengurutkan penguncian bersamaan, sehingga nomor tidak kembar.
        self.env.cr.execute('SELECT id FROM clickerp_sales_report_policy WHERE id = %s FOR UPDATE', [policy.id])
        self.env.cr.execute('SELECT status FROM clickerp_sales_report WHERE id = %s FOR UPDATE', [self.id])
        if self.env.cr.fetchone()[0] == 'closed_locked':
            raise UserError(self.env._('Laporan ini sudah dikunci.'))
        if self.revision and not (self.reason or '').strip():
            raise UserError(self.env._('Isi alasan revisinya dulu.'))
        if '{company_code}' in policy.number_format and not (self.company_code or '').strip():
            raise UserError(self.env._('Isi kode perusahaan untuk nomor laporan dulu. Cukup sekali.'))
        code = (self.company_code or '').strip()
        if code and code != policy.company_code:
            policy.company_code = code
        self._store(report, policy)
        report.write({'status': 'closed_locked', 'locked_at': fields.Datetime.now(), 'locked_by_id': self.env.uid, 'policy': policy._values(), 'policy_version': policy.version, 'engine_version': ENGINE_VERSION})
        self.env['clickerp.sales.report.log']._note('revise' if self.revision else 'lock', f'{self.display_name} · {self.number}' + (f' · {self.reason}' if self.revision else ''), self.company_id)
        return self.action_open_page()

    def _store(self, report, policy):
        builder, period = self.env['clickerp.sales.report.builder'].sudo(), self._period()
        facts = builder._facts(self.company_id, period)
        parts = {('org', False): builder._build(self.company_id, period, 'org', facts=facts)}
        tables = parts['org', False][0]['tables']
        for kind, name in (('team', 'teams'), ('user', 'reps')):
            for row in tables[name]:
                if row['id']:
                    parts[kind, row['id']] = builder._build(self.company_id, period, kind, row['id'], facts=facts)
        numbers = {(s.scope_type, s.team_id.id): s.seq for r in self.sudo().search([*self._same_period(), ('status', '=', 'closed_locked')]) for s in r.snapshot_ids if s.seq}
        self.env.cr.execute('SELECT COALESCE(MAX(s.seq), 0) FROM clickerp_sales_snapshot s JOIN clickerp_sales_report r ON r.id = s.report_id WHERE r.company_id = %s AND r.year = %s', [self.company_id.id, self.year])
        seq, vals_list = self.env.cr.fetchone()[0], []
        for (kind, key), (payload, docs) in sorted(parts.items(), key=lambda kv: (('org', 'team', 'user').index(kv[0][0]), kv[0][1] or 0)):
            payload, secret = builder._split_cost(payload)
            number = mine = False
            if kind != 'user':
                mine = numbers.get((kind, key))
                if not mine:
                    seq += 1
                    mine = seq
                number = policy._number(mine, self.year, self.date_to.month) + (f'-R{self.revision}' if self.revision else '')
            vals_list.append({'report_id': self.id, 'company_id': self.company_id.id, 'scope_type': kind, 'team_id': key if kind == 'team' else False, 'user_id': key if kind == 'user' else False, 'name': payload['scope']['name'],
                              'seq': mine, 'number': number, 'payload': payload, 'cost_payload': secret,
                              'documents': {k: [model, builder.env['clickerp.sales.report.engine']._plain(rows)] for k, (model, rows) in docs.items()}})
        internal(self.env['clickerp.sales.snapshot'].sudo()).create(vals_list)

    # ------------------------------------------------------------------ tombol
    def action_open_page(self):
        self.ensure_one()
        return {'type': 'ir.actions.client', 'tag': 'clickerp_sales_report', 'name': self.display_name, 'params': {'page': 'team', 'scope': 'org', 'kind': self.kind, 'year': self.year, 'number': self.part,
                                                                                                                'report_id': self.id if self.status == 'closed_locked' else False}}

    def action_revise(self):
        self.ensure_one()
        return self._prepare(self._period(), revise=True)._open_form()

    def _open_form(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Kunci Periode'), 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'views': [(False, 'form')]}


class SalesSnapshot(models.Model):
    _name = 'clickerp.sales.snapshot'
    _description = 'Isi Laporan Penjualan Terkunci'
    _order = 'report_id desc, scope_type, id'

    report_id = fields.Many2one('clickerp.sales.report', 'Laporan', required=True, readonly=True, index=True, ondelete='restrict')
    # Kolom biasa, bukan related: kolom turunan ditulis lewat UPDATE kedua, yang ditolak pemicu karena barisnya sudah terkunci.
    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, readonly=True, index=True, ondelete='restrict')
    scope_type = fields.Selection([('org', 'Seluruh Perusahaan'), ('team', 'Tim'), ('user', 'Sales')], 'Untuk', required=True, readonly=True)
    team_id = fields.Many2one('crm.team', 'Tim', readonly=True, ondelete='restrict')
    user_id = fields.Many2one('res.users', 'Sales', readonly=True, ondelete='restrict')
    name = fields.Char('Nama', readonly=True)
    seq = fields.Integer(readonly=True, aggregator=None)
    number = fields.Char('Nomor', readonly=True)
    payload = fields.Json(readonly=True, groups=fields.NO_ACCESS)
    cost_payload = fields.Json(readonly=True, groups=fields.NO_ACCESS)
    documents = fields.Json(readonly=True, groups=fields.NO_ACCESS)

    _number_unique = models.UniqueIndex('(company_id, number) WHERE number IS NOT NULL', 'Nomor laporan sudah dipakai. Sesuaikan format nomornya.')

    def init(self):
        # Isi laporan hanya ada setelah dikunci, jadi setiap perubahan dan penghapusan ditolak PostgreSQL, apa pun jalurnya.
        self.env.cr.execute("""
            CREATE OR REPLACE FUNCTION clickerp_sales_snapshot_guard() RETURNS trigger AS $$
            BEGIN RAISE EXCEPTION 'Isi laporan terkunci tidak dapat diubah' USING ERRCODE = 'check_violation'; END $$ LANGUAGE plpgsql;
            DROP TRIGGER IF EXISTS clickerp_sales_snapshot_locked ON clickerp_sales_snapshot;
            CREATE TRIGGER clickerp_sales_snapshot_locked BEFORE UPDATE OR DELETE ON clickerp_sales_snapshot FOR EACH ROW EXECUTE FUNCTION clickerp_sales_snapshot_guard()""")

    @api.model_create_multi
    def create(self, vals_list):
        if not is_internal(self.env):
            raise AccessError(self.env._('Isi laporan hanya dihitung oleh sistem.'))
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError(self.env._('Laporan terkunci tidak dapat diubah.'))

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise AccessError(self.env._('Laporan terkunci tidak dapat dihapus.'))

    @api.model
    def _latest(self, company, period, scope_type, key=False, report_id=False):
        """Isi laporan terkunci terbaru untuk cakupan ini, atau kosong bila periodenya masih berjalan."""
        reports = self.env['clickerp.sales.report'].sudo().search([('company_id', '=', company.id), ('kind', '=', period.kind), ('year', '=', period.year), ('part', '=', period.number),
                                                                  ('status', '=', 'closed_locked'), *([('id', '=', report_id)] if report_id else [])], order='revision desc', limit=1)
        return reports.snapshot_ids.filtered(lambda s: s.scope_type == scope_type and (scope_type == 'org' or (s.team_id if scope_type == 'team' else s.user_id).id == key))[:1]
