"""Kamus yang diisi modul lain saat dimuat: dokumen, fakta, proses, hubungan, peristiwa, tindakan.

Hanya yang terdaftar di sini yang bisa dipakai aturan. `clickerp_insights` tidak mengenal modul bisnis; pendaftarannya ada di `clickerp_roles`."""
from dataclasses import dataclass, field

SUBJECTS, SCOPES, FACTS, PROCESSES, RELATED, EVENTS, ACTIONS, WORKFLOWS, COVERS, CONTEXT = {}, {}, {}, {}, {}, {}, {}, {}, {}, []

DOMAINS = [('sales', 'Penjualan'), ('sourcing', 'Sourcing dan Pemasok'), ('product', 'Produk'), ('pricing', 'Harga dan Persetujuan'), ('purchase', 'Pembelian'),
           ('marketing', 'Markom dan Penerbitan'), ('finance', 'Keuangan'), ('people', 'SDM'), ('operation', 'Gudang dan Produksi'), ('service', 'Layanan'), ('work', 'Proyek dan Tugas'), ('system', 'Sistem')]
# Jenis peristiwa: technical = kejadian teknis, domain = keadaan satu dokumen berubah, process = pekerjaan berpindah tahap atau tangan.
EVENT_KINDS = [('technical', 'Teknis'), ('domain', 'Data bisnis'), ('process', 'Proses bisnis')]


@dataclass
class Subject:
    model: str
    label: str
    domain: str
    base: list                      # hanya dokumen yang masih berjalan
    people: dict = field(default_factory=dict)   # peran → fn(dokumen) → pengguna. Peran: owner, requester, approver, counterpart
    amount: str = ''                # kode fakta nilai uang, untuk urutan
    name: object = None             # fn(dokumen) → nama yang aman ditampilkan, bila nama aslinya memuat hal pribadi


@dataclass
class Scope:
    """Keadaan lain dari dokumen yang sama, misalnya pesanan yang siap ditagih di samping penawaran.

    Aturan dinilai pada lingkup ini hanya bila memakai fakta yang menyebutnya, jadi aturan lain pada dokumen itu tidak ikut melebar."""
    code: str
    model: str
    label: str
    base: list
    amount: str = ''
    kind: list = field(default_factory=list)    # ciri tetap dokumennya, dipakai untuk menyebut jenisnya walau sudah selesai


@dataclass
class Fact:
    code: str
    subject: str
    label: str
    type: str                       # number, money, percent, days, selection, boolean, text, date
    path: str = ''                  # jalur field; hak baca tiap langkahnya diperiksa untuk penerima
    compute: object = None          # fn(dokumen) → {id: nilai}
    reads: tuple = ()               # fn(dokumen) → rekaman yang juga harus boleh dibaca penerima
    models: tuple = ()              # model yang harus boleh dibaca penerima, untuk fakta hitungan lintas dokumen
    groups: tuple = ()              # penerima wajib punya salah satunya
    cost: bool = False              # memuat modal atau margin
    selection: list = None
    kind: str = 'fact'              # fact, inference, prediction
    help: str = ''
    source: object = None           # fn(dokumen) → rekaman yang menjadi sumbernya
    detail: object = None           # fn(dokumen) → penjelasan singkat, misalnya "14 dari 20 pekerjaan serupa"
    scope: str = ''                 # kode Scope; kosong = berlaku di lingkup mana pun
    renews: bool = False            # nilai baru berarti kabar baru: rekomendasi yang sudah ditindak atau diabaikan muncul lagi


@dataclass
class Stage:
    label: str
    next: tuple = ()                # tahap berikutnya yang sah
    days: int = 0                   # dianggap mandek setelah sekian hari kalender; 0 = tidak pernah
    step: str = ''                  # yang seharusnya dilakukan
    role: str = ''                  # bagian yang bertanggung jawab
    require: tuple = ()             # fn(dokumen) → keterangan yang kurang, atau False
    end: bool = False
    fail: bool = False              # berakhir tanpa hasil


