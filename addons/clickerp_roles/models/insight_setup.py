"""Aturan bawaan dan pengaturan awal Insights.

Aturan bawaan dibuat sekali saja. Setelah itu menjadi milik pengguna: perubahan, jeda, atau penghentiannya tidak ditimpa pembaruan."""
import logging

from odoo import api, models
from odoo.addons.clickerp_insights.lib.guard import system

_logger = logging.getLogger(__name__)
DONE = 'clickerp_roles.insight_defaults'
REVISED = {'po_late': 2, 'stock_reorder': 2, 'order_delayed': 2, 'quote_cost_raised': 2}        # aturan bawaan yang kalimat, penerima, atau tindakannya diperbarui; hanya dipasang bila penggunanya belum pernah mengubahnya
IN = '2000-01-01'       # tanggal lampau untuk contoh "sudah lewat"
FAR = '2999-01-01'


def when(*items, match='all'):
    return {'match': 'all', 'groups': [{'match': match, 'negate': False, 'items': [{'fact': i[0], 'op': i[1], **({'value': i[2]} if len(i) > 2 else {})} for i in items]}]}


def both(*parts):
    return {'match': 'all', 'groups': [group for part in parts for group in part['groups']]}


def to(kind, guidance, action, *others, workflow=False, group=False):
    return {'kind': kind, 'guidance': guidance, 'action': action, 'others': others, 'workflow': workflow, 'group': group}


def r(code, name, subject, conditions, severity, title, body, impact, people, yes, no, **extra):
    return {'code': code, 'name': name, 'subject': subject, 'conditions': conditions, 'severity': severity, 'title': title, 'body': body, 'impact': impact, 'people': people, 'yes': yes, 'no': no, 'extra': extra}


