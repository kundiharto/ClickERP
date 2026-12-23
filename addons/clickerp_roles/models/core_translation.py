"""Melengkapi terjemahan Indonesia bawaan yang masih berbahasa Inggris.

Dijalankan setiap kali modul ini dipasang atau diperbarui. Yang diisi hanya teks yang di bahasa Indonesia masih sama persis
dengan teks Inggrisnya, sehingga terjemahan atau templat yang sudah diubah pengguna tidak pernah ditimpa."""
import re

from odoo import api, models
from odoo.tools import SQL

LABEL_MODELS = ('mrp.%', 'hr.expense%', 'account.payment%')
LABELS = {
    'Amount Company Currency Signed': 'Jumlah dalam Mata Uang Perusahaan',
    'Attach receipts to future customer invoices': 'Lampirkan bukti ke faktur pelanggan berikutnya',
    'Company Card': 'Kartu Perusahaan',
    'Create Payment': 'Buat Pembayaran',
    'Customer/Vendor': 'Pelanggan/Vendor',
    'Duplicate Payment': 'Pembayaran Ganda',
    'In Payment': 'Dalam Pembayaran',
    'Import Expense Attachments': 'Impor Lampiran Pengeluaran',
    'Is Matched With a Bank Statement': 'Cocok dengan Mutasi Bank',
    'Is Sent': 'Sudah Dikirim',
    'Journal Entry Status': 'Status Entri Jurnal',
    'Manufacturing Order': 'Order Produksi',
    'Manufacturing Orders': 'Order Produksi',
    'Memo': 'Catatan',
    'Origin sale order line': 'Baris Order Penjualan Asal',
    'Paid by': 'Dibayar oleh',
    'Paid by Company card': 'Dibayar dengan Kartu Perusahaan',
    'Produce': 'Selesaikan Produksi',
    'Reinvoice to': 'Tagihkan ke',
    'Require Partner Bank Account': 'Wajib Rekening Bank Mitra',
    'Show Partner Bank Account': 'Tampilkan Rekening Bank Mitra',
    'Steps Done': 'Langkah Selesai',
    'Steps Total': 'Jumlah Langkah',
    'Taxes included': 'Termasuk pajak',
    'Today': 'Hari Ini',
    'Vendor': 'Vendor',
    'Writeoff Is Exchange Account': 'Selisih Masuk Akun Kurs',
}
NAMES = {     # judul menu dan jendela, di aplikasi mana pun
    'Manufacturing Orders': 'Order Produksi',
    'Tax Groups': 'Kelompok Pajak',
    'To-do': 'Tugas Pribadi',
    'To-Do': 'Tugas',
    'Send receipt by email': 'Kirim bukti pembayaran lewat email',
    'Set Location': 'Atur Lokasi',
    'Add a Payment Method': 'Tambah Metode Pembayaran',
    'Validate': 'Validasi',
}
NAME_MODELS = ('ir.ui.menu', 'ir.actions.act_window', 'ir.actions.server', 'mail.activity.type')

