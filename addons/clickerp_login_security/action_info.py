from odoo.addons.clickerp_guide.action_info import describe

POLICY = 'clickerp.login.policy'
WHO = 'Berlaku untuk peran sensitif seperti Administrator, direktur, keuangan, dan SDM.'

describe(POLICY, 'action_preset_remind', 'medium', 'Mengingatkan peran sensitif menyiapkan kode masuk, tanpa menahan siapa pun.',
         effects=[WHO, 'Layar mereka terkunci setelah tidak dipakai, dan kata sandi baru minimal 10 huruf.'],
         undo='Ubah aturannya di layar ini.', confirm='Ya, Mulai Ingatkan')
describe(POLICY, 'action_preset_required', 'high', 'Mewajibkan kode masuk bagi peran sensitif.',
         effects=[WHO, 'Termasuk Anda bila memegang peran itu; yang belum menyiapkan dituntun saat masuk.'],
         undo='Ubah lagi aturan per perannya di layar ini.', confirm='Ya, Wajibkan Kode Masuk')

describe('res.users', 'action_totp_disable', 'high', 'Mematikan kode masuk, sehingga akun ini cukup memakai kata sandi.',
         effects=['Perangkat yang diingat dilupakan.', 'Ditolak bila perannya wajib memakai kode masuk, kecuali oleh administrator.'], undo='Siapkan kode masuknya lagi dari awal.',
         opens='Kata sandi ditanyakan lagi sebelum dijalankan.')
