"""Rule Studio: aturan berversi yang disusun dari daftar data dan tindakan yang diizinkan.

Isian di `clickerp.insight.rule` adalah salinan kerja. Mesin hanya membaca `clickerp.insight.rule.version`, yaitu salinan beku yang dibuat saat aturan diaktifkan dan tidak bisa diubah."""
import hashlib
import json
import re
import uuid

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from ..lib import conditions as cond
from ..lib import registry
from ..lib.guard import is_system, system
from .insight_rules import RULES

PLACEHOLDER = re.compile(r'\{([a-z0-9_]+)\}')
WORKING = ('subject', 'trigger', 'schedule_hours', 'event_codes', 'conditions', 'severity', 'title', 'body', 'cause', 'impact', 'expected', 'due_fact', 'cooldown_hours', 'expire_days',
           'dismiss_days', 'max_per_user', 'date_from', 'date_to')
PEOPLE = [('owner', 'Penanggung jawab dokumen'), ('owner_manager', 'Atasan penanggung jawab'), ('requester', 'Pemohon'), ('approver', 'Penyetuju'), ('approver_manager', 'Atasan penyetuju'),
          ('counterpart', 'Bagian yang ditunggu'), ('group', 'Kelompok izin'), ('user', 'Orang tertentu')]
STARTER = {'match': 'all', 'groups': [{'match': 'all', 'items': []}]}


class InsightDomain(models.Model):
    _name = 'clickerp.insight.domain'
    _description = 'Bidang Bisnis'
    _order = 'sequence, id'

    name = fields.Char('Bidang', required=True)
    code = fields.Selection(registry.DOMAINS, 'Kode', required=True, readonly=True)
    sequence = fields.Integer(default=10)
    owner_ids = fields.Many2many('res.users', 'clickerp_insight_domain_owner_rel', 'domain_id', 'user_id', 'Pemilik Proses', domain=[('share', '=', False)],
                                 help='Boleh membuat dan mengubah aturan di bidang ini, tanpa menjadi administrator.')
    manager_group_ids = fields.Many2many('res.groups', 'clickerp_insight_domain_group_rel', 'domain_id', 'group_id', 'Kelompok Pengelola')
    rule_count = fields.Integer('Aturan', compute='_compute_rule_count')

    _code = models.Constraint('unique(code)', 'Bidang ini sudah ada.')

    def _compute_rule_count(self):
        counts = dict(self.env['clickerp.insight.rule']._read_group([('domain_id', 'in', self.ids)], ['domain_id'], ['__count']))
        for rec in self:
            rec.rule_count = counts.get(rec, 0)

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._grant_owners()
        return records

    def write(self, vals):
        res = super().write(vals)
        if 'owner_ids' in vals:
            self._grant_owners()
        return res

    def _grant_owners(self):
        """Pemilik proses butuh menu Aturan. Hanya kelompok pengelola aturan yang diberikan; bidang yang bisa diubah tetap dibatasi di sini."""
        group = self.env.ref('clickerp_insights.group_insight_rule', raise_if_not_found=False)
        missing = self.sudo().owner_ids.filtered(lambda u: group and group not in u.all_group_ids)
        if missing:
            group.sudo().write({'user_ids': [(4, u.id) for u in missing]})

    @api.model
    def _by_code(self, code):
        found = self.sudo().search([('code', '=', code)], limit=1)
        if found:
            return found
        # Memakai tanda pengenal dari data/domains.xml, supaya pembaruan modul ini sesudahnya tidak membuat bidang yang sama dua kali.
        codes = [key for key, _label in registry.DOMAINS]
        return self.sudo()._load_records([{'xml_id': f'clickerp_insights.domain_{code}', 'noupdate': True,
                                           'values': {'code': code, 'name': dict(registry.DOMAINS)[code], 'sequence': 10 * codes.index(code) + 10}}])

    def _can_manage(self):
        """Administrator Insights di semua bidang; pemilik proses hanya di bidangnya."""
        user = self.env.user
        return self.env.su or user.has_group('clickerp_insights.group_insight_admin') or all(user in d.sudo().owner_ids or d.sudo().manager_group_ids & user.all_group_ids for d in self)

    @api.model
    def _administrators(self):
        """Orang yang bisa menunjuk Pemilik Proses."""
        group = self.env.ref('clickerp_insights.group_insight_admin')
        return self.env['res.users'].sudo().search([('all_group_ids', 'in', group.id), ('share', '=', False)], order='name, id')

    def _manage_notice(self):
        """Apa yang kurang supaya pengguna ini boleh mengelola aturan di bidang ini, dan kepada siapa memintanya; '' bila sudah boleh.
        Tanpa bidang: pengguna belum memegang bidang mana pun."""
        if self._can_manage() if self else any(d._can_manage() for d in self.sudo(False).search([])):
            return ''
        names = self._administrators().mapped('name') or [self.env._('Administrator Insights')]
        if len(names) > 3:
            names = [*names[:2], self.env._('administrator lain')]
        admins = names[0] if len(names) == 1 else ', '.join(names[:-1]) + (',' if len(names) > 2 else '') + self.env._(' atau ') + names[-1]
        ask = self.env._('Minta %(admins)s menunjuk Anda di Insights ▸ Konfigurasi ▸ Bidang dan Pemilik Proses.', admins=admins)
        if not self:
            return self.env._('Anda belum menjadi Pemilik Proses di bidang mana pun, jadi aturan baru belum bisa Anda simpan. %s', ask)
        held = [*self.sudo().owner_ids.mapped('name'), *self.sudo().manager_group_ids.mapped('name')]
        if held:
            return self.env._('Aturan bidang %(domain)s dikelola oleh %(held)s, jadi belum bisa Anda simpan. %(ask)s', domain=self.name, held=', '.join(held), ask=ask)
        return self.env._('Bidang %(domain)s belum punya Pemilik Proses, jadi aturannya belum bisa Anda simpan. %(ask)s', domain=self.name, ask=ask)


