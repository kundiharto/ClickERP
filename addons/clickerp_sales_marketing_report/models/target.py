"""C. Target dan bobot. Dihubungkan ke angka aktual lewat `metric_key`.

Prioritas untuk satu cakupan dan satu bulan:
1. target bulan itu; 2. target tahunan (metrik yang bisa dijumlahkan dibagi 12, rasio dipakai apa adanya);
3. jumlah target di tingkat bawahnya (sales → tim → perusahaan), hanya untuk metrik yang bisa dijumlahkan dan tanpa skor."""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from ..lib import scoring
from ..lib.metrics import ARCHETYPES, COST_KEYS, M, PERCENT_KEYS, PRESETS, TARGETABLE
from ..lib.numbers import D, ZERO, group, rupiah
from ..lib.periods import BULAN, Period

SCOPES = [('org', 'Seluruh Perusahaan'), ('team', 'Tim'), ('user', 'Sales')]
MONTHS = [(str(i + 1), name) for i, name in enumerate(BULAN)]


def show_target(key, value):
    metric = M[key]
    value = D(value)
    return rupiah(value) if metric.unit == 'money' else f'{group(value, 1).removesuffix(",0")}%' if metric.unit == 'percent' else group(value, 1).removesuffix(',0')


class SalesTarget(models.Model):
    _name = 'clickerp.sales.target'
    _description = 'Target Penjualan'
    _inherit = ['mail.thread']
    _order = 'year desc, period_start desc, scope_type, team_id, user_id'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company, index=True, ondelete='cascade')
    year = fields.Integer('Tahun', required=True, default=lambda s: fields.Date.context_today(s).year, aggregator=None, tracking=True)
    month = fields.Selection(MONTHS, 'Bulan', default=lambda s: str(fields.Date.context_today(s).month), tracking=True, help='Kosongkan untuk target setahun penuh.')
    period_start = fields.Date(compute='_compute_period', store=True)
    period_end = fields.Date('Berlaku Sampai', compute='_compute_period', store=True)
    scope_type = fields.Selection(SCOPES, 'Untuk', required=True, default='user', tracking=True)
    team_id = fields.Many2one('crm.team', 'Tim', compute='_compute_team', store=True, readonly=False, index=True, ondelete='restrict', tracking=True)
    user_id = fields.Many2one('res.users', 'Sales', index=True, ondelete='restrict', domain="[('share', '=', False), ('company_ids', 'in', company_id)]", tracking=True)
    role_archetype = fields.Selection(ARCHETYPES, 'Peran', default='balanced', required=True, tracking=True, help='Menentukan susunan metrik dan bobot awal. Bobotnya tetap bisa diubah.')
    prorate_factor = fields.Float('Faktor Prorata', default=1.0, digits=(6, 4), tracking=True,
                                  help='0,5 = setengah target, misalnya untuk sales yang bergabung di tengah bulan. Hanya berlaku untuk metrik yang dijumlahkan, bukan persentase.')
    is_active = fields.Boolean('Aktif', default=True, tracking=True)
    line_ids = fields.One2many('clickerp.sales.target.line', 'target_id', 'Metrik', copy=True, default=lambda s: s._preset_lines('balanced'))
    weight_total = fields.Float('Jumlah Bobot (%)', compute='_compute_weight_total', digits=(6, 2), compute_sudo=True)
    has_empty = fields.Boolean('Belum Lengkap', compute='_compute_has_empty', store=True, compute_sudo=True)

    _one_active = models.UniqueIndex("(company_id, year, COALESCE(month, '0'), scope_type, (CASE WHEN scope_type = 'team' THEN team_id ELSE 0 END), (CASE WHEN scope_type = 'user' THEN user_id ELSE 0 END)) WHERE is_active",
                                     'Target aktif untuk periode dan orang atau tim ini sudah ada. Ubah yang ada, atau nonaktifkan dulu.')
    _values = models.Constraint('CHECK(year BETWEEN 2000 AND 2100 AND prorate_factor > 0 AND prorate_factor <= 1)', 'Tahun harus 2000–2100 dan faktor prorata di antara 0 dan 1.')

    @api.depends('year', 'month')
    def _compute_period(self):
        for rec in self:
            period = rec._period() if 2000 <= rec.year <= 2100 else None
            rec.period_start, rec.period_end = (period.start, period.last_day) if period else (False, False)

    @api.depends('user_id', 'scope_type')
    def _compute_team(self):
        for rec in self:
            if rec.scope_type == 'user':
                rec.team_id = rec.user_id.sudo().sale_team_id
            elif rec.scope_type == 'org':
                rec.team_id = False
            else:
                rec.team_id = rec.team_id

    @api.depends('line_ids.weight_pct')
    def _compute_weight_total(self):
        for rec in self:
            rec.weight_total = sum(rec.line_ids.mapped('weight_pct'))

    @api.depends('line_ids.weight_pct', 'line_ids.target_value')
    def _compute_has_empty(self):
        for rec in self:
            rec.has_empty = any(not line.target_value and line.weight_pct for line in rec.line_ids)

    @api.depends('scope_type', 'team_id', 'user_id', 'year', 'month')
    def _compute_display_name(self):
        for rec in self:
            who = {'org': self.env._('Seluruh Perusahaan'), 'team': rec.team_id.name, 'user': rec.user_id.name}.get(rec.scope_type) or self.env._('Target')
            rec.display_name = f'{who} · {rec._period_label()}'

    def _period(self):
        return Period('month', self.year, int(self.month)) if self.month else Period('year', self.year)

    def _period_label(self):
        return f'{BULAN[int(self.month) - 1]} {self.year}' if self.month else f'{self.year}'

    @api.model
    def _preset_lines(self, archetype):
        return [(0, 0, {'metric_key': key, 'weight_pct': weight}) for key, weight in PRESETS[archetype]]

    @api.onchange('role_archetype')
    def _onchange_role_archetype(self):
        """Susunan metrik mengikuti peran; angka yang sudah diisi dipertahankan."""
        if not self.role_archetype:
            return
        filled = {line.metric_key: line.target_value for line in self.line_ids if line.target_value}
        self.line_ids = [(5, 0, 0)] + [(0, 0, {**line[2], 'target_value': filled.get(line[2]['metric_key'], 0)}) for line in self._preset_lines(self.role_archetype)]

    @api.constrains('scope_type', 'team_id', 'user_id')
    def _check_scope(self):
        for rec in self:
            if rec.scope_type == 'team' and not rec.team_id:
                raise ValidationError(self.env._('Pilih timnya.'))
            if rec.scope_type == 'user' and not rec.user_id:
                raise ValidationError(self.env._('Pilih salesnya.'))

    @api.constrains('line_ids', 'is_active')
    def _check_weights(self):
        for rec in self.sudo():
            if not rec.line_ids:
                raise ValidationError(self.env._('Tambahkan sedikitnya satu metrik.'))
            whole = sum((D(line.weight_pct) for line in rec.line_ids), ZERO)
            if abs(whole - 100) > D('0.005'):
                raise ValidationError(self.env._('Jumlah bobot harus 100%%. Sekarang %s%%.', group(whole, 1)))

    # ------------------------------------------------------------------ hak dan catatan
    def _check_manage(self):
        access = self.env['clickerp.sales.report.access']
        if self.env.su:
            return
        for rec in self:
            if not access._manages_target(rec.scope_type, rec.team_id.id, rec.user_id.id):
                raise AccessError(self.env._('Anda hanya dapat mengatur target tim dan orang yang Anda pimpin.'))
            if not access._has('lock') and self.env['clickerp.sales.report'].sudo()._covers(rec.company_id, rec.period_start, rec.period_end):
                raise UserError(self.env._('Laporan periode %s sudah dikunci, jadi targetnya tidak bisa diubah. Minta pemegang hak Kunci Periode membuat revisi.', rec._period_label()))

    def _note(self, text):
        for rec in self:
            self.env['clickerp.sales.report.log']._note('target', f'{rec.display_name}: {text}', rec.company_id)

    @api.model_create_multi
    def create(self, vals_list):
        targets = super().create(vals_list)
        targets._check_manage()
        targets._note(self.env._('dibuat'))
        return targets

    def write(self, vals):
        real = [k for k in vals if not k.startswith(('message_', 'activity_'))]
        if not real:
            return super().write(vals)
        self._check_manage()
        before = {rec.id: rec.sudo()._line_state() for rec in self}
        res = super().write(vals)
        self._check_manage()
        for rec in self:
            changes = rec.sudo()._line_changes(before[rec.id])
            if changes:
                rec.message_post(body=self.env._('Target diubah: %s', '; '.join(text for _cost, text in changes if not _cost) or self.env._('metrik laba')))
            rec._note(self.env._('diubah'))
        return res

    @api.ondelete(at_uninstall=False)
    def _unlink_checked(self):
        self._check_manage()
        self._note(self.env._('dihapus'))

    def _line_state(self):
        return {line.metric_key: (line.target_value, line.weight_pct, line.min_sample_size) for line in self.line_ids}

    def _line_changes(self, before):
        """→ [(memuat biaya?, teks)]"""
        now, out = self._line_state(), []
        for key in sorted({*before, *now}):
            old, new = before.get(key), now.get(key)
            if old != new:
                def show(state):
                    return f'{show_target(key, state[0])} (bobot {group(state[1], 1)}%)' if state else self.env._('tidak ada')  # noqa: B023
                out.append((key in COST_KEYS, f'{M[key].label}: {show(old)} → {show(new)}'))
        return out

    # ------------------------------------------------------------------ tombol
    def action_fill_from_actual(self):
        """Isi metrik yang targetnya masih kosong dengan hasil periode sebelumnya."""
        self.ensure_one()
        self._check_manage()
        builder = self.env['clickerp.sales.report.builder']
        previous, cost = self._period().previous(), self.env['clickerp.sales.report.access']._sees_cost()
        result = builder._actuals(self.company_id, previous, {'org': ('org', False), 'team': ('team', self.team_id.id), 'user': ('user', self.user_id.id)}[self.scope_type])
        filled = 0
        for line in self.line_ids.filtered(lambda li: not li.target_value and (cost or li.metric_key not in COST_KEYS)):
            value = result.get(line.metric_key)
            if value:
                line.target_value = float(round(value * 100, 1) if line.metric_key in PERCENT_KEYS else round(value, 0))
                filled += 1
        text = self.env._('%(n)s target terisi dari hasil %(p)s.', n=filled, p=previous.label) if filled else self.env._('Belum ada hasil %s yang bisa dipakai. Isi targetnya langsung.', previous.label)
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'message': text, 'type': 'success' if filled else 'warning', 'next': {'type': 'ir.actions.act_window_close'}}}

    # ------------------------------------------------------------------ target yang berlaku
    @api.model
    def _resolve(self, company, period, scope_type, key=False):
        """→ {'lines': [{key, target, weight, min_sample}], 'source', 'scored', 'note'}. Target persentase dalam rasio (0,45)."""
        years = self.sudo().search([('company_id', '=', company.id), ('year', '=', period.year), ('is_active', '=', True)])
        own = years.filtered(lambda t: t.scope_type == scope_type and (scope_type == 'org' or (t.team_id if scope_type == 'team' else t.user_id).id == key))
        yearly = own.filtered(lambda t: not t.month)
        if period.kind == 'year' and yearly:
            return self._pack([(yearly, D(1))], 'target tahunan', scored=True)
        months, chosen = [int(m.number) for m in period.months], []
        for month in months:
            found = own.filtered(lambda t: t.month == str(month))  # noqa: B023
            chosen.append((found, D(1)) if found else (yearly, D(1) / 12))
        have = [(t, share) for t, share in chosen if t]
        if have:
            note = f'Target baru ada untuk {len(have)} dari {len(months)} bulan.' if len(have) < len(months) else ''
            return self._pack(have, 'target bulanan' if any(t.month for t, _s in have) else 'target tahunan dibagi 12', scored=True, note=note)
        below = {'org': 'team', 'team': 'user'}.get(scope_type)
        if not below:
            return {'lines': [], 'source': '', 'scored': False, 'note': ''}
        children = years.filtered(lambda t: t.scope_type == below and (scope_type == 'org' or t.team_id.id == key))
        if scope_type == 'org':
            with_target = children.team_id
            children |= years.filtered(lambda t: t.scope_type == 'user' and t.team_id not in with_target)
        sums = {}
        for owner in {(t.scope_type, t.team_id.id if t.scope_type == 'team' else t.user_id.id) for t in children}:
            for line in self._resolve(company, period, *owner)['lines']:
                if M[line['key']].additive:
                    sums[line['key']] = sums.get(line['key'], ZERO) + line['target']
        return {'lines': [{'key': k, 'target': v, 'weight': ZERO, 'min_sample': 0} for k, v in sorted(sums.items())], 'source': 'jumlah target ' + ('tim dan sales' if scope_type == 'org' else 'sales'), 'scored': False, 'note': ''}

    @api.model
    def _pack(self, chosen, source, scored, note=''):
        """Metrik dan bobot mengikuti bulan terakhir; target yang bisa dijumlahkan ditambahkan antarbulan."""
        last, lines = chosen[-1][0], []
        for line in last.line_ids.sorted('sequence'):
            metric = M.get(line.metric_key)
            if not metric:
                continue
            target = ZERO
            for header, share in chosen if metric.additive else chosen[-1:]:
                value = sum((D(x.target_value) for x in header.line_ids if x.metric_key == line.metric_key), ZERO)
                target += value * (share * D(header.prorate_factor) if metric.additive else 1)
            lines.append({'key': line.metric_key, 'target': target / 100 if line.metric_key in PERCENT_KEYS else target, 'weight': D(line.weight_pct), 'min_sample': line.min_sample_size})
        return {'lines': lines, 'source': source, 'scored': scored, 'note': note, 'archetype': last.role_archetype}

    @api.model
    def _score(self, resolved, metrics, policy):
        """Pasangkan target dengan angka aktual dan hitung skor berbobot."""
        cap, lines = D(policy['score_cap']) / 100, []
        for line in resolved['lines']:
            metric, actual = M[line['key']], metrics.get(line['key'], {})
            value, reason, reached = actual.get('value'), '', None
            if value is None:
                reason = 'missing'
            elif line['min_sample'] and (actual.get('n') or 0) < line['min_sample']:
                reason = 'sample'
            else:
                reached = scoring.attainment(value, line['target'], metric.higher, cap)
                reason = '' if reached is not None else 'zero_target'
            # Kemajuan ditampilkan apa adanya, tanpa batas atas dan tanpa memengaruhi skor.
            progress = value / line['target'] if value is not None and line['target'] else None
            lines.append({**line, 'actual': value, 'n': actual.get('n'), 'attainment': reached, 'progress': progress, 'reason': reason})
        score = scoring.weighted(lines, D(policy['min_coverage']) / 100) if resolved['scored'] else {'score': None, 'coverage': None, 'status': 'no_target'}
        return {**{k: resolved.get(k) for k in ('source', 'scored', 'note', 'archetype')}, 'lines': lines, **score}


