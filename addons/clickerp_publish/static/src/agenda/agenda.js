import { registry } from "@web/core/registry";
import { CalendarCommonRenderer } from "@web/views/calendar/calendar_common/calendar_common_renderer";
import { CalendarController } from "@web/views/calendar/calendar_controller";
import { CalendarRenderer } from "@web/views/calendar/calendar_renderer";
import { calendarView } from "@web/views/calendar/calendar_view";

/** Baris kalender ini hanya cermin, jadi satu klik langsung membuka dokumen asalnya. */
class AgendaCommonRenderer extends CalendarCommonRenderer {
    /** Judul panjang terpotong di kotak harinya, jadi lengkapnya tampil saat ditunjuk. */
    onEventDidMount(info) {
        super.onEventDidMount(info);
        const record = this.props.model.records[info.event.id];
        if (record) {
            info.el.title = [record.title, record.rawRecord.state_label, record.rawRecord.user_id?.[1]].filter(Boolean).join(" · ");
        }
    }

    onClick(info) {
        this.props.editRecord(this.props.model.records[info.event.id]);
    }
}

class AgendaRenderer extends CalendarRenderer {
    static components = { ...CalendarRenderer.components, day: AgendaCommonRenderer, week: AgendaCommonRenderer, month: AgendaCommonRenderer };
}

class AgendaController extends CalendarController {
    async editRecord(record) {
        if (record.id) {
            return this.action.doAction(await this.orm.call(this.model.resModel, "action_open_source", [[record.id]]));
        }
    }
}

registry.category("views").add("clickerp_publish_agenda", { ...calendarView, Controller: AgendaController, Renderer: AgendaRenderer });
