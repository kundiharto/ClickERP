"""Penjelasan tombol permintaan kreatif dari inquiry."""
from odoo.addons.clickerp_guide.action_info import describe

describe('pi.inquiry', 'action_new_creative_request', 'medium', 'Membuat permintaan kreatif baru dari inquiry ini.',
         effects=['Produk, pelanggan, kebutuhan, tenggat, dan lampiran dibawa ke brief.'],
         undo='Permintaannya dapat ditutup dengan “Batalkan”.', check='Belum ada permintaan yang sama untuk inquiry ini.',
         confirm='Ya, Buat Permintaan Kreatif')
