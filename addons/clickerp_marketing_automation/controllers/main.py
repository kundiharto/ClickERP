import json

from odoo import http
from odoo.http import request


class MarketingAutomationWebhook(http.Controller):

    @http.route('/marketing_automation/webhook/<string:token>', type='http', auth='public',
                methods=['POST'], csrf=False)
    def webhook(self, token, **kwargs):
        campaign = request.env['marketing.campaign'].sudo().search(
            [('webhook_token', '=', token), ('trigger_type', '=', 'webhook'), ('state', '=', 'running')], limit=1)
        if not campaign:
            return request.make_json_response({'status': 'error', 'message': 'Kampanye tidak ditemukan atau belum berjalan'}, status=404)
        try:
            payload = json.loads(request.httprequest.get_data(as_text=True) or '{}')
        except ValueError:
            return request.make_json_response({'status': 'error', 'message': 'JSON tidak valid'}, status=400)
        ids = payload.get('ids') or ([payload['id']] if payload.get('id') else [])
        ids = [int(i) for i in ids if str(i).isdigit()]
        if not ids:
            return request.make_json_response({'status': 'error', 'message': 'Sertakan "id" atau "ids"'}, status=400)
        records = request.env[campaign.model_name].sudo().browse(ids).exists()
        created = campaign._enroll_records(records)
        return request.make_json_response({'status': 'ok', 'enrolled': len(created)})
