"""Mesin rekonsiliasi bank di atas struktur transaksi bawaan Community:
jurnal transaksi = 1 baris likuiditas + baris penampung (suspense). Rekonsiliasi mengganti baris penampung dengan baris lawan
yang dicocokkan (`reconcile()`) ke item jurnal yang ada; sisa jumlah menjadi selisih (write-off) atau tetap di penampung.
Semua dengan env pengguna (tanpa sudo)."""
import math
import re

from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Domain
from odoo.tools.misc import formatLang

EPS = 0.005
RECV_PAY = ('asset_receivable', 'liability_payable')


def _num(text):
    t = str(text).strip()
    if ',' in t and (t.rfind(',') > t.rfind('.')):
        t = t.replace('.', '').replace(',', '.')
    else:
        t = t.replace(',', '')
    return float(t)


class AccountBankStatementLine(models.Model):
    _inherit = 'account.bank.statement.line'

    # ------------------------------------------------------------------ bantu
    def _clickerp_check_ready(self):
        self.ensure_one()
        cc = self.company_id.currency_id
        if (self.foreign_currency_id and self.foreign_currency_id != cc) or (self.journal_id.currency_id and self.journal_id.currency_id != cc):
            raise UserError('Rekonsiliasi transaksi bermata uang asing belum didukung pada versi ini.')

    def _clickerp_dom(self, *extra):
        """Domain item terbuka bawaan Community digabung (AND) dengan kondisi tambahan."""
        dom = Domain(self._get_default_amls_matching_domain())
        for e in extra:
            dom &= Domain(e)
        return dom

    def _clickerp_item(self, aml):
        return {'id': aml.id, 'move_name': aml.move_id.name or '', 'label': aml.name or '', 'partner': aml.partner_id.display_name or '',
                'date': str(aml.date), 'due': str(aml.date_maturity or ''), 'account': f'{aml.account_id.code} {aml.account_id.name}',
                'residual': aml.amount_residual, 'ref': aml.move_id.ref or aml.move_id.payment_reference or ''}

    def _clickerp_counter_vals(self, aml, balance):
        cc = self.company_id.currency_id
        return {'name': aml.move_id.name or aml.name or self.payment_ref, 'account_id': aml.account_id.id, 'partner_id': aml.partner_id.id,
                'currency_id': cc.id, 'amount_currency': balance, 'debit': max(balance, 0.0), 'credit': max(-balance, 0.0)}

    @api.model
    def _clickerp_label_has(self, label, number):
        """Label memuat nomor dokumen secara utuh. Pemisah boleh beda ("INV 2031 00012" = "INV/2031/00012"); nomor yang terlalu pendek
        (mis. "1") atau hanya potongan nomor lain tidak dianggap cocok."""
        parts = re.findall(r'[a-z0-9]+', (number or '').lower())
        if len(''.join(parts)) < 4 or not any(ch.isdigit() for ch in ''.join(parts)):
            return False
        pattern = r'[\W_]*'.join(parts)
        start = r'(?<!\d)' if parts[0][0].isdigit() else ''
        end = r'(?!\d)' if parts[-1][-1].isdigit() else r'(?![a-z])'
        return bool(re.search(start + pattern + end, (label or '').lower()))

    def _clickerp_label_matches(self, aml):
        return any(self._clickerp_label_has(self.payment_ref, n) for n in (aml.move_id.name, aml.move_id.payment_reference, aml.move_id.ref))

    # ------------------------------------------------------------------ saran & pencarian
    def clickerp_suggest(self):
        """Saran item untuk dicocokkan: skor dari label (nomor/rujukan), jumlah sama, dan mitra."""
        self.ensure_one()
        if self.is_reconciled:
            return []
        AML = self.env['account.move.line']
        cands = AML.search(self._clickerp_dom([('amount_residual', '=', self.amount)]), limit=30)
        if self.partner_id:
            cands |= AML.search(self._clickerp_dom([('partner_id', '=', self.partner_id.id)]), limit=50)
        if self.payment_ref:
            cands |= AML.search(self._clickerp_dom([('account_id.account_type', 'in', RECV_PAY)]), order='date desc, id desc', limit=300).filtered(
                self._clickerp_label_matches)
        scored = []
        for a in cands:
            score, why = 0, []
            if self._clickerp_label_matches(a):
                score += 50
                why.append('Label memuat nomor/rujukan')
            if abs(a.amount_residual - self.amount) < EPS:
                score += 30
                why.append('Jumlah sama')
            if self.partner_id and a.partner_id == self.partner_id:
                score += 10
                why.append('Mitra sama')
            if score:
                scored.append((score, a, why))
        scored.sort(key=lambda x: (-x[0], x[1].date_maturity or x[1].date))
        return [{**self._clickerp_item(a), 'score': s, 'why': ' · '.join(w), 'confidence': 'high' if s >= 80 else 'medium' if s >= 50 else 'low'}
                for s, a, w in scored[:10]]

    def clickerp_search_items(self, term='', limit=30):
        self.ensure_one()
        term = (term or '').strip()
        dom = self._clickerp_dom()
        if term:
            conds = [[('move_id.name', 'ilike', term)], [('move_id.ref', 'ilike', term)], [('name', 'ilike', term)], [('partner_id.name', 'ilike', term)]]
            try:
                value = _num(term)
                conds += [[('amount_residual', '=', value)], [('amount_residual', '=', -value)]]
            except ValueError:
                pass
            dom &= Domain.OR(conds)
        elif self.partner_id:
            dom &= Domain([('partner_id', '=', self.partner_id.id)])
        return [self._clickerp_item(a) for a in self.env['account.move.line'].search(dom, order='date_maturity, date, id', limit=limit)]

    # ------------------------------------------------------------------ model rekonsiliasi
    def _clickerp_model_applies(self, model):
        self.ensure_one()
        if model.match_journal_ids and self.journal_id not in model.match_journal_ids:
            return False
        if model.match_partner_ids and self.partner_id not in model.match_partner_ids:
            return False
        amt = abs(self.amount)
        if model.match_amount == 'lower' and amt > model.match_amount_max + EPS:
            return False
        if model.match_amount == 'greater' and amt < model.match_amount_min - EPS:
            return False
        if model.match_amount == 'between' and not (model.match_amount_min - EPS <= amt <= model.match_amount_max + EPS):
            return False
        text = (self.payment_ref or '')
        param = model.match_label_param or ''
        if model.match_label == 'contains' and param.lower() not in text.lower():
            return False
        if model.match_label == 'not_contains' and param.lower() in text.lower():
            return False
        if model.match_label == 'match_regex' and not re.search(param, text, flags=re.I):
            return False
        return True

    def clickerp_batches(self):
        """Titik ekstensi: modul pembayaran batch menimpa ini dengan daftar batch yang cocok."""
        return []

    def clickerp_models(self):
        """Model rekonsiliasi manual yang berlaku untuk transaksi ini (tombol di layar)."""
        self.ensure_one()
        models_ = self.env['account.reconcile.model'].search([('rule_type', '=', 'reco_model'), ('trigger', '=', 'manual')], order='sequence, id')
        return [{'id': m.id, 'name': m.name} for m in models_ if self._clickerp_model_applies(m)]

    def _clickerp_model_vals(self, model, need):
        """Baris lawan dari baris-baris model. `need` = saldo yang masih harus ditutup (tanda saldo jurnal)."""
        liquidity = self._seek_for_lines()[0][:1]
        cc = self.company_id.currency_id
        vals, remaining = [], need
        for line in model.line_ids.sorted('sequence'):
            if line.amount_type == 'percentage':
                b = remaining * line.amount / 100.0
            elif line.amount_type == 'percentage_st_line':
                b = -liquidity.balance * line.amount / 100.0
            elif line.amount_type == 'fixed':
                b = -line.amount
            else:  # regex
                m = re.search(line.amount_string or '', self.payment_ref or '')
                if not m:
                    continue
                groups = [g for g in m.groups() if g is not None]
                b = math.copysign(_num(groups[0] if len(groups) == 1 else f'{groups[0]}.{groups[1]}') if groups else _num(m.group(0)), need or 1.0)
            b = cc.round(b)
            if abs(b) < EPS:
                continue
            partner = line.partner_id or self.partner_id
            account = line.account_id
            if not account and partner:
                account = partner.property_account_receivable_id if need < 0 else partner.property_account_payable_id
            if not account:
                raise UserError(f'Model “{model.name}”: baris tanpa akun dan tanpa mitra.')
            vals.append({'name': line.label or model.name, 'account_id': account.id, 'partner_id': partner.id, 'currency_id': cc.id,
                         'amount_currency': b, 'debit': max(b, 0.0), 'credit': max(-b, 0.0)})
            remaining = cc.round(remaining - b)
        return vals, remaining

    # ------------------------------------------------------------------ rekonsiliasi inti
    def clickerp_reconcile(self, matches=None, writeoff=None, model_id=None):
        """matches: [{aml_id, amount?, full?}]; writeoff: {account_id, label?}; model_id: model rekonsiliasi untuk sisa."""
        self.ensure_one()
        self._clickerp_check_ready()
        if self.is_reconciled:
            raise UserError('Transaksi ini sudah direkonsiliasi.')
        liquidity, suspense, other = self._seek_for_lines()
        if len(liquidity) != 1:
            raise UserError('Jurnal transaksi tidak konsisten (harus tepat satu baris bank/kas).')
        AML, cc = self.env['account.move.line'], self.company_id.currency_id
        allowed = AML.search(self._clickerp_dom())
        need = cc.round(-(liquidity.balance + sum(other.mapped('balance'))))
        counter, planned = [], []
        for m in matches or []:
            aml = AML.browse(int(m['aml_id'])).exists()
            if not aml or aml not in allowed:
                raise UserError('Salah satu item tidak dapat dicocokkan (sudah lunas, draf, atau bukan item yang boleh direkonsiliasi).')
            if aml.currency_id != cc:
                raise UserError(f'Item {aml.move_id.name} bermata uang asing; belum didukung pada versi ini.')
            if m.get('full'):  # 'Lunas penuh': item ditutup seluruhnya, selisihnya dibukukan sebagai write-off
                b = cc.round(-aml.amount_residual)
            else:
                want = abs(float(m['amount'])) if m.get('amount') else abs(aml.amount_residual)
                part = math.copysign(min(abs(aml.amount_residual), want), aml.amount_residual)
                b = cc.round(-part)
                if b * need > 0:  # searah kebutuhan: dibatasi sisa
                    b = math.copysign(min(abs(b), abs(need)), need)
            if abs(b) < EPS:
                continue
            counter.append(self._clickerp_counter_vals(aml, b))
            planned.append(aml)
            need = cc.round(need - b)
        if abs(need) >= EPS and writeoff:
            if not writeoff.get('account_id'):
                raise UserError('Pilih akun untuk selisih.')
            counter.append({'name': writeoff.get('label') or self.payment_ref, 'account_id': int(writeoff['account_id']),
                            'partner_id': self.partner_id.id, 'currency_id': cc.id, 'amount_currency': need,
                            'debit': max(need, 0.0), 'credit': max(-need, 0.0)})
            planned.append(None)
            need = 0.0
        elif abs(need) >= EPS and model_id:
            model = self.env['account.reconcile.model'].browse(int(model_id)).exists()
            if not model:
                raise UserError('Model rekonsiliasi tidak ditemukan.')
            mvals, need = self._clickerp_model_vals(model, need)
            counter += mvals
            planned += [None] * len(mvals)
        if not counter:
            raise UserError('Tidak ada yang dicocokkan. Pilih item, akun, atau model.')
        new_vals = list(counter)
        if abs(need) >= EPS:  # sisa tetap di akun penampung
            sus = suspense[:1]
            new_vals.append({'name': self.payment_ref, 'account_id': (sus.account_id or self.journal_id.suspense_account_id).id,
                             'partner_id': self.partner_id.id, 'currency_id': cc.id, 'amount_currency': need,
                             'debit': max(need, 0.0), 'credit': max(-need, 0.0)})
        before = self.move_id.line_ids
        self.with_context(force_delete=True, skip_readonly_check=True).write(
            {'line_ids': [Command.delete(s.id) for s in suspense] + [Command.create(v) for v in new_vals]})
        fresh, used = self.move_id.line_ids - before, AML
        for aml, v in zip(planned, counter):
            if not aml:
                continue
            line = (fresh - used).filtered(lambda l: l.account_id == aml.account_id and abs(l.balance - v['amount_currency']) < EPS)[:1]
            if line:
                (aml | line).reconcile()
                used |= line
        return self.clickerp_line_info()

    def clickerp_set_account(self, account_id, label=None):
        """'Set Akun': seluruh sisa jumlah dibukukan ke akun pilihan."""
        self.ensure_one()
        return self.clickerp_reconcile(writeoff={'account_id': account_id, 'label': label})

    def clickerp_apply_model(self, model_id):
        self.ensure_one()
        return self.clickerp_reconcile(model_id=model_id)

    def clickerp_undo(self):
        self.action_undo_reconciliation()
        return self.clickerp_line_info()

    def clickerp_delete(self):
        self.unlink()
        return True

    # ------------------------------------------------------------------ otomatis
    def _clickerp_auto_candidates(self, model=None):
        self.ensure_one()
        AML = self.env['account.move.line']
        tol = 0.0
        if model and model.payment_tolerance:
            tol = model.payment_tolerance if model.payment_tolerance_type == 'amount' else abs(self.amount) * model.payment_tolerance / 100.0
        extra = [('amount_residual', '>=', min(self.amount - tol, self.amount + tol)), ('amount_residual', '<=', max(self.amount - tol, self.amount + tol))]
        if self.partner_id:
            extra.append(('partner_id', '=', self.partner_id.id))
        return AML.search(self._clickerp_dom(extra), limit=5)

    def _clickerp_auto_plan(self, auto_models, used=None):
        """Rencana untuk satu transaksi tanpa menulis apa pun: {'model': ...} atau {'aml': ...}; kosong bila tidak ada yang cocok.
        Model otomatis dulu; lalu aturan bawaan (jumlah sama + nomor/rujukan ada di label). `used` = item yang sudah direncanakan."""
        self.ensure_one()
        used = used if used is not None else self.env['account.move.line']
        for model in auto_models:
            if not self._clickerp_model_applies(model):
                continue
            if model.rule_type == 'reco_model':
                return {'model': model}
            cands = self._clickerp_auto_candidates(model) - used
            if len(cands) == 1:
                return {'aml': cands, 'model': model}
        cands = self._clickerp_auto_candidates().filtered(self._clickerp_label_matches) - used
        if len(cands) == 1 and abs(cands.amount_residual - self.amount) < EPS:
            return {'aml': cands}
        return {}

    def clickerp_try_auto(self, auto_models):
        self.ensure_one()
        plan = self._clickerp_auto_plan(auto_models)
        if plan.get('aml'):
            self.clickerp_reconcile(matches=[{'aml_id': plan['aml'].id}])
        elif plan.get('model'):
            self.clickerp_reconcile(model_id=plan['model'].id)
        return bool(plan)

    @api.model
    def _clickerp_auto_scope(self, journal_id=None, limit=500, line_ids=None):
        dom = [('is_reconciled', '=', False)] + ([('journal_id', '=', int(journal_id))] if journal_id else [])
        if line_ids is not None:
            dom.append(('id', 'in', [int(i) for i in line_ids]))
        auto_models = self.env['account.reconcile.model'].search([('trigger', '=', 'auto_reconcile')], order='sequence, id')
        return self.search(dom, order='date, id', limit=limit), auto_models

    @api.model
    def clickerp_auto_preview(self, journal_id=None, limit=500):
        """Daftar yang AKAN direkonsiliasi otomatis, tanpa menulis apa pun; pengguna memilih sebelum menjalankan."""
        lines, auto_models = self._clickerp_auto_scope(journal_id, limit)
        used, out = self.env['account.move.line'], []
        for st in lines:
            plan = st._clickerp_auto_plan(auto_models, used)
            if not plan:
                continue
            aml, model = plan.get('aml'), plan.get('model')
            if aml:
                used |= aml
            exact = bool(aml) and st._clickerp_label_matches(aml) and abs(aml.amount_residual - st.amount) < EPS
            out.append({'id': st.id, 'date': str(st.date), 'label': st.payment_ref or '', 'amount': st.amount,
                        'target': aml.move_id.name if aml else model.name, 'partner': aml.partner_id.display_name or '' if aml else '',
                        'why': 'Nomor dan jumlah sama' if exact else f'Aturan “{model.name}”', 'confidence': 'high' if exact else 'medium'})
        return out

    @api.model
    def clickerp_auto_reconcile(self, journal_id=None, limit=500, line_ids=None):
        lines, auto_models = self._clickerp_auto_scope(journal_id, limit, line_ids)
        done = failed = 0
        for st in lines:
            try:
                with self.env.cr.savepoint():
                    done += 1 if st.clickerp_try_auto(auto_models) else 0
            except UserError:
                failed += 1
        return {'reconciled': done, 'failed': failed}

    # ------------------------------------------------------------------ keluaran untuk layar
    def clickerp_line_info(self):
        self.ensure_one()
        liquidity, _susp, other = self._seek_for_lines()
        return {
            'id': self.id, 'date': str(self.date), 'label': self.payment_ref or '', 'partner': self.partner_id.display_name or self.partner_name or '',
            'partner_unsure': self.clickerp_partner_confidence == 'medium' and not self.is_reconciled,
            'partner_id': self.partner_id.id or False, 'amount': self.amount, 'currency': self.currency_id.name,
            'is_reconciled': self.is_reconciled, 'residual': self.amount_residual,
            'counterparts': [{'id': l.id, 'name': l.name or l.move_id.name, 'account': f'{l.account_id.code} {l.account_id.name}', 'balance': l.balance}
                             for l in other],
            'move_id': self.move_id.id, 'statement': self.statement_id.display_name or '',
        }

    @api.model
    def clickerp_get_lines(self, journal_id, only_open=True, offset=0, limit=40):
        dom = [('journal_id', '=', int(journal_id))] + ([('is_reconciled', '=', False)] if only_open else [])
        lines = self.search(dom, order='date desc, id desc', limit=limit, offset=offset)
        return {'lines': [l.clickerp_line_info() for l in lines], 'total': self.search_count(dom),
                'open_total': self.search_count([('journal_id', '=', int(journal_id)), ('is_reconciled', '=', False)])}

    @api.model
    def clickerp_journals(self):
        out = []
        for j in self.env['account.journal'].search([('type', 'in', ('bank', 'cash', 'credit')), ('company_id', '=', self.env.company.id)]):
            out.append({'id': j.id, 'name': j.name, 'type': j.type,
                        'open': self.search_count([('journal_id', '=', j.id), ('is_reconciled', '=', False)])})
        return out


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    def action_clickerp_reconcile_selected(self):
        """Netting tanpa transaksi bank (Akuntansi ‣ Akuntansi ‣ Rekonsiliasi): rekonsiliasi item jurnal terpilih."""
        lines = self.filtered(lambda l: not l.reconciled and l.account_id.reconcile)
        if len(lines) < 2:
            raise UserError('Pilih minimal dua item jurnal yang belum direkonsiliasi dan berakun dapat-direkonsiliasi.')
        if len(lines.account_id) > 1:
            raise UserError('Semua item harus berakun sama.')
        total = sum(lines.mapped('balance'))
        lines.reconcile()
        msg = 'Item direkonsiliasi penuh.' if abs(total) < EPS else f'Rekonsiliasi sebagian: selisih {formatLang(self.env, total, currency_obj=lines.company_id[:1].currency_id)} tersisa terbuka.'
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'title': 'Rekonsiliasi', 'message': msg, 'type': 'success'}}