SUBJECTS = {
    "{{ object.company_id.name }} Order (Ref {{ object.name or 'n/a' }})": "Order {{ object.company_id.name }} (Ref {{ object.name or 'n/a' }})",
    "{{ object.company_id.name }} Order {{ object.name or 'n/a' }} {{ object.client_order_ref and ('(' + object.client_order_ref + ')') or '' }}":
        "Order {{ object.company_id.name }} {{ object.name or 'n/a' }} {{ object.client_order_ref and ('(' + object.client_order_ref + ')') or '' }}",
    'Your account at {{ object.company_id.name }}': 'Akun Anda di {{ object.company_id.name }}',
}
PURCHASE = {
    'Dear': 'Yth.', 'with reference:': 'dengan referensi:', 'from': 'dari', 'Best regards,': 'Salam hormat,',
    'If you have any questions, please do not hesitate to contact us.': 'Bila ada pertanyaan, silakan hubungi kami.',
    'Here is a reminder that the delivery of the purchase order': 'Kami mengingatkan bahwa pengiriman order pembelian',
    'is expected for': 'dijadwalkan pada', 'undefined': 'belum ditentukan',
    'Could you please confirm it will be delivered on time?': 'Mohon konfirmasi bahwa barang akan dikirim tepat waktu.',
    'Acknowledge': 'Konfirmasi',
    'Here is in attachment a request for quotation': 'Terlampir permintaan penawaran',
    'Here is in attachment a purchase order': 'Terlampir order pembelian', 'amounting in': 'senilai',
    'The receipt is expected for': 'Barang diharapkan tiba pada',
    'Could you please acknowledge the receipt of this order?': 'Mohon konfirmasi bahwa order ini sudah Anda terima.',
}
ACCOUNT = {
    'Dear': 'Yth.', 'Thanks,': 'Terima kasih,', 'Best regards,': 'Salam hormat,',
    "You added the following user(s) to your database but they haven't registered yet:": 'Pengguna berikut sudah Anda tambahkan tetapi belum mendaftar:',
    'Follow up with them so they can access your database and start working with you.': 'Ingatkan mereka supaya bisa masuk dan mulai bekerja bersama Anda.',
    'Have a nice day!': 'Semoga hari Anda menyenangkan!', 'The': 'Tim', 'Team': '',
    'Your account has been successfully created!': 'Akun Anda berhasil dibuat.', 'Your login is': 'Nama masuk Anda:',
    'To gain access to your account, you can use the following link:': 'Buka akun Anda lewat tautan berikut:',
    'Go to My Account': 'Buka Akun Saya', 'Welcome to': 'Selamat datang di Portal', "'s Portal!": '!',
    'An account has been created for you with the following login:': 'Akun untuk Anda sudah dibuat dengan nama masuk:',
    'Click on the button below to pick a password and activate your account.': 'Klik tombol di bawah untuk membuat kata sandi dan mengaktifkan akun.',
    'Activate Account': 'Aktifkan Akun', "Welcome to our company's portal.": 'Selamat datang di portal perusahaan kami.',
    'Someone is trying to log in into your account with a new device.': 'Ada yang mencoba masuk ke akun Anda dari perangkat baru.',
    'Location:': 'Lokasi:', 'Device:': 'Perangkat:', 'IP address:': 'Alamat IP:',
    'If this is you, please enter the following code to complete the login:': 'Bila ini Anda, masukkan kode berikut untuk melanjutkan:',
    'Expires in': 'Berlaku selama',
    'If you did NOT initiate this log-in, you should immediately change your password to ensure account security.':
        'Bila BUKAN Anda, segera ganti kata sandi untuk mengamankan akun.',
    'We also strongly recommend enabling the two-factor authentication using an authenticator app to help secure your account.':
        'Kami juga sangat menyarankan mengaktifkan autentikasi dua faktor lewat aplikasi autentikator.',
    'Activate my two-factor authentication': 'Aktifkan autentikasi dua faktor', 'Activate my two-factor Authentication': 'Aktifkan autentikasi dua faktor',
    'requested you activate two-factor authentication to protect your account.': 'meminta Anda mengaktifkan autentikasi dua faktor untuk melindungi akun.',
    'Two-factor Authentication ("2FA") is a system of double authentication. The first one is done with your password and the second one with a code '
    'you get from a dedicated mobile app. Popular ones include Authy, Google Authenticator or the Microsoft Authenticator.':
        'Autentikasi dua faktor ("2FA") memeriksa Anda dua kali: pertama dengan kata sandi, lalu dengan kode dari aplikasi di ponsel, '
        'misalnya Authy, Google Authenticator, atau Microsoft Authenticator.',
}
SURVEY = {
    'Dear': 'Yth.', 'participant': 'peserta', 'Certification:': 'Sertifikasi:', 'Please find attached your': 'Terlampir sertifikat',
    'certification': 'Anda.', 'Congratulations for passing the test with a score of': 'Selamat, Anda lulus dengan nilai',
    'You have been invited to take a new certification.': 'Anda diundang mengikuti sertifikasi baru.',
    'We are conducting a survey and your response would be appreciated.': 'Kami sedang mengadakan survei dan sangat menghargai jawaban Anda.',
    'Start Certification': 'Mulai Sertifikasi', 'Start Survey': 'Mulai Survei', 'Please answer the survey for': 'Mohon isi survei sebelum',
    'We wish you good luck!': 'Semoga berhasil!', 'Thank you in advance for your participation.': 'Terima kasih atas partisipasi Anda.',
}
LOYALTY = {
    'Congratulations': 'Selamat', 'Here is your reward from': 'Berikut hadiah Anda dari', 'Reward Description': 'Keterangan Hadiah',
    'Use this promo code': 'Pakai kode promo ini', 'before': 'sebelum', 'Minimum purchase of': 'Pembelian minimal', 'products': 'produk',
    'Valid for purchase above': 'Berlaku untuk pembelian di atas', 'Thank you,': 'Terima kasih,',
}
BADGE = {
    'Hi': 'Halo', "You've just been awarded the": 'Anda baru saja menerima lencana', 'badge': '', 'by': 'dari', 'says:': 'berkata:',
    'Thank you for your contributions, and keep shining!': 'Terima kasih atas kontribusi Anda!',
    'Thank you,': 'Terima kasih,', 'Congratulations': 'Selamat', 'You just reached a new rank:': 'Anda mencapai peringkat baru:', 'Continue your work to become a': 'Teruskan untuk menjadi',
    'Reminder': 'Pengingat', 'You have not updated your progress for the goal': 'Anda belum memperbarui kemajuan sasaran',
    '(currently reached at': '(saat ini tercapai', '%) for at least': '%) selama sedikitnya', 'days. Do not forget to do it.': 'hari. Jangan lupa memperbaruinya.',
}
TEMPLATES = {
    'purchase.email_template_edi_purchase_reminder': PURCHASE,
    'purchase.email_template_edi_purchase': PURCHASE,
    'purchase.email_template_edi_purchase_done': PURCHASE,
    'sale.mail_template_sale_confirmation': {},
    'auth_signup.mail_template_data_unregistered_users': ACCOUNT,
    'auth_signup.mail_template_user_signup_account_created': ACCOUNT,
    'auth_signup.portal_set_password_email': ACCOUNT,
    'auth_totp_mail.mail_template_totp_mail_code': ACCOUNT,
    'auth_totp_mail.mail_template_totp_invite': ACCOUNT,
    'survey.mail_template_certification': SURVEY,
    'survey.mail_template_user_input_invite': SURVEY,
    'loyalty.mail_template_loyalty_card': LOYALTY,
    'gamification.email_template_badge_received': BADGE,
    'gamification.mail_template_data_new_rank_reached': BADGE,
    'gamification.email_template_goal_reminder': BADGE,
}
SEGMENT = re.compile(r'(<[^>]*>)')


