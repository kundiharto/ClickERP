"""Markdown → HTML dengan daftar izin. Hanya memakai pustaka standar, supaya `tools/tutorials_tool.py` memeriksa isi dengan parser yang sama.

Aman menurut susunannya: seluruh teks di-escape lebih dulu, lalu hanya tag di ALLOWED_TAGS yang ditulis oleh parser ini sendiri. HTML mentah
tidak pernah diteruskan; ia tampil sebagai teks. Tautan hanya menjadi `<a>` bila lolos `safe_url`.
"""
import re
from html import escape

ALLOWED_TAGS = ('h2', 'h3', 'h4', 'p', 'ul', 'ol', 'li', 'strong', 'em', 'code', 'pre', 'blockquote', 'table', 'thead', 'tbody', 'tr', 'th', 'td', 'a', 'hr', 'br')
DOCS_SITE = 'https://kundiharto.github.io/ClickERP/'
INTERNAL = re.compile(r'/(?:odoo|help)(?:/[A-Za-z0-9._\-]+)*(?:\?[A-Za-z0-9_=&.\-]*)?')
RAW_HTML = re.compile(r'<\s*/?\s*[a-zA-Z!][^>]*>?')

_CODE = re.compile(r'`([^`]+)`')
_LINK = re.compile(r'\[([^\[\]]+)\]\(([^()\s]*)\)')
_TARGET = re.compile(r'\]\(\s*([^\s)]*)')        # lebih longgar dari _LINK: juga menangkap alamat yang tidak akan menjadi tautan
_BOLD = re.compile(r'\*\*(.+?)\*\*')
_EM = re.compile(r'(?<![\w*])\*([^*\s](?:[^*]*[^*\s])?)\*(?![\w*])')
_ITEM = re.compile(r'^(\s*)([-*]|\d+\.)\s+(.*)$')
_HEAD = re.compile(r'^(#{1,4})\s+(.*?)\s*#*$')
_RULE = re.compile(r'^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$')


def internal_route(url):
    """Alamat relatif di dalam aplikasi: tanpa skema, host, `//`, `..`, garis miring terbalik, atau karakter terenkode."""
    return bool(isinstance(url, str) and INTERNAL.fullmatch(url) and '..' not in url and '//' not in url)


def safe_url(url):
    return internal_route(url) or (isinstance(url, str) and url.startswith(DOCS_SITE) and re.fullmatch(r'[\w:/.\-#]+', url) is not None)


def _inline(text, allowed):
    """`allowed(url)` memutuskan apakah tautan yang aman boleh diklik pembaca ini; bila tidak, hanya labelnya yang tampil."""
    slots = []

    def keep(html):
        slots.append(html)
        return f'\x00{len(slots) - 1}\x00'

    def link(match):
        label, url = match[1], match[2]
        inner = _format(escape(label))
        if not safe_url(url) or not allowed(url):
            return keep(inner)
        outside = '' if internal_route(url) else ' target="_blank" rel="noopener noreferrer"'
        return keep(f'<a href="{escape(url, quote=True)}"{outside}>{inner}</a>')

    text = text.replace('\x00', '')
    text = _CODE.sub(lambda m: keep(f'<code>{escape(m[1])}</code>'), text)
    text = _LINK.sub(link, text)
    text = _format(escape(text))
    for _depth in range(3):         # label tautan boleh memuat kode
        text = re.sub('\x00(\\d+)\x00', lambda m: slots[int(m[1])], text)
    return text


def _format(text):
    return _EM.sub(r'<em>\1</em>', _BOLD.sub(r'<strong>\1</strong>', text))


def _cells(line):
    return [cell.strip() for cell in line.strip().strip('|').split('|')]


