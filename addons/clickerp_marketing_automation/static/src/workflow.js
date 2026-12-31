import { askAction } from "@clickerp_guide/action_confirm";
import { Component, proxy, onMounted, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

const ICONS = {
    send_email: "mail",
    send_sms: "smartphone",
    send_whatsapp: "chat_bubble",
    log_note: "sticky_note_2",
    wait: "hourglass_top",
    new_path: "fork_right",
    split: "shuffle",
    wait_condition: "hourglass_empty",
    update_subscription: "format_list_bulleted",
    coupon: "confirmation_number",
    create_activity: "event_available",
    update_record: "edit_square",
    server_action: "settings",
};
const BRANCH_LABEL = { yes: "Ya", no: "Tidak", default: "" };
const NODE_W = 280;
const NODE_H = 118;
const GAP_X = 64;
const GAP_Y = 24;
const STATE_LABEL = { draft: "Baru", running: "Berjalan", stopped: "Dihentikan" };

export class MarketingWorkflow extends Component {
    static template = "clickerp_marketing_automation.Workflow";
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.dialog = useService("dialog");
        this.notification = useService("notification");
        this.state = proxy({ loading: true, data: null, error: "", view: "diagram" });
        onMounted(() => this.load());
    }

    get campaignId() {
        return this.props.action.context.campaign_id;
    }
    stateLabel(s) {
        return STATE_LABEL[s] || s;
    }
    icon(type) {
        return ICONS[type] || "radio_button_unchecked";
    }
    branchLabel(b) {
        return BRANCH_LABEL[b] || "";
    }

    async load() {
        this.state.loading = true;
        this.state.error = "";
        try {
            this.state.data = await this.orm.call("marketing.campaign", "get_workflow", [[this.campaignId]]);
        } catch (e) {
            this.state.error = e?.data?.message || e?.message || "Gagal memuat alur kerja.";
        } finally {
            this.state.loading = false;
        }
    }

    setView(v) {
        this.state.view = v;
    }

    // pohon -> tata letak diagram (kolom per kedalaman, baris per daun)
    get diagram() {
        const nodes = [];
        const edges = [];
        let leaf = 0;
        const place = (n, depth) => {
            const x = depth * (NODE_W + GAP_X);
            let y;
            const kids = n.children.map((c) => place(c, depth + 1));
            if (!kids.length) {
                y = leaf * (NODE_H + GAP_Y);
                leaf += 1;
            } else {
                y = (kids[0].y + kids[kids.length - 1].y) / 2;
            }
            const box = { node: n, x, y };
            nodes.push(box);
            for (const k of kids) {
                edges.push({
                    id: `${n.id}-${k.node.id}`,
                    branch: k.node.branch,
                    d: `M ${x + NODE_W} ${y + NODE_H / 2} C ${x + NODE_W + GAP_X / 2} ${y + NODE_H / 2}, ${k.x - GAP_X / 2} ${k.y + NODE_H / 2}, ${k.x} ${k.y + NODE_H / 2}`,
                });
            }
            return box;
        };
        if (this.state.data) {
            for (const r of this.state.data.roots) {
                place(r, 0);
            }
        }
        const width = nodes.reduce((m, b) => Math.max(m, b.x + NODE_W), 0) + 40;
        const height = nodes.reduce((m, b) => Math.max(m, b.y + NODE_H), 0) + 40;
        return { nodes, edges, width, height };
    }
    nodeStyle(b) {
        return `left:${b.x}px;top:${b.y}px;width:${NODE_W}px;min-height:${NODE_H}px`;
    }
    edgeClass(e) {
        return `mw_edge mw_edge_${e.branch}`;
    }

    // pohon -> baris berindentasi
    get rows() {
        const out = [];
        const walk = (nodes, depth) => {
            for (const n of nodes) {
                out.push({ node: n, depth });
                walk(n.children, depth + 1);
            }
        };
        if (this.state.data) {
            walk(this.state.data.roots, 0);
        }
        return out;
    }
    indent(depth) {
        return `margin-left:${depth * 36}px`;
    }
    hasMetrics(n) {
        return ["send_email", "send_sms", "send_whatsapp"].includes(n.type);
    }

    openForm(resId, ctx) {
        this.action.doAction(
            {
                type: "ir.actions.act_window",
                res_model: "marketing.activity",
                res_id: resId || false,
                views: [[false, "form"]],
                target: "new",
                context: ctx || {},
            },
            { onClose: () => this.load() }
        );
    }
    addRoot() {
        this.openForm(false, { default_campaign_id: this.campaignId });
    }
    addChild(node, branch) {
        this.openForm(false, {
            default_campaign_id: this.campaignId,
            default_parent_id: node.id,
            default_branch: branch || "default",
        });
    }
    edit(node) {
        this.openForm(node.id, {});
    }
    remove(node) {
        const plain = { risk: "critical", purpose: `Menghapus "${node.name}" beserta semua langkah di bawahnya.`, undo: "Tidak bisa dikembalikan.", confirm: "Ya, Hapus Langkah" };
        return askAction(this, { model: "marketing.activity", name: "unlink", ids: [node.id], label: "Hapus Langkah", plain }, async () => {
            await this.orm.unlink("marketing.activity", [node.id]);
            await this.load();
        });
    }
    async call(method) {
        try {
            await this.orm.call("marketing.campaign", method, [[this.campaignId]]);
            await this.load();
        } catch (e) {
            this.notification.add(e?.data?.message || e?.message || "Gagal.", { type: "danger" });
        }
    }
    start() {
        return askAction(this, { model: "marketing.campaign", name: "action_start", ids: [this.campaignId], label: "Mulai Kampanye" }, () => this.call("action_start"));
    }
    stop() {
        return this.call("action_stop");
    }
    async test() {
        const act = await this.orm.call("marketing.campaign", "action_open_test_wizard", [[this.campaignId]]);
        // aksi lewat orm.call tidak dilengkapi server; tanpa `views` layanan aksi gagal membukanya
        this.action.doAction({ ...act, views: act.views || [[false, "form"]] }, { onClose: () => this.load() });
    }
    openCampaign() {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "marketing.campaign",
            res_id: this.campaignId,
            views: [[false, "form"]],
        });
    }
}

registry.category("actions").add("clickerp_marketing_workflow", MarketingWorkflow);
