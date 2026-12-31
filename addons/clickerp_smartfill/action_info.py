from odoo.addons.clickerp_guide.action_info import describe

MODELS = ['clickerp.smartfill.mixin', 'clickerp.planning.slot', 'clickerp.helpdesk.ticket', 'pi.supplier.quotation', 'account.loan', 'pi.inquiry',
          'clickerp.quality.point']

describe(MODELS, 'action_zf_apply_preset', 'medium', 'Mengisi kolom yang masih kosong dari preset yang cocok.',
         effects=['Isian yang sudah Anda tulis tidak diubah.'], undo='Ubah lagi isiannya.')
describe(MODELS, 'action_zf_save_preset', 'medium', 'Menyimpan isian dokumen ini sebagai preset untuk dipakai lagi.',
         undo='Ubah atau hapus presetnya di daftar Preset Isian.')
