"""Kenapa angkanya segitu: setiap baris slip menyimpan apa saja yang dibaca aturannya saat dihitung, lalu diceritakan dengan bahasa biasa."""
from markupsafe import Markup

from odoo import api, fields, models
from odoo.tools import format_date
from odoo.tools.misc import formatLang


class HrPayslipLine(models.Model):
    _inherit = 'hr.payslip.line'

    trace = fields.Json('Asal Angka', readonly=True, copy=False)


class HrPayslip(models.Model):
    _inherit = 'hr.payslip'

    explanation = fields.Html('Kenapa Angkanya Segini', compute='_compute_explanation', sanitize=False)

    def _extra_line_vals(self, rule, localdict, read):
        Parameter, rules = self.env['hr.rule.parameter'], dict(localdict['result_rules'])
        trace = {
            'rules': [[code, rules[code].name, rules[code].total] for code in sorted(read['result_rules'], key=list(rules).index)],
            'categories': [[code, dict.get(localdict['categories'], code, 0.0)] for code in sorted(read['categories'])],
            'inputs': [[code, dict.get(localdict['inputs'], code).name, dict.get(localdict['inputs'], code).amount] for code in sorted(read['inputs'])],
            'worked_days': [[wd.name, wd.days, wd.hours, wd.amount] for code in sorted(read['worked_days'], key=str) if (wd := dict.get(localdict['worked_days'], code))],
            'parameters': [{'code': code, 'name': value.rule_parameter_id.name, 'value_id': value.id, 'since': fields.Date.to_string(value.date_from), 'version': value.version,
                            'source': value.source_reference or False, 'verified': value.is_verified}
                           for code in sorted(read['parameters']) if (value := Parameter._version_for(code, self.date_to))],
        }
        return {**super()._extra_line_vals(rule, localdict, read), 'trace': {key: rows for key, rows in trace.items() if rows}}

    def _previous_slip(self):
        """Slip selesai terakhir sebelum periode ini, tanpa pembalik dan slip yang sudah dibalik."""
        self.ensure_one()
        Slip = self.env['hr.payslip'].sudo()
        for slip in Slip.search([('employee_id', '=', self.employee_id.id), ('company_id', '=', self.company_id.id), ('struct_id', '=', self.struct_id.id), ('state', 'in', ['validated', 'paid']),
                                 ('date_to', '<', self.date_from), ('refund_of_id', '=', False)], order='date_to desc, id desc', limit=6):
            if not Slip.search_count([('refund_of_id', '=', slip.id), ('state', '!=', 'cancel')], limit=1):
                return slip
        return Slip

    def _changes(self):
        """[(nama baris, dulu, sekarang)] yang berbeda dari slip sebelumnya, selisih terbesar lebih dulu."""
        self.ensure_one()
        before = self._previous_slip()
        if not before:
            return before, []
        shown = lambda slip: {l.code: l for l in slip.line_ids if l.salary_rule_id.appears_on_payslip != 'never' and l.code != 'NET'}
        old, new = shown(before), shown(self)
        rows = [((new.get(code) or old.get(code)).name, old[code].total if code in old else 0.0, new[code].total if code in new else 0.0) for code in [*new, *(c for c in old if c not in new)]]
        rounding = self.currency_id.rounding or 0.01
        return before, sorted((row for row in rows if abs(row[1] - row[2]) >= rounding), key=lambda row: -abs(row[2] - row[1]))

    @api.depends('line_ids.trace', 'line_ids.total', 'input_line_ids.description')
    def _compute_explanation(self):
        _ = self.env._
        for slip in self:
            if not slip.line_ids:
                slip.explanation = False
                continue
            money = lambda value: formatLang(self.env, value, currency_obj=slip.currency_id)
            before, changes = slip._changes()
            out = Markup()
            if before:
                head = _('Gaji bersih %(now)s, bulan sebelumnya %(old)s.', now=money(slip.net_wage), old=money(before.net_wage))
                out += Markup('<p class="fw-bold mb-1">%s</p>') % head
                items = Markup().join(Markup('<li>%s: %s → %s</li>') % (name, money(old), money(new)) for name, old, new in changes[:8])
                out += Markup('<p class="mb-1">%s</p><ul>%s</ul>') % (_('Yang berubah:'), items) if items else Markup('<p>%s</p>') % _('Tidak ada komponen yang berubah.')
            else:
                out += Markup('<p>%s</p>') % _('Belum ada slip sebelumnya untuk dibandingkan.')
            if slip.basis_note:
                out += Markup('<p>%s</p>') % slip.basis_note
            rows = Markup()
            for line in slip.line_ids.filtered(lambda l: l.salary_rule_id.appears_on_payslip != 'never' and l.total):
                rows += Markup('<tr><td>%s</td><td class="text-end text-nowrap">%s</td><td>%s</td></tr>') % (line.name, money(line.total), slip._explain_line(line, money))
            out += Markup('<table class="table table-sm"><thead><tr><th>%s</th><th class="text-end">%s</th><th>%s</th></tr></thead><tbody>%s</tbody></table>') % (
                _('Komponen'), _('Jumlah'), _('Dari mana'), rows)
            slip.explanation = out

    def _explain_line(self, line, money):
        """Satu kalimat asal angka. Bagian tarif menyebut sejak kapan berlaku dan sumbernya."""
        _, trace, parts = self.env._, line.trace or {}, []
        if line.manual:
            return _('Diisi langsung oleh petugas penggajian.')
        if days := trace.get('worked_days'):
            parts.append(', '.join(_('%(name)s %(days)g hari', name=name, days=round(count, 2)) for name, count, _hours, _amount in days))
        if trace.get('inputs'):
            notes = [i.description for i in self.input_line_ids if i.salary_rule_id == line.salary_rule_id and i.description]
            parts.append('; '.join(notes) if notes else _('Jumlah yang diisikan untuk periode ini'))
        if trace.get('categories'):
            names = {c.code: c.name for c in self.env['hr.salary.rule.category'].sudo().search([('code', 'in', [code for code, _v in trace['categories']])])}
            parts.append(' + '.join(f'{names.get(code, code)} {money(value)}' for code, value in trace['categories'] if value))
        if trace.get('rules'):
            parts.append(_('Dihitung dari %s', ', '.join(f'{name} {money(value)}' for _code, name, value in trace['rules'] if value) or '-'))
        for tariff in trace.get('parameters', []):
            text = _('%(name)s yang berlaku sejak %(date)s', name=tariff['name'], date=format_date(self.env, tariff['since']))
            parts.append(text + (f" ({tariff['source']})" if tariff.get('source') else ''))
        return '. '.join(filter(None, parts)) or _('Sesuai aturan di struktur gaji.')
