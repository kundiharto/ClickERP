"""Penjelasan tombol tugas dan proyek instalasi."""
from odoo.addons.clickerp_guide.action_info import describe

describe('sale.order', 'action_create_install_project', 'medium', 'Membuat proyek instalasi dari templat untuk pesanan ini, atau membuka yang sudah ada.',
         effects=['Bila ada beberapa templat, Anda memilih dulu.'], undo='Proyek yang terlanjur dibuat bisa diarsipkan di aplikasi Proyek.')
describe('clickerp.install.project', 'action_create', 'medium', 'Membuat proyek instalasi pesanan ini dari templat yang dipilih.',
         undo='Proyek yang terlanjur dibuat bisa diarsipkan di aplikasi Proyek.')
describe('clickerp.task.create', 'action_create', 'medium', 'Membuat tugas yang tertaut ke dokumen ini.', undo='Tugasnya bisa dibatalkan dari daftar tugas.')
describe('clickerp.task.create', 'action_create_open', 'medium', 'Membuat tugas yang tertaut ke dokumen ini, lalu membukanya.', undo='Tugasnya bisa dibatalkan.')
