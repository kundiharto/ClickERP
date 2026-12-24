"""Isi awal: proses, kebijakan, dan profil KPI. Aman dijalankan ulang; pengaturan yang sudah ada tidak ditimpa."""
from datetime import date, datetime

from odoo import api, models
from odoo.addons.clickerp_pi_core.models.util import internal

START = datetime(2020, 1, 1)
# kode: (nama, yang diukur, respons, selesai, usaha standar; dalam jam kerja, tambahan)
PROCESSES = {
    'inquiry': ('Inquiry', 'Dari inquiry masuk sampai ditawarkan atau ditutup', 4, 16, 1, {}),
    'discovery': ('Pencarian Barang', 'Dari permintaan pencarian sampai ada hasilnya', 8, 24, 2, {}),
    'supplier_quotation': ('Penawaran Pemasok', 'Dari penawaran pemasok dicatat sampai diputuskan', 0, 16, 1, {}),
    'quotation': ('Penawaran', 'Dari draf sampai terkirim atau dikonfirmasi', 0, 16, 2, {}),
    'purchase': ('Pembelian', 'Dari permintaan harga sampai pesanan dikonfirmasi', 0, 16, 1, {}),
    'approval': ('Persetujuan', 'Dari diminta sampai diputuskan, per penyetuju', 0, 8, .25, {}),
    'creative': ('Permintaan Kreatif', 'Dari permintaan sampai aset disetujui', 8, 40, 6, {'use_document_deadline': True}),
    'content': ('Konten', 'Dari draf sampai siap terbit', 0, 24, 3, {}),
    'publication': ('Publikasi', 'Dari siap sampai terbit', 0, 16, 1, {}),
    'invoice': ('Faktur Pelanggan', 'Dari draf sampai dibukukan', 0, 8, .5, {}),
    'vendor_bill': ('Tagihan Pemasok', 'Dari draf sampai dibukukan', 0, 24, .5, {}),
    'helpdesk': ('Tiket Bantuan', 'Dari tiket masuk sampai selesai', 4, 24, 1, {}),
    'leave': ('Persetujuan Cuti', 'Dari cuti diajukan sampai diputuskan', 0, 16, .25, {}),
    'task': ('Tugas Proyek', 'Dari tugas dibuat sampai ditandai selesai', 0, 24, 2, {'use_document_deadline': True}),
    'activity': ('Aktivitas', 'Dari aktivitas dijadwalkan sampai ditandai selesai', 0, 16, .5, {'use_document_deadline': True, 'activity_completion': True}),
}
# kode: (nama, untuk siapa, proses yang dinilai, indikator kualitas {ukuran: (bobot, batas)}, tambahan)
PROFILES = {
    'umum': ('Umum', 'Cadangan bila tidak ada profil lain yang cocok.', (), {'reopen_rate': (1, 20), 'rework_rate': (1, 30), 'rejection_rate': (1, 30)}, {}),
    'cs': ('Layanan Pelanggan', 'Agen layanan dan penerima inquiry.', ('helpdesk', 'inquiry', 'activity'), {'reopen_rate': (2, 20), 'validated_rate': (1, 100)},
           {'speed_weight': 45, 'throughput_weight': 25, 'quality_weight': 30, 'speed_target': 85}),
    'sales': ('Penjualan', 'Staf penjualan.', ('inquiry', 'quotation', 'activity'), {'reopen_rate': (1, 25), 'rework_rate': (1, 30), 'rejection_rate': (1, 30)}, {}),
    'purchasing': ('Pembelian', 'Staf pembelian dan pencarian barang.', ('discovery', 'supplier_quotation', 'purchase', 'activity'), {'rejection_rate': (2, 25), 'reopen_rate': (1, 20)},
                   {'speed_weight': 35, 'throughput_weight': 30, 'quality_weight': 35}),
    'markom': ('Pemasaran dan Kreatif', 'Perancang dan pembuat konten.', ('creative', 'content', 'activity'), {'rework_rate': (2, 40), 'rejection_rate': (1, 30)},
               {'speed_weight': 30, 'throughput_weight': 30, 'quality_weight': 40}),
    'publish': ('Publikasi', 'Penerbit konten dan katalog.', ('publication', 'content', 'activity'), {'reopen_rate': (1, 15), 'rejection_rate': (1, 20)}, {}),
    'finance': ('Keuangan', 'Staf keuangan.', ('invoice', 'vendor_bill', 'approval', 'activity'), {'reopen_rate': (2, 10), 'rejection_rate': (1, 20)},
                {'speed_weight': 35, 'throughput_weight': 25, 'quality_weight': 40, 'speed_target': 85}),
    'manager': ('Manajer', 'Atasan yang banyak memutuskan persetujuan.', (), {'reopen_rate': (1, 20), 'rejection_rate': (1, 40)},
                {'speed_weight': 50, 'throughput_weight': 20, 'quality_weight': 30, 'utilization_target': 40}),
}

# Terdaftar tetapi tidak diukur sampai dinyalakan di Kinerja Kerja ▸ Konfigurasi ▸ Proses yang Diukur: dokumennya sendiri sudah dihitung.
OFF = ('task',)


class PerformanceSetup(models.AbstractModel):
    _name = 'clickerp.performance.setup'
    _description = 'Isi Awal Kinerja Kerja'

    @api.model
    def _run(self):
        env = internal(self.sudo()).env
        Process, Policy, Version = env['clickerp.work.process'].with_context(active_test=False), env['clickerp.sla.policy'], env['clickerp.sla.policy.version']
        processes = {p.code: p for p in Process.search([])}
        for index, (code, (name, description, response, resolution, effort, extra)) in enumerate(PROCESSES.items(), 1):
            if code in processes:
                continue
            processes[code] = Process.create({'code': code, 'name': name, 'description': description, 'sequence': index * 10, 'active': code not in OFF})
            policy = Policy.create({'process_id': processes[code].id, 'company_id': False})
            Version.create({'policy_id': policy.id, 'state': 'active', 'effective_from': START, 'response_seconds': response * 3600, 'resolution_seconds': resolution * 3600,
                            'effort_seconds': round(effort * 3600), 'note': 'Bawaan. Sesuaikan dengan kesepakatan tim Anda.', **extra})
        Profile = env['clickerp.kpi.profile'].with_context(active_test=False)
        known = set(Profile.search([]).mapped('code'))
        for index, (code, (name, description, scope, quality, extra)) in enumerate(PROFILES.items(), 1):
            if code in known:
                continue
            profile = Profile.create({'code': code, 'name': name, 'description': description, 'sequence': index * 10})
            env['clickerp.kpi.profile.version'].create({
                'profile_id': profile.id, 'state': 'active', 'date_from': date(2020, 1, 1), 'note': 'Bawaan.', 'process_ids': [(6, 0, [processes[c].id for c in scope])],
                'quality_line_ids': [(0, 0, {'metric': metric, 'weight': weight, 'limit': limit}) for metric, (weight, limit) in quality.items()], **extra})
