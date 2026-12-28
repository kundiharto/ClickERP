"""Template antarmuka hanya mengenal `this`, variabel yang dibuat di template itu sendiri, dan sedikit nama JavaScript.

Nama lain (mis. `parseInt`) lolos saat aset dibangun, lalu baru menjadi galat ketika pengguna mengkliknya.
"""
import re
from pathlib import Path

from lxml import etree

from odoo.tests import BaseCase, tagged

ADDONS = Path(__file__).parents[2]
# Sama dengan RESERVED_WORDS dan WORD_REPLACEMENT di pustaka tampilan
KNOWN = set('true false NaN null undefined debugger console window in instanceof new function return eval void Math RegExp Array Object Date '
            'and or gt gte lt lte this typeof'.split())
STRINGS = re.compile(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"")
NAME = r'[A-Za-z_$][\w$]*'
FREE = re.compile(r'(?<![\w$.])(?:(?<=\.\.\.)|(?<!\.))(%s)' % NAME)
PARAMS = re.compile(r'(?:\(([^()]*)\)|(%s))\s*=>' % NAME)
LITERAL = {'t-ref', 't-set', 't-call-slot', 't-name', 't-as', 't-slot', 't-set-slot', 't-translation', 't-inherit', 't-inherit-mode', 't-slot-scope', 't-custom-ref', 't-tag-name'}


def expressions(node):
    component = node.tag[:1].isupper()
    for name, value in node.attrib.items():
        if name.startswith('t-attf-') or name == 't-call':
            yield from (a or b for a, b in re.findall(r'\{\{(.*?)\}\}|#\{(.*?)\}', value))
        elif name in LITERAL or name.endswith('.translate'):
            continue
        elif name.startswith('t-') or component or node.get('t-call'):        # <t t-call="x" rows="this.left"/>: nilainya juga ekspresi
            yield value


def unknown_names(root):
    """Variabel dihitung per berkas, karena template yang dipanggil dengan t-call memakai variabel pemanggilnya."""
    local = {'__globals__'}
    for node in root.iter(etree.Element):
        if node.get('t-set'):
            local.add(node.get('t-set'))
        if node.get('t-as'):
            local |= {node.get('t-as') + suffix for suffix in ('', '_index', '_first', '_last', '_value')}
        if node.get('t-call'):
            local |= {name for name in node.attrib if not name.startswith('t-')}
        if node.get('t-slot-scope'):
            local.add(node.get('t-slot-scope'))
    for node in root.iter(etree.Element):
        if any(up.get('t-inherit') for up in (node, *node.iterancestors())):
            continue        # turunan template inti boleh memakai variabel dari induknya
        for expression in expressions(node):
            code = STRINGS.sub('0', expression)
            code = re.sub(r'`[^`]*`', lambda m: ' '.join(re.findall(r'\$\{(.*?)\}', m.group())), code)
            params = {n for group in PARAMS.findall(code) for part in group for n in re.findall(NAME, part)}
            code = re.sub(r'([{,]\s*)%s\s*:' % NAME, r'\1', code)      # kunci objek
            for name in FREE.findall(code):
                if name not in KNOWN and name not in local and name not in params:
                    yield node.sourceline, name, expression


@tagged('post_install', '-at_install')
class TestTemplateNames(BaseCase):

    def test_templates_only_use_known_names(self):
        problems = []
        for path in sorted(ADDONS.glob('clickerp_*/static/src/**/*.xml')):
            root = etree.parse(path).getroot()
            problems += [f'{path.relative_to(ADDONS)}:{line} {name} pada {code}' for line, name, code in unknown_names(root)]
        for path in sorted(ADDONS.glob('clickerp_*/static/src/**/*.js')):
            for text in re.findall(r'\bxml`(.*?)`', path.read_text(), re.S):
                problems += [f'{path.relative_to(ADDONS)} {name} pada {code}' for _line, name, code in unknown_names(etree.fromstring(f'<t>{text}</t>'))]
        self.assertEqual(problems, [])

    def test_values_sent_to_a_called_template_are_checked(self):
        """Yang dikirim lewat t-call dikenal di template yang dipanggil, tetapi nilainya sendiri tetap harus sah."""
        names = lambda text: [name for _line, name, _code in unknown_names(etree.fromstring(f'<t>{text}</t>'))]
        self.assertEqual(names('<t t-name="a"><p t-out="rows.length"/></t><t t-call="a" rows="this.left"/>'), [])
        self.assertEqual(names('<t t-call="a" rows="left"/>'), ['left'])
        self.assertEqual(names('<p t-out="rows.length"/>'), ['rows'])
