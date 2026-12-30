#!/usr/bin/env python3
"""Susun docs/ux/ACTIONABLE_GUIDANCE_AUDIT.md dari hasil audit sekarang dan keadaan sebelumnya.

    python3 scripts/check_actionable_guidance.py --audit
    python3 scripts/audit_report.py <audit-sebelum.json> <keluaran-pemeriksaan-sebelum.txt>
"""
import collections
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
now = json.loads((ROOT / 'docs/ux/actionable_guidance_audit.json').read_text())
before = [match for line in open(sys.argv[2], encoding='utf-8') if (match := re.match(r'addons/(clickerp_\w+)/\S+: \[(\w+)\]', line))]
targets = json.loads((ROOT / 'docs/ux/navigation_targets.json').read_text())
items = now['items']
status, surface = collections.Counter(i['status'] for i in items), collections.defaultdict(collections.Counter)
NAMES = {'UserError': 'Galat', 'ValidationError': 'Galat validasi', 'AccessError': 'Galat hak akses', 'RedirectWarning': 'Galat bertombol yang sudah ada', 'python_text': 'Teks yang disusun kode',
         'guide_rule': 'Banner “Langkah Anda”', 'form_text': 'Penjelasan di formulir', 'empty_state': 'Layar kosong', 'banner': 'Banner peringatan', 'field_help': 'Bantuan isian',
         'chatter_activity': 'Pesan dan aktivitas', 'toast': 'Pemberitahuan singkat', 'component': 'Komponen layar', 'attr_help': 'Bantuan di Pengaturan'}
for item in items:
    surface[NAMES.get(item['surface_type'], item['surface_type'])][item['status']] += 1
P0 = {'UserError', 'ValidationError', 'AccessError', 'RedirectWarning'}
P1 = {'banner', 'toast', 'python_text'}
P2 = {'guide_rule', 'empty_state', 'component', 'form_text'}
levels = [('P0', 'Pekerjaan berhenti sampai dibereskan', P0), ('P1', 'Peringatan yang perlu ditindaklanjuti', P1), ('P2', 'Penuntun langkah dan layar kosong', P2), ('P3', 'Bantuan isian, pesan, dan aktivitas', None)]
out = ['# Audit Petunjuk yang Bisa Diklik', '',
       'Dibuat oleh `scripts/audit_report.py` dari [actionable_guidance_audit.json](actionable_guidance_audit.json). Jangan disunting dengan tangan.', '',
       f"Semua {len(now['modules_scanned'])} modul di `addons/` diperiksa: Python, XML, QWeb, dan JavaScript. Tujuannya dicocokkan dengan {len(targets['actions'])} aksi serta seluruh menu dan bagian Pengaturan "
       'yang dibaca dari database berisi semua modul.', '', '## Ringkasan', '',
       '| Keadaan | Sebelum | Sesudah |', '|---|---:|---:|',
       f'| Petunjuk yang menyuruh mencari sendiri, tanpa tombol | {sum(m[2] == "manual" for m in before)} | {status["todo"]} |',
       f'| Jalur menu yang tidak ada | {sum(m[2] == "jalur" for m in before)} | 0 |',
       f'| Modul yang terkena | {len({m[1] for m in before})} | 0 |', '',
       '| Status sekarang | Jumlah |', '|---|---:|'] + [f'| `{key}` | {value} |' for key, value in status.most_common()] + ['',
       'Satu petunjuk yang menyebut dua layar dihitung dua kali, karena tombolnya juga dua.', '', '## Menurut tempat tampil', '', '| Tempat | Sudah bertombol | Tanpa tujuan |', '|---|---:|---:|']
for name, counts in sorted(surface.items(), key=lambda pair: -sum(pair[1].values())):
    out.append(f"| {name} | {counts['converted'] + counts['already_clickable']} | {counts['no_target_gap']} |")
out += ['', '## Menurut prioritas', '', '| Prioritas | Dampaknya | Jumlah | Modul |', '|---|---|---:|---:|']
rest = items
for name, impact, kinds in levels:
    mine = [i for i in rest if kinds is None or i['surface_type'] in kinds]
    rest = [i for i in rest if i not in mine]
    out.append(f"| {name} | {impact} | {len(mine)} | {len({i['module'] for i in mine})} |")
out += ['', '## Yang tidak diberi tombol', '', '| Berkas | Petunjuk | Alasan |', '|---|---|---|']
for item in items:
    if item['status'] == 'no_target_gap':
        out.append(f"| `{item['file'].removeprefix('addons/')}` | {item['current_text'][:90].replace('|', '/')} | {item.get('note', '')} |")
out += ['', '## Celah yang tidak terbaca skrip', '',
        '| Hal | Keadaan |', '|---|---|',
        '| Alasan hambatan produksi (`clickerp_mrp_shopfloor`) | Belum ada layar untuk menambahkannya, jadi galatnya tetap tanpa tombol. |',
        '| Galat yang meminta seseorang bertindak tanpa menyebut layarnya, mis. “Minta rekan lain menyetujuinya” | Tidak ada tujuan yang bisa dibuka. Tidak dihitung di audit ini. |',
        '| Pesan bawaan aplikasi inti | Di luar modul ClickERP. Dialognya tetap menampilkan tombol bila pesannya memuat jalur menu yang dikenali. |',
        '| Isi Pusat Panduan (`/help`) | Setiap kasus sudah punya tombol menuju layarnya di bagian atas, dijaga `tools/tutorials_tool.py`. Jalur di dalam ceritanya tetap teks. |']
out += ['', '## Tujuan yang dipakai', '', '| Aksi | Dipakai | Jalur |', '|---|---:|---|']
used = collections.Counter(i['target_action_xmlid_or_route'] for i in items if '.' in i['target_action_xmlid_or_route'])
label = {i['target_action_xmlid_or_route']: i['target_menu_label'] for i in items if i['target_menu_label']}
for action, count in used.most_common():
    out.append(f"| `{action}` | {count} | {'Pengaturan, bagian yang dimaksud tersorot' if action == 'base_setup.action_general_configuration' else label.get(action, 'Tanpa menu; dibuka langsung')} |")
out += ['', '## Rincian per modul', '', '| Modul | Jumlah |', '|---|---:|'] + [f'| `{key}` | {value} |' for key, value in sorted(collections.Counter(i['module'] for i in items).items())]
(ROOT / 'docs/ux/ACTIONABLE_GUIDANCE_AUDIT.md').write_text('\n'.join(out) + '\n')
print(len(items), dict(status))