class InsightRule(models.Model):
    _name = 'clickerp.insight.rule'
    _description = 'Aturan Rekomendasi'
    _inherit = ['mail.thread']
    _order = 'domain_id, name, id'

    name = fields.Char('Nama Aturan', required=True, tracking=True)
    code = fields.Char('Kode', required=True, readonly=True, copy=False, index=True, default=lambda s: f'rule_{uuid.uuid4().hex[:10]}')
    description = fields.Char('Tujuan', help='Mengapa aturan ini ada. Dibaca pengelola lain, bukan penerima.')
    kind = fields.Selection([('custom', 'Rule Studio'), ('code', 'Bawaan Program')], 'Jenis', default='custom', required=True, readonly=True, copy=False)
    state = fields.Selection([('draft', 'Draf'), ('active', 'Aktif'), ('paused', 'Dijeda'), ('retired', 'Dihentikan')], 'Status', default='draft', required=True, readonly=True, copy=False, tracking=True, index=True)
    domain_id = fields.Many2one('clickerp.insight.domain', 'Bidang', compute='_compute_domain_id', store=True, readonly=False, index=True, ondelete='restrict')
    access_notice = fields.Text('Yang Masih Kurang', compute='_compute_access_notice')
    company_id = fields.Many2one('res.company', 'Perusahaan', help='Kosong berarti berlaku untuk semua perusahaan.')

    subject = fields.Selection('_subjects', 'Dokumen yang Diperiksa')
    trigger = fields.Selection([('both', 'Saat dokumen berubah dan terjadwal'), ('event', 'Saat dokumen berubah'), ('schedule', 'Terjadwal')], 'Diperiksa', default='both', required=True,
                               help='Syarat yang bergantung pada waktu, misalnya “mandek 3 hari”, butuh pemeriksaan terjadwal.')
    schedule_hours = fields.Integer('Setiap (jam)', default=4)
    event_codes = fields.Json('Peristiwa Tertentu', help='Kosong berarti semua peristiwa pada dokumen ini.')
    conditions = fields.Json('Syarat', default=lambda s: json.loads(json.dumps(STARTER)))
    condition_text = fields.Text('Syarat dalam Kalimat', compute='_compute_condition_text')
    placeholder_help = fields.Text('Kode yang Bisa Dipakai', compute='_compute_placeholder_help')
    needs = fields.Char('Data yang Dipakai', compute='_compute_needs', help='Penerima yang tidak berhak atas salah satunya tidak akan menerima rekomendasi ini.')
    severity = fields.Selection([('critical', 'Kritis'), ('warning', 'Perlu perhatian'), ('info', 'Info')], 'Tingkat', default='warning', required=True)
    title = fields.Char('Kalimat Masalah', help='Boleh memakai {kode_data}, misalnya: {name} mandek {stage_days} hari')
    body = fields.Text('Penjelasan')
    cause = fields.Char('Penyebab', help='Kosong berarti dicari dari dokumen lain yang sedang ditunggu.')
    impact = fields.Char('Dampak bila Dibiarkan')
    expected = fields.Char('Hasil yang Diharapkan', help='Keadaan setelah tindakannya berhasil, misalnya: Pelanggan memberi kepastian sebelum penawarannya berakhir.')
    due_fact = fields.Char('Tenggat dari Data', help='Kode data bertipe tanggal yang menentukan kemendesakan.')
    cooldown_hours = fields.Integer('Jeda Setelah Selesai (jam)', default=24, help='Masalah yang sama tidak dikirim lagi selama jeda ini.')
    expire_days = fields.Integer('Berlaku (hari)', default=14, help='Rekomendasi yang tidak ditindak ditutup setelah sekian hari.')
    dismiss_days = fields.Integer('Redam Setelah Diabaikan (hari)', default=30)
    max_per_user = fields.Integer('Maksimum per Orang', default=10, help='Mencegah satu aturan membanjiri satu orang. Yang paling berat didahulukan.')
    suppress_ids = fields.Many2many('clickerp.insight.rule', 'clickerp_insight_rule_suppress_rel', 'rule_id', 'other_id', 'Tidak Dikirim Bila Ada', help='Bila salah satu aturan ini sudah aktif pada dokumen yang sama untuk orang yang sama.')
    date_from = fields.Date('Mulai Berlaku')
    date_to = fields.Date('Berakhir')
    audience_ids = fields.One2many('clickerp.insight.audience', 'rule_id', 'Penerima', copy=True)
    test_ids = fields.One2many('clickerp.insight.rule.test', 'rule_id', 'Kasus Uji', copy=True)

    version_ids = fields.One2many('clickerp.insight.rule.version', 'rule_id', 'Riwayat Versi', readonly=True)
    current_version_id = fields.Many2one('clickerp.insight.rule.version', 'Versi Aktif', readonly=True, copy=False, ondelete='restrict')
    has_changes = fields.Boolean('Ada Perubahan Belum Aktif', compute='_compute_has_changes')
    last_run_at = fields.Datetime('Terakhir Diperiksa', readonly=True, copy=False)
    last_result = fields.Char('Hasil Terakhir', readonly=True, copy=False)
    live_count = fields.Integer('Rekomendasi Aktif', compute='_compute_live_count')

    _code_unique = models.Constraint('unique(code)', 'Kode aturan ini sudah dipakai.')
    _ranges = models.Constraint('CHECK(schedule_hours BETWEEN 1 AND 720 AND cooldown_hours BETWEEN 0 AND 8760 AND expire_days BETWEEN 1 AND 365 AND dismiss_days BETWEEN 0 AND 365 AND max_per_user BETWEEN 1 AND 100)',
                                'Periksa lagi jadwal, jeda, masa berlaku, dan batas per orang.')

    # ------------------------------------------------------------------ pilihan dari registri
    @api.model
    def _subjects(self):
        return sorted(((m, s.label) for m, s in registry.SUBJECTS.items() if m in self.env), key=lambda x: x[1])

    @api.model
    def get_catalog(self, subject):
        """Daftar data, operator, orang, dan tindakan yang boleh dipakai untuk satu jenis dokumen."""
        if subject not in registry.SUBJECTS:
            return {'facts': [], 'operators': {}, 'actions': []}
        facts = registry.facts_of(subject)
        return {'facts': [{'code': c, 'label': f.label, 'type': f.type, 'family': cond.family(f.type), 'selection': self._options(f), 'kind': f.kind, 'help': f.help} for c, f in sorted(facts.items(), key=lambda kv: kv[1].label)],
                'operators': {fam: [{'op': k, 'label': v, 'needs_value': k not in cond.NO_VALUE, 'comparable': fam == 'numeric' and k in cond.COMPARE} for k, v in ops.items()] for fam, ops in cond.OPS.items()}}

    @api.model
    def _options(self, fact):
        if fact.type != 'selection':
            return []
        if fact.selection:
            return [list(pair) for pair in fact.selection]
        model = self.env[fact.subject]
        for hop in fact.path.split('.')[:-1]:
            model = self.env[model._fields[hop].comodel_name]
        return [list(pair) for pair in model._fields[fact.path.split('.')[-1]]._description_selection(self.env)]

    @api.model
    def _catalog(self, subject):
        return {c: {'type': f.type, 'label': f.label, 'selection': {k for k, _l in self._options(f)} if f.type == 'selection' else None} for c, f in registry.facts_of(subject).items()}

    @api.onchange('name', 'subject')
    def _onchange_starter(self):
        """Usulan awal supaya aturan baru tinggal diisi syaratnya. Isian pengguna tidak pernah ditimpa."""
        subject = registry.SUBJECTS.get(self.subject)
        if not subject or self.kind != 'custom':
            return
        if self.name and not self.title:
            self.title = '{name}: %s' % (self.name[:1].lower() + self.name[1:]).replace('{', '').replace('}', '')
        kind = next((k for k, _label in PEOPLE if k in subject.people), None)
        if kind and not self.audience_ids:
            self.audience_ids = [fields.Command.create({'kind': kind, 'guidance': self.env._('Periksa dokumennya, lalu tentukan langkah berikutnya'), 'action_id': self.env.ref('clickerp_insights.action_open').id})]

    # ------------------------------------------------------------------ hitungan
    @api.depends('subject')
    def _compute_domain_id(self):
        for rec in self:
            if rec.subject in registry.SUBJECTS:
                rec.domain_id = self.env['clickerp.insight.domain']._by_code(registry.SUBJECTS[rec.subject].domain)
            else:
                rec.domain_id = rec.domain_id

    @api.depends('conditions', 'title', 'body', 'cause', 'impact', 'expected', 'due_fact', 'subject')
    def _compute_needs(self):
        for rec in self:
            facts = registry.facts_of(rec.subject or '')
            rec.needs = ', '.join(facts[c].label for c in rec._facts_used() if c in facts)

    @api.depends('subject')
    def _compute_placeholder_help(self):
        for rec in self:
            rec.placeholder_help = '\n'.join(['{name}: %s' % self.env._('nama dokumen'), *(f'{{{c}}}: {f.label}' for c, f in sorted(registry.facts_of(rec.subject or '').items(), key=lambda kv: kv[1].label))])

    @api.depends(*WORKING, 'audience_ids', 'suppress_ids', 'current_version_id')
    def _compute_has_changes(self):
        for rec in self:
            rec.has_changes = rec.state in ('active', 'paused') and rec.kind == 'custom' and rec.current_version_id.checksum != rec._checksum(rec._definition())

    def _compute_live_count(self):
        counts = dict(self.env['clickerp.insight'].sudo()._read_group([('rule_id', 'in', self.ids)], ['rule_id'], ['__count']))
        for rec in self:
            rec.live_count = counts.get(rec, 0)

    @api.depends('subject', 'conditions')
    def _compute_condition_text(self):
        for rec in self:
            rec.condition_text = rec._describe(rec.subject, rec.conditions)

    @api.model
    def _describe(self, subject, conditions):
        facts = registry.facts_of(subject or '')
        groups = []
        for group in (conditions or {}).get('groups') or []:
            rows = []
            for item in group.get('items') or []:
                fact = facts.get(item.get('fact'))
                if fact:
                    rows.append(self._describe_item(fact, item, facts))
            if rows:
                text = (self.env._(' dan ') if group.get('match', 'all') == 'all' else self.env._(' atau ')).join(rows)
                groups.append(self.env._('bukan (%s)', text) if group.get('negate') else f'({text})' if len(rows) > 1 and len(conditions['groups']) > 1 else text)
        return (self.env._('\ndan ') if (conditions or {}).get('match', 'all') == 'all' else self.env._('\natau ')).join(groups)

    @api.model
    def _describe_item(self, fact, item, facts):
        op, value = item.get('op'), item.get('value')
        label = cond.operators(fact.type).get(op, op)
        if item.get('other'):
            other = facts.get(item['other'])
            return f'{fact.label} {label} {other.label if other else item["other"]}'
        if op in cond.NO_VALUE:
            return f'{fact.label}: {label}'
        if fact.type == 'selection':
            options = dict(self._options(fact))
            value = ', '.join(options.get(v, str(v)) for v in value or [])
        elif op == 'between':
            value = '%g sampai %g' % tuple(value) if isinstance(value, list) and len(value) == 2 else ''
        elif fact.type == 'date':
            return f'{fact.label} {label.replace("…", "%g" % (value or 0))}'
        return f'{fact.label} {label} {value if value is not None else "…"}'

    # ------------------------------------------------------------------ penjagaan
    @api.depends('domain_id')
    @api.depends_context('uid')
    def _compute_access_notice(self):
        for rec in self:
            rec.access_notice = rec.domain_id._manage_notice()

    @api.model
    def _check_new_domain(self, vals):
        """Menolak sebelum disimpan, dengan pesan yang menyebut bidang dan siapa yang bisa membantu."""
        Domain = self.env['clickerp.insight.domain']
        subject = registry.SUBJECTS.get(vals.get('subject'))
        domain = Domain._by_code(subject.domain).sudo(False) if subject else Domain.browse(vals.get('domain_id') or [])
        if domain and not domain._can_manage():
            raise AccessError(domain._manage_notice())

    def _check_rights(self):
        for rec in self:
            if not rec.domain_id._can_manage():
                raise AccessError(rec.domain_id._manage_notice())

    @api.model_create_multi
    def create(self, vals_list):
        if not is_system(self.env) and any(vals.get('kind', 'custom') != 'custom' or vals.get('state', 'draft') != 'draft' for vals in vals_list):
            raise AccessError(self.env._('Aturan baru selalu dimulai sebagai draf.'))
        for vals in vals_list:
            self._check_new_domain(vals)
        rules = super().create(vals_list)
        rules._check_rights()
        return rules

    def write(self, vals):
        if not is_system(self.env):
            if {'code', 'kind', 'state', 'current_version_id', 'last_run_at', 'last_result'} & set(vals):
                raise AccessError(self.env._('Status aturan diubah lewat tombolnya, bukan diisi langsung.'))
            self._check_rights()
            if any(r.kind == 'code' for r in self) and set(vals) & {*WORKING, 'name', 'domain_id', 'company_id', 'audience_ids', 'suppress_ids', 'test_ids'}:
                raise UserError(self.env._('Aturan bawaan program hanya bisa dijeda atau dijalankan lagi. Buat aturan baru untuk kondisi yang berbeda.'))
            if 'subject' in vals and any(r.version_ids and r.subject != vals['subject'] for r in self):
                raise UserError(self.env._('Dokumen yang diperiksa tidak bisa diganti setelah aturan pernah aktif. Buat aturan baru.'))
        res = super().write(vals)
        if not is_system(self.env) and {'subject', 'domain_id'} & set(vals):
            self._check_rights()
        return res

    @api.constrains('domain_id', 'subject')
    def _check_domain(self):
        for rec in self.filtered(lambda r: r.kind == 'custom' and r.subject):
            if rec.domain_id.code != registry.SUBJECTS[rec.subject].domain:
                raise ValidationError(self.env._('Dokumen %(d)s termasuk bidang %(b)s.', d=registry.SUBJECTS[rec.subject].label, b=dict(registry.DOMAINS)[registry.SUBJECTS[rec.subject].domain]))

    @api.ondelete(at_uninstall=False)
    def _unlink_draft_only(self):
        if any(r.version_ids or r.kind == 'code' for r in self):
            raise UserError(self.env._('Aturan yang pernah aktif tidak bisa dihapus karena menjadi rujukan riwayat. Pakai “Hentikan”.'))

    # ------------------------------------------------------------------ definisi
    def _facts_used(self):
        self.ensure_one()
        used = cond.facts_used(self.conditions)
        for text in (self.title, self.body, self.cause, self.impact, self.expected, *self.audience_ids.mapped('guidance')):
            used += [c for c in PLACEHOLDER.findall(text or '') if c not in used and c != 'name']
        return used + ([self.due_fact] if self.due_fact and self.due_fact not in used else [])

    def _definition(self):
        self.ensure_one()
        out = {name: self[name] for name in WORKING if name != 'expected' or self.expected}    # aturan lama tanpa isian ini tidak dianggap berubah
        out.update(date_from=fields.Date.to_string(self.date_from) or False, date_to=fields.Date.to_string(self.date_to) or False, facts=self._facts_used(), suppress=sorted(self.suppress_ids.mapped('code')),
                   audiences=[{'kind': a.kind, 'group': a.group_id.id, 'user': a.user_id.id, 'action': a.action_id.code, 'alternatives': a.alternative_ids.sorted(lambda x: (x.sequence, x.id)).mapped('code'), 'workflow': a.workflow or False,
                               'guidance': a.guidance or ''} for a in self.audience_ids.sorted(lambda a: (a.sequence, a.id or 0))])
        return json.loads(json.dumps(out))

    @api.model
    def _checksum(self, definition):
        return hashlib.sha256(json.dumps(definition, sort_keys=True).encode()).hexdigest()

    def _check_definition(self):
        """Semua yang harus benar sebelum aturan boleh aktif. Pesannya menyebut cara memperbaikinya."""
        self.ensure_one()
        _, facts = self.env._, self._catalog(self.subject)
        if not facts:
            raise UserError(_('Pilih dokumen yang diperiksa.'))
        try:
            cond.validate(self.conditions, facts)
        except cond.ConditionError as error:
            raise UserError(_('Syarat belum benar. %s', error)) from error
        if not (self.title or '').strip():
            raise UserError(_('Isi “Kalimat Masalah”, yaitu kalimat yang dibaca penerima.'))
        unknown = [c for c in self._facts_used() if c not in facts]
        if unknown:
            raise UserError(_('Data ini tidak tersedia untuk dokumen tersebut: %s.', ', '.join(unknown)))
        scopes = registry.scopes_in(self.subject, self._facts_used())
        if len(scopes) > 1:
            raise UserError(_('Aturan ini mencampur data %s. Buat aturan terpisah untuk masing-masing.', _(' dan ').join(registry.SCOPES[(self.subject, s)].label for s in scopes)))
        if self.due_fact and facts[self.due_fact]['type'] != 'date':
            raise UserError(_('Tenggat harus berasal dari data bertipe tanggal.'))
        if self.date_from and self.date_to and self.date_to < self.date_from:
            raise UserError(_('Tanggal berakhir tidak boleh sebelum tanggal mulai.'))
        unknown = [c for c in self.event_codes or [] if c not in registry.EVENTS]
        if unknown:
            raise UserError(_('Peristiwa tidak dikenal: %s.', ', '.join(unknown)))
        if not self.audience_ids:
            raise UserError(_('Tambahkan minimal satu penerima.'))
        for line in self.audience_ids:
            line._check_line()

    # ------------------------------------------------------------------ tombol
    def action_run_tests(self):
        self.ensure_one()
        self._check_rights()
        self._check_definition()
        self.test_ids._run()
        failed = self.test_ids.filtered(lambda t: not t.passed)
        return self._notify(self.env._('%(ok)s dari %(all)s kasus uji lulus.', ok=len(self.test_ids) - len(failed), all=len(self.test_ids)), 'danger' if failed or not self.test_ids else 'success')

    def action_make_tests(self):
        """Buat contoh dari dokumen nyata: satu yang memenuhi syarat dan satu yang tidak. Pengelola tinggal memeriksa apakah hasilnya memang diinginkan."""
        self.ensure_one()
        self._check_rights()
        self._check_definition()
        verdicts = self.env['clickerp.insight.engine']._simulate(self, limit=300)
        for expected in (True, False):
            if self.test_ids.filtered(lambda t: t.expected is expected):
                continue
            values = next((v for _r, ok, v in verdicts if ok is expected and any(v.get(c) is not None for c in cond.facts_used(self.conditions))), None) or self._boundary(expected)
            if values is not None:
                self.env['clickerp.insight.rule.test'].create({'rule_id': self.id, 'expected': expected, 'name': self.env._('Memenuhi syarat') if expected else self.env._('Tidak memenuhi syarat'),
                                                               'given': {c: values.get(c) for c in cond.facts_used(self.conditions)}})
        return self.action_run_tests()

    def _boundary(self, expected):
        """Nilai contoh di sekitar batas syarat, dipakai bila belum ada dokumen yang cocok."""
        types, today = {c: v['type'] for c, v in self._catalog(self.subject).items()}, self.env.company._clickerp_local_day()
        options = {}
        for item in cond.items(self.conditions):
            kind, op, value = types[item['fact']], item['op'], item.get('value')
            fam = cond.family(kind)
            if item.get('other'):
                tries = [0, 1, 2]
                options.setdefault(item['other'], []).append(1)
            elif fam == 'numeric':
                points = value if op == 'between' else [value if op not in cond.NO_VALUE else 1]
                tries = [None, *(p + d for p in points for d in (0, 1, -1))]
            elif fam == 'selection':
                tries = [*value[:1], *(k for k, _l in self._options(registry.facts_of(self.subject)[item['fact']]) if k not in value), None]
            elif fam == 'boolean':
                tries = [True, False]
            elif fam == 'date':
                span = value or 1
                tries = [None, *(fields.Date.to_string(fields.Date.add(today, days=d)) for d in (-span - 1, -1, 0, span, span + 1))]
            else:
                tries = [value or 'contoh', 'lain', None]
            options.setdefault(item['fact'], []).extend(t for t in tries if t not in options.get(item['fact'], []))
        names, values = list(options), {}
        for name in names:
            values[name] = options[name][0]
        for _round in range(3):         # naik bukit sederhana: cukup untuk syarat yang wajar, dan gagal dengan jujur untuk yang tidak
            for name in names:
                for candidate in options[name]:
                    trial = {**values, name: candidate}
                    if cond.evaluate(self.conditions, types, trial, today)[0] is expected:
                        return trial
                    if expected and len(cond.evaluate(self._flat(), types, trial, today)[1]) > len(cond.evaluate(self._flat(), types, values, today)[1]):
                        values = trial
        return None

    def _flat(self):
        return {'match': 'any', 'groups': [{'match': 'any', 'items': [i], 'negate': g.get('negate', False)} for g in self.conditions['groups'] for i in g['items']]}

    def action_simulate(self):
        """Coba pada dokumen nyata tanpa mengirim apa pun. Yang ditampilkan hanya dokumen yang boleh dibaca pengelola."""
        self.ensure_one()
        self._check_rights()
        self._check_definition()
        hits = [r.id for r, ok, _v in self.env['clickerp.insight.engine']._simulate(self) if ok]
        if not hits:
            return self._notify(self.env._('Saat ini tidak ada dokumen yang memenuhi syarat.'), 'info')
        return {'type': 'ir.actions.act_window', 'name': self.env._('Memenuhi syarat: %s', self.name), 'res_model': self.subject, 'views': [[False, 'list'], [False, 'form']], 'domain': [('id', 'in', hits)], 'target': 'current'}

    def action_activate(self):
        for rec in self:
            rec._check_rights()
            if rec.kind == 'code':
                system(rec.sudo()).state = 'active'
                continue
            rec._check_definition()
            rec.test_ids._run()
            if not (rec.test_ids.filtered('expected') and rec.test_ids.filtered(lambda t: not t.expected)):
                raise UserError(self.env._('Aturan butuh minimal satu kasus uji yang memenuhi syarat dan satu yang tidak. Klik “Buat Contoh Uji”.'))
            failed = rec.test_ids.filtered(lambda t: not t.passed)
            if failed:
                raise UserError(self.env._('Kasus uji belum lulus: %s. Perbaiki syarat atau kasusnya.', ', '.join(failed.mapped('name'))))
            definition = rec._definition()
            checksum = rec._checksum(definition)
            if rec.current_version_id.checksum != checksum:
                Version = system(self.env['clickerp.insight.rule.version'].sudo())
                rec.sudo().version_ids.filtered(lambda v: v.state == 'active').with_context(insight_system=Version.env.context['insight_system']).write({'state': 'superseded'})
                version = Version.create({'rule_id': rec.id, 'number': max(rec.sudo().version_ids.mapped('number'), default=0) + 1, 'definition': definition, 'checksum': checksum, 'activated_by': self.env.uid,
                                          'tests': [{'name': t.name, 'given': t.given, 'expected': t.expected} for t in rec.test_ids]})
                system(rec.sudo()).current_version_id = version
            system(rec.sudo()).write({'state': 'active', 'last_run_at': False})
            self.env.ref('clickerp_insights.ir_cron_insights_engine').sudo()._trigger()
        return True

    def action_pause(self):
        self._check_rights()
        rules = self.filtered(lambda r: r.state == 'active')
        system(rules.sudo()).write({'state': 'paused'})
        rules._close_live(self.env._('Aturannya dijeda'))
        return True

    def action_retire(self):
        self._check_rights()
        if any(r.kind == 'code' for r in self):
            raise UserError(self.env._('Aturan bawaan program hanya bisa dijeda.'))
        system(self.sudo()).write({'state': 'retired'})
        self._close_live(self.env._('Aturannya dihentikan'))
        return True

    def _close_live(self, reason):
        self.env['clickerp.insight'].sudo().search([('rule_id', 'in', self.ids)])._move('expired', reason)

    def action_view_live(self):
        self.ensure_one()
        return {'type': 'ir.actions.client', 'tag': 'clickerp_insights.workspace', 'name': self.name, 'params': {'page': 'analytics', 'rule_id': self.id}}

    def _notify(self, message, kind):
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'message': message, 'type': kind, 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}}}

    # ------------------------------------------------------------------ aturan bawaan kode
    @api.model
    def _code_rules(self):
        """{kode: aturan} untuk aturan `@rule`. Didaftarkan sekali supaya bisa dijeda dan ikut dinilai mutunya."""
        rules = {r.code: r for r in self.sudo().search([('kind', '=', 'code')])}
        return rules

    @api.model
    def _summary_scope(self, code):
        """Penerima satu ringkasan bagi pengguna ini: `None` = bukan penerimanya, `[]` = seluruh perusahaan, atau syarat tambahan
        yang mempersempitnya. Diisi modul yang mengenal peran (`clickerp_roles`)."""
        return []

    @api.model
    def _sync_code_rules(self, names=None):
        """`names`: {kode: (nama, bidang)}. Dipanggil saat pemasangan dan pembaruan."""
        known, names = self._code_rules(), names or {}
        for r in RULES:
            name, domain = names.get(r['code']) or (r.get('name') or r['code'].replace('_', ' ').capitalize(), r.get('domain') or 'system')
            vals = {'name': name, 'domain_id': self.env['clickerp.insight.domain']._by_code(domain).id, 'title': False}
            if r['code'] not in known:
                system(self.sudo()).create({**vals, 'code': r['code'], 'kind': 'code', 'state': 'active', 'trigger': 'schedule', 'conditions': False,
                                            'description': self.env._('Ringkasan yang dihitung program dengan hak akses tiap pengguna.')})
            elif r['code'] in names and (known[r['code']].name, known[r['code']].domain_id.id) != (name, vals['domain_id']):
                system(known[r['code']]).write(vals)


