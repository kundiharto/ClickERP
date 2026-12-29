from odoo.addons.clickerp_helpdesk.controllers.main import HelpdeskController


class SerialForm(HelpdeskController):
    """Nomor seri di formulir publik. Hasil pencariannya hanya dibaca agen: jawabannya sama untuk nomor siapa pun, juga yang tidak dikenal."""

    def _form_fields(self, team):
        return super()._form_fields(team) + (
            '<label>Nomor Seri Alat <span class="muted">(bila ada)</span></label><input name="serial" maxlength="80" placeholder="Tertulis di badan alat atau kartu garansinya"/>')

    def _form_extra(self, team, values):
        serial = (values.get('serial') or '').strip()[:80]
        return {**super()._form_extra(team, values), **({'customer_serial': serial} if serial else {})}
