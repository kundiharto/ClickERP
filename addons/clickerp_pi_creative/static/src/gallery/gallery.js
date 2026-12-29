import { Component, proxy, signal, useEffect, useProps } from "@odoo/owl";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { useSortable } from "@web/core/utils/sortable_owl";
import { standardWidgetProps } from "@web/views/widgets/standard_widget_props";

const BADGES = { draft: "text-bg-secondary", in_review: "text-bg-info", rejected: "text-bg-danger" };
const reason = (error) => error?.data?.message || "Server tidak dapat dihubungi. Periksa koneksi lalu coba lagi.";

function read(file) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve({ name: file.name, data: String(reader.result).split(",")[1] || "" });
        reader.onerror = reject;
        reader.readAsDataURL(file);
    });
}

/**
 * Galeri foto di halaman Produk dan varian. Isinya dibaca dari Pustaka Aset; yang disimpan hanya urutan dan foto utamanya.
 * Unggahan baru menjadi aset Draf. Hak dan urutannya ditentukan server.
 */
export class PhotoGallery extends Component {
    static template = "clickerp_pi_creative.PhotoGallery";
    props = useProps({ ...standardWidgetProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.dialog = useService("dialog");
        this.notification = useService("notification");
        this.root = signal.ref();
        this.state = proxy({ data: null, error: "", busy: false, dragging: false });
        this.turn = 0;
        useEffect(() => this.load(), () => [this.props.record.resId]);
        useSortable({
            enable: () => Boolean(this.state.data?.can_edit) && !this.state.busy,
            ref: this.root,
            elements: ".o_pi_photo_movable",
            ignore: "figcaption button",
            cursor: "grabbing",
            delay: 150,
            tolerance: 8,
            onDrop: ({ element, previous }) => this.move(Number(element.dataset.id), previous ? Number(previous.dataset.id) : 0),
        });
    }

    call(method, ...args) {
        return this.orm.call(this.props.record.resModel, method, [[this.props.record.resId], ...args]);
    }

    async load() {
        const turn = ++this.turn;
        if (!this.props.record.resId) {
            this.state.data = null;
            return;
        }
        try {
            const data = await this.call("action_pi_gallery");
            if (turn === this.turn) {
                Object.assign(this.state, { data, error: "" });
            }
        } catch (error) {
            if (turn === this.turn) {
                this.state.error = reason(error);
            }
        }
    }

    /** Jalankan satu perubahan, lalu baca ulang apa pun hasilnya. */
    async run(work) {
        this.state.busy = true;
        try {
            await work();
        } catch (error) {
            this.notification.add(reason(error), { type: "danger" });
        } finally {
            await this.load();
            this.state.busy = false;
        }
    }

    badge(photo) {
        return BADGES[photo.state];
    }

    open(photo) {
        return this.action.doAction({ type: "ir.actions.act_window", res_model: "clickerp.documents.document", res_id: photo.id, views: [[false, "form"]] });
    }

    move(id, after) {
        const ids = this.state.data.photos.filter((p) => p.state === "approved").map((p) => p.id).filter((other) => other !== id);
        ids.splice(ids.indexOf(after) + 1, 0, id);
        const photos = new Map(this.state.data.photos.map((p) => [p.id, p]));
        this.state.data.photos = [...ids.map((i) => photos.get(i)), ...this.state.data.photos.filter((p) => p.state !== "approved")];
        return this.run(() => this.call("action_pi_gallery_sort", ids));
    }

    /** Foto buatan orang tidak punya salinan di Pustaka Aset, jadi ditanyakan dulu. */
    choose(photo) {
        if (this.state.data.main.source !== "person") {
            return this.replace(photo);
        }
        this.dialog.add(ConfirmationDialog, {
            title: "Ganti foto utama?",
            body: "Foto utama yang sekarang dipasang langsung di produk. Fotonya diganti, dan yang lama disimpan sebagai lampiran di pesan produk ini.",
            confirmLabel: "Ganti Foto",
            cancelLabel: "Batal",
            confirm: () => this.replace(photo),
            cancel: () => {},
        });
    }

    replace(photo) {
        return this.run(async () => {
            const { record } = this.props;
            if (record.dirty && !(await record.save())) {
                return;
            }
            await this.call("action_pi_gallery_main", photo.id);
            await record.load();
        });
    }

    adopt() {
        return this.run(async () => {
            await this.call("action_pi_gallery_adopt");
            this.notification.add("Fotonya tersimpan sebagai draf. Klik “Ajukan Persetujuan” bila sudah siap.", { type: "success" });
        });
    }

    submit() {
        return this.run(async () => {
            const count = await this.call("action_pi_gallery_submit");
            this.notification.add(`${count} foto diajukan. Fotonya masuk galeri setelah disetujui.`, { type: "success" });
        });
    }

    onPick(ev) {
        const files = [...ev.target.files];
        ev.target.value = "";
        return this.upload(files);
    }

    onDrop(ev) {
        this.state.dragging = false;
        return this.upload([...(ev.dataTransfer?.files || [])]);
    }

    /** Satu per satu, supaya berkas yang ditolak tidak menahan yang lain. */
    upload(files) {
        if (!files.length || !this.state.data?.can_edit) {
            return;
        }
        return this.run(async () => {
            let done = 0;
            for (const file of files) {
                try {
                    await this.call("action_pi_gallery_upload", [await read(file)]);
                    done++;
                } catch (error) {
                    this.notification.add(reason(error), { type: "danger" });
                }
            }
            if (done) {
                this.notification.add(`${done} foto tersimpan sebagai draf. Klik “Ajukan Persetujuan” bila sudah siap.`, { type: "success" });
            }
        });
    }
}

registry.category("view_widgets").add("pi_photo_gallery", { component: PhotoGallery });
