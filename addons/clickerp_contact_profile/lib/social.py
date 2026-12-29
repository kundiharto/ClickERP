"""Merapikan tautan media sosial. Murni teks, tanpa database, dan tidak membuka jaringan."""
import re
from urllib.parse import parse_qsl, urlencode, urlsplit

PLATFORMS = [('linkedin', 'LinkedIn'), ('instagram', 'Instagram'), ('facebook', 'Facebook'), ('tiktok', 'TikTok'), ('youtube', 'YouTube'), ('x', 'X'), ('other', 'Lainnya')]
HOSTS = {'linkedin.com': 'linkedin', 'lnkd.in': 'linkedin', 'instagram.com': 'instagram', 'instagr.am': 'instagram', 'facebook.com': 'facebook', 'fb.com': 'facebook', 'fb.me': 'facebook',
         'tiktok.com': 'tiktok', 'youtube.com': 'youtube', 'youtu.be': 'youtube', 'x.com': 'x', 'twitter.com': 'x'}
PROFILE = {'instagram': 'https://www.instagram.com/%s', 'facebook': 'https://www.facebook.com/%s', 'tiktok': 'https://www.tiktok.com/@%s', 'youtube': 'https://www.youtube.com/@%s',
           'x': 'https://x.com/%s', 'linkedin': 'https://www.linkedin.com/in/%s'}
COMPANY_PAGE = 'https://www.linkedin.com/company/%s'
KEEP = {'id', 'v', 'list'}      # selebihnya penanda pelacakan
HANDLE = re.compile(r'[\w.-]{1,100}', re.ASCII)
HOST = re.compile(r'(?!-)[\w-]+(\.[\w-]+)*\.\w{2,}')


class BadLink(ValueError):
    """Alasannya: 'scheme', 'platform', atau 'link'."""


def _platform_of(host):
    return next((name for known, name in HOSTS.items() if host == known or host.endswith(f'.{known}')), None)


def _main_host(host):
    """Alamat ponsel dan alamat negara dari media yang sama dijadikan satu, supaya tautannya tidak dobel."""
    if host == 'twitter.com' or host.endswith(('.twitter.com', '.x.com')):
        return 'x.com'
    return next((f'www.{main}' for main in ('linkedin.com', 'instagram.com', 'facebook.com', 'tiktok.com', 'youtube.com')
                 if host == main or host.endswith(f'.{main}') and not host.startswith(('vt.', 'vm.'))), host)


def clean(value, platform=None, company=False):
    """(media, tautan) dari tautan yang ditempel atau dari @nama. `company` menentukan jenis halaman LinkedIn-nya."""
    text = (value or '').strip()
    if not text or re.search(r'[\s\x00-\x1f\x7f\\<>"\']', text):
        raise BadLink('link')
    scheme = re.match(r'([a-z][a-z0-9+.-]*):', text, re.I)
    if scheme and scheme[1].lower() not in ('http', 'https'):
        raise BadLink('scheme')
    bare = text.removeprefix('@')
    first = bare.split('/')[0].lower()
    if not scheme and '/' not in bare and (text != bare or not HOST.fullmatch(first) or platform in PROFILE and not first.startswith('www.') and not _platform_of(first)):
        if platform not in PROFILE:
            raise BadLink('platform')
        if not HANDLE.fullmatch(bare):
            raise BadLink('link')
        return platform, (COMPANY_PAGE if company and platform == 'linkedin' else PROFILE[platform]) % bare.lower()
    try:
        parts = urlsplit(text if scheme else f'https://{text.lstrip("/")}')
        host, port = (parts.hostname or '').lower(), parts.port
    except ValueError:
        raise BadLink('link') from None
    if parts.username is not None or not HOST.fullmatch(host):
        raise BadLink('link')
    found = _platform_of(host)
    if not found:
        return 'other', parts._replace(netloc=host + (f':{port}' if port else ''), scheme=parts.scheme.lower()).geturl()
    query = urlencode([(key, val) for key, val in parse_qsl(parts.query) if key in KEEP])
    return found, parts._replace(scheme='https', netloc=_main_host(host), path=parts.path.rstrip('/'), query=query, fragment='').geturl()
