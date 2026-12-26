from odoo import api, fields, models

KINDS = [('applied', 'Lamaran Masuk'), ('screening', 'Penyaringan'), ('interview', 'Wawancara'), ('technical_test', 'Tes Teknis'), ('offering', 'Penawaran'), ('hired', 'Diterima')]
STANDARD = {'stage_job0': 'applied', 'stage_job1': 'screening', 'stage_job2': 'interview', 'stage_job3': 'interview', 'stage_job4': 'offering', 'stage_job5': 'hired'}
# Dua nama bawaan disamakan dengan kata yang dipakai tombol dan panduan. Yang sudah diganti pengguna dibiarkan.
RENAMED = {'stage_job4': (('Contract Proposal', 'Proposal Kontrak'), 'Penawaran'), 'stage_job5': (('Contract Signed', 'Kontrak Ditandatangani'), 'Diterima')}


class HrRecruitmentStage(models.Model):
    _inherit = 'hr.recruitment.stage'

    hcm_kind = fields.Selection(KINDS, 'Arti Tahap', help='Nama tahap boleh apa saja. Artinya dipakai untuk memeriksa urutan dan menghitung laporan.')

    @api.model
    def _hcm_classify(self):
        """Mengenali tahap yang sudah ada saat modul dipasang. Nama buatan pengguna tidak diubah."""
        for name, kind in STANDARD.items():
            stage = self.env.ref(f'hr_recruitment.{name}', raise_if_not_found=False)
            if stage and not stage.hcm_kind:
                stage.hcm_kind = kind
        for name, (default, plain) in RENAMED.items():
            stage = self.env.ref(f'hr_recruitment.{name}', raise_if_not_found=False)
            for code, _name in self.env['res.lang'].get_installed() if stage else []:
                if stage.with_context(lang=code).name in default:
                    stage.with_context(lang=code).name = plain
        self.search([('hired_stage', '=', True), ('hcm_kind', '=', False)]).hcm_kind = 'hired'
        for name in ('refuse_reason_2', 'refuse_reason_8'):
            reason = self.env.ref(f'hr_recruitment.{name}', raise_if_not_found=False)
            if reason:
                reason.hcm_withdrawn = True


class HrApplicantRefuseReason(models.Model):
    _inherit = 'hr.applicant.refuse.reason'

    hcm_withdrawn = fields.Boolean('Pelamar yang Mundur', help='Dibedakan dari pelamar yang ditolak perusahaan.')