RULES = [
    r('inquiry_ready', 'Inquiry siap tetapi belum ditawarkan', 'pi.inquiry', when(('stage', 'in', ['analyzing', 'matched']), ('ready', '>=', 1), ('stage_days', '>=', 1)), 'warning',
      '{name} siap ditawarkan sejak {stage_days}', 'Produk untuk {ready} kebutuhan sudah lolos kelayakan, tetapi penawarannya belum dibuat.', 'Pelanggan bisa lebih dulu menerima penawaran lain.',
      [to('owner', 'Buat penawaran dari inquiry ini', 'workflow', 'activity', 'assign', workflow='action_quick_quote'), to('owner_manager', 'Tanyakan hambatannya, atau alihkan ke rekan lain', 'open', 'assign', 'activity')],
      {'stage': 'matched', 'ready': 2, 'stage_days': 1}, {'stage': 'matched', 'ready': 0, 'stage_days': 5}, due_fact='deadline'),
    r('inquiry_waiting_sourcing', 'Inquiry terhambat sourcing', 'pi.inquiry', when(('stage', 'in', ['sourcing']), ('stage_days', '>=', 3)), 'warning',
      '{name} menunggu sourcing {stage_days}', 'Masih ada {unmatched} kebutuhan tanpa produk.', 'Penawaran belum bisa dibuat selama produknya belum ada.',
      [to('owner', 'Kabari pelanggan tentang perkembangannya, lalu minta perkiraan waktu ke Purchasing', 'activity', 'message', 'escalate'), to('counterpart', 'Selesaikan pencarian produk yang ditunggu inquiry ini', 'open', 'activity')],
      {'stage': 'sourcing', 'stage_days': 4}, {'stage': 'sourcing', 'stage_days': 1}, due_fact='deadline'),
    r('inquiry_stalled_new', 'Inquiry baru belum diproses', 'pi.inquiry', when(('stage', 'in', ['new']), ('stalled', 'yes')), 'warning',
      '{name} belum diproses selama {stage_days}', 'Prasyarat yang masih kurang: {missing}.', 'Waktu tanggap ke pelanggan makin lama.',
      [to('owner', 'Lengkapi kebutuhannya, lalu cocokkan produk', 'workflow', 'open', 'assign', workflow='action_analyze'), to('owner_manager', 'Pastikan inquiry ini ada yang mengerjakan', 'assign', 'open')],
      {'stage': 'new', 'stalled': True}, {'stage': 'new', 'stalled': False}, due_fact='deadline'),
    r('discovery_blocks_inquiry', 'Pencarian produk menahan inquiry', 'pi.discovery.request', when(('waiting_inquiries', '>=', 1), ('stalled', 'yes')), 'warning',
      '{name} menahan {waiting_inquiries} inquiry', 'Pencarian berada di tahap {stage} selama {stage_days} dengan {candidates} kandidat.', 'Sales tidak bisa mengirim penawaran sampai pencarian ini selesai.',
      [to('owner', 'Minta penawaran pemasok atau catat kandidat hari ini', 'open', 'activity', 'escalate'), to('owner_manager', 'Bantu cari pemasok lain, atau bagi pekerjaannya', 'assign', 'open')],
      {'waiting_inquiries': 1, 'stalled': True}, {'waiting_inquiries': 0, 'stalled': True}, due_fact='due'),
    r('discovery_unowned', 'Pencarian produk tanpa penanggung jawab', 'pi.discovery.request', when(('has_owner', 'no'), ('stage_days', '>=', 1)), 'warning',
      '{name} belum ada yang mengerjakan', 'Permintaan ini sudah menunggu {stage_days}.', 'Pencariannya tidak akan bergerak tanpa penanggung jawab.',
      [to('group', 'Ambil pekerjaan ini atau tunjuk orangnya', 'workflow', 'assign', workflow='action_start_search', group='clickerp_pi_core.group_pi_purchasing')],
      {'has_owner': False, 'stage_days': 2}, {'has_owner': True, 'stage_days': 2}, due_fact='due', max_per_user=5),
    r('supplier_stalled', 'Verifikasi pemasok mandek', 'pi.supplier.profile', when(('stalled', 'yes'), ('stage', 'in', ['under_review'])), 'warning',
      'Verifikasi {name} mandek {stage_days}', 'Hasil verifikasi terakhir: {verification}. Ada {quotations} kutipan yang bergantung pada pemasok ini.', 'Kutipan dari pemasok ini belum boleh dipakai.',
      [to('owner', 'Selesaikan daftar periksa, lalu ajukan persetujuan', 'workflow', 'open', 'activity', workflow='action_submit_approval')],
      {'stalled': True, 'stage': 'under_review'}, {'stalled': False, 'stage': 'under_review'}),
    r('product_demanded_not_ready', 'Produk diminta tetapi belum siap dijual', 'product.template', when(('stage', 'in', ['candidate', 'under_review']), ('demand', '>=', 1)), 'warning',
      '{name} dibutuhkan {demand} inquiry, tetapi masih {stage}', 'Lulus verifikasi teknis: {verified}. Kelayakan penawaran: {eligibility}.', 'Inquiry yang membutuhkan produk ini tidak bisa ditawarkan.',
      [to('group', 'Selesaikan validasi produk ini lebih dulu', 'open', 'activity', group='clickerp_pi_core.group_pi_product_admin')], {'stage': 'under_review', 'demand': 2}, {'stage': 'active', 'demand': 2}),
    r('offer_expiring', 'Harga hampir berakhir tanpa pengganti', 'pi.offer.version', when(('stage', 'in', ['active']), ('valid_until', 'within', 7), ('renewal', 'no')), 'warning',
      'Harga {name} berakhir {valid_until}', 'Belum ada versi pengganti. Inquiry terbuka yang membutuhkan produk ini: {demand}.', 'Setelah tanggal itu produknya tidak bisa ditawarkan.',
      [to('owner', 'Perbarui harga sebelum masa berlakunya habis', 'workflow', 'activity', 'open', workflow='action_request_revalidation')], {'stage': 'active', 'valid_until': '@+3', 'renewal': False}, {'stage': 'active', 'valid_until': '@+30', 'renewal': False}, due_fact='valid_until'),
    r('approval_waiting', 'Persetujuan menunggu lama', 'clickerp.approval.request', when(('stage', 'in', ['pending']), ('stage_days', '>=', 2)), 'warning',
      '{name} menunggu keputusan {stage_days}', '{category}. Menunggu: {waiting_for}.', 'Dokumen yang bergantung padanya ikut tertahan.',
      [to('requester', 'Ingatkan penyetuju, atau minta bantuan atasan', 'activity', 'escalate', 'open'), to('approver_manager', 'Pastikan permintaan ini diputuskan', 'open', 'activity')],
      {'stage': 'pending', 'stage_days': 3}, {'stage': 'pending', 'stage_days': 0}),
    r('price_decision', 'Pengecualian harga menunggu keputusan', 'pi.price.override', when(('stage', 'in', ['pending']), ('stage_days', '>=', 1)), 'warning',
      'Putuskan harga khusus {name}', 'Harga diminta {requested}, batas bawah {floor}, selisih {gap}. Pelanggan ini punya {customer_orders} pesanan sebelumnya.', 'Penawaran ke pelanggan tertahan sampai diputuskan.',
      [to('approver', 'Bandingkan selisih harga dengan riwayat pesanannya, lalu putuskan', 'open', 'activity'), to('owner', 'Siapkan alternatif harga di batas bawah bila ditolak', 'open', 'escalate')],
      {'stage': 'pending', 'stage_days': 2}, {'stage': 'pending', 'stage_days': 0}),
    r('po_late', 'Barang terlambat datang', 'purchase.order', when(('stage', 'in', ['purchase']), ('planned', 'overdue')), 'critical',
      '{name} dari {supplier} terlambat datang', 'Rencana datang {planned}. Penerimaan: {receipt}.', 'Pengiriman ke pelanggan atau produksi bisa ikut mundur.',
      [to('owner', 'Hubungi pemasok dan perbarui tanggal datangnya', 'message', 'activity', 'open', 'escalate'), to('owner_manager', 'Pertimbangkan pemasok pengganti bila belum ada kepastian', 'open', 'activity')],
      {'stage': 'purchase', 'planned': IN}, {'stage': 'purchase', 'planned': FAR}, due_fact='planned'),
    r('po_anomaly', 'Harga beli janggal belum diperiksa', 'purchase.order', when(('anomaly', '>=', 1), ('stage', 'in', ['draft', 'sent', 'to approve'])), 'critical',
      'Periksa harga {name} sebelum disetujui', 'Ada {anomaly} harga yang jauh dari kebiasaan pembelian sebelumnya.', 'Perusahaan bisa membayar lebih mahal dari yang wajar.',
      [to('owner', 'Bandingkan dengan penawaran pemasok, lalu perbaiki atau jelaskan', 'open', 'activity')], {'anomaly': 1, 'stage': 'draft'}, {'anomaly': 0, 'stage': 'draft'}),
    r('po_unapproved_supplier', 'Pesanan ke pemasok yang belum disetujui', 'purchase.order', when(('supplier_status', 'in', ['draft', 'under_review', 'suspended', 'rejected']), ('stage', 'in', ['draft', 'sent', 'to approve'])), 'warning',
      '{name} memakai pemasok berstatus {supplier_status}', 'Pemasok {supplier} belum lolos persetujuan.', 'Mutu dan legalitas pemasok belum dipastikan.',
      [to('owner', 'Selesaikan verifikasi pemasok, atau pilih pemasok lain', 'open', 'activity')], {'supplier_status': 'under_review', 'stage': 'draft'}, {'supplier_status': 'approved', 'stage': 'draft'}),
    r('customer_replied', 'Pelanggan membalas tetapi belum ditanggapi', 'sale.order', when(('reply_days', '>=', 1)), 'critical',
      '{customer} menunggu jawaban tentang {name}', 'Balasan WhatsApp sudah menunggu {reply_days}.', 'Pelanggan yang sedang tertarik bisa hilang minatnya.',
      [to('owner', 'Balas pelanggan sekarang', 'message', 'open', 'activity'), to('owner_manager', 'Pastikan ada yang membalas pelanggan ini', 'open', 'assign')], {'reply_days': 1}, {'reply_days': 0}),
    r('quote_no_reply', 'Penawaran belum dijawab', 'sale.order', both(when(('stage', 'in', ['sent']), ('silent_days', '>=', 5)), when(('days_left', 'not_set'), ('days_left', '>', 3), match='any')), 'warning',
      '{customer} belum menjawab {name}', 'Penawaran senilai {total} sudah {silent_days} tanpa kabar dari pelanggan.', 'Pelanggan bisa memilih penawaran lain tanpa kita tahu alasannya.',
      [to('owner', 'Tanyakan keputusannya', 'message', 'activity', 'open', 'escalate')], {'stage': 'sent', 'silent_days': 6}, {'stage': 'sent', 'silent_days': 1},
      trigger='schedule', schedule_hours=12, max_per_user=5, expected='Pelanggan memberi kabar, atau tercatat sudah dihubungi lagi.'),
    r('quote_expiring', 'Penawaran hampir berakhir', 'sale.order', when(('stage', 'in', ['sent']), ('expires', 'within', 3)), 'warning',
      '{name} untuk {customer} berakhir {expires}', 'Penawaran senilai {total} belum disetujui.', 'Setelah tanggal itu pelanggan tidak bisa menyetujuinya lagi.',
      [to('owner', 'Ingatkan pelanggan, atau buat revisi bila perlu waktu lebih', 'message', 'workflow', 'activity', 'open', workflow='action_quote_revise')], {'stage': 'sent', 'expires': '@+2'}, {'stage': 'sent', 'expires': '@+20'},
      due_fact='expires', trigger='schedule', schedule_hours=12, max_per_user=5, expected='Pelanggan menyetujui atau menolak sebelum masa berlakunya habis, atau revisinya mulai disusun.'),
    r('quote_expired', 'Penawaran sudah berakhir', 'sale.order', when(('stage', 'in', ['sent']), ('expires', 'overdue')), 'warning',
      '{name} untuk {customer} sudah berakhir', 'Penawaran senilai {total} berakhir {expires} dan belum disetujui.', 'Pelanggan tidak bisa menyetujui penawaran yang sudah berakhir.',
      [to('owner', 'Buat revisi dengan masa berlaku baru, atau tanyakan apakah masih dibutuhkan', 'workflow', 'message', 'open', workflow='action_quote_revise')], {'stage': 'sent', 'expires': IN}, {'stage': 'sent', 'expires': FAR},
      trigger='schedule', schedule_hours=24, max_per_user=5, expected='Revisinya mulai disusun, atau penawarannya dibatalkan.'),
    r('quote_cost_raised', 'Modal naik saat penawaran masih terbuka', 'sale.order', when(('cost_raised', 'set')), 'warning',
      'Tinjau harga {name} untuk {customer}', 'Modal {raised_items} naik sejak penawaran ini dibuat.', 'Pelanggan bisa menyetujui harga yang belum memperhitungkan kenaikan itu.',
      [to('owner', 'Tinjau harganya. Pilih “Harga Tetap” bila tidak perlu diubah', 'open', 'workflow', 'activity', workflow='action_pi_keep_price')],
      {'cost_raised': IN}, {}, expected='Harganya diperbarui, atau dipastikan tetap.'),
    r('quote_overdue_customer', 'Penawaran untuk pelanggan yang menunggak', 'sale.order', when(('overdue_amount', '>', 0)), 'warning',
      '{customer} masih menunggak {overdue_amount}', '{name} senilai {total} sedang ditawarkan ke pelanggan yang punya faktur lewat jatuh tempo.', 'Piutang macet bisa bertambah.',
      [to('owner', 'Sepakati pelunasan atau uang muka sebelum pesanan dikonfirmasi', 'activity', 'message', 'escalate')], {'overdue_amount': 1000000}, {'overdue_amount': 0}),
    r('quote_cross_sell', 'Peluang produk pelengkap', 'sale.order', when(('options', '>=', 1), ('stage', 'in', ['draft'])), 'info',
      'Tawarkan produk pelengkap di {name}', 'Ada {options} produk pelengkap dari data produk yang belum masuk penawaran.', 'Nilai penawaran bisa bertambah tanpa mencari pelanggan baru.',
      [to('owner', 'Tanyakan apakah pelanggan juga membutuhkannya', 'open', 'activity')], {'options': 2, 'stage': 'draft'}, {'options': 0, 'stage': 'draft'}, max_per_user=3, expire_days=7),
    r('customer_reorder', 'Pelanggan waktunya memesan lagi', 'res.partner', {'match': 'all', 'groups': [{'match': 'all', 'negate': False, 'items': [
        {'fact': 'last_order', 'op': '>=', 'other': 'usual_gap'}, {'fact': 'usual_gap', 'op': '>=', 'value': 7}, {'fact': 'open_quotes', 'op': '=', 'value': 0}]}]}, 'info',
      '{name} biasanya sudah memesan lagi', 'Pesanan terakhir {last_order} lalu, padahal biasanya memesan setiap {usual_gap}.', 'Pelanggan mungkin sedang membeli di tempat lain.',
      [to('owner', 'Hubungi dan tanyakan kebutuhannya', 'message', 'activity', 'open')], {'last_order': 45, 'usual_gap': 30, 'open_quotes': 0}, {'last_order': 10, 'usual_gap': 30, 'open_quotes': 0}, trigger='schedule', schedule_hours=24, max_per_user=5, expire_days=14),
    r('invoice_risky', 'Faktur jatuh tempo dari pelanggan yang sering telat', 'account.move', when(('stage', 'in', ['open']), ('due', 'within', 5), ('late_share', '>=', 50)), 'info',
      'Ingatkan {customer} sebelum {due}', 'Sisa tagihan {residual}. {late_share} faktur lunasnya dibayar terlambat.', 'Pembayaran kemungkinan mundur dari jatuh tempo.',
      [to('owner', 'Kirim pengingat sebelum jatuh tempo', 'message', 'activity', 'open')], {'stage': 'open', 'due': '@+2', 'late_share': 80}, {'stage': 'open', 'due': '@+2', 'late_share': 10}, due_fact='due', trigger='schedule', schedule_hours=24),
    r('invoice_overdue', 'Faktur lewat jatuh tempo belum diingatkan', 'account.move', both(when(('stage', 'in', ['open']), ('due', 'overdue')), when(('reminder_days', 'not_set'), ('reminder_days', '>=', 7), match='any')), 'warning',
      '{customer} belum membayar {name}', 'Sisa tagihan {residual}, jatuh tempo {due}. Belum ada pengingat dalam 7 hari terakhir.', 'Makin lama ditunggu, makin sulit ditagih.',
      [to('owner', 'Kirim pengingat pembayaran', 'message', 'activity', 'open', 'escalate')], {'stage': 'open', 'due': IN}, {'stage': 'open', 'due': IN, 'reminder_days': 2},
      trigger='schedule', schedule_hours=24, max_per_user=5, expected='Fakturnya lunas, atau pelanggan memberi tanggal bayar. Bila belum, pengingat berikutnya disarankan setelah 7 hari.'),
    r('creative_at_risk', 'Materi terancam terlambat', 'pi.creative.request', when(('due', 'within', 2), ('stage', 'in', ['new', 'brief_ready', 'in_production', 'revision'])), 'warning',
      'Materi {name} jatuh tempo {due}', 'Masih di tahap {stage} setelah {revisions} putaran revisi. Ada penghalang: {blocked}.', 'Rencana terbit yang memakai materi ini ikut mundur.',
      [to('owner', 'Kirim ke review hari ini, atau sepakati tenggat baru', 'open', 'activity', 'escalate'), to('requester', 'Pastikan brief dan data produknya sudah lengkap', 'open', 'activity')],
      {'due': '@+1', 'stage': 'in_production'}, {'due': '@+20', 'stage': 'in_production'}, due_fact='due'),
    r('content_at_risk', 'Konten terancam lewat jadwal terbit', 'pi.content', when(('planned', 'within', 3), ('stage', 'in', ['planned', 'drafting', 'review', 'approved'])), 'warning',
      'Konten {name} rencananya terbit {planned}', 'Naskah masih di tahap {stage} selama {stage_days}.', 'Jadwal terbit terlewat.',
      [to('owner', 'Selesaikan naskah, atau geser jadwalnya', 'open', 'activity', 'escalate')], {'planned': '@+1', 'stage': 'drafting'}, {'planned': '@+20', 'stage': 'drafting'}, due_fact='planned'),
    r('leave_undecided', 'Cuti hampir mulai tetapi belum diputuskan', 'hr.leave', when(('starts', 'within', 3)), 'warning',
      '{name} mulai {starts} dan belum diputuskan', 'Lama cuti {length}.', 'Karyawan dan timnya belum bisa menyiapkan pengganti.',
      [to('approver', 'Putuskan pengajuan cuti ini', 'open')], {'starts': '@+1'}, {'starts': '@+20'}, due_fact='starts', expire_days=7),
    r('hcm_leave_pending_approval', 'Cuti terlalu lama menunggu keputusan', 'hr.leave', when(('waiting', '>=', 2)), 'info',
      '{name} sudah menunggu {waiting}', 'Mulai {starts}, lama cuti {length}.', 'Karyawan belum bisa memastikan rencananya.',
      [to('approver', 'Putuskan pengajuan cuti ini', 'open')], {'waiting': 3}, {'waiting': 0}, due_fact='starts', trigger='schedule', schedule_hours=24, max_per_user=5, expire_days=14, expected='Pengajuannya disetujui atau ditolak.'),
    # Radar SDM sudah mengingatkan jauh hari lewat kegiatan. Dua aturan ini hanya untuk yang belum diputuskan menjelang harinya.
    r('hcm_contract_expiring', 'Kontrak hampir habis dan belum diputuskan', 'hr.employee', when(('contract_end', 'within', 14), ('contract_decided', 'no')), 'warning',
      'Kontrak {name} berakhir {contract_end}', 'Belum ada kontrak lanjutan dan belum dijadwalkan keluar.', 'Karyawan tetap bekerja tanpa dasar kontrak setelah tanggal itu.',
      [to('group', 'Perpanjang kontraknya, atau jadwalkan keluar', 'open', 'activity', group='hr.group_hr_user')], {'contract_end': '@+5', 'contract_decided': False}, {'contract_end': '@+5', 'contract_decided': True},
      due_fact='contract_end', trigger='schedule', schedule_hours=24, max_per_user=5, expected='Kontrak lanjutannya tercatat, atau tanggal keluarnya dijadwalkan.'),
    r('hcm_probation_review_due', 'Masa percobaan hampir berakhir', 'hr.employee', when(('probation_end', 'within', 7)), 'warning',
      'Masa percobaan {name} berakhir {probation_end}', 'Hasil tinjauannya perlu disampaikan sebelum tanggal itu.', 'Tanpa keputusan, karyawan dianggap lulus.',
      [to('group', 'Pastikan hasil tinjauan atasannya sudah ada', 'open', 'activity', group='hr.group_hr_user')], {'probation_end': '@+3'}, {'probation_end': '@+30'},
      due_fact='probation_end', trigger='schedule', schedule_hours=24, max_per_user=5, expected='Hasil tinjauan sudah disampaikan ke karyawannya.'),
    r('inactive_owner', 'Akun nonaktif masih memegang pekerjaan', 'res.users', when(('left_work', '>=', 1)), 'warning',
      '{name} sudah nonaktif, tetapi pekerjaannya belum diserahkan', 'Masih atas namanya: {left_list}.', 'Tidak ada yang diingatkan tentang pekerjaan ini selama pemiliknya akun yang mati.',
      [to('group', 'Pilih penerimanya, lalu alihkan sekaligus', 'workflow', 'activity', workflow='action_insight_handover', group='hr.group_hr_user')], {'left_work': 5}, {'left_work': 0},
      trigger='schedule', schedule_hours=24, expected='Semua pekerjaannya punya penanggung jawab yang masih aktif.'),
    r('hcm_attendance_anomaly_nudge', 'Absensi sendiri perlu dibetulkan', 'hcm.attendance.issue', when(('kind', 'in', ['open', 'single']), ('age', '>=', 1), ('age', '<=', 7)), 'info',
      'Absensi {day} belum lengkap', 'Masalahnya: {kind}.', 'Hari itu bisa terhitung tidak hadir atau kurang jam.',
      [to('owner', 'Ajukan koreksi absen', 'open')], {'kind': 'open', 'age': 2}, {'kind': 'area', 'age': 2}, trigger='schedule', schedule_hours=24, max_per_user=2, expire_days=7, expected='Koreksinya diajukan, atau absensinya sudah lengkap.'),
    r('hcm_asset_return_overdue', 'Barang kantor belum dikembalikan', 'hcm.asset.handover', when(('due', 'overdue')), 'warning',
      '{asset} seharusnya sudah kembali {due}', 'Barang ini masih tercatat pada Anda.', 'Penyelesaian berkas keluar kerja tertahan.',
      [to('owner', 'Serahkan barangnya ke bagian SDM', 'open')], {'due': IN}, {'due': FAR}, due_fact='due', trigger='schedule', schedule_hours=24, max_per_user=3, expected='Barangnya diterima bagian SDM.'),
    r('hcm_payroll_anomaly_blocker', 'Gaji tertahan kejanggalan', 'hr.payslip.run', when(('blockers', '>=', 1)), 'warning',
      '{name} tertahan {blockers} kejanggalan', 'Yang menghalangi harus dibetulkan sebelum gajinya dikunci.', 'Gajian bisa terlambat.',
      [to('group', 'Buka daftar kejanggalannya', 'open', 'activity', group='clickerp_payroll.group_payroll_user')], {'blockers': 2}, {'blockers': 0}, trigger='schedule', schedule_hours=24, max_per_user=3, expire_days=14, expected='Tidak ada lagi yang menghalangi.'),
    r('hcm_commission_ready_review', 'Komisi menunggu persetujuan', 'hcm.commission.period', when(('people', '>=', 1)), 'info',
      '{name} siap diperiksa', 'Penerimanya {people} orang.', 'Komisi baru masuk slip gaji setelah dikunci.',
      [to('approver', 'Periksa rinciannya, lalu setujui atau tarik', 'open')], {'people': 3}, {'people': 0}, trigger='schedule', schedule_hours=24, max_per_user=2, expire_days=14, expected='Komisinya dikunci atau ditarik.'),
    r('hcm_reimbursement_pending', 'Klaim pengeluaran lama menunggu', 'hr.expense', when(('status', 'in', ['submitted']), ('waiting', '>=', 3)), 'info',
      '{name} belum diputuskan', 'Sudah {waiting} sejak dicatat.', 'Karyawan menalangi uangnya sendiri selama belum diputuskan.',
      [to('approver', 'Putuskan klaimnya', 'open')], {'status': 'submitted', 'waiting': 4}, {'status': 'draft', 'waiting': 4}, trigger='schedule', schedule_hours=24, max_per_user=5, expire_days=14, expected='Klaimnya disetujui atau ditolak.'),
    r('hcm_payslip_published', 'Slip gaji sudah tersedia', 'hr.payslip', when(('published', '<=', 7)), 'info',
      '{name} sudah tersedia', 'Buka dari Kepegawaian Saya.', 'Slip ini hanya bisa dibuka oleh Anda.',
      [to('owner', 'Baca slip gaji Anda', 'open')], {'published': 1}, {'published': 30}, trigger='schedule', schedule_hours=24, max_per_user=1, expire_days=7, expected='Slipnya sudah dibaca.'),
    # Terjadwal juga, supaya tetap berjalan walau tugas tidak diukur Kinerja Kerja (sumber kabar perubahannya).
    r('task_late', 'Tugas melewati tenggat', 'project.task', when(('due', 'overdue'), ('stage', 'in', ['01_in_progress', '02_changes_requested', '03_approved'])), 'warning',
      'Tugas “{name}” sudah lewat tenggat', 'Tenggatnya {due}, di proyek {project}. Langkah yang belum selesai: {open_steps}.', 'Dokumen atau rekan yang menunggu hasilnya ikut tertahan.',
      [to('owner', 'Selesaikan hari ini, atau sepakati tenggat baru', 'open', 'escalate'), to('requester', 'Tanyakan hambatannya kepada pelaksananya', 'open', 'activity')],
      {'due': IN, 'stage': '01_in_progress'}, {'due': FAR, 'stage': '01_in_progress'}, due_fact='due', max_per_user=5, trigger='both', schedule_hours=2, expected='Tugasnya selesai, atau tenggatnya disepakati ulang.'),
    r('task_unowned', 'Tugas tanpa pelaksana', 'project.task', when(('has_owner', 'no'), ('stage_days', '>=', 1)), 'warning',
      'Tugas “{name}” belum ada pelaksananya', 'Tugas di proyek {project} ini sudah menunggu {stage_days}.', 'Pekerjaannya tidak akan bergerak tanpa pelaksana.',
      [to('requester', 'Tunjuk pelaksananya, atau batalkan bila tidak lagi diperlukan', 'open')], {'has_owner': False, 'stage_days': 2}, {'has_owner': True, 'stage_days': 2}, due_fact='due', max_per_user=5, trigger='both', schedule_hours=2, expected='Tugasnya punya pelaksana, atau dibatalkan.'),
    r('task_blocked', 'Tugas lama tertahan tugas lain', 'project.task', when(('stage', 'in', ['04_waiting_normal']), ('stage_days', '>=', 3)), 'warning',
      'Tugas “{name}” tertahan {stage_days}', 'Masih menunggu {blockers} tugas lain di proyek {project}.', 'Pekerjaan berikutnya belum bisa dimulai.',
      [to('owner', 'Tanyakan perkembangan tugas yang ditunggu', 'open', 'activity', 'escalate'), to('counterpart', 'Dahulukan tugas Anda yang sedang ditunggu rekan', 'open')],
      {'stage': '04_waiting_normal', 'stage_days': 4}, {'stage': '04_waiting_normal', 'stage_days': 1}, due_fact='due', max_per_user=5, trigger='both', schedule_hours=2, expected='Tugas yang ditunggu selesai.'),
    r('work_predicted_late', 'Pekerjaan diperkirakan terlambat', 'clickerp.sla.instance', when(('breached', 'no'), ('late_chance', '>=', 60)), 'warning',
      '{document} kemungkinan terlambat', '{late_chance} pekerjaan serupa yang sudah berjalan selama ini akhirnya melewati target. Waktu terpakai {used}.', 'Target SLA kemungkinan tidak tercapai.',
      [to('owner', 'Dahulukan pekerjaan ini', 'open', 'escalate'), to('owner_manager', 'Bantu atau alihkan sebelum lewat target', 'open')], {'breached': False, 'late_chance': 75}, {'breached': False, 'late_chance': 20}, due_fact='due', trigger='schedule', schedule_hours=2),
    r('lead_untouched', 'Prospek belum dihubungi', 'crm.lead', when(('untouched_days', '>=', 2), ('planned', 'no')), 'warning',
      '{name} belum tercatat dihubungi', 'Prospek ini masuk {untouched_days} lalu dan belum ada pesan, email, atau aktivitas yang tercatat.', 'Minat pelanggan cepat turun bila lama tidak ditanggapi.',
      [to('owner', 'Hubungi hari ini dan tanyakan kebutuhannya', 'message', 'activity', 'assign', 'open')], {'untouched_days': 3, 'planned': False}, {'untouched_days': 3, 'planned': True},
      trigger='schedule', schedule_hours=12, max_per_user=5, expected='Prospek sudah dihubungi, atau punya jadwal untuk dihubungi.'),
    r('lead_still', 'Peluang tidak bergerak', 'crm.lead', when(('kind', 'in', ['opportunity']), ('still_days', '>=', 14), ('planned', 'no'), ('touched', 'yes')), 'info',
      '{name} tidak bergerak selama {still_days}', 'Masih di tahap {crm_stage} dan belum ada aktivitas terjadwal. Perkiraan nilai {value}.', 'Peluang yang didiamkan biasanya hilang tanpa kabar.',
      [to('owner', 'Jadwalkan langkah berikutnya, atau tutup peluangnya', 'activity', 'message', 'open', 'escalate')], {'kind': 'opportunity', 'still_days': 20, 'planned': False, 'touched': True}, {'kind': 'opportunity', 'still_days': 3, 'planned': False, 'touched': True},
      trigger='schedule', schedule_hours=24, max_per_user=5, expected='Peluangnya punya langkah berikutnya, pindah tahap, atau ditutup.'),
    r('rfq_no_reply', 'Permintaan harga belum dijawab pemasok', 'purchase.order', when(('stage', 'in', ['sent']), ('quiet_days', '>=', 5)), 'warning',
      '{supplier} belum menjawab {name}', 'Permintaan harga ini sudah {quiet_days} tanpa kabar dari pemasok.', 'Pembelian tertunda dan barangnya bisa datang terlambat.',
      [to('owner', 'Tanyakan jawabannya, atau minta harga ke pemasok lain', 'message', 'activity', 'open')], {'stage': 'sent', 'quiet_days': 6}, {'stage': 'sent', 'quiet_days': 1},
      trigger='schedule', schedule_hours=12, max_per_user=5, expected='Pemasok memberi harga, atau permintaannya dibatalkan.'),
    r('order_delayed', 'Barang pesanan mundur dari jadwal', 'sale.order', when(('delay_days', '>=', 1)), 'warning',
      '{name}: barangnya mundur ke {arrival}', 'Jadwal kirimnya {promise}. Yang mundur: {late_items}.', 'Pelanggan masih menunggu barangnya di tanggal lama.',
      [to('owner', 'Kabari pelanggan jadwal barunya, lalu ubah Janji Pengiriman di pesanannya', 'message', 'activity', 'open'),
       to('owner_manager', 'Pastikan pelanggannya sudah dikabari jadwal barunya', 'open', 'activity')],
      {'delay_days': 5}, {'delay_days': 0}, expected='Pelanggan tahu jadwal barunya sebelum tanggal lama lewat.'),
    r('order_to_invoice', 'Pesanan siap ditagih', 'sale.order', when(('billable_days', '>=', 2)), 'warning',
      '{name} untuk {customer} belum difakturkan', 'Sudah boleh ditagih sejak {billable_days} lalu. Yang siap ditagih {uninvoiced} sebelum pajak, dari pesanan {order_total}.', 'Uang masuk mundur selama fakturnya belum dibuat.',
      [to('owner', 'Buat fakturnya sekarang', 'workflow', 'activity', 'open', workflow='action_insight_invoice')], {'billable_days': 3}, {'billable_days': 0},
      trigger='schedule', schedule_hours=12, max_per_user=5, expected='Fakturnya dibuat.'),
    r('delivery_late', 'Pengiriman terlambat', 'stock.picking', when(('scheduled', 'overdue')), 'critical',
      '{name} ke {customer} lewat jadwal', 'Jadwal kirim {scheduled}, asal {order}. Semua barang tersedia: {reserved}.', 'Pelanggan menunggu barang yang sudah dijanjikan.',
      [to('group', 'Kirim hari ini, atau perbarui jadwalnya', 'open', 'activity', 'message', group='stock.group_stock_user'), to('counterpart', 'Kabari pelanggan tentang jadwal barunya', 'message', 'activity', 'open')],
      {'scheduled': IN}, {'scheduled': FAR}, due_fact='scheduled', trigger='schedule', schedule_hours=6, max_per_user=5, expected='Barangnya dikirim, atau jadwalnya diperbarui.'),
    r('delivery_short', 'Barang belum cukup untuk dikirim', 'stock.picking', when(('condition', 'in', ['confirmed', 'assigned']), ('scheduled', 'within', 3), ('reserved', 'no')), 'warning',
      '{name} dikirim {scheduled}, barangnya belum cukup', 'Belum tersedia: {lacking}.', 'Pengirimannya bisa mundur dari jadwal.',
      [to('group', 'Periksa ketersediaannya, lalu minta Pembelian bila masih kurang', 'workflow', 'activity', 'open', workflow='action_assign', group='stock.group_stock_user')],
      {'condition': 'confirmed', 'scheduled': '@+1', 'reserved': False}, {'condition': 'assigned', 'scheduled': '@+1', 'reserved': True}, due_fact='scheduled', trigger='schedule', schedule_hours=6, max_per_user=5,
      expected='Semua barang tersedia sebelum jadwal kirimnya.'),
    r('stock_reorder', 'Stok perlu dipesan ulang', 'stock.warehouse.orderpoint', when(('supply', 'in', ['buy']), ('to_order', '>', 0)), 'warning',
      '{name} perlu dipesan ulang', 'Perkiraan stok {forecast}, batas minimum {minimum}. Pesan {to_order} dari {supplier} untuk {place}.', 'Barang bisa habis sebelum pasokan berikutnya datang.',
      [to('group', 'Buat permintaan pembeliannya', 'workflow', 'open', workflow='action_insight_replenish', group='stock.group_stock_manager'),
       to('group', 'Buat permintaan pembeliannya, lalu periksa harga dan jumlahnya', 'workflow', 'open', workflow='action_insight_replenish', group='purchase.group_purchase_user')],
      {'supply': 'buy', 'to_order': 10}, {'supply': 'buy', 'to_order': 0}, due_fact='need_by', trigger='schedule', schedule_hours=12, max_per_user=5, expected='Permintaan pembeliannya dibuat.'),
    r('bill_due', 'Tagihan pemasok jatuh tempo', 'account.move', both(when(('held', 'no')), when(('bill_due', 'overdue'), ('bill_due', 'within', 3), match='any')), 'warning',
      'Tagihan {vendor} jatuh tempo {bill_due}', 'Nomor {name}, sisa {payable}.', 'Terlambat membayar bisa kena denda atau menahan pasokan berikutnya.',
      [to('group', 'Jadwalkan atau catat pembayarannya', 'workflow', 'activity', 'open', workflow='action_register_payment', group='account.group_account_invoice')], {'held': False, 'bill_due': '@+2'}, {'held': False, 'bill_due': '@+20'},
      due_fact='bill_due', trigger='schedule', schedule_hours=24, max_per_user=5, expected='Pembayarannya tercatat.'),
    r('bill_held', 'Pembayaran pemasok ditahan', 'account.move', both(when(('held', 'yes')), when(('bill_due', 'overdue'), ('bill_due', 'within', 7), match='any')), 'warning',
      'Tagihan {name} dari {vendor} belum bisa dibayar', 'Sebabnya: {held_why}. Jatuh tempo {bill_due}, sisa {payable}.', 'Pembayaran tetap tertahan sampai perbedaannya diselesaikan.',
      [to('counterpart', 'Cocokkan dengan pemasok atau bagian gudang, lalu minta koreksi tagihannya', 'open', 'activity', 'escalate')], {'held': True, 'bill_due': '@+2'}, {'held': False, 'bill_due': '@+2'},
      due_fact='bill_due', trigger='schedule', schedule_hours=24, max_per_user=5, expected='Tagihannya cocok, atau pengecualiannya disetujui.'),
    r('ticket_unassigned', 'Tiket belum punya petugas', 'clickerp.helpdesk.ticket', when(('has_owner', 'no'), ('age', '>=', 1)), 'warning',
      '{name} belum ada petugasnya', 'Tiket tim {team} ini sudah menunggu {age}.', 'Pelanggan tidak mendapat jawaban selama belum ada yang memegang.',
      [to('group', 'Tunjuk petugasnya', 'assign', 'open', group='clickerp_helpdesk.group_helpdesk_manager')], {'has_owner': False, 'age': 2}, {'has_owner': True, 'age': 2},
      due_fact='target', trigger='schedule', schedule_hours=4, max_per_user=5, expected='Tiketnya punya petugas.'),
    r('ticket_due', 'Tiket hampir melewati target', 'clickerp.helpdesk.ticket', when(('missed', 'yes'), ('target', 'overdue'), ('target', 'within', 1), match='any'), 'critical',
      '{name} harus selesai {target}', 'Sudah melewati target: {missed}.', 'Target layanan ke pelanggan tidak tercapai.',
      [to('owner', 'Selesaikan tiket ini lebih dulu', 'open', 'message', 'activity', 'escalate')], {'target': '@+1'}, {'target': '@+10', 'missed': False}, due_fact='target', trigger='schedule', schedule_hours=2, max_per_user=5,
      expected='Tiketnya selesai, atau pelanggan sudah dikabari.'),
]

