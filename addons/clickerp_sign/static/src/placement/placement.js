import { Component, onWillDestroy, proxy, signal, useOnChange, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { GuideLinks } from "@clickerp_guide/navigation";
import { loadPDFJSAssets } from "@web/core/utils/pdfjs";
import { url } from "@web/core/utils/urls";
import { standardWidgetProps } from "@web/views/widgets/standard_widget_props";
import { STEP, boxAt, boxStyle, moveBox, resizeBox, sameBox, toPercent } from "./placement_math";

const WORKER = "/web/static/lib/pdfjs/build/pdf.worker.js";
const ARROWS = { ArrowLeft: [-STEP, 0], ArrowRight: [STEP, 0], ArrowUp: [0, -STEP], ArrowDown: [0, STEP] };

/**
 * Letak bidang di atas halaman PDF. Yang diubah adalah baris `item_ids` di formulir yang sama, jadi simpan, batal, hak, dan
 * kuncinya mengikuti formulir; daftar angka di bawahnya selalu menunjukkan nilai yang sama.
 */
export class SignPlacement extends Component {
    static template = "clickerp_sign.Placement";
    static components = { GuideLinks };
    props = useProps({ ...standardWidgetProps });
    canvasRef = signal.ref(HTMLCanvasElement);
    layerRef = signal.ref(HTMLDivElement);
    sheet = signal(null); // halaman yang sudah digambar, menunggu kanvasnya terpasang

    setup() {
        this.orm = useService("orm");
        this.state = proxy({ page: 1, pages: 0, error: "", loading: false, roles: [], type: "signature", role: 0, drag: null });
        this.seq = 0;
        this.pdf = null;
        this.orm.searchRead("clickerp.sign.role", [], ["name", "color"]).then((roles) => {
            this.state.roles = roles;
            this.state.role = this.state.role || this.items.at(-1)?.data.role_id?.id || roles[0]?.id || 0;
        });
        useOnChange(
            () => [this.source],
            () => {
                this.open();
            }
        );
        // PDF yang sudah tersimpan di peramban bisa siap sebelum formulirnya terpasang, jadi ditempel saat keduanya ada.
        useOnChange(
            () => [this.canvasRef(), this.sheet()],
            (canvas, sheet) => {
                if (canvas && sheet) {
                    Object.assign(canvas, { width: sheet.width, height: sheet.height });
                    canvas.getContext("2d").drawImage(sheet, 0, 0);
                }
            }
        );
        onWillDestroy(() => {
            this.seq++;
            this.pdf?.destroy();
        });
    }

    // ------------------------------------------------------------------ data
    get record() {
        return this.props.record;
    }
    get locked() {
        return Boolean(this.props.readonly || this.record.data.used);
    }
    get items() {
        return this.record.data.item_ids.records;
    }
    get types() {
        return this.record.data.item_ids.fields.type.selection;
    }
    /** Berkas yang baru dipilih masih ada di peramban; yang sudah tersimpan diambil dari server. */
    get source() {
        const value = this.record.data.datas;
        if (!value) {
            return "";
        }
        return value.content ? `data:${value.content}` : url("/web/content", { model: this.record.resModel, id: this.record.resId, field: "datas" });
    }
    get boxes() {
        const drag = this.state.drag;
        return this.items
            .filter((item) => item.data.page === this.state.page)
            .map((item) => {
                const box = drag?.id === item.id ? drag.box : this.boxOf(item);
                const role = item.data.role_id;
                const color = this.state.roles.find((r) => r.id === role?.id)?.color || 0;
                const label = item.data.name || this.types.find(([key]) => key === item.data.type)?.[1] || "";
                return { id: item.id, item, style: boxStyle(box), label, role: role?.display_name || "", color: color % 12 };
            });
    }
    boxOf(item) {
        const { pos_x: x, pos_y: y, width: w, height: h } = item.data;
        return { x, y, w, h };
    }
    pickRole(ev) {
        this.state.role = Number(ev.target.value);
    }
    store(item, box) {
        if (!sameBox(box, this.boxOf(item))) {
            return item.update({ pos_x: box.x, pos_y: box.y, width: box.w, height: box.h });
        }
    }

    // ------------------------------------------------------------------ halaman
    async open() {
        const seq = ++this.seq;
        const source = this.source;
        this.pdf?.destroy();
        this.pdf = null;
        Object.assign(this.state, { pages: 0, page: 1, error: "", loading: Boolean(source) });
        if (!source) {
            return;
        }
        try {
            await loadPDFJSAssets();
            const lib = globalThis.pdfjsLib;
            lib.GlobalWorkerOptions.workerSrc = lib.GlobalWorkerOptions.workerSrc || WORKER;
            const params = source.startsWith("data:") ? { data: Uint8Array.from(atob(source.slice(5)), (c) => c.charCodeAt(0)) } : { url: source };
            const pdf = await lib.getDocument(params).promise;
            if (seq !== this.seq) {
                return pdf.destroy();
            }
            this.pdf = pdf;
            this.state.pages = pdf.numPages;
            await this.draw(1);
        } catch {
            if (seq === this.seq) {
                Object.assign(this.state, { loading: false, error: "Halaman PDF tidak bisa ditampilkan. Letak bidang tetap bisa diisi lewat kolom angka di bawah." });
            }
        }
    }

    /** pdf.js sudah memutar halamannya, jadi persen di layar adalah persen dari yang dilihat orang. */
    async draw(number) {
        const seq = ++this.seq;
        this.state.loading = true;
        const page = await this.pdf.getPage(number);
        if (seq !== this.seq) {
            return;
        }
        const plain = page.getViewport({ scale: 1 });
        const wide = (this.layerRef()?.parentElement?.clientWidth || 800) * Math.min(window.devicePixelRatio || 1, 2);
        const viewport = page.getViewport({ scale: wide / plain.width });
        // Digambar di kanvas lain dulu: halaman yang dibuka cepat berturut-turut tidak saling menimpa.
        const draft = document.createElement("canvas");
        Object.assign(draft, { width: Math.round(viewport.width), height: Math.round(viewport.height) });
        await page.render({ canvasContext: draft.getContext("2d"), viewport }).promise;
        if (seq !== this.seq) {
            return;
        }
        this.sheet.set(draft);
        Object.assign(this.state, { page: number, loading: false });
    }

    async turn(offset) {
        const number = this.state.page + offset;
        if (this.pdf && number >= 1 && number <= this.state.pages) {
            await this.draw(number);
        }
    }

    // ------------------------------------------------------------------ menggeser, mengubah ukuran, menambah
    grab(ev, item, mode) {
        if (this.locked || ev.button > 0) {
            return;
        }
        ev.stopPropagation();
        ev.currentTarget.setPointerCapture?.(ev.pointerId);
        const box = this.boxOf(item);
        this.state.drag = { id: item.id, pointer: ev.pointerId, mode, start: box, box, x: ev.clientX, y: ev.clientY };
    }
    pull(ev) {
        const drag = this.state.drag;
        if (!drag || drag.pointer !== ev.pointerId) {
            return;
        }
        const page = this.layerRef().getBoundingClientRect();
        const change = drag.mode === "resize" ? resizeBox : moveBox;
        drag.box = change(drag.start, toPercent(ev.clientX - drag.x, page.width), toPercent(ev.clientY - drag.y, page.height));
    }
    async drop(ev, item) {
        const drag = this.state.drag;
        if (!drag || drag.pointer !== ev.pointerId) {
            return;
        }
        ev.stopPropagation();
        await this.store(item, drag.box);
        this.state.drag = null;
    }
    cancel() {
        this.state.drag = null;
    }
    keydown(ev, item) {
        if (this.locked) {
            return;
        }
        if (ev.key === "Delete") {
            ev.preventDefault();
            return this.remove(item);
        }
        const step = ARROWS[ev.key];
        if (step) {
            ev.preventDefault();
            return this.store(item, (ev.shiftKey ? resizeBox : moveBox)(this.boxOf(item), ...step));
        }
    }
    remove(item) {
        return this.record.data.item_ids.delete(item);
    }
    async add(ev) {
        if (this.locked || !this.state.pages || ev.target !== this.layerRef()) {
            return;
        }
        if (!this.state.role) {
            this.state.error = "Belum ada peran penandatangan. Administrator Sign menambahkannya di Sign ▸ Konfigurasi ▸ Peran.";
            return;
        }
        const page = this.layerRef().getBoundingClientRect();
        const box = boxAt(this.state.type, toPercent(ev.clientX - page.left, page.width), toPercent(ev.clientY - page.top, page.height));
        await this.record.data.item_ids.addNewRecord({
            position: "bottom",
            mode: "readonly",
            context: { default_type: this.state.type, default_role_id: this.state.role, default_page: this.state.page, default_pos_x: box.x, default_pos_y: box.y, default_width: box.w, default_height: box.h },
        });
    }
}

registry.category("view_widgets").add("clickerp_sign_placement", { component: SignPlacement });
