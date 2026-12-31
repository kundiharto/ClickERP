"""Penjelasan tindakan: untuk apa sebuah tombol, apa akibatnya, dan bagaimana mengoreksinya.

    from odoo.addons.clickerp_guide.action_info import describe, facts

    describe('clickerp.rental', 'action_confirm', 'high',
             'Mengonfirmasi sewa dan menahan alatnya untuk tanggal itu.',
             effects=['Alatnya tidak bisa disewakan ke pelanggan lain pada tanggal yang sama.'],
             undo='Klik “Batalkan” selama alatnya belum diserahkan.',
             check='Tanggal dan alatnya sudah disepakati pelanggan.',
             confirm='Ya, Konfirmasi Sewa')

Isinya harus sesuai kode tombolnya. Yang tergantung keadaan dokumennya ditulis sebagai fakta, yang dihitung saat tombolnya diklik:

    @facts('clickerp.rental', 'action_confirm')
    def _(rentals):
        return [rentals.env._('%s alat ditahan.', len(rentals.equipment_ids))]

Tombol yang hanya kadang berbahaya ditanyakan hanya pada saat itu:

    @asks_when('clickerp.market.match', 'action_link')
    def _(matches):
        return matches.kind == 'twin'

Risiko:
    low       hanya membuka, mencari, atau menghitung ulang. Tooltip seperlunya, tanpa konfirmasi.
    medium    mengubah data yang mudah dikoreksi. Tooltip; konfirmasi hanya bila `confirm` diisi, dan itu jarang perlu.
    high      menyentuh stok, pembukuan, persetujuan, atau pihak luar. Dialog konfirmasi.
    critical  tidak bisa dibatalkan, atau dampaknya besar sekaligus. Dialog konfirmasi yang tidak bisa dimatikan.
Konfirmasi tidak menggantikan pemeriksaan di server; hak dan syaratnya tetap diperiksa metodenya sendiri.
"""
from typing import NamedTuple

RISKS = ('low', 'medium', 'high', 'critical')
CONFIRMED = ('high', 'critical')
GENERIC = {'ok', 'oke', 'ya', 'yes', 'lanjut', 'lanjutkan', 'ya, lanjutkan', 'continue', 'konfirmasi', 'setuju'}
ACTIONS, ADDED, FACTS, ASKS = {}, {}, {}, {}


class Info(NamedTuple):
    risk: str
    purpose: str
    effects: tuple
    undo: str
    check: str
    confirm: str
    opens: str
    where: str

    def tooltip(self):
        return ' '.join(filter(None, [self.purpose, self.undo if self.risk != 'low' else '']))

    def summary(self):
        """Isi dialog bawaan, dipakai bila dialog lengkapnya tidak termuat."""
        return '\n\n'.join(filter(None, [self.purpose, '\n'.join(f'• {line}' for line in self.effects), self.undo, self.check]))


def describe(models, name, risk, purpose, effects=(), undo='', check='', confirm='', opens=''):
    """Daftarkan penjelasan satu tindakan.

    :param models: nama model, atau beberapa bila tombolnya sama.
    :param name: nama metodenya, atau ID XML aksi untuk tombol dan menu tindakan yang menjalankan aksi.
    :param purpose: satu kalimat: untuk apa dan apa yang terjadi. Menjadi tooltip.
    :param effects: akibat lanjutannya, satu kalimat per butir, hanya yang selalu terjadi.
    :param undo: cara mengoreksinya, atau kalimat bahwa ia tidak bisa dibatalkan. Wajib mulai risiko `medium`.
    :param check: yang perlu diperiksa sebelumnya.
    :param confirm: label tombol di dialog, mis. "Ya, Konfirmasi Pesanan".
    :param opens: alasan tanpa dialog walau berisiko tinggi, mis. "Membuka jendela isian yang menjelaskan akibatnya".
    """
    models = [models] if isinstance(models, str) else list(models)
    label = f'{models} {name}'
    if risk not in RISKS:
        raise ValueError(f'{label}: risiko {risk!r} tidak dikenal')
    if not purpose or not purpose.rstrip().endswith(('.', '?', '!')):
        raise ValueError(f'{label}: tujuannya harus berupa kalimat')
    if risk != 'low' and not undo:
        raise ValueError(f'{label}: cara mengoreksinya belum ditulis')
    if risk in CONFIRMED and bool(confirm) == bool(opens):
        raise ValueError(f'{label}: isi salah satu, `confirm` atau `opens`')
    if risk == 'low' and confirm:
        raise ValueError(f'{label}: tindakan berisiko rendah tidak memakai konfirmasi')
    if confirm and (confirm.lower().strip(' .!') in GENERIC or not confirm.startswith('Ya, ') or len(confirm) > 45):
        raise ValueError(f'{label}: label konfirmasi {confirm!r} harus menyebut tindakannya, mis. "Ya, Batalkan Pesanan"')
    info = Info(risk, purpose.strip(), tuple(effects), undo.strip(), check.strip(), confirm, opens, '')
    for model in models:
        if (model, name) in ACTIONS and ACTIONS[model, name] != info:
            raise ValueError(f'{model} {name}: sudah dijelaskan di tempat lain')
        ACTIONS[model, name] = info


def adds(models, name, *effects):
    """Akibat tambahan yang dibawa modul lain pada tombol yang sudah dijelaskan. Hanya tampil bila modulnya terpasang."""
    if not effects or not all(line.rstrip().endswith(('.', '?', '!')) for line in effects):
        raise ValueError(f'{models} {name}: akibat tambahannya harus berupa kalimat')
    for model in [models] if isinstance(models, str) else models:
        ADDED.setdefault((model, name), []).extend(line for line in effects if line not in ADDED.get((model, name), []))


def facts(models, *names):
    """Dekorator: `fn(records) -> [kalimat]`, dihitung dengan hak pengguna saat tombolnya diklik. Hanya membaca."""
    def deco(fn):
        for model in [models] if isinstance(models, str) else models:
            for name in names:
                FACTS.setdefault((model, name), []).append(fn)
        return fn
    return deco


def asks_when(models, *names):
    """Dekorator: `fn(records) -> bool`. Untuk satu dokumen, dialognya hanya muncul bila hasilnya benar. Bila tidak bisa dinilai, tetap ditanyakan."""
    def deco(fn):
        for model in [models] if isinstance(models, str) else models:
            for name in names:
                ASKS[model, name] = fn
        return fn
    return deco