class SalesTargetLine(models.Model):
    _name = 'clickerp.sales.target.line'
    _description = 'Target per Metrik'
    _order = 'target_id, sequence, id'
    _rec_name = 'metric_key'

    target_id = fields.Many2one('clickerp.sales.target', 'Lembar Target', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='target_id.company_id', store=True)
    sequence = fields.Integer(default=10)
    metric_key = fields.Selection([(m.key, m.label) for m in TARGETABLE], 'Metrik', required=True)
    unit = fields.Char('Satuan', compute='_compute_unit')
    target_value = fields.Float('Target', digits=(20, 2), help='Persentase ditulis apa adanya: 45 berarti 45%.')
    weight_pct = fields.Float('Bobot (%)', digits=(5, 2))
    min_sample_size = fields.Integer('Minimum Data', help='Metrik belum dinilai bila jumlah datanya di bawah angka ini. 0 = selalu dinilai.')

    _once = models.Constraint('unique(target_id, metric_key)', 'Metrik yang sama hanya boleh satu kali.')
    _positive = models.Constraint('CHECK(target_value >= 0 AND weight_pct >= 0 AND weight_pct <= 100 AND min_sample_size >= 0)', 'Target dan bobot tidak boleh negatif, dan bobot paling besar 100%.')

    @api.depends('metric_key')
    def _compute_unit(self):
        names = {'money': 'Rp', 'percent': '%', 'count': self.env._('jumlah'), 'score': '1–5', 'number': self.env._('rata-rata')}
        for line in self:
            line.unit = names[M[line.metric_key].unit] if line.metric_key else ''

    @api.constrains('metric_key')
    def _check_cost_right(self):
        if not self.env.su and not self.env['clickerp.sales.report.access']._sees_cost() and any(line.metric_key in COST_KEYS for line in self):
            raise AccessError(self.env._('Target laba hanya dapat diatur oleh pemegang hak melihat biaya.'))

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines.target_id._check_manage()
        return lines

    def write(self, vals):
        self.target_id._check_manage()
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_checked(self):
        self.target_id._check_manage()


