"""Penjelasan tombol Shop Floor."""
from odoo.addons.clickerp_guide.action_info import describe

describe('clickerp.mrp.step.copy', 'action_copy', 'medium', 'Menyalin langkah yang belum ada dari operasi lain ke operasi ini.',
         effects=['Langkah dengan nama dan jenis yang sama tidak disalin lagi.'], undo='Hapus langkah salinan yang tidak perlu.')
