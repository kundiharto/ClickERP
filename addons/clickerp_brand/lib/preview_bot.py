"""Pengenal robot pratinjau tautan (WhatsApp, Slack, pemindai email, dll.). Murni Python, tanpa jaringan.

Dipakai halaman publik supaya pratinjau tautan tidak dihitung sebagai tindakan manusia. Ini lapis kedua: lapis pertamanya
adalah aturan bahwa GET tidak pernah mengubah data."""
import re

# Nama aplikasi saja (Telegram, Teams, LinkedIn) tidak dianggap robot, karena peramban bawaannya dipakai orang sungguhan.
_BOT = re.compile(
    r'bot\b|bot/|crawl|spider|slurp|preview|unfurl|whatsapp/|facebookexternalhit|facebot|slack-imgproxy|slackbot|'
    r'embedly|google-safety|googleimageproxy|google-read-aloud|bingpreview|safelinks|proofpoint|mimecast|barracuda|'
    r'headlesschrome|python-requests|python-urllib|curl/|wget/|go-http-client|okhttp|java/|axios|node-fetch|libwww', re.I)


def is_preview_bot(user_agent, method='GET'):
    """Benar bila permintaan tampak berasal dari robot. Tanpa User-Agent dianggap robot; HEAD selalu robot."""
    ua = (user_agent or '').strip()
    return method == 'HEAD' or not ua or bool(_BOT.search(ua))
