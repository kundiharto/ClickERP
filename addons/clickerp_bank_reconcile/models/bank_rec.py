"""Mesin rekonsiliasi bank di atas struktur transaksi bawaan Community:
jurnal transaksi = 1 baris likuiditas + baris penampung (suspense). Rekonsiliasi mengganti baris penampung dengan baris lawan
yang dicocokkan (`reconcile()`) ke item jurnal yang ada; sisa jumlah menjadi selisih (write-off) atau tetap di penampung.
Semua dengan env pengguna (tanpa sudo).

Mata uang asing: T = mata uang transaksi (baris penampung), C = mata uang perusahaan. Dokumen dalam T dinilai dengan kurs transaksi itu sendiri;
dokumen dalam mata uang lain dinilai dengan kurs yang benar-benar terjadi (rupiah keluar ÷ valas dilunasi). Selisihnya terhadap nilai buku
dibukukan ke akun selisih kurs perusahaan oleh `reconcile()` bawaan."""
import math
import re

from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Domain
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_guide.navigation import settings_error

EPS = 0.005
RECV_PAY = ('asset_receivable', 'liability_payable')
# Kata yang ada di hampir semua keterangan bank atau nama perusahaan, jadi tidak menunjuk siapa pun.
COMMON_WORDS = frozenset('pt cv ud pd tb fa tbk persero perseroan terbatas toko bapak ibu trf trsf tf transfer pembayaran bayar pelunasan setoran kiriman uang dana dari ke '
                         'untuk an atas nama no nomor ref inv invoice faktur tagihan order po so dp bi fast bifast rtgs skn llg kliring ebanking banking mbanking internet mobile '
                         'cr db kr dr via online atm edc switching biaya admin rp idr dan the ltd inc co'.split())