class InsightRuleVersion(models.Model):
    _name = 'clickerp.insight.rule.version'
    _description = 'Versi Aturan'
    _order = 'rule_id, number desc'

    rule_id = fields.Many2one('clickerp.insight.rule', 'Aturan', required=True, readonly=True, index=True, ondelete='restrict')
    number = fields.Integer('Versi', required=True, readonly=True)
    state = fields.Selection([('active', 'Dipakai'), ('superseded', 'Digantikan')], 'Status', default='active', required=True, readonly=True)
    definition = fields.Json('Isi Aturan', required=True, readonly=True)
    tests = fields.Json('Kasus Uji Saat Diaktifkan', readonly=True)
    checksum = fields.Char(readonly=True)
    activated_by = fields.Many2one('res.users', 'Diaktifkan Oleh', readonly=True, ondelete='set null')
    activated_at = fields.Datetime('Diaktifkan', default=fields.Datetime.now, readonly=True)
    summary = fields.Text('Ringkasan', compute='_compute_summary')

    _number = models.Constraint('unique(rule_id, number)', 'Nomor versi ini sudah ada.')

    @api.depends('rule_id', 'number')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = self.env._('%(r)s versi %(n)s', r=rec.rule_id.name, n=rec.number)

    @api.depends('definition')
    def _compute_summary(self):
        for rec in self:
            d = rec.definition or {}
            rec.summary = '\n'.join(filter(None, [d.get('title'), rec.rule_id._describe(d.get('subject'), d.get('conditions'))]))

    @api.model_create_multi
    def create(self, vals_list):
        if not is_system(self.env):
            raise AccessError(self.env._('Versi dibuat otomatis saat aturan diaktifkan.'))
        return super().create(vals_list)

    def write(self, vals):
        if not is_system(self.env) or set(vals) - {'state'}:
            raise UserError(self.env._('Versi yang sudah aktif tidak bisa diubah. Ubah aturannya, lalu aktifkan sebagai versi baru.'))
        return super().write(vals)

    def action_restore(self):
        """Kembalikan isi versi ini ke salinan kerja. Belum berlaku sampai diaktifkan."""
        self.ensure_one()
        rule, d = self.rule_id, self.definition
        rule._check_rights()
        actions = {a.code: a.id for a in self.env['clickerp.insight.action'].sudo().search([])}
        rule.audience_ids.unlink()
        rule.test_ids.unlink()
        rule.write({**{name: d.get(name) for name in WORKING if name != 'subject'}, 'suppress_ids': [(6, 0, self.env['clickerp.insight.rule'].sudo().search([('code', 'in', d.get('suppress') or [])]).ids)],
                    'audience_ids': [(0, 0, {'sequence': i, 'kind': a['kind'], 'group_id': a['group'], 'user_id': a['user'], 'action_id': actions.get(a['action']), 'workflow': a['workflow'], 'guidance': a['guidance'],
                                             'alternative_ids': [(6, 0, [actions[c] for c in a['alternatives'] if c in actions])]}) for i, a in enumerate(d['audiences'])],
                    'test_ids': [(0, 0, t) for t in self.tests or []]})
        return True


