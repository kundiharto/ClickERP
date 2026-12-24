import { Component, onMounted, proxy, signal, useLayoutEffect, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { LucideIcon } from "@clickerp_theme/icons/icon";

const ZOOMS = [{ code: "week", label: "Minggu", px: 44 }, { code: "month", label: "Bulan", px: 22 }, { code: "quarter", label: "Triwulan", px: 9 }];
const ROW = 40;

const toDay = (text) => Math.round(Date.parse(`${text}T00:00:00Z`) / 864e5);
const toText = (day) => new Date(day * 864e5).toISOString().slice(0, 10);
const format = (day, options) => new Intl.DateTimeFormat("id-ID", { timeZone: "UTC", ...options }).format(new Date(day * 864e5));

/** Jadwal tugas satu proyek. Hari dihitung sebagai bilangan bulat, jadi tidak terpengaruh zona waktu peramban. */
export class ProjectTimeline extends Component {
    static template = "clickerp_project.Timeline";
    static components = { LucideIcon };
    props = useProps({ ...standardActionServiceProps });
    card = signal.ref();

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.zooms = ZOOMS;
        this.state = proxy({ loading: true, error: "", data: null, zoom: "month", drag: null, hideDone: true });
        onMounted(() => this.load());
        useLayoutEffect(() => this.toToday(), () => [this.state.zoom, Boolean(this.state.data)]);
    }

    get projectId() {
        return this.props.action.params?.project_id || this.props.action.context?.active_id;
    }

    async load() {
        this.state.loading = true;
        this.state.error = "";
        try {
            this.state.data = await this.orm.call("clickerp.task.timeline", "get_data", [this.projectId]);
        } catch (e) {
            this.state.error = e?.data?.message || "Linimasa gagal dimuat. Periksa koneksi, lalu coba lagi.";
        } finally {
            this.state.loading = false;
        }
    }

    /** Rentang bisa berbulan-bulan, jadi mulai dari pekan berjalan. */
    toToday() {
        const card = this.card();
        if (card) {
            card.scrollLeft = Math.max(this.board.today - (card.clientWidth - card.firstElementChild.offsetWidth) / 3, 0);
        }
    }

    openTasks() {
        return this.action.doActionButton({ type: "object", name: "action_view_tasks", resModel: "project.project", resId: this.projectId, resIds: [this.projectId] });
    }

    get px() {
        return ZOOMS.find((zoom) => zoom.code === this.state.zoom).px;
    }

    get shown() {
        return (this.state.data?.tasks || []).filter((task) => !this.state.hideDone || !task.closed);
    }

    get unscheduled() {
        return this.shown.filter((task) => !task.start && !task.end);
    }

    /** Rentang mengikuti isinya, dengan sedikit ruang di kedua sisi. */
    get range() {
        const { today, milestones } = this.state.data;
        const days = [toDay(today), ...milestones.map((m) => toDay(m.date))];
        for (const task of this.shown) {
            days.push(...[task.start, task.end].filter(Boolean).map(toDay));
        }
        return { from: Math.min(...days) - 7, to: Math.max(...days) + 21 };
    }

    get board() {
        const { from, to } = this.range;
        const px = this.px;
        const bars = this.shown.filter((task) => task.start || task.end).map((task, index) => {
            const end = toDay(task.end || task.start);
            const start = toDay(task.start || task.end);
            return { task, start, end, top: index * ROW, left: (start - from) * px, width: (end - start + 1) * px };
        });
        const at = Object.fromEntries(bars.map((bar) => [bar.task.id, bar]));
        const links = bars.flatMap((bar) => bar.task.blockers.filter((id) => at[id]).map((id) => {
            const a = at[id];
            const [x1, y1, x2, y2] = [a.left + a.width, a.top + ROW / 2, bar.left, bar.top + ROW / 2];
            return { key: `${id}-${bar.task.id}`, clash: bar.start <= a.end && !a.task.closed, d: `M${x1} ${y1} h6 V${y2} H${x2}` };
        }));
        const months = [];
        const ticks = [];
        for (let day = from; day <= to; day++) {
            const date = new Date(day * 864e5);
            const left = (day - from) * px;
            if (day === from || date.getUTCDate() === 1) {
                months.push({ key: day, left, label: format(day, { month: "long", year: "numeric" }) });
            }
            if (px >= 20 || date.getUTCDay() === 1) {
                ticks.push({ key: day, left, width: px >= 20 ? px : px * 7, label: date.getUTCDate(), weekend: px >= 20 && [0, 6].includes(date.getUTCDay()) });
            }
        }
        const width = (to - from + 1) * px;
        months.forEach((month, i) => { month.width = (months[i + 1]?.left ?? width) - month.left; });
        const today = (toDay(this.state.data.today) - from) * px;
        const milestones = this.state.data.milestones.map((m) => ({ ...m, left: (toDay(m.date) - from + 1) * px, label: format(toDay(m.date), { day: "numeric", month: "short" }) }));
        return { bars, links, months, ticks, today, milestones, width, height: Math.max(bars.length, 1) * ROW };
    }

    dates(task) {
        const text = [task.start, task.end].filter(Boolean).map((day) => format(toDay(day), { day: "numeric", month: "short" }));
        return text.join(" – ");
    }

    title(task) {
        return [task.name, this.dates(task), task.people || "Belum ada pelaksana", task.late && "Terlambat", task.clash.length && `Bentrok: menunggu ${task.clash.join(", ")}`].filter(Boolean).join("\n");
    }

    tone(task) {
        return task.closed ? "done" : task.late || task.clash.length ? "late" : task.waiting.length ? "wait" : "open";
    }

    barStyle(bar) {
        const drag = this.state.drag;
        let { left, width } = bar;
        if (drag?.id === bar.task.id) {
            const shift = drag.days * this.px;
            left += drag.edge === "end" ? 0 : shift;
            width += drag.edge === "end" ? shift : drag.edge === "start" ? -shift : 0;
        }
        return `left:${left}px;top:${bar.top + 6}px;width:${Math.max(width, 8)}px`;
    }

    grab(ev, bar, edge) {
        if (ev.button || !bar.task.movable) {
            return;
        }
        ev.stopPropagation();
        ev.currentTarget.setPointerCapture(ev.pointerId);
        this.state.drag = { id: bar.task.id, edge, x: ev.clientX, days: 0 };
    }

    pull(ev) {
        const drag = this.state.drag;
        if (drag) {
            const days = Math.round((ev.clientX - drag.x) / this.px);
            const bar = this.board.bars.find((b) => b.task.id === drag.id);
            const span = bar.end - bar.start;
            drag.days = drag.edge === "end" ? Math.max(days, -span) : drag.edge === "start" ? Math.min(days, span) : days;
        }
    }

    async drop(ev, bar) {
        const drag = this.state.drag;
        if (!drag) {
            if (!bar.task.movable && !ev.button) {
                this.open(bar.task);
            }
            return;
        }
        ev.stopPropagation();
        if (drag.days) {
            await this.move(bar, drag.edge, drag.days);
        } else if (Math.abs(ev.clientX - drag.x) < 4) {
            this.open(bar.task);
        }
        this.state.drag = null;
    }

    keydown(ev, bar) {
        const step = { ArrowLeft: -1, ArrowRight: 1 }[ev.key];
        if (ev.key === "Enter") {
            this.open(bar.task);
        } else if (step && bar.task.movable) {
            ev.preventDefault();
            if (!ev.shiftKey || step > 0 || bar.end > bar.start) {
                this.move(bar, ev.shiftKey ? "end" : "", step);
            }
        }
    }

    async move(bar, edge, days) {
        const { task } = bar;
        // Menggeser hanya mengubah sisi yang memang sudah diisi; menarik ujungnya mengisi sisi itu.
        const start = edge !== "end" && (task.start || edge === "start") ? toText(bar.start + days) : null;
        const end = edge !== "start" && (task.end || edge === "end") ? toText(bar.end + days) : null;
        try {
            await this.orm.call("clickerp.task.timeline", "move", [task.id], { start, end });
        } catch (e) {
            this.notification.add(e?.data?.message || "Jadwal gagal disimpan. Coba lagi.", { type: "danger" });
        }
        await this.load();
    }

    async schedule(task) {
        const today = this.state.data.today;
        await this.move({ task, start: toDay(today), end: toDay(today) }, "start", 0);
    }

    open(task) {
        return this.action.doAction({ type: "ir.actions.act_window", res_model: "project.task", res_id: task.id, views: [[false, "form"]] });
    }
}

registry.category("actions").add("clickerp_project_timeline", ProjectTimeline);
