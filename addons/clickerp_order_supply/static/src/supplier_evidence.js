import { Component, proxy, useListener, useProps } from "@odoo/owl";
import { FileModel } from "@web/core/file_viewer/file_model";
import { useFileViewer } from "@web/core/file_viewer/file_viewer_hook";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { getDataURLFromFile } from "@web/core/utils/urls";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

const MODEL = "clickerp.supplier.evidence";
const LARGEST = 25 * 1024 * 1024;

class EvidenceFile extends FileModel {
    get urlRoute() {
        return this.url;
    }
}

/** Bukti penawaran pemasok: gambar tampil langsung, dan tangkapan layar cukup ditempel. */
export class SupplierEvidence extends Component {
    static template = "clickerp_order_supply.SupplierEvidence";
    props = useProps({ ...standardFieldProps });

    setup() {
        this.notification = useService("notification");
        this.viewer = useFileViewer();
        this.state = proxy({ dragging: false, busy: false });
        // Tab ini hanya dipasang saat dibuka, jadi menempel di mana pun di layar masuk ke sini, kecuali sedang mengetik.
        useListener(window, "paste", (ev) => this.onPaste(ev));
    }

    get list() {
        return this.props.record.data[this.props.name];
    }
    get files() {
        return this.list.records.map((record) => this.describe(record));
    }
    describe(record) {
        const { name, mimetype, file } = record.data;
        const source = record.resId ? `/web/content/${MODEL}/${record.resId}/file` : `data:${mimetype};base64,${file}`;
        const shown = Object.assign(new EvidenceFile(), { name, mimetype, type: "binary", url: source });
        return { key: record.id, record, name, shown, source, image: shown.isImage, kind: (name.split(".").pop() || "").slice(0, 5).toUpperCase() };
    }

    /** Yang belum disimpan sudah terlihat di gambarnya; penampil penuh menunggu berkasnya ada di server. */
    open(file) {
        if (!file.record.resId) {
            return;
        }
        if (file.shown.isViewable) {
            const files = this.files.filter((other) => other.record.resId);
            const shown = files.map((other) => other.shown);
            return this.viewer.open(shown[files.findIndex((other) => other.key === file.key)], shown);
        }
        window.open(`${file.source}?download=true`, "_blank");
    }
    remove(file) {
        return this.list.delete(file.record);
    }

    async add(files) {
        this.state.busy = true;
        try {
            for (const file of files) {
                if (file.size > LARGEST) {
                    this.notification.add(`${file.name} lebih dari 25 MB. Kecilkan dulu, lalu coba lagi.`, { type: "warning" });
                    continue;
                }
                const content = (await getDataURLFromFile(file)).split(",")[1];
                const record = await this.list.addNewRecord({ position: "bottom" });
                await record.update({ name: this.label(file), mimetype: file.type || "application/octet-stream", file: content });
            }
        } finally {
            this.state.busy = false;
        }
    }
    /** Tangkapan layar yang ditempel selalu bernama image.png; tanggalnya lebih berguna. */
    label(file) {
        if (file.name && file.name !== "image.png") {
            return file.name;
        }
        return `Tempelan ${new Date().toLocaleDateString("id-ID", { day: "numeric", month: "short", year: "numeric" })}.png`;
    }

    async onPick(ev) {
        const files = [...ev.target.files];
        ev.target.value = "";
        await this.add(files);
    }
    async onPaste(ev) {
        const files = [...(ev.clipboardData?.files || [])];
        if (this.props.readonly || !files.length || ev.target?.closest?.("input, textarea, [contenteditable=true]")) {
            return;
        }
        ev.preventDefault();
        await this.add(files);
    }
    async onDrop(ev) {
        this.state.dragging = false;
        if (!this.props.readonly) {
            await this.add([...(ev.dataTransfer?.files || [])]);
        }
    }
}

registry.category("fields").add("supplier_evidence", {
    component: SupplierEvidence,
    supportedTypes: ["one2many"],
    isEmpty: () => false,
    relatedFields: [
        // tanpa ini isinya dianggap hanya untuk dibaca, lalu tidak ikut tersimpan
        { name: "name", type: "char", readonly: false },
        { name: "mimetype", type: "char", readonly: false },
        { name: "file", type: "binary", readonly: false },
    ],
});
