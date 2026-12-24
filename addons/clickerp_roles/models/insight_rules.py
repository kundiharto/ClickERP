"""Aturan Insight untuk modul-modul layanan, SDM, dan keuangan (audit I-05). Mengikuti pola clickerp_mrp_panel."""
from datetime import timedelta

from odoo import fields

from odoo.addons.clickerp_insights.models.insight_rules import _result, rule


@rule('helpdesk_sla_failed', ['clickerp.helpdesk.ticket'])
def helpdesk_sla_failed(env):
    domain = [('closed', '=', False), ('sla_failed', '=', True)]
    tickets = env['clickerp.helpdesk.ticket'].search(domain)
    if not tickets:
        return None
    return _result(f'{len(tickets)} tiket terbuka sudah melewati SLA',
                   'Tenggat respons/penyelesaian terlewat. Prioritaskan tiket ini dan tinjau beban tim.',
                   'critical', 'clickerp.helpdesk.ticket', domain, len(tickets), None,
                   'Analisis tiket helpdesk yang melewati SLA: tim, penanggung jawab, dan urutan penanganan yang disarankan.')


@rule('helpdesk_unassigned', ['clickerp.helpdesk.ticket'])
def helpdesk_unassigned(env):
    limit = fields.Datetime.now() - timedelta(hours=24)
    domain = [('closed', '=', False), ('user_id', '=', False), ('create_date', '<', limit)]
    tickets = env['clickerp.helpdesk.ticket'].search(domain)
    if not tickets:
        return None
    return _result(f'{len(tickets)} tiket belum ditugaskan lebih dari 24 jam',
                   'Tiket tanpa penanggung jawab cenderung terlambat. Tugaskan atau aktifkan penugasan otomatis.',
                   'warning', 'clickerp.helpdesk.ticket', domain, len(tickets), None,
                   'Tampilkan tiket helpdesk yang belum ditugaskan dan sarankan penanggung jawab berdasarkan beban dan keahlian tim.')


@rule('approvals_waiting_me', ['clickerp.approval.request'])
def approvals_waiting_me(env):
    domain = [('state', '=', 'pending'), ('approver_ids.user_id', '=', env.uid), ('approver_ids.status', '=', 'pending')]
    requests = env['clickerp.approval.request'].search(domain)
    if not requests:
        return None
    return _result(f'{len(requests)} permintaan persetujuan menunggu Anda',
                   'Permintaan yang tertahan menghambat proses di belakangnya.',
                   'warning', 'clickerp.approval.request', domain, len(requests), None,
                   'Ringkas permintaan persetujuan yang menunggu saya: pemohon, nominal, dan mana yang paling mendesak.')


@rule('sign_expiring', ['clickerp.sign.request'])
def sign_expiring(env):
    horizon = env.company._clickerp_local_day() + timedelta(days=3)
    domain = [('state', '=', 'sent'), ('valid_until', '!=', False), ('valid_until', '<=', horizon)]
    requests = env['clickerp.sign.request'].search(domain)
    if not requests:
        return None
    return _result(f'{len(requests)} dokumen tanda tangan akan/sudah kedaluwarsa',
                   'Kirim pengingat atau perpanjang masa berlaku sebelum permintaan kedaluwarsa.',
                   'warning', 'clickerp.sign.request', domain, len(requests), None,
                   'Tampilkan dokumen tanda tangan yang segera kedaluwarsa beserta penandatangan yang belum menandatangani.')


@rule('planning_open_shifts', ['clickerp.planning.slot'])
def planning_open_shifts(env):
    now = fields.Datetime.now()
    domain = [('resource_id', '=', False), ('state', '=', 'published'), ('start_datetime', '>=', now),
              ('start_datetime', '<=', now + timedelta(days=7))]
    slots = env['clickerp.planning.slot'].search(domain)
    if not slots:
        return None
    return _result(f'{len(slots)} shift terbuka dalam 7 hari ke depan',
                   'Shift tanpa petugas berisiko tidak terisi. Gunakan Rencana Otomatis atau umumkan ke karyawan.',
                   'warning', 'clickerp.planning.slot', domain, len(slots), None,
                   'Daftar shift terbuka 7 hari ke depan dan karyawan berperan sesuai yang masih bebas.')


@rule('appointments_pending', ['clickerp.appointment.booking'])
def appointments_pending(env):
    domain = [('state', '=', 'pending'), ('start', '>=', fields.Datetime.now())]
    bookings = env['clickerp.appointment.booking'].search(domain)
    if not bookings:
        return None
    return _result(f'{len(bookings)} pemesanan janji temu menunggu konfirmasi',
                   'Tamu menunggu kepastian; konfirmasi atau tolak segera.',
                   'info', 'clickerp.appointment.booking', domain, len(bookings), None,
                   'Tampilkan pemesanan janji temu yang menunggu konfirmasi, urut dari yang paling dekat waktunya.')


