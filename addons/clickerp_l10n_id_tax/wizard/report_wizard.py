from collections import defaultdict

from odoo import fields, models

from ..models import exporters
from ..models.tax_object import KINDS


class TaxReportWizard(models.TransientModel):
    _name = 'clickerp.tax.report.wizard'
    _description = 'Wizard Laporan PPh (Daftar Bukti Potong & Rekap per Jenis)'

    company_id = fields.Many2one('res.company', 'Perusahaan', required=True, default=lambda s: s.env.company)
    date_from = fields.Date('Dari', required=True, default=lambda s: fields.Date.context_today(s).replace(day=1))
    date_to = fields.Date('Sampai', required=True, default=fields.Date.context_today)
    kind = fields.Selection(KINDS, 'Jenis Pajak', help='Kosong = semua jenis.')
    include_draft = fields.Boolean('Sertakan Draf', default=False, help='Bawaan: hanya bukti potong yang diterbitkan.')

    def _domain(self):
        self.ensure_one()
        states = ['draft', 'issued'] if self.include_draft else ['issued']
        dom = [('company_id', '=', self.company_id.id), ('date', '>=', self.date_from), ('date', '<=', self.date_to), ('state', 'in', states)]
        if self.kind:
            dom.append(('kind', '=', self.kind))
        return dom

    def _withholdings(self):
        return self.env['clickerp.tax.withholding'].search(self._domain(), order='date, id')

    def _kind_label(self, kind):
        return dict(KINDS).get(kind, kind)

    # ------------------------------------------------------------------ data laporan
    def _list_rows(self):
        return [[w.name or '', w.coretax_number or '', w.date.isoformat(), w.period_label, self._kind_label(w.kind), w.object_code or '',
                 w.tax_object_id.name, w.partner_id.name, w.partner_npwp or '', w.move_id.name or '', w.dpp, w.rate, w.amount,
                 'Ya' if w.higher_rate else '', dict(w._fields['state'].selection)[w.state]] for w in self._withholdings()]

    LIST_HEADER = ['No. Bukti Potong', 'No. Coretax', 'Tanggal', 'Masa', 'Jenis', 'Kode Objek', 'Objek Pajak', 'Penerima Penghasilan',
                   'NPWP/NIK', 'Tagihan', 'DPP', 'Tarif (%)', 'PPh Dipotong', 'Tarif Tanpa NPWP', 'Status']

    def _recap_rows(self):
        """Rekap PPh per jenis → objek pajak → masa. Mengembalikan baris datar dan total per jenis."""
        agg = defaultdict(lambda: [0.0, 0.0, 0])
        for w in self._withholdings():
            key = (w.kind, w.tax_object_id.name, w.period_label)
            agg[key][0] += w.dpp
            agg[key][1] += w.amount
            agg[key][2] += 1
        return [[self._kind_label(k[0]), k[1], k[2], v[2], v[0], v[1]] for k, v in sorted(agg.items())]

    RECAP_HEADER = ['Jenis Pajak', 'Objek Pajak', 'Masa', 'Jumlah Bukti Potong', 'DPP', 'PPh Dipotong']

    def recap_by_kind(self):
        """[(label_jenis, dpp, pph, jumlah)] untuk laporan PDF."""
        tot = defaultdict(lambda: [0.0, 0.0, 0])
        for row in self._recap_rows():
            tot[row[0]][0] += row[4]
            tot[row[0]][1] += row[5]
            tot[row[0]][2] += row[3]
        return [(k, v[0], v[1], v[2]) for k, v in tot.items()]

    # ------------------------------------------------------------------ aksi
    def action_print_list(self):
        return self.env.ref('clickerp_l10n_id_tax.action_report_withholding_list').report_action(self)

    def action_print_recap(self):
        return self.env.ref('clickerp_l10n_id_tax.action_report_pph_recap').report_action(self)

    def action_export_csv(self):
        content = exporters.to_csv(self.LIST_HEADER, self._list_rows())
        return exporters.attachment_action(self.env, 'daftar_bukti_potong.csv', content, exporters.CSV_MIME)

    def action_export_xlsx(self):
        content = exporters.to_xlsx([('Daftar Bukti Potong', self.LIST_HEADER, self._list_rows()),
                                     ('Rekap PPh', self.RECAP_HEADER, self._recap_rows())])
        return exporters.attachment_action(self.env, 'rekap_pph.xlsx', content, exporters.XLSX_MIME)