def _list(lines, allowed):
    """Daftar bertingkat menurut lekukan. Baris tanpa penanda menyambung butir sebelumnya."""
    items = []
    for line in lines:
        match = _ITEM.match(line)
        if match:
            items.append([len(match[1]), match[2][0].isdigit(), match[3], match[2]])
        elif items:
            items[-1][2] += ' ' + line.strip()

    def build(start, indent):
        ordered, out, i = items[start][1], [], start
        while i < len(items) and items[i][0] >= indent:
            if items[i][0] > indent:
                nested, i = build(i, items[i][0])
                out[-1] = out[-1][:-5] + nested + '</li>'
                continue
            if items[i][1] != ordered:
                break
            text = re.sub(r'^\[( |x|X)\]\s+', lambda m: '☑ ' if m[1] != ' ' else '☐ ', items[i][2])
            out.append(f'<li>{_inline(text, allowed)}</li>')
            i += 1
        tag = 'ol' if ordered else 'ul'
        # langkah yang diselingi kotak estafet meneruskan nomornya
        first = f' start="{int(items[start][3][:-1])}"' if ordered and items[start][3] != '1.' else ''
        return f'<{tag}{first}>{"".join(out)}</{tag}>', i

    html, i = '', 0
    while i < len(items):
        part, i = build(i, items[i][0])
        html += part
    return html


def render(text, allowed=lambda url: True):
    lines = (text or '').replace('\r\n', '\n').replace('\t', '    ').split('\n')
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.lstrip().startswith('```'):
            body, i = [], i + 1
            while i < len(lines) and not lines[i].lstrip().startswith('```'):
                body.append(lines[i])
                i += 1
            i += 1
            out.append('<pre><code>%s</code></pre>' % escape('\n'.join(body)))
            continue
        head = _HEAD.match(line)
        if head:
            level = min(max(len(head[1]), 2), 4)
            out.append(f'<h{level}>{_inline(head[2], allowed)}</h{level}>')
            i += 1
            continue
        if re.fullmatch(r'\s*(-{3,}|\*{3,})\s*', line):
            out.append('<hr>')
            i += 1
            continue
        if '|' in line and i + 1 < len(lines) and '-' in lines[i + 1] and _RULE.match(lines[i + 1]):
            header = _cells(line)
            i += 2
            rows = []
            while i < len(lines) and '|' in lines[i] and lines[i].strip():
                rows.append((_cells(lines[i]) + [''] * len(header))[:len(header)])
                i += 1
            head = '<thead><tr>%s</tr></thead>' % ''.join(f'<th>{_inline(c, allowed)}</th>' for c in header) if any(header) else ''
            out.append('<table>%s<tbody>%s</tbody></table>' % (
                head,
                ''.join('<tr>%s</tr>' % ''.join(f'<td>{_inline(c, allowed)}</td>' for c in row) for row in rows)))
            continue
        block = []
        if line.lstrip().startswith('>'):
            while i < len(lines) and lines[i].lstrip().startswith('>'):
                block.append(re.sub(r'^\s*>\s?', '', lines[i]))
                i += 1
            out.append('<blockquote>%s</blockquote>' % render('\n'.join(block), allowed))
            continue
        if _ITEM.match(line):
            while i < len(lines) and lines[i].strip() and (_ITEM.match(lines[i]) or lines[i].startswith(' ')):
                block.append(lines[i])
                i += 1
            out.append(_list(block, allowed))
            continue
        while i < len(lines) and lines[i].strip() and not (block and (_HEAD.match(lines[i]) or _ITEM.match(lines[i]) or lines[i].lstrip().startswith(('>', '```')))):
            block.append(lines[i].strip())
            i += 1
        out.append(f'<p>{_inline(" ".join(block), allowed)}</p>')
    return ''.join(out)


def links(text):
    """Semua alamat tautan di dalam teks, untuk diperiksa sebelum terbit."""
    return _TARGET.findall(_CODE.sub('', text or ''))


def raw_html(text):
    """HTML mentah yang ditulis penulis. Tidak berbahaya karena tampil sebagai teks, tetapi pasti bukan yang dimaksud."""
    return RAW_HTML.findall(re.sub(r'```.*?```', '', _CODE.sub('', text or ''), flags=re.S))