@rule('fsm_overdue', ['project.task'])
def fsm_overdue(env):
    domain = [('is_fsm', '=', True), ('state', 'not in', ('1_done', '1_canceled')), ('fsm_end', '<', fields.Datetime.now())]
    tasks = env['project.task'].search(domain)
    if not tasks:
        return None
    return _result(f'{len(tasks)} tugas lapangan melewati jadwal tetapi belum selesai',
                   'Hubungi teknisi dan jadwalkan ulang bila perlu agar pelanggan tidak menunggu.',
                   'warning', 'project.task', domain, len(tasks), None,
                   'Analisis tugas layanan lapangan yang terlambat: pelanggan, teknisi, dan jadwal ulang yang disarankan.')


@rule('payslips_unpaid', ['hr.payslip'])
def payslips_unpaid(env):
    limit = env.company._clickerp_local_day() - timedelta(days=7)
    domain = [('state', '=', 'validated'), ('date_to', '<', limit)]
    slips = env['hr.payslip'].search(domain)
    if not slips:
        return None
    total = sum(slips.mapped('net_wage'))
    return _result(f'{len(slips)} slip gaji divalidasi tetapi belum dibayar',
                   'Gaji tertahan lebih dari 7 hari setelah periode berakhir. Buat batch pembayaran gaji.',
                   'critical', 'hr.payslip', domain, len(slips), total,
                   'Tampilkan slip gaji yang sudah divalidasi tetapi belum dibayar dan langkah membuat batch pembayaran.')


@rule('bank_unreconciled_old', ['account.bank.statement.line'])
def bank_unreconciled_old(env):
    limit = env.company._clickerp_local_day() - timedelta(days=30)
    domain = [('is_reconciled', '=', False), ('date', '<', limit)]
    lines = env['account.bank.statement.line'].search(domain)
    if not lines:
        return None
    return _result(f'{len(lines)} mutasi bank belum direkonsiliasi lebih dari 30 hari',
                   'Mutasi lama yang menggantung mengganggu ketepatan laporan kas. Rekonsiliasi atau cari penyebabnya.',
                   'warning', 'account.bank.statement.line', domain, len(lines), None,
                   'Analisis mutasi bank yang belum direkonsiliasi lebih dari 30 hari dan sarankan pencocokan.')


@rule('tax_vat_period_overdue', ['clickerp.tax.vat.period'])
def tax_vat_period_overdue(env):
    domain = [('state', '=', 'draft'), ('due_report', '<', fields.Date.context_today(env['clickerp.tax.vat.period']))]
    periods = env['clickerp.tax.vat.period'].search(domain)
    if not periods:
        return None
    return _result(f'{len(periods)} Masa PPN belum ditutup padahal batas lapor/setor umum sudah lewat',
                   'Periksa rekap PPN, tutup masa, lalu laporkan melalui Coretax agar terhindar dari sanksi administrasi.',
                   'critical', 'clickerp.tax.vat.period', domain, len(periods), None,
                   'Ringkas Masa PPN yang belum ditutup: selisih kurang/lebih bayar dan faktur bermasalah per masa.')


@rule('tax_withholding_draft_old', ['clickerp.tax.withholding'])
def tax_withholding_draft_old(env):
    limit = fields.Date.context_today(env['clickerp.tax.withholding']) - timedelta(days=20)
    domain = [('state', '=', 'draft'), ('date', '<', limit)]
    rows = env['clickerp.tax.withholding'].search(domain)
    if not rows:
        return None
    return _result(f'{len(rows)} bukti potong PPh masih draf lebih dari 20 hari',
                   'Bukti potong perlu diterbitkan di Coretax/e-Bupot paling lambat batas lapor SPT Masa PPh (umumnya tanggal 20 bulan berikutnya).',
                   'warning', 'clickerp.tax.withholding', domain, len(rows), None,
                   'Tampilkan bukti potong PPh draf yang sudah lama, dikelompokkan per masa pajak dan penerima.')


@rule('barcode_unknown_scans', ['clickerp.barcode.scan.log'])
def barcode_unknown_scans(env):
    """Banyak pindaian tak dikenal dalam 24 jam: biasanya barcode produk/lokasi belum diisi di master data."""
    limit = fields.Datetime.now() - timedelta(hours=24)
    domain = [('status', '=', 'unknown'), ('date', '>=', limit)]
    count = env['clickerp.barcode.scan.log'].search_count(domain)
    if count < 5:
        return None
    return _result(f'{count} pindaian barcode tidak dikenal dalam 24 jam',
                   'Kemungkinan barcode produk, kemasan, atau lokasi belum terisi di data master. Lengkapi agar pemindaian tidak tersendat.',
                   'warning', 'clickerp.barcode.scan.log', domain, count, None,
                   'Analisis log pindaian barcode yang tidak dikenal dan sebutkan kode yang paling sering muncul beserta dugaan produk/lokasinya.')
