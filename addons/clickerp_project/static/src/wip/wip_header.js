import { onWillStart, proxy } from "@odoo/owl";
import { patch } from "@web/core/utils/patch";
import { ProjectTaskKanbanHeader } from "@project/views/project_task_kanban/project_task_kanban_header";

let waiting = null;

/** Batas semua kolom diminta sekaligus, bukan satu permintaan per kolom. */
function taskLimit(orm, stageId) {
    if (!waiting) {
        const ids = new Set();
        const result = Promise.resolve().then(() => {
            waiting = null;
            return orm.silent.call("project.task.type", "task_limits", [[...ids]]);
        });
        waiting = { ids, result };
    }
    waiting.ids.add(stageId);
    return waiting.result.then((limits) => limits[stageId] || 0);
}

patch(ProjectTaskKanbanHeader.prototype, {
    setup() {
        super.setup();
        this.wip = proxy({ limit: 0 });
        onWillStart(async () => {
            const { name } = this.group.groupByField;
            if (name === "stage_id" && this.group.value && !this.props.list.model.useSampleModel) {
                // Papan tetap tampil walau batasnya gagal dibaca.
                this.wip.limit = await taskLimit(this.orm, this.group.value).catch(() => 0);
            }
        });
    },
    get wipOver() {
        return this.group.count > this.wip.limit;
    },
    get wipTitle() {
        return this.wipOver
            ? `${this.group.count} tugas tampil, melewati batas ${this.wip.limit}. Selesaikan sebagian sebelum menambah.`
            : `${this.group.count} dari batas ${this.wip.limit} tugas`;
    },
});

ProjectTaskKanbanHeader.template = "clickerp_project.TaskKanbanHeader";
