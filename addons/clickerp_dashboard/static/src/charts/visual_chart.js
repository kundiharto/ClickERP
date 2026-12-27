import { Component, onMounted, onWillUnmount, signal, t, useEffect, useProps } from "@odoo/owl";
import { play } from "./motion";
import { VISUALS } from "./visuals";

/** Keterangan melayang: satu untuk seluruh halaman, isinya selalu teks biasa. */
class Tip {
    show(ev, [title, rows]) {
        if (!this.node) {
            this.node = document.createElement("div");
            this.node.className = "ck-float-tip";
            document.body.append(this.node);
        }
        const head = document.createElement("b");
        head.textContent = title;
        this.node.replaceChildren(
            head,
            ...rows.map(([name, value]) => {
                const row = document.createElement("div");
                const strong = document.createElement("b");
                strong.textContent = value;
                row.append(name, strong);
                return row;
            })
        );
        const { width, height } = this.node.getBoundingClientRect();
        this.node.style.left = `${Math.max(8, Math.min(window.innerWidth - width - 8, ev.clientX + 14))}px`;
        this.node.style.top = `${Math.max(8, Math.min(window.innerHeight - height - 8, ev.clientY - height - 12))}px`;
        this.node.classList.add("ck-on");
    }
    hide() {
        this.node?.classList.remove("ck-on");
    }
    remove() {
        this.node?.remove();
        this.node = null;
    }
}

/** Satu grafik dari charts/visuals.js. Bergerak sekali saat pertama terlihat; ganti data atau ukuran langsung ke hasil akhirnya. */
export class VisualChart extends Component {
    static template = "clickerp_dashboard.VisualChart";
    props = useProps({ type: t.string(), data: t.object(), currency: t.object(), label: t.string(), open: t.function().optional(() => () => {}) });
    root = signal.ref();

    setup() {
        this.tooltip = new Tip();
        this.played = false;
        onMounted(() => {
            this.resize = new ResizeObserver(([entry]) => {
                const width = Math.floor(entry.contentRect.width);
                if (width && width !== this.width) {
                    this.width = width;
                    this.build();
                }
            });
            this.sight = new IntersectionObserver((entries) => {
                if (entries.some((e) => e.isIntersecting) && this.draw && !this.played) {
                    this.start();
                }
            }, { threshold: 0.25 });
            this.width = Math.floor(this.root().clientWidth);
            this.build();
            this.resize.observe(this.root());
            this.sight.observe(this.root());
        });
        useEffect(() => {
            const { data } = this.props;
            if (this.draw && data !== this.data) {
                this.played = true; // angkanya berganti: tidak perlu diputar ulang
                this.build();
            }
        });
        onWillUnmount(() => {
            this.stop?.();
            this.resize?.disconnect();
            this.sight?.disconnect();
            this.tooltip.remove();
        });
    }

    build() {
        const el = this.root();
        if (!el || !this.width) {
            return;
        }
        this.stop?.();
        this.tooltip.hide();
        el.replaceChildren();
        this.data = this.props.data;
        this.draw = VISUALS[this.props.type].build({
            el,
            data: this.data,
            currency: this.props.currency,
            open: (action) => action && this.props.open(action),
            tip: (node, content, leave) => {
                node.addEventListener("pointermove", (ev) => this.tooltip.show(ev, content(ev)));
                node.addEventListener("pointerleave", () => {
                    this.tooltip.hide();
                    leave?.();
                });
            },
        });
        this.draw(this.played ? 1 : 0);
    }
    start() {
        this.played = true;
        this.stop = play((p) => this.draw(p));
    }
}