class InsightAudience(models.Model):
    _name = 'clickerp.insight.audience'
    _description = 'Penerima Rekomendasi'
    _order = 'sequence, id'

    rule_id = fields.Many2one('clickerp.insight.rule', 'Aturan', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    kind = fields.Selection(PEOPLE, 'Dikirim Kepada', required=True, default='owner')
    group_id = fields.Many2one('res.groups', 'Kelompok Izin', ondelete='cascade')
    user_id = fields.Many2one('res.users', 'Orang', ondelete='cascade', domain=[('share', '=', False)])
    guidance = fields.Char('Yang Sebaiknya Dilakukan', help='Kalimat khusus untuk penerima ini. Boleh memakai {kode_data}.')
    action_id = fields.Many2one('clickerp.insight.action', 'Tindakan Utama', ondelete='restrict')
    alternative_ids = fields.Many2many('clickerp.insight.action', 'clickerp_insight_audience_action_rel', 'audience_id', 'action_id', 'Alternatif')
    workflow = fields.Char('Tombol Dokumen', help='Untuk tindakan “Jalankan tombol dokumen”: nama tombol yang diizinkan.')

    def _check_rule(self):
        self.rule_id._check_rights()

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines._check_rule()
        return lines

    def write(self, vals):
        self._check_rule()
        return super().write(vals)

    def unlink(self):
        self._check_rule()
        return super().unlink()

    def _check_line(self):
        self.ensure_one()
        _, subject = self.env._, registry.SUBJECTS[self.rule_id.subject]
        label = dict(PEOPLE)[self.kind]
        if self.kind == 'group' and not self.group_id or self.kind == 'user' and not self.user_id:
            raise UserError(_('Lengkapi penerima “%s”.', label))
        if self.kind not in ('group', 'user') and self.kind.replace('_manager', '') not in subject.people:
            raise UserError(_('%(d)s tidak punya “%(p)s”. Pilih penerima lain.', d=subject.label, p=label))
        for action in self.action_id | self.alternative_ids:
            handler = registry.ACTIONS.get(action.code)
            if not handler or handler.models and self.rule_id.subject not in handler.models:
                raise UserError(_('Tindakan “%(a)s” tidak tersedia untuk %(d)s.', a=action.name, d=subject.label))
        if 'workflow' in (self.action_id | self.alternative_ids).mapped('code') and (self.rule_id.subject, self.workflow) not in registry.WORKFLOWS:
            allowed = [f'{w.label} ({m})' for (model, m), w in registry.WORKFLOWS.items() if model == self.rule_id.subject]
            raise UserError(_('Tombol dokumen yang diizinkan untuk %(d)s: %(t)s.', d=subject.label, t=', '.join(allowed) or _('tidak ada')))


class InsightRuleTest(models.Model):
    _name = 'clickerp.insight.rule.test'
    _description = 'Kasus Uji Aturan'
    _order = 'expected desc, id'

    rule_id = fields.Many2one('clickerp.insight.rule', 'Aturan', required=True, ondelete='cascade', index=True)
    name = fields.Char('Kasus', required=True, default='Kasus uji')
    given = fields.Json('Keadaan', default=dict)
    given_text = fields.Char('Keadaannya', compute='_compute_given_text')
    expected = fields.Boolean('Seharusnya Memenuhi')
    passed = fields.Boolean('Lulus', readonly=True)
    checked_at = fields.Datetime('Diuji', readonly=True)

    @api.depends('given', 'rule_id.subject')
    def _compute_given_text(self):
        for rec in self:
            facts, options = registry.facts_of(rec.rule_id.subject or ''), {}
            parts = []
            for code, value in (rec.given or {}).items():
                fact = facts.get(code)
                if fact and fact.type == 'selection' and value:
                    options = dict(self.env['clickerp.insight.rule']._options(fact))
                    value = options.get(value, value)
                parts.append('%s: %s' % (fact.label if fact else code, {True: 'ya', False: 'tidak', None: 'kosong'}.get(value, value) if isinstance(value, bool) or value is None else value))
            rec.given_text = '; '.join(parts)

    @api.model_create_multi
    def create(self, vals_list):
        tests = super().create(vals_list)
        tests.rule_id._check_rights()
        return tests

    def write(self, vals):
        if not is_system(self.env):
            self.rule_id._check_rights()
            if {'passed', 'checked_at'} & set(vals):
                raise AccessError(self.env._('Hasil uji diisi oleh sistem.'))
            if {'given', 'expected'} & set(vals):
                vals = {**vals}
                res = super().write(vals)
                super(InsightRuleTest, system(self)).write({'passed': False, 'checked_at': False})
                return res
        return super().write(vals)

    def _run(self):
        for rec in self:
            rule = rec.rule_id
            types = {c: v['type'] for c, v in rule._catalog(rule.subject).items()}
            outcome = cond.evaluate(rule.conditions, types, rec.given or {}, self.env.company._clickerp_local_day())[0]
            system(rec).write({'passed': outcome == rec.expected, 'checked_at': fields.Datetime.now()})
