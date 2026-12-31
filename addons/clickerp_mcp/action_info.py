from odoo.addons.clickerp_guide.action_info import describe, facts

CONNECTION = 'clickerp.mcp.connection'
AGAIN = 'Tidak bisa dibatalkan. Aplikasinya harus disambungkan lagi.'

describe('clickerp.mcp.client', 'action_revoke_connections', 'critical', 'Mencabut akses semua pengguna aplikasi AI ini.',
         effects=['Kunci aksesnya dihapus.', 'Usulannya yang belum diputuskan ditutup.'], undo=AGAIN, confirm='Ya, Cabut Semua Koneksi')
describe(CONNECTION, 'action_revoke', 'high', 'Mencabut akses aplikasi AI ini ke data Anda.',
         effects=['Kunci aksesnya dihapus.', 'Usulannya yang belum diputuskan ditutup.'], undo=AGAIN, confirm='Ya, Cabut Akses')
describe(CONNECTION, 'action_pause', 'medium', 'Menghentikan sementara akses aplikasi AI ini.', undo='Klik “Lanjutkan”.')
describe(CONNECTION, 'action_resume', 'medium', 'Membuka lagi akses aplikasi AI yang dijeda.', undo='Klik “Jeda”.')
describe('clickerp.mcp.connect.wizard', 'action_connect', 'medium', 'Membuat kunci supaya aplikasi AI bisa membaca data dengan hak akses Anda.',
         effects=['Kuncinya ditampilkan untuk disalin.', 'Anda diberi tahu bahwa ada aplikasi baru tersambung.'],
         undo='Klik “Cabut Akses” di Aplikasi Tersambung.', check='Bidang data yang dipilih.')


@facts('clickerp.mcp.client', 'action_revoke_connections')
def _(clients):
    live = clients.connection_ids.filtered(lambda connection: connection.state != 'revoked')
    return [clients.env._('%s koneksi aktif atau dijeda akan dicabut.', len(live))]