class SalesTargetCopy(models.TransientModel):
    _name = 'clickerp.sales.target.copy'
    _description = 'Salin Target'

    from_year = fields.Integer('Dari Tahun', required=True, default=lambda s: s._window()[0].year)
    from_month = fields.Selection(MONTHS, 'Dari Bulan', default=lambda s: str(s._window()[0].number))
    to_year = fields.Integer('Ke Tahun', required=True, default=lambda s: s._window()[1].year)
    to_month = fields.Selection(MONTHS, 'Ke Bulan', default=lambda s: str(s._window()[1].number))
    increase_pct = fields.Float('Ubah Angka (%)', digits=(6, 2), help='10 = naik 10%, -5 = turun 5%. Persentase dan rata-rata tidak ikut berubah.')

    @api.model
    def _window(self):
        """(asal, tujuan). Bulan ini diisi dari periode bertarget terakhir; bila bulan ini sudah punya target, yang disiapkan bulan depan."""
        Target, access = self.env['clickerp.sales.target'], self.env['clickerp.sales.report.access']
        this = Period.containing(fields.Date.context_today(self))
        monthly = [('company_id', '=', self.env.company.id), ('is_active', '=', True), ('month', '!=', False)]
        # Hanya target yang memang dikelola orang ini: target ketua tim sendiri bukan tanda timnya sudah diisi.
        if Target.search([*monthly, ('period_start', '=', this.start)]).filtered(lambda t: access._manages_target(t.scope_type, t.team_id.id, t.user_id.id)):
            return this, Period.containing(this.end)
        last = Target.search([*monthly, ('period_start', '<', this.start)], order='period_start desc', limit=1)
        return last._period() if last else this.previous(), this

    def action_copy(self):
        self.ensure_one()
        Target, access = self.env['clickerp.sales.target'], self.env['clickerp.sales.report.access']
        if (self.from_year, self.from_month) == (self.to_year, self.to_month):
            raise UserError(self.env._('Periode asal dan tujuan sama.'))
        if bool(self.from_month) != bool(self.to_month):
            raise UserError(self.env._('Salin bulan ke bulan, atau tahun ke tahun.'))
        domain = [('company_id', '=', self.env.company.id), ('is_active', '=', True)]
        source = Target.search([*domain, ('year', '=', self.from_year), ('month', '=', self.from_month)])
        taken = {(t.scope_type, t.team_id.id if t.scope_type == 'team' else t.user_id.id) for t in Target.search([*domain, ('year', '=', self.to_year), ('month', '=', self.to_month)])}
        factor, made = 1 + D(self.increase_pct) / 100, Target
        if factor <= 0:
            raise UserError(self.env._('Penurunan harus kurang dari 100%.'))
        for target in source:
            if (target.scope_type, target.team_id.id if target.scope_type == 'team' else target.user_id.id) in taken or not access._manages_target(target.scope_type, target.team_id.id, target.user_id.id):
                continue
            if target.scope_type == 'user' and not target.user_id.active:
                continue
            # Disalin dengan hak sistem supaya baris laba yang tidak terlihat tidak hilang; haknya sudah diperiksa di atas.
            lines = [(0, 0, {'metric_key': li.metric_key, 'weight_pct': li.weight_pct, 'min_sample_size': li.min_sample_size, 'sequence': li.sequence,
                             'target_value': float(D(li.target_value) * factor) if M[li.metric_key].additive else li.target_value}) for li in target.sudo().line_ids]
            made |= Target.sudo().create({'year': self.to_year, 'month': self.to_month, 'scope_type': target.scope_type, 'team_id': target.team_id.id, 'user_id': target.user_id.id,
                                          'role_archetype': target.role_archetype, 'company_id': target.company_id.id, 'line_ids': lines}).sudo(False)
        if not made:
            raise UserError(self.env._('Tidak ada target yang bisa disalin. Periode asalnya kosong, atau targetnya sudah ada di periode tujuan.'))
        return {'type': 'ir.actions.act_window', 'name': self.env._('Target Hasil Salinan'), 'res_model': 'clickerp.sales.target', 'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')], 'domain': [('id', 'in', made.ids)]}