@dataclass
class Process:
    code: str
    name: str
    model: str
    domain: str
    stages: dict
    stage: object = 'state'         # nama field, atau fn(dokumen)
    order: int = 10
    exceptions: str = ''            # keadaan khusus yang sah, untuk dokumentasi dan layar


@dataclass
class Relation:
    label: str
    path: str = ''
    find: object = None             # fn(dokumen sudo) → rekaman
    blocks: bool = False            # dokumen ini menunggu dokumen di ujung hubungan


@dataclass
class Event:
    code: str
    label: str
    kind: str
    subjects: object = None         # fn(rekaman) → daftar rekaman yang dinilai; bawaan: rekamannya sendiri


@dataclass
class Workflow:
    """Tombol dokumen yang boleh dipicu dari rekomendasi."""
    model: str
    method: str
    label: str
    sensitive: bool = False         # wajib lewat gerbang persetujuan
    ready: object = None            # fn(dokumen) → alasan belum bisa, atau False
    opens: bool = False             # menyiapkan draf yang masih harus dilanjutkan pengguna, jadi dokumennya dibuka sesudahnya
    ask: object = None              # fn(dokumen) → pertanyaan yang harus dijawab ya sebelum berjalan, atau False
    makes: object = None            # fn(dokumen) → rekaman yang dihasilkan layar tombol ini. Diisi bila tombolnya hanya membuka layar: baru berhasil setelah rekaman baru ada
    may: object = None              # fn(dokumen) → boleh dijalankan. Bawaan: penekannya punya hak ubah atas dokumennya
    short: object = None            # fn(dokumen) → alasan tujuannya belum tercapai sesudah tombol berjalan, atau False
    module: str = 'clickerp_roles'
    version: str = '1'


# Tingkat tindakan. Tingkat 4 disediakan untuk mesin otomasi yang sudah ada dan selalu ditolak gerbang layar.
NAVIGATE, PREPARE, EXECUTE, AUTOMATIC = 1, 2, 3, 4
LEVELS = [(NAVIGATE, 'Buka'), (PREPARE, 'Siapkan'), (EXECUTE, 'Jalankan'), (AUTOMATIC, 'Otomatis')]
CONFIRMS = [('none', 'Langsung'), ('screen', 'Di layar berikutnya'), ('ask', 'Sesuai tombol dokumennya')]
AUTOMATION = [('manual', 'Selalu ditekan orang'), ('approval', 'Boleh diusulkan, jalan setelah disetujui'), ('safe', 'Aman diotomatiskan bila kelak dinyalakan')]
RETRIES = [('again', 'Boleh diulang kapan saja'), ('after', 'Menunggu yang sebelumnya selesai')]


@dataclass
class Channel:
    """Satu jalur pesan untuk satu dokumen. `open(dokumen)` hanya membuka layar kirim; pengguna sendiri yang mengirim."""
    code: str
    name: str
    open: object
    icon: str = 'message-circle'
    note: str = ''                  # keterangan yang tampil bersama tombolnya
    blocked: str = ''               # alasan jalur ini belum bisa dipakai


def add_subject(model, **vals):
    SUBJECTS[model] = Subject(model=model, **vals)


def add_scope(model, code, **vals):
    SCOPES[(model, code)] = Scope(code=code, model=model, **vals)


def scopes_in(model, codes):
    """Kode lingkup yang disebut fakta-fakta ini. Lebih dari satu berarti aturannya tidak masuk akal."""
    facts = facts_of(model)
    return sorted({facts[c].scope for c in codes if c in facts and facts[c].scope})


def reach(model, codes=()):
    """Subject, atau Scope bila salah satu faktanya hanya berlaku di sana. Keduanya punya label, base, dan amount."""
    found = scopes_in(model, codes or ())
    return SCOPES[(model, found[0])] if found else SUBJECTS.get(model)


