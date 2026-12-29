"""Penjaga kalimat di layar: python3 -m unittest discover -s tools/tests -p 'test_kalimat_bertingkat.py'

Pemadat berkas tampilan tidak mengenal template JavaScript di dalam template. Isi yang di dalam dianggap kode, jadi spasinya dibuang:
`${a} baris${b ? `, dan ${b} lain` : ""}` terbaca "5 baris,dan 3lain". Susun bagian dalamnya sebagai variabel tersendiri lebih dulu."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SEBELUM_REGEX = re.compile(r'(?:^|[(,=:\[!&|?{};+\n]|\breturn|=>)\s*$')


def kalimat_rusak(js):
    """[(baris, isi)] template di dalam template yang isinya memuat spasi atau garis miring ganda."""
    rusak, tumpukan, i = [], [], 0      # tumpukan: ['`', mulai, teks] untuk template, ['{', kedalaman] untuk ${...}
    while i < len(js):
        c = js[i]
        if tumpukan and tumpukan[-1][0] == '`':
            if c == '\\':
                tumpukan[-1][2] += js[i:i + 2]
                i += 2
                continue
            if js.startswith('${', i):
                tumpukan.append(['{', 0])
                i += 2
                continue
            if c == '`':
                _jenis, mulai, teks = tumpukan.pop()
                if any(t[0] == '`' for t in tumpukan) and (re.search(r'\s', teks) or '//' in teks):
                    rusak.append((js.count('\n', 0, mulai) + 1, teks))
            else:
                tumpukan[-1][2] += c
            i += 1
            continue
        if js.startswith('//', i):
            i = js.find('\n', i) if '\n' in js[i:] else len(js)
        elif js.startswith('/*', i):
            i = js.index('*/', i) + 2
        elif c in '"\'':
            i = re.compile(r'(?:\\.|[^\\%s])*' % c, re.S).match(js, i + 1).end() + 1
        elif c == '/' and SEBELUM_REGEX.search(js[max(0, i - 20):i]):
            i = re.compile(r'/(?:\\.|\[(?:\\.|[^\]\\])*\]|[^/\\\[\n])+/').match(js, i).end()
        else:
            if c == '`':
                tumpukan.append(['`', i, ''])
            elif c == '{' and tumpukan:
                tumpukan[-1][1] += 1
            elif c == '}' and tumpukan:
                if tumpukan[-1][1]:
                    tumpukan[-1][1] -= 1
                else:
                    tumpukan.pop()
            i += 1
    return rusak


class TestKalimatBertingkat(unittest.TestCase):
    def test_mengenali_yang_rusak(self):
        self.assertEqual(kalimat_rusak('a;\nx = `${n} baris${s ? `, dan ${s} lain` : ""}.`;'), [(2, ', dan  lain')])
        self.assertEqual(kalimat_rusak('x = `${r.map((v) => { return `a ${v}`; })}`'), [(1, 'a ')])
        self.assertTrue(kalimat_rusak('x = `${s ? `https://${s}` : ""}`'))

    def test_membiarkan_yang_aman(self):
        for js in ('x = `a b ${c} d`', 'x = `${p}${q ? `?${q}` : ""}`', 'x = `${s ? "a b" : ""}`', '// `${`a b`}`\n/* `${`a b`}` */', 'x = s.replace(/[`"/]/g, "") + `a b`',
                   'const t = `, dan ${s} lain`;\nx = `${n}${t}`', "x = '`${`a b`}`'"):
            self.assertEqual(kalimat_rusak(js), [], js)

    def test_semua_layar(self):
        berkas = [p for p in sorted((ROOT / 'addons').glob('*/static/src/**/*.js')) if 'lib' not in p.parts]
        self.assertGreater(len(berkas), 50)
        rusak = [f'{p.relative_to(ROOT)}:{baris}: {isi.strip()}' for p in berkas for baris, isi in kalimat_rusak(p.read_text(encoding='utf-8'))]
        self.assertEqual(rusak, [], 'Kalimat ini kehilangan spasinya di layar. Susun bagian dalamnya sebagai variabel dulu.')


if __name__ == '__main__':
    unittest.main()
