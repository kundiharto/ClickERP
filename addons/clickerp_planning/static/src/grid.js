import { askAction } from "@clickerp_guide/action_confirm";
import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

const MODEL = "clickerp.planning.slot";
const DAY_NAMES = ["Min", "Sen", "Sel", "Rab", "Kam", "Jum", "Sab"];

function pad(n) {
    return String(n).padStart(2, "0");
}
function isoDay(date) {
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}
function mondayOf(date) {
    const d = new Date(date.getFullYear(), date.getMonth(), date.getDate());
    d.setDate(d.getDate() - ((d.getDay() + 6) % 7));
    return d;
}
function parseUtc(value) {
    return new Date(value.replace(" ", "T") + "Z");
}

export class PlanningGrid extends Component {
    static template = "clickerp_planning.Grid";
    static displayName = "Jadwal";
    props = useProps(standardActionServiceProps);

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.dialog = useService("dialog");
        this.notification = useService("notification");
        this.state = proxy({ loading: true, data: null, start: mondayOf(new Date()), days: 7, error: "" });
        onWillStart(() => this.load());
    }

    async load() {
        this.state.loading = true;
        try {
            this.state.data = await this.orm.call(MODEL, "planning_grid", [`${isoDay(this.state.start)} 00:00:00`, this.state.days]);
            this.state.error = "";
        } catch (error) {
            this.state.error = (error && error.data && error.data.message) || String(error);
        }
        this.state.loading = false;
    }

    get columns() {
        const cols = [];
        for (let i = 0; i < this.state.days; i++) {
            const d = new Date(this.state.start);
            d.setDate(d.getDate() + i);
            cols.push({ key: isoDay(d), label: `${DAY_NAMES[d.getDay()]} ${d.getDate()}/${d.getMonth() + 1}` });
        }
        return cols;
    }

    get title() {
        const cols = this.columns;
        return `${cols[0].label} – ${cols[cols.length - 1].label}`;
    }

    slotsFor(row, key) {
        return row.slots.filter((s) => isoDay(parseUtc(s.start)) === key);
    }

    slotLabel(slot) {
        const s = parseUtc(slot.start);
        const e = parseUtc(slot.end);
        return `${pad(s.getHours())}:${pad(s.getMinutes())}–${pad(e.getHours())}:${pad(e.getMinutes())}`;
    }

    slotTitle(slot) {
        return [
            slot.note,
            slot.conflict ? "Bentrok dengan cuti orangnya" : "",
            slot.untold ? `Berubah, belum dikabarkan ke ${slot.untold}` : "",
        ].filter(Boolean).join("\n");
    }

    rowTotal(row) {
        // server mengirim margin satu hari di kedua sisi; jumlahkan hanya yang tampil
        const visible = new Set(this.columns.map((c) => c.key));
        return row.slots
            .filter((s) => visible.has(isoDay(parseUtc(s.start))))
            .reduce((sum, s) => sum + s.hours, 0)
            .toLocaleString("id-ID", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
    }

    async shift(weeks) {
        const d = new Date(this.state.start);
        d.setDate(d.getDate() + weeks * 7);
        this.state.start = d;
        await this.load();
    }

    async today() {
        this.state.start = mondayOf(new Date());
        await this.load();
    }

    openSlot(slot) {
        return this.action.doAction(
            { type: "ir.actions.act_window", res_model: MODEL, res_id: slot.id, views: [[false, "form"]] },
            { onClose: () => this.load() }
        );
    }

    addSlot(row, key) {
        if (!this.state.data.can_manage) {
            return;
        }
        const startLocal = new Date(`${key}T08:00:00`);
        const endLocal = new Date(`${key}T16:00:00`);
        const toUtc = (d) => d.toISOString().slice(0, 19).replace("T", " ");
        return this.action.doAction(
            {
                type: "ir.actions.act_window",
                res_model: MODEL,
                views: [[false, "form"]],
                context: {
                    default_resource_id: row.id || false,
                    default_start_datetime: toUtc(startLocal),
                    default_end_datetime: toUtc(endLocal),
                },
            },
            { onClose: () => this.load() }
        );
    }

    openSendWizard() {
        return this.action.doAction("clickerp_planning.action_send_wizard", { onClose: () => this.load() });
    }

    /** Mengirim email, jadi ditanyakan dulu: berapa shift dan apa akibatnya. */
    askSendChanges() {
        const ids = this.state.data.untold;
        return askAction(this, { model: MODEL, name: "action_send_changes", ids, label: "Kabarkan Perubahan" }, () => this.sendChanges(ids));
    }

    async sendChanges(ids) {
        this.state.loading = true;
        try {
            const result = await this.orm.call(MODEL, "action_send_changes", [ids]);
            this.notification.add(result.params.message, { type: result.params.type, sticky: result.params.sticky });
        } catch (error) {
            this.notification.add((error && error.data && error.data.message) || String(error), { type: "danger" });
        }
        await this.load();
    }

    openList() {
        return this.action.doAction("clickerp_planning.action_slot");
    }
}

registry.category("actions").add("clickerp_planning_grid", PlanningGrid);
