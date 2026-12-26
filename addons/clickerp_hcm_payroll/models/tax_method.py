"""Siapa yang menanggung PPh 21. Rumus pajaknya sendiri tidak disentuh; yang berbeda hanya tunjangan pajak atau pajak yang ditanggung perusahaan."""
from odoo import fields, models

METHODS = [('gross', 'Dipotong dari gaji karyawan'), ('nett', 'Ditanggung perusahaan'), ('gross_up', 'Diberi tunjangan pajak (gross up)')]
MAX_STEPS = 60


class HrVersion(models.Model):
    _inherit = 'hr.version'

    l10n_id_tax_method = fields.Selection(METHODS, 'Cara Menanggung PPh 21', default='gross', required=True, tracking=1, groups='hr.group_hr_manager',
                                          help='Dipotong: gaji bersih berkurang sebesar pajak. Ditanggung perusahaan: gaji bersih tidak berkurang, pajaknya menjadi biaya perusahaan. '
                                               'Tunjangan pajak: karyawan mendapat tunjangan sebesar pajaknya, dan tunjangan itu ikut dikenai pajak.')


class HrPayslip(models.Model):
    _inherit = 'hr.payslip'

    def _get_localdict(self):
        return {**super()._get_localdict(), 'tax_allowance': self.env.context.get('hcm_tax_allowance', 0.0)}

    def _get_payslip_lines(self, manual=None):
        lines = super()._get_payslip_lines(manual)
        if self.version_id.sudo().l10n_id_tax_method != 'gross_up' or not any(l['code'] == 'TUNJ_PPH' for l in lines) or 'TUNJ_PPH' in (manual or {}):
            return lines
        # Tunjangan ikut dipajaki, jadi dicari sampai tunjangan sama dengan pajaknya. Pajak tidak pernah turun saat bruto naik, sehingga urutannya selalu berhenti.
        allowance, rounding = 0.0, self.currency_id.rounding or 0.01
        for _step in range(MAX_STEPS):
            tax = max(-sum(l['total'] for l in lines if l['code'] == 'PPH21'), 0.0)
            if abs(tax - allowance) < max(rounding, 1.0):
                break
            allowance = tax
            lines = super(HrPayslip, self.with_context(hcm_tax_allowance=allowance))._get_payslip_lines(manual)
        return lines
