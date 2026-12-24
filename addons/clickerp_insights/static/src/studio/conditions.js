import { Component, proxy, onWillStart, useEffect, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

const EMPTY = { match: "all", groups: [{ match: "all", negate: false, items: [] }] };
const catalogs = {};

/** Daftar data dan operator dari server. Hanya yang ada di sini yang diterima server saat aturan diaktifkan. */
async function loadCatalog(orm, subject) {
    if (!subject) {
        return { facts: [], operators: {} };
    }
    catalogs[subject] ||= orm.call("clickerp.insight.rule", "get_catalog", [subject]);
    return catalogs[subject];
}

class RegistryField extends Component {
    setup() {
        this.orm = useService("orm");
        this.state = proxy({ facts: [], operators: {} });
        onWillStart(() => this.refresh());
    }
    async refresh() {
        this.subject = this.currentSubject;
        Object.assign(this.state, await loadCatalog(this.orm, this.subject));
    }
    fact(code) {
        return this.state.facts.find((f) => f.code === code);
    }
    number(text) {
        const value = parseFloat(String(text).replace(",", "."));
        return Number.isNaN(value) ? null : value;
    }
}

/** Penyusun syarat: pilih data, bandingkan, isi nilai. Tidak ada rumus atau kode yang diketik. */
export class InsightConditions extends RegistryField {
    static template = "clickerp_insights.Conditions";
    props = useProps({ ...standardFieldProps });

    setup() {
        super.setup();
        useEffect(() => {
            if (this.currentSubject !== this.subject) {
                this.refresh();
            }
        });
    }
    get currentSubject() {
        return this.props.record.data.subject;
    }
    get value() {
        const value = this.props.record.data[this.props.name];
        return value?.groups?.length ? value : EMPTY;
    }
    operators(item) {
        return this.state.operators[this.fact(item.fact)?.family] || [];
    }
    operator(item) {
        return this.operators(item).find((o) => o.op === item.op) || {};
    }
    /** Data angka lain yang sejenis, untuk perbandingan antardata. */
    peers(item) {
        const fact = this.fact(item.fact);
        return this.state.facts.filter((f) => f.family === "numeric" && f.code !== item.fact && (f.type === "money") === (fact?.type === "money"));
    }
    change(edit) {
        const next = JSON.parse(JSON.stringify(this.value));
        edit(next);
        return this.props.record.update({ [this.props.name]: next });
    }
    addGroup() {
        return this.change((v) => v.groups.push({ match: "all", negate: false, items: [] }));
    }
    removeGroup(g) {
        return this.change((v) => {
            v.groups.splice(g, 1);
            if (!v.groups.length) {
                v.groups.push({ match: "all", negate: false, items: [] });
            }
        });
    }
    addItem(g) {
        const fact = this.state.facts[0];
        return this.change((v) => v.groups[g].items.push({ fact: fact.code, op: this.state.operators[fact.family][0].op, value: null }));
    }
    removeItem(g, i) {
        return this.change((v) => v.groups[g].items.splice(i, 1));
    }
    setFact(g, i, code) {
        const fact = this.fact(code);
        return this.change((v) => (v.groups[g].items[i] = { fact: code, op: this.state.operators[fact.family][0].op, value: null }));
    }
    setOp(g, i, op) {
        return this.change((v) => {
            const item = v.groups[g].items[i];
            const family = this.fact(item.fact).family;
            v.groups[g].items[i] = { fact: item.fact, op, value: op === "between" ? [0, 0] : family === "selection" || item.op !== "between" ? item.value ?? null : null };
        });
    }
    setValue(g, i, value) {
        return this.change((v) => (v.groups[g].items[i].value = value));
    }
    setBound(g, i, index, value) {
        return this.change((v) => (v.groups[g].items[i].value[index] = value));
    }
    toggleOption(g, i, key) {
        return this.change((v) => {
            const chosen = v.groups[g].items[i].value || [];
            v.groups[g].items[i].value = chosen.includes(key) ? chosen.filter((k) => k !== key) : [...chosen, key];
        });
    }
    setPeer(g, i, code) {
        return this.change((v) => {
            const { fact, op } = v.groups[g].items[i];
            v.groups[g].items[i] = code ? { fact, op, other: code } : { fact, op, value: null };
        });
    }
}

/** Isian keadaan untuk kasus uji: satu baris per data yang dipakai aturannya. */
export class InsightGiven extends RegistryField {
    static template = "clickerp_insights.Given";
    props = useProps({ ...standardFieldProps });

    get parent() {
        return this.props.record._parentRecord?.data || {};
    }
    get currentSubject() {
        return this.parent.subject;
    }
    get value() {
        return this.props.record.data[this.props.name] || {};
    }
    get rows() {
        const codes = new Set(Object.keys(this.value));
        for (const group of this.parent.conditions?.groups || []) {
            for (const item of group.items) {
                codes.add(item.fact);
                if (item.other) {
                    codes.add(item.other);
                }
            }
        }
        return [...codes].map((code) => this.fact(code)).filter(Boolean);
    }
    set(code, value) {
        return this.props.record.update({ [this.props.name]: { ...this.value, [code]: value } });
    }
}

registry.category("fields").add("insight_conditions", { component: InsightConditions, supportedTypes: ["json"] });
registry.category("fields").add("insight_given", { component: InsightGiven, supportedTypes: ["json"] });