# Diuji saat dipasang, lalu dijeda: tugas hanya untuk titipan, jadi pengingatnya dinyalakan bila tim memang banyak memakai tugas.
PAUSED = ('task_late', 'task_unowned', 'task_blocked')

# Nama dan bidang aturan bawaan program. Kode yang tidak ada di sini tetap terdaftar dengan nama dari kodenya.
CODE_RULES = {
    'backup_attention': ('Pencadangan data tidak aman', 'system'),
    'purchase_approval': ('Pembelian menunggu persetujuan', 'purchase'), 'invoices_overdue': ('Faktur lewat jatuh tempo', 'finance'), 'bills_due_soon': ('Tagihan segera jatuh tempo', 'finance'), 'slow_stock': ('Stok lambat bergerak', 'operation'),
    'stale_quotations': ('Penawaran belum dijawab', 'sales'), 'stale_leads': ('Prospek belum disentuh', 'sales'), 'anomalies_open': ('Temuan janggal belum diperiksa', 'finance'), 'cashflow_risk': ('Risiko arus kas', 'finance'),
    'stockout_risk': ('Risiko kehabisan stok', 'operation'), 'payment_risk': ('Risiko pembayaran pelanggan', 'finance'), 'agent_plans_waiting': ('Usulan AI menunggu keputusan', 'system'), 'subs_exception': ('Langganan bermasalah', 'sales'),
    'subs_churn_risk': ('Langganan berisiko berhenti', 'sales'), 'address_needs_review': ('Alamat perlu diperiksa', 'system'), 'dedupe_pending': ('Dugaan kontak ganda', 'system'), 'helpdesk_sla_failed': ('Tiket melewati target', 'service'),
    'helpdesk_unassigned': ('Tiket tanpa petugas', 'service'), 'approvals_waiting_me': ('Persetujuan menunggu Anda', 'pricing'), 'sign_expiring': ('Tanda tangan hampir kedaluwarsa', 'system'), 'planning_open_shifts': ('Jadwal kerja kosong', 'people'),
    'appointments_pending': ('Janji temu belum dikonfirmasi', 'service'), 'fsm_overdue': ('Tugas lapangan terlambat', 'service'), 'payslips_unpaid': ('Slip gaji belum dibayar', 'people'), 'bank_unreconciled_old': ('Mutasi bank belum dicocokkan', 'finance'), 'money_refund_attention': ('Pengembalian dana perlu diperiksa', 'finance'),
    'tax_vat_period_overdue': ('Masa PPN belum dilaporkan', 'finance'), 'tax_withholding_draft_old': ('Bukti potong masih draf', 'finance'), 'tax_withheld_waiting_old': ('Bukti potong pelanggan belum diterima', 'finance'), 'barcode_unknown_scans': ('Barcode tidak dikenal', 'operation'), 'mrp_orders_late': ('Produksi terlambat', 'operation'),
    'mrp_material_shortage': ('Bahan produksi kurang', 'operation'), 'mrp_workcenter_blocked': ('Pusat kerja terhenti', 'operation'), 'mrp_low_oee': ('Efektivitas mesin rendah', 'operation'), 'mrp_quality_alerts': ('Peringatan mutu terbuka', 'operation'),
    'pi_inquiry_unprocessed': ('Ringkasan inquiry belum diproses', 'sales'), 'pi_unmatched_demand': ('Kebutuhan tanpa produk', 'sales'), 'pi_quotation_expiring': ('Kutipan pemasok hampir berakhir', 'sourcing'), 'pi_discovery_overdue': ('Pencarian produk lewat tenggat', 'sourcing'),
    'pi_cost_basis_changed': ('Dasar biaya berubah', 'pricing'), 'pi_quotation_unapproved_supplier': ('Kutipan dari pemasok belum disetujui', 'sourcing'), 'pi_validity_expiring': ('Masa berlaku hampir habis', 'pricing'), 'pi_products_blocked': ('Produk tertahan', 'product'),
    'pi_event_dead': ('Antrean peristiwa gagal', 'system'), 'work_sla_breached': ('Pekerjaan melewati target', 'system'), 'work_overload': ('Beban kerja berlebih', 'people'), 'pi_asset_spec_stale': ('Materi memakai data lama', 'marketing'),
    'pi_asset_retired_unrenewed': ('Materi ditarik tanpa pengganti', 'marketing'), 'pi_asset_claims_unchecked': ('Klaim materi belum diperiksa', 'marketing'), 'pi_creative_blocked': ('Permintaan materi terhalang', 'marketing'),
    'pi_repeated_unmet_demand': ('Permintaan berulang tak terpenuhi', 'product'), 'pi_content_stale': ('Konten perlu diperbarui', 'marketing'), 'pi_publication_broken': ('Halaman rusak', 'marketing'), 'pi_product_link_broken': ('Tautan produk rusak', 'marketing'),
    'pi_presence_missing': ('Produk belum tampil di website', 'marketing'), 'pi_unpublish_pending': ('Halaman menunggu diturunkan', 'marketing'), 'currency_feed_problem': ('Kurs gagal diperbarui', 'finance'), 'pi_dossier_incomplete': ('Data produk belum lengkap', 'product'),
    'pi_spec_impact_open': ('Dampak perubahan spesifikasi', 'product'), 'vendor_claims_waiting': ('Klaim pemasok belum dijawab', 'purchase'),
    'calibration_due': ('Alat standar mendekati jadwal kalibrasi', 'operation'), 'recal_due': ('Alat pelanggan perlu dikalibrasi ulang', 'sales'),
    'warranty_ending': ('Garansi barang pelanggan segera habis', 'sales')}