OPEN_BALANCE = ('asset_current', 'asset_prepayments', 'asset_non_current', 'liability_current', 'liability_non_current')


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
    def _clickerp_currency(self):
        """Mata uang transaksi: mata uang asing di mutasi, atau mata uang jurnalnya, atau rupiah."""
        self.ensure_one()
        return self.foreign_currency_id or self.journal_id.currency_id or self.company_id.currency_id

    def _clickerp_amount(self):
        """Jumlah transaksi dalam mata uang transaksi."""
        self.ensure_one()
        return self.amount_currency if self.foreign_currency_id else self.amount

    def _clickerp_open(self):
        """Yang masih harus ditutup: (dalam mata uang transaksi, dalam mata uang perusahaan), bertanda saldo jurnal."""
        self.ensure_one()
        liquidity, suspense, other = self._seek_for_lines()
        cc = self.company_id.currency_id
        if self._clickerp_currency() == cc:
            need = cc.round(-(liquidity.balance + sum(other.mapped('balance'))))
            return need, need
        return sum(suspense.mapped('amount_currency')), sum(suspense.mapped('balance'))

    def _clickerp_dom(self, *extra):
        """Domain item terbuka bawaan Community digabung (AND) dengan kondisi tambahan."""
        dom = Domain(self._get_default_amls_matching_domain())
        for e in extra:
            dom &= Domain(e)
        return dom

    def _clickerp_offer_dom(self, *extra):
        """Yang boleh ditawarkan sendiri: piutang, utang, pembayaran, dan saldo terbuka di jurnal biasa (mis. utang gaji). Baris pendapatan,
        biaya, dan mutasi bank lain bisa saja berjumlah sama, tetapi bukan yang dibayar transaksi ini; itu hanya lewat pencarian."""
        return self._clickerp_dom(Domain('account_id.account_type', 'in', RECV_PAY) | Domain('payment_id', '!=', False) | (
            Domain('move_id.move_type', '=', 'entry') & Domain('account_id.account_type', 'in', OPEN_BALANCE)), *extra)

    def _clickerp_item(self, aml):
        cc = self.company_id.currency_id
        foreign = aml.currency_id != cc or self._clickerp_currency() != cc
        owner = self._clickerp_owner(aml)
        return {'foreign': foreign, 'owner': owner.commercial_partner_id.id, 'owner_name': owner.display_name or '', 'currency': aml.currency_id.name, 'residual_currency': aml.amount_residual_currency,
                'id': aml.id, 'move_name': aml.move_id.name or '', 'label': aml.name or '', 'partner': aml.partner_id.display_name or '',
                'date': str(aml.date), 'due': str(aml.date_maturity or ''), 'account': f'{aml.account_id.code} {aml.account_id.name}',
                'residual': aml.amount_residual, 'ref': aml.move_id.ref or aml.move_id.payment_reference or ''}

    @api.model
    def _clickerp_owner(self, amls):
        """Pemilik uangnya bila semua dokumen yang dipilih piutang atau utang satu mitra; selain itu kosong, karena orang yang harus menentukan."""
        if not amls or any(aml.account_id.account_type not in RECV_PAY for aml in amls) or len(amls.account_id) != 1 or len(amls.partner_id.commercial_partner_id) != 1:
            return self.env['res.partner']
        return amls.partner_id if len(amls.partner_id) == 1 else amls.partner_id.commercial_partner_id

    def _clickerp_vals(self, name, account, partner, currency, amount_currency, balance):
        return {'name': name, 'account_id': account.id, 'partner_id': partner.id, 'currency_id': currency.id, 'amount_currency': amount_currency,
                'debit': max(balance, 0.0), 'credit': max(-balance, 0.0)}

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

    # ------------------------------------------------------------------ nama di keterangan
    @api.model
    def _clickerp_words(self, text):
        """Kata yang dapat menunjuk seseorang atau perusahaan, tanpa kata umum, angka, dan singkatan dua huruf."""
        return [w for w in re.findall(r'[^\W_]+', (text or '').lower()) if len(w) > 2 and w not in COMMON_WORDS and not any(ch.isdigit() for ch in w)]

    def _clickerp_name_score(self, words, partner):
        """Bagian (0–1) kata nama mitra yang tertulis di keterangan. Bank sering memotong nama, jadi potongan awal minimal empat huruf ikut dihitung."""
        name = dict.fromkeys(self._clickerp_words(partner.name))
        found = sum(any(w == n or (len(w) > 3 and n.startswith(w)) for w in words) for n in name)
        return found / len(name) if name else 0.0

    def _clickerp_named(self):
        """{mitra: 'sole' | 'similar'} yang namanya tertulis di keterangan dan masih punya tagihan terbuka searah transaksi ini.
        'similar' = ada lebih dari satu nama yang sama cocoknya, jadi orang yang memilih."""
        self.ensure_one()
        words = self._clickerp_words(f'{self.payment_ref or ""} {self.partner_name or ""}')
        if not words or self.partner_id:   # mitra yang sudah terisi lebih kuat daripada tebakan nama
            return {}
        groups = self.env['account.move.line']._read_group(self._clickerp_dom([
            ('account_id.account_type', 'in', RECV_PAY), ('partner_id', '!=', False), ('balance', '>' if self.amount > 0 else '<', 0)]), ['partner_id'])
        scores = {}
        for partner, in groups:
            owner = partner.commercial_partner_id
            scores[owner] = max(scores.get(owner, 0.0), self._clickerp_name_score(words, owner), self._clickerp_name_score(words, partner))
        found = [owner for owner, score in scores.items() if score > 0.5]   # separuh nama saja terlalu sering kebetulan
        return {owner: 'sole' if len(found) == 1 else 'similar' for owner in found}

    # ------------------------------------------------------------------ saran & pencarian
    def clickerp_suggest(self):
        """Saran item untuk dicocokkan: skor dari label (nomor/rujukan), jumlah sama, mitra, dan nama yang tertulis di keterangan."""
        self.ensure_one()
        if self.is_reconciled:
            return []
        AML, cc = self.env['account.move.line'], self.company_id.currency_id
        currency, amount = self._clickerp_currency(), self._clickerp_amount()
        cands = AML.search(self._clickerp_offer_dom([('currency_id', '=', currency.id), ('amount_residual_currency', '=', amount)]), limit=30)
        if self.partner_id:
            # Mitra sama saja hanya berarti untuk piutang, utang, dan pembayaran; bukan baris pendapatan atau biaya di fakturnya.
            cands |= AML.search(self._clickerp_dom([('partner_id', '=', self.partner_id.id), '|', ('account_id.account_type', 'in', RECV_PAY), ('payment_id', '!=', False)]), limit=50)
        if self.payment_ref:
            cands |= AML.search(self._clickerp_dom([('account_id.account_type', 'in', RECV_PAY)]), order='date desc, id desc', limit=300).filtered(
                self._clickerp_label_matches)
        # Tagihan valas yang dibayar dari rekening bermata uang lain: jumlahnya hanya mendekati, menurut kurs hari itu.
        cands |= AML.search(self._clickerp_dom([('currency_id', 'not in', (currency | cc).ids), ('account_id.account_type', 'in', RECV_PAY),
                                                ('balance', '>' if self.amount > 0 else '<', 0)]), order='date desc, id desc', limit=200).filtered(self._clickerp_near)
        named = self._clickerp_named()
        for owner in named:
            cands |= AML.search(self._clickerp_dom([('partner_id', 'child_of', owner.id), ('account_id.account_type', 'in', RECV_PAY),
                                                    ('balance', '>' if self.amount > 0 else '<', 0)]), order='date_maturity, date, id', limit=20)
        scored = []
        for a in cands:
            score, why = 0, []
            if self._clickerp_label_matches(a):
                score += 50
                why.append('Label memuat nomor/rujukan')
            if a.currency_id == currency and currency.compare_amounts(a.amount_residual_currency, amount) == 0:
                score += 30
                why.append('Jumlah sama')
            elif a.currency_id != currency and self._clickerp_near(a):
                score += 20
                why.append(f'Jumlah mendekati menurut kurs {self.date}')
            if self.partner_id and a.partner_id == self.partner_id:
                score += 10
                why.append('Mitra sama')
            match = named.get(a.partner_id.commercial_partner_id)
            if match:
                score += 20 if match == 'sole' else 10
                why.append('Nama tertulis di keterangan' if match == 'sole' else 'Nama mirip dengan keterangan, pilih yang benar')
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
                conds += [[(name, '=', signed)] for name in ('amount_residual', 'amount_residual_currency') for signed in (value, -value)]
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

    def _clickerp_model_vals(self, model, need, rate):
        """Baris lawan dari baris-baris model. `need` = saldo yang masih harus ditutup dalam mata uang transaksi; `rate` = nilai rupiahnya per satuan."""
        currency, cc = self._clickerp_currency(), self.company_id.currency_id
        vals, remaining = [], need
        for line in model.line_ids.sorted('sequence'):
            if line.amount_type == 'percentage':
                b = remaining * line.amount / 100.0
            elif line.amount_type == 'percentage_st_line':
                b = -self._clickerp_amount() * line.amount / 100.0
            elif line.amount_type == 'fixed':
                b = -line.amount
            else:  # regex
                m = re.search(line.amount_string or '', self.payment_ref or '')
                if not m:
                    continue
                groups = [g for g in m.groups() if g is not None]
                b = math.copysign(_num(groups[0] if len(groups) == 1 else f'{groups[0]}.{groups[1]}') if groups else _num(m.group(0)), need or 1.0)
            b = currency.round(b)
            if currency.is_zero(b):
                continue
            partner = line.partner_id or self.partner_id
            account = line.account_id
            if not account and partner:
                account = partner.property_account_receivable_id if need < 0 else partner.property_account_payable_id
            if not account:
                raise UserError(f'Model “{model.name}”: baris tanpa akun dan tanpa mitra.')
            vals.append(self._clickerp_vals(line.label or model.name, account, partner, currency, b, cc.round(b * rate)))
            remaining = currency.round(remaining - b)
        return vals, remaining

    # ------------------------------------------------------------------ mata uang asing
    def _clickerp_table_rate(self, currency):
        """Rupiah per satuan valas pada tanggal transaksi, menurut tabel kurs."""
        return currency._get_conversion_rate(currency, self.company_id.currency_id, self.company_id, self.date)

    def _clickerp_value_now(self, aml, part=None):
        """Nilai item menurut kurs tanggal transaksi, dalam mata uang perusahaan."""
        part = aml.amount_residual_currency if part is None else part
        return part * self._clickerp_table_rate(aml.currency_id)

    def _clickerp_within_tolerance(self, actual, expected):
        limit = self.company_id.clickerp_fx_tolerance or 0.0
        return bool(expected) and abs(actual / expected - 1) * 100 <= limit + 1e-9

    def _clickerp_near(self, aml):
        liquidity = self._seek_for_lines()[0]
        return self._clickerp_within_tolerance(sum(liquidity.mapped('balance')), self._clickerp_value_now(aml))

    def _clickerp_cross(self, amls, need):
        """Item yang mata uangnya bukan mata uang transaksi. `amls` = [(item, bagian yang dilunasi dalam mata uang item)], `need` = rupiah yang tersedia.
        Rupiahnya dibagi menurut nilai masing-masing, sehingga semuanya memakai satu kurs yang benar-benar terjadi."""
        cc = self.company_id.currency_id
        expected = [self._clickerp_value_now(aml, part) for aml, part in amls]
        total = sum(expected)
        if not self._clickerp_within_tolerance(-need, total):
            raise settings_error(self.env, f'Nilai transaksi {formatLang(self.env, abs(need), currency_obj=cc)} terlalu jauh dari nilai dokumennya menurut kurs {self.date}, '
                            f'yaitu {formatLang(self.env, abs(total), currency_obj=cc)}. Untuk pembayaran sebagian, isi jumlah valas yang dibayar. '
                            f'Batas perbedaannya {self.company_id.clickerp_fx_tolerance:g}% (Pengaturan ▸ Penagihan ▸ Rekonsiliasi Bank).',
                                 'account', 'clickerp_fx_tolerance', 'Buka Batas Selisih Kurs')
        result, left = [], need
        for index, ((aml, part), value) in enumerate(zip(amls, expected)):
            balance = left if index == len(amls) - 1 else cc.round(need * value / total)
            left = cc.round(left - balance)
            result.append((aml, part, balance))
        return result

    # ------------------------------------------------------------------ rekonsiliasi inti
    def _clickerp_plan(self, matches=None, writeoff=None, model_id=None):
        """Menghitung baris lawan tanpa menulis apa pun: ([(nilai baris, item | None, rincian)], sisa mata uang transaksi, sisa rupiah).
        Dipakai pratinjau maupun Validasi, jadi yang terlihat sama dengan yang dibukukan."""
        self.ensure_one()
        if self.is_reconciled:
            raise UserError('Transaksi ini sudah direkonsiliasi.')
        if len(self._seek_for_lines()[0]) != 1:
            raise UserError('Jurnal transaksi tidak konsisten (harus tepat satu baris bank/kas).')
        AML, cc, currency = self.env['account.move.line'], self.company_id.currency_id, self._clickerp_currency()
        allowed = AML.search(self._clickerp_dom([('id', 'in', [int(m['aml_id']) for m in matches or []])]))
        need, need_cc = self._clickerp_open()
        rate = need_cc / need if need else 0.0   # rupiah per satuan mata uang transaksi
        plan, cross, seen = [], [], set()
        for m in matches or []:
            aml = AML.browse(int(m['aml_id'])).exists()
            if not aml or aml not in allowed or aml.id in seen:
                raise UserError('Salah satu item tidak dapat dicocokkan (sudah lunas, draf, atau bukan item yang boleh direkonsiliasi).')
            seen.add(aml.id)
            residual = aml.amount_residual_currency
            want = abs(float(m['amount'])) if m.get('amount') and not m.get('full') else abs(residual)
            part = math.copysign(min(abs(residual), want), residual)
            if aml.currency_id != currency:
                cross.append((aml, part))
                continue
            b = currency.round(-part)
            if not m.get('full') and b * need > 0:  # searah kebutuhan: dibatasi sisa. 'Lunas penuh' menutup seluruhnya, selisihnya jadi write-off.
                b = math.copysign(min(abs(b), abs(need)), need)
            if currency.is_zero(b):
                continue
            left = currency.round(need - b)
            # Bagian yang menghabiskan transaksi mengambil semua sisa rupiahnya, supaya pembulatan kurs tidak menyisakan apa pun.
            balance = need_cc if currency.is_zero(left) else cc.round(b * rate)
            plan.append((self._clickerp_vals(aml.move_id.name or aml.name or self.payment_ref, aml.account_id, aml.partner_id, currency, b, balance), aml, {}))
            need, need_cc = left, cc.round(need_cc - balance)
        if cross:
            if writeoff or model_id:
                raise UserError('Pembayaran beda mata uang memakai seluruh nilai transaksi, dan selisihnya menjadi selisih kurs. Kosongkan akun atau model selisihnya.')
            if currency.is_zero(need) or any(part * need > 0 for _aml, part in cross):
                raise UserError('Transaksi ini tidak punya sisa untuk melunasi item bermata uang lain itu.')
            for aml, part, balance in self._clickerp_cross(cross, need_cc):
                amount = -part
                if aml.currency_id == cc:
                    # Dokumen rupiah dibayar dari rekening valas: dokumennya lunas senilai rupiahnya, sisanya selisih kurs.
                    plan.append((self._clickerp_vals(aml.move_id.name or self.payment_ref, aml.account_id, aml.partner_id, cc, amount, amount), aml, {'given': balance}))
                    gap = cc.round(balance - amount)
                    if not cc.is_zero(gap):
                        plan.append((self._clickerp_vals('Selisih kurs', self._clickerp_exchange_account(gap), aml.partner_id, cc, gap, gap), None, {}))
                else:
                    plan.append((self._clickerp_vals(aml.move_id.name or self.payment_ref, aml.account_id, aml.partner_id, aml.currency_id, amount, balance), aml, {}))
            need = need_cc = 0.0
        chosen = AML.browse(seen)
        owner = self._clickerp_owner(chosen)
        if writeoff and writeoff.get('keep_credit') and not self._clickerp_over(plan, need, owner):
            raise UserError('Kelebihannya belum bisa disimpan sebagai kredit. Pilih dokumen dari satu pelanggan atau pemasok yang nilainya lebih kecil dari transaksinya.')
        if not currency.is_zero(need) and writeoff:
            if writeoff.get('keep_credit'):
                account, label = chosen.account_id, writeoff.get('label') or f'Kelebihan bayar {self.payment_ref or ""}'.strip()
            elif not writeoff.get('account_id'):
                raise UserError('Pilih akun untuk selisih.')
            else:
                account, label = self.env['account.account'].browse(int(writeoff['account_id'])).exists(), writeoff.get('label') or self.payment_ref
            open_account = account.account_type in RECV_PAY
            partner = owner or self.partner_id if open_account else self.partner_id or owner
            if open_account and not partner:
                raise UserError('Uang ini milik siapa? Pilih dulu faktur atau tagihannya, supaya sisanya tercatat atas nama pelanggan atau pemasok itu.')
            plan.append((self._clickerp_vals(label, account, partner, currency, need, need_cc), None, {'writeoff': True}))
            need = need_cc = 0.0
        elif not currency.is_zero(need) and model_id:
            model = self.env['account.reconcile.model'].browse(int(model_id)).exists()
            if not model:
                raise UserError('Model rekonsiliasi tidak ditemukan.')
            vals, left = self._clickerp_model_vals(model, need, rate)
            if vals and currency.is_zero(left):   # sisa pembulatan rupiah ikut ke baris terakhir
                gap = cc.round(need_cc - sum(v['debit'] - v['credit'] for v in vals))
                balance = vals[-1]['debit'] - vals[-1]['credit'] + gap
                vals[-1].update(debit=max(balance, 0.0), credit=max(-balance, 0.0))
            plan += [(v, None, {}) for v in vals]
            need_cc = cc.round(need_cc - sum(v['debit'] - v['credit'] for v in vals))
            need = left
        return plan, need, need_cc

    def _clickerp_over(self, plan, need, owner):
        """Transaksinya lebih besar dari dokumen yang dilunasi, dan pemiliknya jelas."""
        paid = sum(vals['amount_currency'] for vals, aml, _extra in plan if aml)
        return bool(owner) and need * paid > 0 and not self._clickerp_currency().is_zero(need)

    def _clickerp_exchange_account(self, balance):
        """Akun selisih kurs perusahaan: debit = rugi, kredit = laba."""
        company = self.company_id
        account = company.expense_currency_exchange_account_id if balance > 0 else company.income_currency_exchange_account_id
        if not account:
            raise settings_error(self.env, 'Akun laba/rugi selisih kurs belum diisi. Lengkapi di Pengaturan ▸ Penagihan.',
                                 'account', button='Buka Pengaturan')
        return account

    def clickerp_preview(self, matches=None, writeoff=None, model_id=None):
        """Yang akan dibukukan bila Validasi diklik: valas, kurs, rupiah, dan selisih kurs per item (laba positif, rugi negatif)."""
        try:
            plan, need, need_cc = self._clickerp_plan(matches, writeoff, model_id)
        except UserError as error:
            return {'error': str(error), 'rows': [], 'remainder': 0, 'exchange': 0, 'credit_to': ''}
        cc, rows, exchange = self.company_id.currency_id, [], 0.0
        need_open, need_open_cc = self._clickerp_open()
        for vals, aml, extra in plan:
            balance = vals['debit'] - vals['credit']
            if not aml:
                continue
            residual = aml.amount_residual_currency
            booked = aml.amount_residual * abs(vals['amount_currency'] / residual) if residual else 0.0
            gain = cc.round(-(extra.get('given', balance) + booked))
            exchange += gain
            # Kurs yang terjadi: untuk dokumen rupiah yang dibayar dari rekening valas, kursnya milik transaksinya.
            rate = abs(need_open_cc / need_open) if aml.currency_id == cc and need_open else abs(balance / vals['amount_currency'])
            rows.append({'id': aml.id, 'name': aml.move_id.name, 'currency': aml.currency_id.name, 'amount': abs(vals['amount_currency']), 'rate': rate,
                         'balance': abs(extra.get('given', balance)), 'exchange': gain, 'left': abs(residual) - abs(vals['amount_currency'])})
        owner = self._clickerp_owner(self.env['account.move.line'].browse([aml.id for _vals, aml, _extra in plan if aml]))
        return {'credit_to': owner.display_name if self._clickerp_over(plan, need, owner) else '', 'rows': rows, 'remainder': -need, 'remainder_cc': -need_cc, 'exchange': cc.round(exchange), 'currency': self._clickerp_currency().name}

    def clickerp_reconcile(self, matches=None, writeoff=None, model_id=None):
        """matches: [{aml_id, amount?, full?}], jumlah dalam mata uang item; model_id: model rekonsiliasi untuk sisa.
        writeoff: {account_id, label?}, atau {keep_credit: True} supaya kelebihannya menjadi kredit pemilik dokumennya."""
        plan, need, need_cc = self._clickerp_plan(matches, writeoff, model_id)
        if not plan:
            raise UserError('Tidak ada yang dicocokkan. Pilih item, akun, atau model.')
        currency, cc = self._clickerp_currency(), self.company_id.currency_id
        suspense = self._seek_for_lines()[1]
        new_vals = [vals for vals, _aml, _extra in plan]
        if not currency.is_zero(need) or not cc.is_zero(need_cc):  # sisa tetap di akun penampung
            account = suspense[:1].account_id or self.journal_id.suspense_account_id
            new_vals.append(self._clickerp_vals(self.payment_ref, account, self.partner_id, currency, need, need_cc))
        before = self.move_id.line_ids
        self.with_context(force_delete=True, skip_readonly_check=True).write(
            {'line_ids': [Command.delete(s.id) for s in suspense] + [Command.create(v) for v in new_vals]})
        fresh, used = self.move_id.line_ids - before, self.env['account.move.line']
        for vals, aml, _extra in plan:
            if not aml:
                continue
            line = (fresh - used).filtered(lambda l: l.account_id == aml.account_id and l.currency_id == aml.currency_id
                                           and abs(l.balance - (vals['debit'] - vals['credit'])) < EPS
                                           and aml.currency_id.compare_amounts(l.amount_currency, vals['amount_currency']) == 0)[:1]
            if not line:   # jangan pernah membukukan tanpa melunasi dokumennya
                raise UserError(f'Baris lawan untuk {aml.move_id.name} tidak terbentuk. Tidak ada yang dibukukan.')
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
        extra = [('currency_id', '=', self.company_id.currency_id.id), ('amount_residual', '>=', min(self.amount - tol, self.amount + tol)), ('amount_residual', '<=', max(self.amount - tol, self.amount + tol))]
        if self.partner_id:
            extra.append(('partner_id', '=', self.partner_id.id))
        return AML.search(self._clickerp_offer_dom(extra), limit=5)

    def _clickerp_auto_plan(self, auto_models, used=None):
        """Rencana untuk satu transaksi tanpa menulis apa pun: {'model': ...} atau {'aml': ...}; kosong bila tidak ada yang cocok.
        Model otomatis dulu; lalu aturan bawaan (jumlah sama + nomor/rujukan ada di label). `used` = item yang sudah direncanakan."""
        self.ensure_one()
        if self._clickerp_currency() != self.company_id.currency_id:
            return {}   # valas selalu dilihat orang: kursnya menentukan laba rugi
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
        cc, currency = self.company_id.currency_id, self._clickerp_currency()
        foreign = currency != cc
        return {
            'foreign': foreign, 'balance': sum(liquidity.mapped('balance')), 'company_currency': cc.name, 'transaction_currency': currency.name,
            'transaction_amount': self._clickerp_amount(),
            'id': self.id, 'date': str(self.date), 'label': self.payment_ref or '', 'partner': self.partner_id.display_name or self.partner_name or '',
            'partner_unsure': self.clickerp_partner_confidence == 'medium' and not self.is_reconciled,
            'partner_id': self.partner_id.id or False, 'amount': self.amount, 'currency': (self.journal_id.currency_id or cc).name,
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