def label_of(record):
    """Sebutan jenis dokumen ini, misalnya "Tagihan Pemasok" dan bukan "Faktur Pelanggan"."""
    scope = next((s for (model, _code), s in SCOPES.items() if model == record._name and s.kind and record.sudo().filtered_domain(s.kind)), None)
    subject = scope or SUBJECTS.get(record._name)
    return subject.label if subject else ''


def name_of(record):
    subject = SUBJECTS.get(record._name)
    return (subject.name(record) if subject and subject.name else record.display_name) or ''


def add_fact(subject, code, label, kind_of, **vals):
    if vals.get('scope'):
        vals['help'] = ('Hanya untuk %s. ' % SCOPES[(subject, vals['scope'])].label + vals.get('help', '')).strip()
    FACTS.setdefault(subject, {})[code] = Fact(code=code, subject=subject, label=label, type=kind_of, **vals)


def facts_of(subject):
    """{kode: Fact} untuk satu jenis dokumen. Kodenya pendek karena selalu dibaca bersama dokumennya."""
    return FACTS.get(subject, {})


def add_process(code, **vals):
    process = PROCESSES[code] = Process(code=code, **vals)
    process_facts(process)


def process_facts(process):
    """Fakta tahap yang sama untuk semua proses, dihitung dari status asli dokumennya."""
    def ask(key):
        return lambda records: {i: v[key] for i, v in records.env['clickerp.insight.process']._states(records).items()}

    def why(key):
        return lambda record: record.env['clickerp.insight.process']._states(record)[record.id][key]

    stages = [(k, s.label) for k, s in process.stages.items()]
    for code, label, kind_of, vals in (
            ('stage', 'Tahap', 'selection', {'selection': stages}),
            ('stage_days', 'Lama di tahap ini (hari)', 'days', {'detail': why('since_note')}),
            ('stalled', 'Mandek di tahap ini', 'boolean', {'detail': why('stalled_note')}),
            ('missing', 'Jumlah prasyarat yang kurang', 'number', {'detail': why('missing_note')}),
            ('irregular', 'Melompati atau menyalahi urutan tahap', 'boolean', {'detail': why('irregular_note')}),
            ('unusual', 'Lebih lama dari biasanya di tahap ini', 'boolean', {'kind': 'inference', 'detail': why('unusual_note')})):
        add_fact(process.model, code, label, kind_of, compute=ask(code), **vals)


def process_of(model):
    return next((p for p in PROCESSES.values() if p.model == model), None)


def add_relations(model, *relations):
    RELATED.setdefault(model, []).extend(relations)


def add_event(code, label, kind, subjects=None):
    EVENTS[code] = Event(code, label, kind, subjects)


def add_workflow(model, method, label, **vals):
    WORKFLOWS[(model, method)] = Workflow(model, method, label, **vals)


def add_cover(summary, *rules):
    """Ringkasan `summary` tidak perlu ditampilkan bila setiap dokumennya sudah punya rekomendasi dari salah satu `rules`."""
    COVERS.setdefault(summary, set()).update(rules)


def action(code, inputs=(), models=None, level=EXECUTE, module='clickerp_insights', version='1', confirm='none', automation='manual', retry='again'):
    """Dekorator kelas penangan tindakan. Kelas menyediakan `check(env, record, values)` dan `run(env, record, values)`.

    `inputs`: [{'name','type','label','required'}]. Sifat lainnya hanya ditentukan di sini, di kode; administrator hanya bisa mempersempit."""
    def deco(cls):
        cls.code, cls.inputs, cls.models, cls.level, cls.module, cls.version = code, list(inputs), models, level, module, version
        cls.confirm, cls.automation, cls.retry = confirm, automation, retry
        ACTIONS[code] = cls
        return cls
    return deco


def context_provider(section):
    """fn(env pengguna, dokumen) → daftar baris untuk bagian `section` di laci konteks. Dijalankan dengan hak pengguna."""
    def deco(fn):
        CONTEXT.append((section, fn))
        return fn
    return deco


def walk(record, path):
    """→ (rekaman pemilik field terakhir, nama field)."""
    *hops, last = path.split('.')
    for hop in hops:
        record = record[hop]
    return record, last
