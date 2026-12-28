"""Siapa pemilik uang ini, dan untuk tagihan yang mana.

Bukti dasarnya memakai mesin rekonsiliasi yang ada (`clickerp_suggest`, `clickerp_combos`). Di sini ditambahkan rekening pengirim, riwayat, tanggal,
dan data yang bertentangan, lalu semuanya diterjemahkan ke lima tingkat lewat aturan tertulis. Tidak ada yang dibukukan di berkas ini."""
from datetime import timedelta

from odoo import models
from odoo.tools.sql import escape_psql
from odoo.tools.misc import formatLang

from odoo.addons.clickerp_smartfill.lib.identifiers import compact

LEVELS = [('exact', 'Persis'), ('strong', 'Kuat'), ('possible', 'Mungkin'), ('weak', 'Lemah'), ('none', 'Tidak Ada')]
ORDER = [key for key, _label in LEVELS]
NEAR_DAYS = 7       # jarak ke jatuh tempo yang masih dianggap wajar
RECENT = 300        # faktur lunas terbaru yang nomornya dicari di keterangan


def lower(level):
    return ORDER[min(ORDER.index(level) + 1, ORDER.index('weak'))]


class AccountBankStatementLine(models.Model):
    _inherit = 'account.bank.statement.line'

    # ------------------------------------------------------------------ pengirim
    def _money_owner(self):
        """Mitra yang akhirnya memiliki uang ini: yang terisi di mutasinya, atau pemilik dokumen yang dilunasinya."""
        self.ensure_one()
        paid = self.move_id.line_ids.filtered(lambda aml: aml.account_id.account_type == 'asset_receivable').partner_id
        return (self.partner_id or paid).commercial_partner_id

    def _money_senders(self):
        """{mitra: alasan} menurut nomor rekening pengirimnya: terdaftar di kontak, atau pernah membayar dari rekening itu."""
        self.ensure_one()
        number, found = self.sanitized_account_number, {}
        if not number:
            return found
        for bank in self.env['res.partner.bank'].search([('sanitized_account_number', '=', number)]):
            found[bank.partner_id.commercial_partner_id] = self.env._('rekening pengirimnya terdaftar atas nama ini')
        for line in self.search([('id', '!=', self.id), ('company_id', '=', self.company_id.id), ('account_number', '=', number), ('amount', '>', 0),
                                 ('is_reconciled', '=', True)], order='date desc, id desc', limit=20):
            for partner in line._money_owner():
                found.setdefault(partner, self.env._('rekening ini pernah membayar untuk pelanggan ini'))
        return found

    def _money_past_names(self):
        """Mitra yang dulu membayar dengan nama pengirim yang sama persis."""
        name = (self.partner_name or '').strip()
        if len(name) < 4:
            return self.env['res.partner']
        lines = self.search([('id', '!=', self.id), ('company_id', '=', self.company_id.id), ('partner_name', '=ilike', escape_psql(name)), ('amount', '>', 0), ('is_reconciled', '=', True)],
                            order='date desc, id desc', limit=20)
        return self.env['res.partner'].union([line._money_owner() for line in lines])

    # ------------------------------------------------------------------ kandidat
    def _money_candidates(self):
        """[{kind, level, partner, amls, name, amount, reasons, notes, conflicts, action, ...}] yang terbaik lebih dulu."""
        self.ensure_one()
        senders, past = self._money_senders(), self._money_past_names()
        AML = self.env['account.move.line']
        items = AML.browse([item['id'] for item in self.clickerp_suggest()])
        owners = self.env['res.partner'].union([*senders, past])
        if owners:
            items |= AML.search(self._clickerp_dom([('partner_id', 'child_of', owners.ids), ('account_id.account_type', '=', 'asset_receivable'), ('amount_residual', '>', 0)]),
                                order='date_maturity, date, id', limit=20)
        items = items.filtered(lambda aml: aml.balance > 0 and (aml.payment_id or aml.account_id.account_type == 'asset_receivable'))
        named = self._clickerp_named()
        found = [candidate for aml in items if (candidate := self._money_item(aml, senders, past, named))]
        best = [c for c in found if c['level'] in ('exact', 'strong')]
        if len(best) > 1:       # beberapa yang sama kuatnya: orang yang memilih
            for candidate in best:
                candidate['level'] = 'possible'
                candidate['notes'].append(self.env._('ada kandidat lain yang sama kuatnya'))
        found += self._money_combos() + self._money_paid_invoices()
        for candidate in found:
            candidate['action'] = self._money_advice(candidate)
        return sorted(found, key=lambda c: (ORDER.index(c['level']), -len(c['reasons']), c['date']))

    def _money_item(self, aml, senders, past, named):
        """Nilai satu tagihan terbuka. Bukti kuat: nomor, jumlah, rekening, referensi bank, atau mitra yang sudah diisi orang."""
        _, partner, currency, amount = self.env._, aml.partner_id.commercial_partner_id, self._clickerp_currency(), self._clickerp_amount()
        money = lambda value: formatLang(self.env, abs(value), currency_obj=currency)     # noqa: E731
        strong, weak, notes, conflicts = [], [], [], []
        reference = compact(self.clickerp_bank_ref)
        number = self._clickerp_label_matches(aml)
        if number:
            strong.append(_('nomor dokumennya tertulis di keterangan'))
        if len(reference) > 5 and reference == compact(aml.payment_id.payment_reference):
            number = True
            strong.append(_('referensi banknya sama'))
        gap = amount - aml.amount_residual_currency
        same = aml.currency_id == currency and currency.is_zero(gap)
        if same:
            strong.append(_('jumlahnya sama persis'))
        elif aml.currency_id != currency:
            if self._clickerp_near(aml):
                weak.append(_('jumlahnya mendekati menurut kurs hari itu'))
        else:
            notes.append(_('uangnya lebih %s dari sisa tagihan', money(gap)) if gap > 0 else _('uangnya kurang %s dari sisa tagihan', money(gap)))
        if partner in senders:
            strong.append(senders[partner])
        elif senders:
            conflicts.append(_('rekening pengirimnya milik %s', ', '.join(p.name for p in senders)))
        if partner in past:
            weak.append(_('nama pengirim ini pernah membayar untuk pelanggan ini'))
        filled = self.partner_id.commercial_partner_id
        if filled and self.clickerp_partner_confidence != 'high':       # 'high' berasal dari rekeningnya, jadi sudah dihitung di atas
            guess = self.clickerp_partner_confidence == 'medium'
            if filled == partner:
                (weak if guess else strong).append(_('nama pengirimnya sama') if guess else _('mitranya sudah diisi'))
            elif not guess:
                conflicts.append(_('mitra di mutasinya %s', filled.name))
        if partner in named:
            weak.append(_('namanya tertulis di keterangan') if named[partner] == 'sole' else _('namanya mirip dengan keterangan'))
        elif len(named) == 1 and 'sole' in named.values():
            conflicts.append(_('keterangannya menyebut %s', next(iter(named)).name))
        due = aml.date_maturity or aml.date
        if (strong or weak) and abs((self.date - due).days) <= NEAR_DAYS:
            weak.append(_('dekat dengan jatuh temponya'))
        if self.date < aml.date:
            conflicts.append(_('uangnya masuk sebelum dokumennya terbit'))
        if not strong and not weak:
            return None
        if number and same:
            level = 'exact'
        elif len(strong) > 1:
            level = 'strong'
        else:
            level = 'possible' if strong or len(weak) > 1 else 'weak'
        return {'kind': 'item', 'level': lower(level) if conflicts else level, 'partner': partner, 'amls': aml, 'name': aml.move_id.name or aml.name or '', 'date': due,
                'amount': aml.amount_residual_currency, 'currency': aml.currency_id, 'reasons': strong + weak, 'notes': notes, 'conflicts': conflicts, 'gap': gap if not same else 0.0,
                'deduction': None, 'numbered': number}

    def _money_combos(self):
        """Satu transfer untuk beberapa faktur, menurut mesin gabungan yang ada."""
        out, currency = [], self._clickerp_currency()
        for combo in self.clickerp_combos()['combos'][:3]:
            amls = self.env['account.move.line'].browse([item['id'] for item in combo['items']])
            reasons = [self.env._('jumlah %s dokumen sama dengan uangnya', len(amls))]
            if combo['mentioned']:
                reasons.append(self.env._('%s nomornya tertulis di keterangan', combo['mentioned']))
            deduction = combo['deduction']
            out.append({'kind': 'combo', 'level': {'high': 'strong', 'medium': 'possible', 'low': 'weak'}[combo['confidence']], 'partner': amls.partner_id.commercial_partner_id[:1], 'amls': amls,
                        'name': ', '.join(amls.move_id.mapped('name')), 'date': min(aml.date_maturity or aml.date for aml in amls), 'amount': combo['total'], 'currency': currency,
                        'reasons': reasons, 'notes': [self.env._('setelah %s', deduction['label'])] if deduction else [], 'conflicts': [], 'gap': 0.0, 'deduction': deduction, 'numbered': bool(combo['mentioned'])})
        return out

    def _money_paid_invoices(self):
        """Faktur yang nomornya disebut, padahal sudah lunas: kemungkinan bayar ganda."""
        if not any(ch.isdigit() for ch in self.payment_ref or ''):
            return []
        moves = self.env['account.move'].search([('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('company_id', '=', self.company_id.id), ('amount_total', '>', 0),
                                                 ('payment_state', 'in', ('paid', 'in_payment', 'reversed'))], order='invoice_date desc, id desc', limit=RECENT)
        moves = moves.filtered(lambda move: any(self._clickerp_label_has(self.payment_ref, number) for number in (move.name, move.payment_reference, move.ref)))
        return [{'kind': 'paid', 'level': 'strong' if move.currency_id == self._clickerp_currency() and move.currency_id.compare_amounts(move.amount_total, self._clickerp_amount()) == 0 else 'possible',
                 'partner': move.commercial_partner_id, 'amls': self.env['account.move.line'], 'name': move.name, 'date': move.invoice_date_due or move.date, 'amount': move.amount_total,
                 'currency': move.currency_id, 'reasons': [self.env._('nomor dokumennya tertulis di keterangan')], 'notes': [], 'conflicts': [self.env._('piutangnya sudah dihapus: buka fakturnya, klik “Pulihkan”, lalu cocokkan') if 'bad_debt_state' in move._fields and move.bad_debt_state == 'posted' else self.env._('fakturnya sudah lunas')], 'gap': 0.0,
                 'deduction': None, 'numbered': True} for move in moves[:3]]

    def _money_advice(self, candidate):
        _ = self.env._
        if candidate['kind'] == 'paid':
            return _('Tanyakan ke pelanggan: dipakai untuk tagihan lain, atau dikembalikan')
        if candidate['level'] in ('exact', 'strong'):
            return (_('Lunasi, sisanya simpan sebagai kredit pelanggan') if candidate['gap'] > 0 else _('Cocokkan sebagai pembayaran sebagian') if candidate['gap'] < 0 else _('Periksa, lalu cocokkan'))
        return _('Tanyakan ke penjualan') if candidate['level'] == 'possible' else _('Minta bukti transfer dari pelanggan')

    # ------------------------------------------------------------------ bayar ganda
    def _money_twin(self, partner):
        """Uang masuk lain dengan jumlah sama dalam rentang yang diatur, dari rekening, mitra, atau nomor dokumen yang sama."""
        self.ensure_one()
        window = timedelta(days=self.company_id.money_duplicate_days)
        numbers = lambda text: {word for word in map(compact, (text or '').split()) if len(word) > 3 and any(ch.isdigit() for ch in word)}     # noqa: E731
        mine = numbers(self.payment_ref)
        for line in self.search([('id', '!=', self.id), ('company_id', '=', self.company_id.id), ('amount', '=', self.amount), ('currency_id', '=', self.currency_id.id),
                                 ('date', '>=', self.date - window), ('date', '<=', self.date)], order='date desc, id desc', limit=50):
            if line.date == self.date and line.id > self.id:
                continue
            if (self.sanitized_account_number and line.sanitized_account_number == self.sanitized_account_number) \
                    or (partner and partner in line._money_owner()) or mine & numbers(line.payment_ref):
                return line
        return self.browse()

    def _money_finding(self, candidates):
        """(jenis, uraian) temuan yang mengubah tindakannya. Faktur lunas didahulukan karena menyebut dokumennya."""
        self.ensure_one()
        partner = self.partner_id.commercial_partner_id or (candidates[0]['partner'] if candidates and candidates[0]['level'] != 'weak' else self.env['res.partner'])
        paid = next((c for c in candidates if c['kind'] == 'paid'), None)
        if paid and candidates[0]['kind'] == 'paid':
            return 'paid_invoice', self.env._('%s sudah lunas', paid['name'])
        twin = self._money_twin(partner)
        if twin:
            return 'duplicate', self.env._('Jumlahnya sama dengan uang masuk %(date)s: %(label)s', date=twin.date.strftime('%d/%m/%Y'), label=twin.payment_ref or '-')
        if candidates and candidates[0]['gap'] > 0 and candidates[0]['numbered']:
            return 'overpaid', self.env._('Lebih dari sisa tagihan %s', candidates[0]['name'])
        return False, False