def translate_segments(html, phrases):
    """Ganti hanya kalimat utuh di antara dua tag; tag, atribut, dan ekspresi templat tidak disentuh."""
    parts = SEGMENT.split(html)
    for i in range(0, len(parts), 2):
        text = ' '.join(parts[i].split())
        core = text.rstrip(',.!')            # "Dear" dan "Dear," memakai entri yang sama
        for key, tail in ((text, ''), (core, text[len(core):])):
            if key and key in phrases:
                lead = parts[i][:len(parts[i]) - len(parts[i].lstrip())]
                trail = parts[i][len(parts[i].rstrip()):]
                parts[i] = lead + phrases[key] + tail + trail
                break
    return ''.join(parts)


class IrModuleModule(models.Model):
    _inherit = 'ir.module.module'

    @api.model
    def _clickerp_complete_translations(self):
        if 'id_ID' not in dict(self.env['res.lang'].get_installed()):
            return
        self._complete_labels()
        self._complete_views()
        self._complete_templates()
        self._brand_action_help()

    def _complete_char(self, record, field, phrases):
        source, value = (record.with_context(lang=lang)[field] for lang in ('en_US', 'id_ID'))
        target = phrases.get(source)
        if target and value == source and target != source:
            # Teks Inggrisnya ikut disebut: tanpa itu baris yang belum punya terjemahan berubah di kedua bahasa
            record.update_field_translations(field, {'en_US': source, 'id_ID': target})

    def _complete_labels(self):
        for pattern in LABEL_MODELS:
            fields = self.env['ir.model.fields'].sudo().search([('model', '=like', pattern)])
            for field in fields:
                self._complete_char(field, 'field_description', LABELS)
            for selection in fields.selection_ids:
                self._complete_char(selection, 'name', LABELS)
        for model in NAME_MODELS:
            for record in self.env[model].sudo().with_context(active_test=False, lang='en_US').search([('name', 'in', list(NAMES))]):
                self._complete_char(record, 'name', NAMES)

    def _complete_views(self):
        for pattern in LABEL_MODELS + ('sale.order',):
            for view in self.env['ir.ui.view'].sudo().search([('model', '=like', pattern), ('type', '!=', 'qweb')]):
                terms = {t['source']: LABELS[t['source']] for t in view.get_field_translations('arch_db', ['id_ID'])[0]
                         if t['source'] in LABELS and not t['value']}
                if terms:
                    view.update_field_translations('arch_db', {'id_ID': terms})

    def _complete_templates(self):
        for xmlid, phrases in TEMPLATES.items():
            template = self.env.ref(xmlid, raise_if_not_found=False)
            if not template:
                continue
            template = template.sudo()
            self._complete_char(template, 'subject', SUBJECTS)
            source, value = (str(template.with_context(lang=lang).body_html or '') for lang in ('en_US', 'id_ID'))
            target = translate_segments(source, phrases)
            if value == source and target != source:
                template.update_field_translations('body_html', {'en_US': source, 'id_ID': target})

    def _brand_action_help(self):
        """Nama sistem inti di teks bantuan layar kosong (terlewat oleh penggantian di berkas terjemahan)."""
        self.env.cr.execute(SQL(
            r"UPDATE ir_act_window SET help = regexp_replace(help::text, '\mOdoo\M(?! Enterprise)', 'ClickERP', 'g')::jsonb "
            r"WHERE help::text ~ '\mOdoo\M(?! Enterprise)'"))
        self.env['ir.actions.act_window'].invalidate_model(['help'])
        self.env.transaction.invalidate_ormcache()