class InsightRule(models.Model):
    _inherit = 'clickerp.insight.rule'

    @api.model
    def _revision_key(self, code):
        return f'{code}@{REVISED[code]}' if code in REVISED else code

    @api.model
    def _audience_vals(self, spec, actions):
        return [(0, 0, {'sequence': i, 'kind': p['kind'], 'guidance': p['guidance'], 'action_id': actions[p['action']], 'alternative_ids': [(6, 0, [actions[a] for a in p['others']])], 'workflow': p['workflow'],
                        'group_id': self.env.ref(p['group']).id if p['group'] else False}) for i, p in enumerate(spec['people'])]

    @api.model
    def _install_defaults(self):
        """Dipanggil saat pemasangan dan pembaruan. Aturan yang pernah dibuat tidak disentuh lagi."""
        self._sync_code_rules(CODE_RULES)
        params = self.env['ir.config_parameter'].sudo()
        done = set(filter(None, (params.get_str(DONE) or '').split(',')))
        Action = self.env['clickerp.insight.action'].sudo()
        actions = {a.code: a.id for a in Action.with_context(active_test=False).search([])}
        rules = system(self.sudo().with_context(lang='id_ID', mail_notrack=True, tracking_disable=True))
        for spec in RULES:
            if spec['code'] in done or rules.search_count([('code', '=', spec['code'])], limit=1):
                done.add(spec['code'])
                continue
            rule = rules.create({
                'code': spec['code'], 'name': spec['name'], 'subject': spec['subject'], 'conditions': spec['conditions'], 'severity': spec['severity'], 'title': spec['title'], 'body': spec['body'], 'impact': spec['impact'], **spec['extra'],
                'audience_ids': self._audience_vals(spec, actions),
                'test_ids': [(0, 0, {'name': 'Memenuhi syarat', 'given': spec['yes'], 'expected': True}), (0, 0, {'name': 'Tidak memenuhi syarat', 'given': spec['no'], 'expected': False})]})
            rule.action_activate()
            if spec['code'] in PAUSED:
                rule.action_pause()
            done.update({spec['code'], self._revision_key(spec['code'])})
        for spec in RULES:
            key = self._revision_key(spec['code'])
            if spec['code'] not in REVISED or key in done:
                continue
            rule = rules.search([('code', '=', spec['code']), ('state', '=', 'active')])
            if rule and len(rule.version_ids) == 1 and not rule.has_changes:
                rule.write({'name': spec['name'], 'title': spec['title'], 'body': spec['body'], 'impact': spec['impact'], 'audience_ids': [(5, 0, 0), *self._audience_vals(spec, actions)]})
                rule.action_activate()
            done.add(key)
        params.set_str(DONE, ','.join(sorted(done)))
