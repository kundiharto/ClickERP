import { Component, proxy, onMounted, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

const WO = "mrp.workorder";
const HOUR = 3600 * 1000;
const DAY = 24 * HOUR;
// px per jam & jumlah hari yang ditampilkan untuk tiap zoom
const ZOOMS = {
    hari: { label: "Hari", pxHour: 28, days: 3 },
    minggu: { label: "Minggu", pxHour: 7, days: 14 },
    bulan: { label: "Bulan", pxHour: 2.2, days: 42 },
};
const SNAP = 15 * 60 * 1000;

function parseUtc(s) {
    return new Date(s.replace(" ", "T") + "Z");
}
function toUtcString(d) {
    const p = (n) => String(n).padStart(2, "0");
    return `${d.getUTCFullYear()}-${p(d.getUTCMonth() + 1)}-${p(d.getUTCDate())} ${p(d.getUTCHours())}:${p(d.getUTCMinutes())}:${p(d.getUTCSeconds())}`;
}
function startOfDay(d) {
    const x = new Date(d);
    x.setHours(0, 0, 0, 0);
    return x;
}
const CONFLICT_LABELS = {
    overlap: "Bentrok dengan work order lain di mesin yang sama",
    dependency: "Mulai sebelum pendahulunya selesai",
    late: "Selesai melewati tenggat pesanan",
};

export class ProductionPlanning extends Component {
    static template = "clickerp_mrp_planning.Planning";
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.state = proxy({
            loading: true,
            zoom: "minggu",
            anchor: startOfDay(new Date()).getTime(),
            workcenters: [],
            orders: [],
            unscheduled: [],
            now: Date.now(),
            drag: null,
            onlyConflicts: false,
            busy: false,
        });
        onMounted(() => this.load());
    }

    get z() {
        return ZOOMS[this.state.zoom];
    }
    get zooms() {
        return Object.entries(ZOOMS).map(([key, v]) => ({ key, label: v.label }));
    }
    get rangeStart() {
        return this.state.anchor;
    }
    get rangeEnd() {
        return this.state.anchor + this.z.days * DAY;
    }
    get width() {
        return this.z.days * 24 * this.z.pxHour;
    }
    get rangeLabel() {
        const f = new Intl.DateTimeFormat("id-ID", { day: "numeric", month: "short", year: "numeric" });
        return `${f.format(new Date(this.rangeStart))} – ${f.format(new Date(this.rangeEnd - 1))}`;
    }
    get days() {
        const f = new Intl.DateTimeFormat("id-ID", { weekday: "short", day: "numeric", month: "short" });
        const out = [];
        for (let i = 0; i < this.z.days; i++) {
            const t = this.rangeStart + i * DAY;
            const d = new Date(t);
            out.push({
                key: i,
                label: this.state.zoom === "bulan" ? String(d.getDate()) : f.format(d),
                left: i * 24 * this.z.pxHour,
                width: 24 * this.z.pxHour,
                weekend: d.getDay() === 0 || d.getDay() === 6,
            });
        }
        return out;
    }
    get hours() {
        if (this.state.zoom !== "hari") {
            return [];
        }
        const out = [];
        for (let i = 0; i < this.z.days * 24; i += 2) {
            out.push({ key: i, label: String(i % 24).padStart(2, "0"), left: i * this.z.pxHour });
        }
        return out;
    }
    get nowLeft() {
        const t = this.state.now;
        if (t < this.rangeStart || t > this.rangeEnd) {
            return null;
        }
        return ((t - this.rangeStart) / HOUR) * this.z.pxHour;
    }
    get conflictCount() {
        return this.state.orders.filter((o) => o.conflicts.length).length;
    }

    rows() {
        // setiap work center mendapat "lajur" supaya bar yang bertumpuk tetap terlihat
        const result = [];
        for (const wc of this.state.workcenters) {
            let orders = this.state.orders.filter((o) => o.workcenter_id === wc.id);
            if (this.state.onlyConflicts) {
                orders = orders.filter((o) => o.conflicts.length);
            }
            const laneEnds = [];
            const bars = [];
            for (const o of orders) {
                const s = parseUtc(o.date_start).getTime();
                const e = parseUtc(o.date_finished).getTime();
                let lane = laneEnds.findIndex((end) => end <= s);
                if (lane < 0) {
                    lane = laneEnds.length;
                    laneEnds.push(e);
                } else {
                    laneEnds[lane] = e;
                }
                const left = ((s - this.rangeStart) / HOUR) * this.z.pxHour;
                const width = Math.max(((e - s) / HOUR) * this.z.pxHour, 6);
                bars.push({ o, lane, left, width, s, e });
            }
            result.push({ wc, bars, height: Math.max(laneEnds.length, 1) * 38 + 8 });
        }
        return result;
    }

    barClass(o) {
        return `pl_bar pl_${o.state}${o.conflicts.length ? " pl_conflict" : ""}${o.movable ? " pl_movable" : ""}`;
    }
    barTitle(o) {
        const c = o.conflicts.map((k) => CONFLICT_LABELS[k]).join("; ");
        return `${o.mo} · ${o.name}\n${o.product} (${o.qty} ${o.uom})\n${o.date_start} → ${o.date_finished} UTC${c ? "\n⚠ " + c : ""}`;
    }
    conflictText(o) {
        return o.conflicts.map((k) => CONFLICT_LABELS[k]).join("; ");
    }
    loadWidth(load) {
        return Math.min(100, load);
    }
    minutes(m) {
        return Math.round(m);
    }
    wcName(id) {
        const wc = this.state.workcenters.find((w) => w.id === id);
        return wc ? wc.name : "";
    }
    loadClass(load) {
        return load > 100 ? "bg-danger" : load > 80 ? "bg-warning" : "bg-success";
    }

    async load() {
        this.state.loading = true;
        try {
            const data = await this.orm.call(WO, "plan_data", [
                toUtcString(new Date(this.rangeStart)),
                toUtcString(new Date(this.rangeEnd)),
            ]);
            this.state.workcenters = data.workcenters;
            this.state.orders = data.orders;
            this.state.unscheduled = data.unscheduled;
            this.state.now = parseUtc(data.now).getTime();
        } catch (e) {
            this.fail(e);
        } finally {
            this.state.loading = false;
        }
    }
    fail(e) {
        this.notification.add(e?.data?.message || e?.message || "Terjadi kesalahan.", { type: "danger" });
    }

    setZoom(key) {
        this.state.zoom = key;
        this.load();
    }
    shift(dir) {
        this.state.anchor += dir * Math.max(1, Math.floor(this.z.days / 2)) * DAY;
        this.load();
    }
    today() {
        this.state.anchor = startOfDay(new Date()).getTime();
        this.load();
    }

    async auto(mode) {
        this.state.busy = true;
        try {
            const n = await this.orm.call(WO, "plan_auto_all", [], { mode });
            this.notification.add(n ? `${n} pesanan produksi dijadwalkan.` : "Tidak ada pesanan yang perlu dijadwalkan.", {
                type: n ? "success" : "info",
            });
            await this.load();
        } catch (e) {
            this.fail(e);
        } finally {
            this.state.busy = false;
        }
    }
    async resolve() {
        this.state.busy = true;
        try {
            const n = await this.orm.call(WO, "plan_resolve_conflicts", []);
            this.notification.add(`${n} work order dijadwalkan ulang.`, { type: n ? "success" : "info" });
            await this.load();
        } catch (e) {
            this.fail(e);
        } finally {
            this.state.busy = false;
        }
    }
    async scheduleOne(card, mode) {
        try {
            await this.orm.call(WO, "plan_auto", [[card.id]], { mode });
            await this.load();
        } catch (e) {
            this.fail(e);
        }
    }
    openWorkorder(o) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: WO,
            res_id: o.id,
            views: [[false, "form"]],
            target: "current",
        });
    }
    openMo(o) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "mrp.production",
            res_id: o.mo_id,
            views: [[false, "form"]],
            target: "current",
        });
    }

    // ---- seret & lepas ----
    onPointerDown(ev, bar, rowEl) {
        if (!bar.o.movable || ev.button !== 0) {
            return;
        }
        ev.preventDefault();
        ev.currentTarget.setPointerCapture(ev.pointerId);
        this.state.drag = {
            id: bar.o.id,
            startX: ev.clientX,
            startY: ev.clientY,
            dx: 0,
            dy: 0,
            moved: false,
        };
    }
    onPointerMove(ev) {
        const d = this.state.drag;
        if (!d) {
            return;
        }
        d.dx = ev.clientX - d.startX;
        d.dy = ev.clientY - d.startY;
        if (Math.abs(d.dx) + Math.abs(d.dy) > 4) {
            d.moved = true;
        }
    }
    async onPointerUp(ev, bar) {
        const d = this.state.drag;
        if (!d) {
            return;
        }
        this.state.drag = null;
        if (!d.moved) {
            this.openWorkorder(bar.o);
            return;
        }
        const deltaMs = Math.round(((d.dx / this.z.pxHour) * HOUR) / SNAP) * SNAP;
        const newStart = new Date(bar.s + deltaMs);
        // baris tujuan ditentukan dari posisi pointer
        let wcId = bar.o.workcenter_id;
        for (const rowEl of document.querySelectorAll(".pl_row[data-wc]")) {
            const r = rowEl.getBoundingClientRect();
            if (ev.clientY >= r.top && ev.clientY <= r.bottom) {
                wcId = parseInt(rowEl.dataset.wc);
                break;
            }
        }
        if (deltaMs === 0 && wcId === bar.o.workcenter_id) {
            return;
        }
        try {
            await this.orm.call(WO, "plan_move", [[bar.o.id], toUtcString(newStart), wcId]);
            await this.load();
        } catch (e) {
            this.fail(e);
            await this.load();
        }
    }
    dragStyle(bar) {
        const d = this.state.drag;
        if (d && d.id === bar.o.id && d.moved) {
            return `left:${bar.left}px;width:${bar.width}px;top:${bar.lane * 38 + 4}px;transform:translate(${d.dx}px,${d.dy}px);z-index:30;opacity:.85;`;
        }
        return `left:${bar.left}px;width:${bar.width}px;top:${bar.lane * 38 + 4}px;`;
    }
}

registry.category("actions").add("clickerp_planning", ProductionPlanning);
