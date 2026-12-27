/** Grafik bergambar untuk kartu dashboard.
 *
 * Tiap pembuat menerima `ctx` ({ el, data, currency, open, tip }), menggambar sekali ke `el`, lalu mengembalikan `draw(p)` yang menggerakkannya
 * dari 0 ke 1. Data selalu ditulis lewat textContent, tidak pernah lewat innerHTML. Warna memakai token --ck-*, jadi ikut tema. */
import { deserializeDate, serializeDateTime } from "@web/core/l10n/dates";
import { compact, full, short } from "../format";
import { LAND } from "./archipelago";
import { niceScale, round, smoothPath } from "./geometry";
import { part } from "./motion";

const NS = "http://www.w3.org/2000/svg";
const TAU = Math.PI * 2;
const NUMBER = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 1 });
const color = (n) => `var(--ck-chart-${n})`;
const on = (n) => `var(--ck-on-${n})`;
const text = (n) => NUMBER.format(n);
const share = (value, total) => (total ? `${text((value / total) * 100)}%` : "–");
let ids = 0;

function svg(tag, attrs = {}, ...children) {
    const node = document.createElementNS(NS, tag);
    for (const name in attrs) {
        node.setAttribute(name, attrs[name]);
    }
    node.append(...children);
    return node;
}

function label(value, x, y, attrs = {}) {
    const node = svg("text", { x: round(x), y: round(y), ...attrs });
    node.textContent = value;
    return node;
}

function canvas(el, height) {
    const width = Math.max(120, Math.floor(el.clientWidth));
    const root = svg("svg", { width, height, viewBox: `0 0 ${width} ${height}`, "aria-hidden": "true" });
    el.append(root);
    return [root, width];
}

/** Pembuka dari kiri ke kanan. */
function curtain(root, width, height) {
    const id = `ck-clip-${++ids}`;
    const rect = svg("rect", { x: 0, y: -10, width: 0, height: height + 20 });
    root.append(svg("clipPath", { id }, rect));
    return [`url(#${id})`, (p) => rect.setAttribute("width", width * p)];
}

/** Pecah nama menjadi beberapa baris yang muat di `width` piksel. */
function wrap(name, width, size = 6.4) {
    const lines = [];
    for (const word of name.split(" ")) {
        const last = lines[lines.length - 1];
        if (last !== undefined && (last.length + word.length + 1) * size <= width) {
            lines[lines.length - 1] = `${last} ${word}`;
        } else {
            lines.push(word);
        }
    }
    return lines;
}

/** Tandai unsur sebagai bisa diklik, dengan tetikus maupun papan ketik. */
function clickable(node, name, go, focus = true) {
    node.classList.add("ck-hit");
    node.addEventListener("click", go);
    if (focus) {
        node.setAttribute("tabindex", "0");
        node.setAttribute("role", "button");
        node.setAttribute("aria-label", name);
        node.addEventListener("keydown", (ev) => {
            if (ev.key === "Enter" || ev.key === " ") {
                ev.preventDefault();
                go();
            }
        });
    }
    return node;
}

// ---------------------------------------------------------------- perkiraan pendapatan
function forecast({ el, data, currency, tip }) {
    const H = 250;
    const [root, W] = canvas(el, H);
    const [L, R, T, B] = [48, 12, 22, 24];
    const { actual, now, future } = data;
    const here = actual.length; // letak bulan ini di sumbu waktu
    const months = [...actual, now, ...future.slice(1)];
    const last = months.length - 1;
    const scale = niceScale(Math.min(0, ...actual.map((m) => m.value)), Math.max(...actual.map((m) => m.value), now.value, ...future.map((m) => m.high)), 4);
    const x = (i) => L + ((W - L - R) * i) / Math.max(1, last);
    const y = (v) => H - B - ((v - scale.from) / (scale.to - scale.from)) * (H - B - T);

    for (const tick of scale.ticks) {
        root.append(svg("line", { x1: L, x2: W - R, y1: y(tick), y2: y(tick), class: "ck-grid" }));
        root.append(label((tick < 0 ? "−" : "") + short(tick), L - 8, y(tick) + 4, { "text-anchor": "end" }));
    }
    const every = Math.ceil(months.length / Math.max(2, Math.floor((W - L) / 44)));
    months.forEach((m, i) => i % every === 0 && root.append(label(m.label, x(i), H - 6, { "text-anchor": "middle" })));

    const [clip, reveal] = curtain(root, W, H);
    const group = svg("g", { "clip-path": clip });
    const line = actual.map((m, i) => [x(i), y(m.value)]);
    if (line.length > 1) {
        const id = `ck-fill-${++ids}`;
        root.append(
            svg("defs", {}, svg("linearGradient", { id, x1: 0, x2: 0, y1: 0, y2: 1 },
                svg("stop", { offset: 0, "stop-color": color(1), "stop-opacity": 0.32 }), svg("stop", { offset: 1, "stop-color": color(1), "stop-opacity": 0.02 })))
        );
        const path = smoothPath(line);
        group.append(svg("path", { d: `${path}L${line[line.length - 1][0]},${y(0)}L${line[0][0]},${y(0)}Z`, fill: `url(#${id})` }));
        if (future.length) {
            const from = line[line.length - 1];
            const high = [from, ...future.map((m, i) => [x(here + i), y(m.high)])];
            const low = [from, ...future.map((m, i) => [x(here + i), y(m.low)])].reverse();
            group.append(svg("path", { d: `${smoothPath(high)}${smoothPath(low).replace("M", "L")}Z`, fill: color(5), "fill-opacity": 0.17 }));
            group.append(svg("path", { d: smoothPath([from, ...future.map((m, i) => [x(here + i), y(m.value)])]), class: "ck-stroke", stroke: color(5), "stroke-dasharray": "2 5" }));
        }
        group.append(svg("path", { d: path, class: "ck-stroke", stroke: color(1) }));
    }
    root.append(group);
    root.append(svg("line", { x1: x(here), x2: x(here), y1: T - 4, y2: H - B, class: "ck-now" }));
    root.append(label("Bulan ini", x(here), 12, { "text-anchor": here === last ? "end" : "middle", class: "ck-strong" }));
    const today = svg("circle", { cx: x(here), cy: y(now.value), r: 4.5, fill: color(1), class: "ck-ring" });
    root.append(today);

    const cross = svg("line", { y1: T, y2: H - B, class: "ck-cross", opacity: 0 });
    const dot = svg("circle", { r: 4.5, class: "ck-ring", opacity: 0 });
    root.append(cross, dot);
    const money = (v) => compact(v, "money", currency);
    tip(root, (ev) => {
        const i = Math.max(0, Math.min(last, Math.round(((ev.offsetX - L) / (W - L - R)) * last)));
        const ahead = i >= here ? future[i - here] : null;
        const value = i > here ? ahead.value : months[i].value;
        for (const node of [cross, dot]) {
            node.setAttribute("opacity", 1);
        }
        cross.setAttribute("x1", x(i));
        cross.setAttribute("x2", x(i));
        dot.setAttribute("cx", x(i));
        dot.setAttribute("cy", y(value));
        dot.setAttribute("fill", color(i > here ? 5 : 1));
        const rows = i > here ? [] : [[i === here ? "Sampai hari ini" : "Pendapatan", money(value)]];
        if (ahead) {
            rows.push([i === here ? "Perkiraan sebulan penuh" : "Perkiraan", money(ahead.value)], ["Rentang wajar", `${money(ahead.low)} – ${money(ahead.high)}`]);
        }
        return [months[i].title, rows];
    }, () => [cross, dot].forEach((node) => node.setAttribute("opacity", 0)));
    return (p) => {
        reveal(part(p, 0, 0.95));
        today.setAttribute("opacity", part(p, 0.5, 0.7));
    };
}

// ---------------------------------------------------------------- target setahun
function target({ el, data, currency, tip, open }) {
    const H = 200;
    const [root, W] = canvas(el, H);
    const [cx, cy, r] = [W / 2, 116, 84];
    const [from, to] = [(-220 * Math.PI) / 180, (40 * Math.PI) / 180];
    const at = (angle, radius) => [round(cx + radius * Math.cos(angle)), round(cy + radius * Math.sin(angle))];
    const arc = (a, b) => `M${at(a, r)}A${r},${r} 0 ${b - a > Math.PI ? 1 : 0} 1 ${at(b, r)}`;
    const goal = Math.min(100, Math.max(0, data.percent)) / 100;
    const TICKS = 44;
    for (let i = 0; i <= TICKS; i++) {
        const angle = from + ((to - from) * i) / TICKS;
        const [a, b] = [at(angle, r + 12), at(angle, r + 17)];
        root.append(svg("line", { x1: a[0], y1: a[1], x2: b[0], y2: b[1], stroke: i / TICKS <= data.elapsed / 100 ? color("compare") : "var(--ck-track)", "stroke-width": 1.6, "stroke-linecap": "round" }));
    }
    const wide = { fill: "none", "stroke-width": 13, "stroke-linecap": "round" };
    root.append(svg("path", { ...wide, d: arc(from, to), stroke: "var(--ck-track)" }));
    const done = svg("path", { ...wide, stroke: color(1) });
    const tipDot = svg("circle", { r: 4, fill: "#fff" });
    const big = label("", cx, cy + 6, { "text-anchor": "middle", class: "ck-big" });
    root.append(done, tipDot, big, label(`dari ${compact(data.target, "money", currency)}`, cx, cy + 26, { "text-anchor": "middle" }));
    tip(root, () => [`Target ${data.year}`, [["Tercapai", full(data.value, "money", currency)], ["Target", full(data.target, "money", currency)], ["Tahun sudah berjalan", `${data.elapsed}%`]]]);
    clickable(root, `Tercapai ${text(data.percent)}% dari target ${data.year}. Buka laporannya`, () => open(data.action));
    root.removeAttribute("aria-hidden");
    return (p) => {
        const q = part(p, 0.05, 0.9);
        const angle = from + (to - from) * Math.max(goal * q, 0.004);
        done.setAttribute("d", arc(from, angle));
        const [x, y] = at(angle, r);
        tipDot.setAttribute("cx", x);
        tipDot.setAttribute("cy", y);
        big.textContent = `${p >= 1 ? text(data.percent) : Math.round(data.percent * q)}%`;
    };
}

// ---------------------------------------------------------------- komposisi (kotak sebanding nilainya)
function composition({ el, data, currency, tip, open }) {
    const H = 236;
    const [root, W] = canvas(el, H);
    const boxes = [];
    const place = (items, x, y, w, h) => {
        if (items.length === 1) {
            boxes.push([items[0], x, y, w, h]);
            return;
        }
        const total = items.reduce((sum, item) => sum + item.value, 0);
        let count = 1;
        let sum = items[0].value;
        while (count < items.length - 1 && sum / total < 0.42) {
            sum += items[count++].value;
        }
        const ratio = sum / total;
        if (w > h * 1.2) {
            place(items.slice(0, count), x, y, w * ratio, h);
            place(items.slice(count), x + w * ratio, y, w * (1 - ratio), h);
        } else {
            place(items.slice(0, count), x, y, w, h * ratio);
            place(items.slice(count), x, y + h * ratio, w, h * (1 - ratio));
        }
    };
    const items = data.items.map((item, i) => ({ ...item, tone: item.other ? "other" : (i % 5) + 1 }));
    place(items, 0, 0, W, H);
    const unnamed = [];
    const groups = boxes.map(([item, x, y, w, h]) => {
        const group = svg("g");
        const fill = item.other ? "var(--ck-text)" : on(item.tone);
        group.append(svg("rect", { x: x + 2, y: y + 2, width: Math.max(1, w - 4), height: Math.max(1, h - 4), rx: Math.min(9, w / 4, h / 4), fill: color(item.tone) }));
        const lines = wrap(item.label, w - 22, 6.7);
        const widest = Math.max(...lines.map((l) => l.length * 6.7));
        if (widest <= w - 16 && lines.length * 14 + 26 <= h) {
            lines.forEach((l, i) => group.append(label(l, x + 11, y + 20 + i * 14, { class: "ck-strong", style: `fill:${fill}` })));
            group.append(label(`${text(item.share)}%`, x + 11, y + 21 + lines.length * 14, { style: `fill:${fill}` }));
        } else {
            unnamed.push(item);
        }
        group.style.transformOrigin = `${x + w / 2}px ${y + h / 2}px`;
        tip(group, () => [item.label, [[data.label || "Nilai", full(item.value, data.kind, currency)], ["Bagian", `${text(item.share)}%`]]]);
        if (item.action) {
            clickable(group, `${item.label}: ${text(item.share)}%. Buka rinciannya`, () => open(item.action));
        }
        root.append(group);
        return group;
    });
    root.removeAttribute("aria-hidden");
    if (unnamed.length) {
        // kotak yang terlalu kecil untuk tulisannya tetap punya nama di bawah gambar
        const legend = document.createElement("div");
        legend.className = "ck-visual-legend";
        for (const item of unnamed) {
            const row = document.createElement("span");
            const key = document.createElement("i");
            key.style.background = color(item.tone);
            row.append(key, `${item.label} ${text(item.share)}%`);
            legend.append(row);
        }
        el.append(legend);
    }
    return (p) =>
        groups.forEach((group, i) => {
            const q = part(p, 0.08 * i, 0.08 * i + 0.5);
            group.style.opacity = q;
            group.style.transform = q < 1 ? `scale(${0.75 + 0.25 * q})` : "";
        });
}

// ---------------------------------------------------------------- corong
const FUNNEL_TONES = [1, 4, 2, 3, 5];

function funnel({ el, data, tip, open }) {
    const steps = data.steps;
    const row = 54;
    const H = steps.length * row;
    const [root, W] = canvas(el, H);
    const top = Math.max(...steps.map((s) => s.value), 1);
    const [mid, reach] = [W * 0.53, W * 0.2];
    const half = (v) => 7 + (reach * v) / top;
    const rows = steps.map((step, i) => {
        const a = half(step.value);
        const b = half(steps[Math.min(steps.length - 1, i + 1)].value) * 0.5 + a * 0.5;
        const y = i * row + 3;
        const h = row - 6;
        const shape = svg("path", {
            d: `M${mid - a + 5},${y}H${mid + a - 5}Q${mid + a},${y} ${mid + a - 1},${y + 5}L${mid + b + 1},${y + h - 5}Q${mid + b},${y + h} ${mid + b - 5},${y + h}` +
                `H${mid - b + 5}Q${mid - b},${y + h} ${mid - b - 1},${y + h - 5}L${mid - a + 1},${y + 5}Q${mid - a},${y} ${mid - a + 5},${y}Z`,
            fill: color(FUNNEL_TONES[i]),
        });
        shape.style.transformOrigin = `${mid}px ${y}px`;
        const lines = wrap(step.label, mid - reach - 18);
        lines.forEach((l, j) => root.append(label(l, 0, y + h / 2 + 4 + (j - (lines.length - 1) / 2) * 13, { class: "ck-strong" })));
        const count = label("", W, y + h / 2 - 1, { "text-anchor": "end", class: "ck-strong ck-mid" });
        const before = i ? steps[i - 1].value : 0;
        root.append(shape, count, label(i ? (before ? `${Math.round((step.value / before) * 100)}% lanjut` : "–") : "mulai", W, y + h / 2 + 13, { "text-anchor": "end" }));
        tip(shape, () => [step.label, [["Jumlah", text(step.value)], ["Dari yang masuk", share(step.value, steps[0].value)], ...(step.note ? [["Nilai", step.note]] : [])]]);
        if (step.action) {
            clickable(shape, `${step.label}: ${text(step.value)}. Buka daftarnya`, () => open(step.action));
        }
        return [shape, count, step.value];
    });
    root.removeAttribute("aria-hidden");
    return (p) =>
        rows.forEach(([shape, count, value], i) => {
            const q = part(p, 0.13 * i, 0.13 * i + 0.42);
            shape.style.transform = q < 1 ? `scale(${0.3 + 0.7 * q},${q})` : "";
            shape.style.opacity = q;
            count.textContent = text(Math.round(value * q));
        });
}

// ---------------------------------------------------------------- peta pengiriman
function map({ el, data, tip, open }) {
    const H = Math.round(Math.min(286, Math.max(150, el.clientWidth * 0.41)));
    const [root, W] = canvas(el, H);
    const k = Math.min(W / 47.5, H / 18.6);
    const [ox, oy] = [(W - 47 * k) / 2, (H - 17.6 * k) / 2];
    const x = (lon) => ox + (lon - 94.5) * k;
    const y = (lat) => oy + (6.4 - lat) * k;
    const land = svg("g", { class: "ck-land" });
    for (const [lat, row] of LAND) {
        for (const lon of row) {
            land.append(svg("circle", { cx: round(x(lon)), cy: round(y(lat)), r: round(k * 0.17) }));
        }
    }
    root.append(land);
    const top = data.items[0]?.value || 1;
    const home = data.origin && [x(data.origin.lon), y(data.origin.lat)];
    const arcs = svg("g");
    const dots = svg("g");
    root.append(arcs, dots);
    const marks = data.items.map((item) => {
        const [px, py] = [x(item.lon), y(item.lat)];
        let path = null;
        if (home && item.name !== data.origin.name) {
            const bend = Math.min(home[1], py) - Math.hypot(px - home[0], py - home[1]) * 0.28;
            path = svg("path", { d: `M${home.map(round)}Q${round((home[0] + px) / 2)},${round(bend)} ${round(px)},${round(py)}`, class: "ck-arc", stroke: color(1), pathLength: 1, "stroke-dasharray": "1 1" });
            arcs.append(path);
        }
        const radius = 3.5 + 11 * Math.sqrt(item.value / top);
        const circle = svg("circle", { cx: px, cy: py, r: radius, fill: color(1), "fill-opacity": 0.86, class: "ck-ring" });
        tip(circle, () => [item.name, [["Pengiriman", text(item.value)], ["Bagian", `${text(item.share)}%`]]]);
        clickable(circle, `${item.name}: ${text(item.value)} pengiriman. Buka daftarnya`, () => open(item.action), false);
        dots.append(circle);
        return { item, path, circle, radius, x: px, y: py };
    });
    // yang kecil di atas yang besar, supaya tetap bisa ditunjuk
    [...marks].reverse().forEach((m) => dots.prepend(m.circle));
    if (home) {
        root.append(svg("path", { d: `M${home[0] - 4},${home[1]}l4,-5l4,5v4h-8z`, class: "ck-home" }));
    }

    // nama provinsi teratas, sejauh ada tempat yang tidak menabrak nama atau lingkaran lain
    const taken = marks.slice(0, 8).map((m) => [m.x - m.radius, m.y - m.radius, m.x + m.radius, m.y + m.radius]);
    const labels = [];
    for (const m of marks) {
        if (labels.length >= (W > 560 ? 9 : 4)) {
            break;
        }
        const words = `${m.item.name} ${text(m.item.value)}`;
        const w = words.length * 6.4;
        const gap = m.radius + 5;
        const spots = [[m.x + gap, m.y + 4, "start"], [m.x - gap, m.y + 4, "end"], [m.x, m.y - gap, "middle"], [m.x, m.y + gap + 9, "middle"], [m.x - gap * 0.7, m.y + gap + 6, "end"], [m.x + gap * 0.7, m.y - gap, "start"]];
        for (const [tx, ty, anchor] of spots) {
            const left = anchor === "start" ? tx : anchor === "end" ? tx - w : tx - w / 2;
            const box = [left - 2, ty - 11, left + w + 2, ty + 3];
            const own = taken[marks.indexOf(m)];
            if (box[0] >= 0 && box[2] <= W && box[1] >= 0 && box[3] <= H && !taken.some((t) => t !== own && box[0] < t[2] && box[2] > t[0] && box[1] < t[3] && box[3] > t[1])) {
                const node = label(words, tx, ty, { "text-anchor": anchor, class: "ck-strong ck-halo" });
                root.append(node);
                labels.push(node);
                taken.push(box);
                break;
            }
        }
    }
    const each = 0.3 / Math.max(1, marks.length);
    return (p) => {
        marks.forEach((m, i) => {
            m.path?.setAttribute("stroke-dashoffset", 1 - part(p, 0.05 + each * i, 0.6 + each * i));
            m.circle.setAttribute("r", round(m.radius * part(p, 0.3 + each * i, 0.62 + each * i)));
        });
        labels.forEach((node) => node.setAttribute("opacity", part(p, 0.75, 1)));
    };
}

// ---------------------------------------------------------------- kalender setahun
function calendar({ el, data, tip, open }) {
    const L = 30;
    const weeks = Math.ceil(data.days.length / 7);
    const W0 = Math.max(120, el.clientWidth);
    const cell = (W0 - L) / weeks;
    const floor = cell * 7 + 20;
    const H = Math.round(floor + 70);
    const [root] = canvas(el, H);
    const start = deserializeDate(data.start);
    // batas pekat menurut kuartil hari yang ada pesanannya, supaya satu hari luar biasa tidak memucatkan hari lain
    const busy = data.days.filter(Boolean).sort((a, b) => a - b);
    const limits = [0.25, 0.5, 0.75].map((q) => busy[Math.floor(q * (busy.length - 1))]);
    const level = (n) => (n ? 1 + limits.filter((limit) => n > limit).length : 0);
    const place = (date) => L + (date.diff(start, "days").days / 7) * cell;

    ["Sen", "Rab", "Jum"].forEach((day, i) => root.append(label(day, 0, 20 + cell * (i * 2 + 0.78))));
    const columns = [];
    data.days.forEach((count, i) => {
        const w = Math.floor(i / 7);
        columns[w] ||= root.appendChild(svg("g"));
        const rect = svg("rect", { x: round(L + w * cell + 1), y: round(17 + (i % 7) * cell + 1), width: round(cell - 2), height: round(cell - 2), rx: round(Math.min(4, cell * 0.27)), fill: `var(--ck-heat-${level(count)})` });
        const day = start.plus({ days: i });
        tip(rect, () => [day.setLocale("id").toFormat("cccc, d LLLL yyyy"), [["Pesanan", text(count)]]]);
        if (count) {
            const domain = [...data.domain, ["date_order", ">=", serializeDateTime(day)], ["date_order", "<", serializeDateTime(day.plus({ days: 1 }))]];
            clickable(rect, "", () => open({ ...data.action, name: `Pesanan ${day.setLocale("id").toFormat("d LLLL yyyy")}`, domain }), false);
        }
        columns[w].append(rect);
    });
    const top = Math.max(...data.months.map((m) => m.value), 1);
    const end = start.plus({ days: data.days.length });
    const bars = data.months.map((month, i) => {
        const first = end.minus({ days: 1 }).startOf("month").minus({ months: 11 - i });
        const [a, b] = [place(first), Math.min(W0, place(first.plus({ months: 1 })))];
        root.append(label(month.label, a + 2, 11));
        const rect = svg("rect", { x: round(a + 1), width: round(Math.max(2, b - a - 3)), rx: 4, fill: color(1) });
        const value = label(text(month.value), (a + b) / 2 - 0.5, 0, { "text-anchor": "middle" });
        tip(rect, () => [month.title, [["Pesanan", text(month.value)]]]);
        root.append(rect, ...(b - a > 20 ? [value] : []));
        return [rect, value, (month.value / top) * 42];
    });
    return (p) => {
        columns.forEach((column, w) => column.setAttribute("opacity", part(p, (w / weeks) * 0.75, (w / weeks) * 0.75 + 0.2)));
        bars.forEach(([rect, value, height], i) => {
            const q = part(p, 0.1 + i * 0.045, 0.5 + i * 0.045);
            const y = H - Math.max(1, height * q);
            rect.setAttribute("y", round(y));
            rect.setAttribute("height", round(H - y));
            value.setAttribute("y", round(y - 5));
            value.setAttribute("opacity", q);
        });
    };
}

// ---------------------------------------------------------------- jam ramai
const hourTone = (i) => (i >= 5 && i < 11 ? 2 : i >= 11 && i < 15 ? 1 : i >= 15 && i < 19 ? 3 : 4);
const clock = (i) => `${String(i).padStart(2, "0")}.00`;

function hours({ el, data, tip }) {
    const H = 212;
    const [root, W] = canvas(el, H);
    const [cx, cy, r] = [W / 2, H / 2, 58];
    const top = Math.max(...data.hours, 1);
    const angle = (i) => (i / 24 - 0.25) * TAU;
    const spokes = data.hours.map((count, i) => {
        const a = angle(i);
        const line = svg("line", { x1: round(cx + r * Math.cos(a)), y1: round(cy + r * Math.sin(a)), stroke: count ? color(hourTone(i)) : "var(--ck-track)", "stroke-width": 8, "stroke-linecap": "round" });
        tip(line, () => [`Pukul ${clock(i)} – ${clock((i + 1) % 24)}`, [["Pesanan", text(count)], ["Bagian", share(count, data.total)]]]);
        root.append(line);
        return [line, a, 4 + (count / top) * 32];
    });
    for (const i of [0, 6, 12, 18]) {
        root.append(label(String(i).padStart(2, "0"), cx + (r - 15) * Math.cos(angle(i)), cy + (r - 15) * Math.sin(angle(i)) + 4, { "text-anchor": "middle" }));
    }
    root.append(label(clock(data.peak), cx, cy - 1, { "text-anchor": "middle", class: "ck-strong ck-mid" }), label("tersibuk", cx, cy + 13, { "text-anchor": "middle" }));
    return (p) =>
        spokes.forEach(([line, a, length], i) => {
            const q = part(p, (i / 24) * 0.55, (i / 24) * 0.55 + 0.4);
            line.setAttribute("x2", round(cx + (r + length * q) * Math.cos(a)));
            line.setAttribute("y2", round(cy + (r + length * q) * Math.sin(a)));
            line.setAttribute("opacity", q > 0 ? 1 : 0);
        });
}

// ---------------------------------------------------------------- alur barang
const FLOW_TONES = { Impor: 4, "Pemasok lokal": 2, "Produksi sendiri": 5, "Retur pelanggan": 3, "Retur ke pemasok": 3 };
const sum = (values) => values.reduce((a, b) => a + b, 0);

function flow({ el, data, tip }) {
    const { left, mid, right, into, out } = data;
    const width = Math.max(120, Math.floor(el.clientWidth));
    const side = Math.max(76, Math.min(140, width * 0.24));
    const column = (names, values, room) => names.map((name, i) => ({ name, value: values[i], lines: wrap(name, room) }));
    const nodes = [
        column(left, into.map(sum), side - 10),
        column(mid, mid.map((_, j) => Math.max(sum(into.map((row) => row[j])), sum(out[j]))), 110),
        column(right, right.map((_, j) => sum(out.map((row) => row[j]))), side - 10),
    ];
    const slot = (node, k) => Math.max(node.value * k, node.lines.length * 13 + 17);
    const tall = (k) => Math.max(...nodes.map((col) => sum(col.map((n) => slot(n, k))) + (col.length - 1) * 10));
    const H = Math.max(320, Math.ceil(tall(0)) + 8);
    let k = H / Math.max(1, ...nodes.map((col) => sum(col.map((n) => n.value))));
    while (tall(k) > H - 6 && k > 1e-6) {
        k *= 0.96;
    }
    const [root, W] = canvas(el, H);
    const xs = [side, W / 2 - 5, W - side - 10];
    for (const col of nodes) {
        let y = (H - sum(col.map((n) => slot(n, k))) - (col.length - 1) * 10) / 2;
        for (const node of col) {
            node.size = node.value * k;
            node.y = y + (slot(node, k) - node.size) / 2;
            y += slot(node, k) + 10;
        }
    }
    const [clip, reveal] = curtain(root, W, H);
    const group = svg("g", { "clip-path": clip });
    root.append(group);
    const tones = [left.map((name) => FLOW_TONES[name] || "other"), mid.map((_, i) => [1, 5, 2, "other"][i]), right.map((name) => FLOW_TONES[name] || 1)];
    const ribbons = (matrix, from, to, x1, x2, tone) => {
        const used = to.map((n) => n.y);
        matrix.forEach((row, i) => {
            let y = from[i].y;
            row.forEach((count, j) => {
                if (!count) {
                    return;
                }
                const h = Math.max(1, count * k);
                const m = (x1 + x2) / 2;
                const y2 = used[j];
                const path = svg("path", { d: `M${x1},${round(y)}C${m},${round(y)} ${m},${round(y2)} ${x2},${round(y2)}V${round(y2 + h)}C${m},${round(y2 + h)} ${m},${round(y + h)} ${x1},${round(y + h)}Z`, fill: color(tone(i, j)), class: "ck-ribbon" });
                tip(path, () => [`${from[i].name} → ${to[j].name}`, [["Transfer", text(count)], [`Bagian dari ${from[i].name}`, share(count, from[i].value)]]]);
                group.append(path);
                y += count * k;
                used[j] += count * k;
            });
        });
    };
    ribbons(into, nodes[0], nodes[1], xs[0] + 10, xs[1], (i) => tones[0][i]);
    ribbons(out, nodes[1], nodes[2], xs[1] + 10, xs[2], (i, j) => (tones[2][j] === 1 ? tones[1][i] : tones[2][j]));
    nodes.forEach((col, c) =>
        col.forEach((node, i) => {
            group.append(svg("rect", { x: xs[c], y: round(node.y), width: 10, height: round(Math.max(3, node.size)), rx: 3, fill: color(tones[c][i]) }));
            const [x, anchor] = c === 0 ? [xs[0] - 8, "end"] : [xs[c] + 17, "start"];
            const middle = node.y + node.size / 2 + 4 - (node.lines.length * 13) / 2;
            node.lines.forEach((l, j) => root.append(label(l, x, middle + j * 13, { "text-anchor": anchor, class: "ck-strong ck-halo" })));
            root.append(label(text(node.value), x, middle + node.lines.length * 13, { "text-anchor": anchor, class: "ck-halo" }));
        })
    );
    return (p) => reveal(part(p, 0, 0.95));
}

// ---------------------------------------------------------------- nilai tim
function radar({ el, data, tip }) {
    const H = 250;
    const [root, W] = canvas(el, H);
    const n = data.axes.length;
    const [cx, cy, r] = [W / 2, H / 2 + (n % 2 ? 8 : 0), Math.min(86, W / 2 - 46)];
    const at = (i, q) => {
        const a = (i / n - 0.25) * TAU;
        return [round(cx + r * q * Math.cos(a)), round(cy + r * q * Math.sin(a))];
    };
    const ring = (values, q = 1) => values.map((v, i) => at(i, (v / 100) * q)).join(" ");
    for (const q of [25, 50, 75, 100]) {
        root.append(svg("polygon", { points: ring(data.axes.map(() => q)), fill: "none", class: "ck-grid" }));
    }
    data.axes.forEach((name, i) => {
        const [x, y] = at(i, 1);
        root.append(svg("line", { x1: cx, y1: cy, x2: x, y2: y, class: "ck-grid" }));
        const [tx, ty] = at(i, 1.14);
        const anchor = Math.abs(tx - cx) < 8 ? "middle" : tx > cx ? "start" : "end";
        const room = W / 2 - Math.abs(tx - cx) - 2;
        const lines = anchor === "middle" ? [name] : wrap(name, room);
        const over = Math.max(...lines.map((l) => l.length * 6.7)) - room; // kata yang tidak muat digeser ke dalam dan dinaikkan dari titiknya
        const shift = anchor !== "middle" && over > 0 ? [anchor === "start" ? -over : over, ty < cy + r / 2 ? -14 : 14] : [0, anchor === "middle" ? (ty < cy ? -2 : 6) : 0];
        lines.forEach((l, j) => root.append(label(l, tx + shift[0], ty + 4 + shift[1] + (j - (lines.length - 1) / 2) * 12, { "text-anchor": anchor })));
    });
    const before = data.previous.length ? svg("polygon", { fill: "none", stroke: color(3), "stroke-width": 2, "stroke-linejoin": "round" }) : null;
    const area = svg("polygon", { fill: color(1), "fill-opacity": 0.24, stroke: color(1), "stroke-width": 2.2, "stroke-linejoin": "round" });
    root.append(area, ...(before ? [before] : []));
    const dots = data.current.map((value, i) => {
        const dot = svg("circle", { r: 4.5, fill: color(1), class: "ck-ring" });
        const rows = [[data.labels[0], text(value)]];
        if (before) {
            rows.push([data.labels[1], text(data.previous[i])]);
        }
        tip(dot, () => [data.axes[i], rows]);
        root.append(dot);
        return dot;
    });
    return (p) => {
        const q = part(p, 0.1, 0.85);
        area.setAttribute("points", ring(data.current, q));
        before?.setAttribute("points", ring(data.previous, q));
        dots.forEach((dot, i) => {
            const [x, y] = at(i, (data.current[i] / 100) * q);
            dot.setAttribute("cx", x);
            dot.setAttribute("cy", y);
        });
    };
}

// ---------------------------------------------------------------- daftar jenis
const money = (v, currency) => full(v, "money", currency);

/** Per kode kartu: pembuat gambar, keterangan di bawah judul, legenda [nama, warna], isi tabel, dan apakah gambarnya di wadah cekung. */
export const VISUALS = {
    forecast: {
        build: forecast,
        well: true,
        sub: (d) => (d.future.length ? "Bulan-bulan lalu dan perkiraan 6 bulan ke depan" : d.note),
        legend: (d) => [["Nyata", 1], ...(d.future.length ? [["Perkiraan", 5]] : [])],
        table: (d, c) => [
            ["Bulan", "Pendapatan"],
            ...d.actual.map((m) => [m.title, money(m.value, c)]),
            [`${d.now.title} (sampai hari ini)`, money(d.now.value, c)],
            ...d.future.map((m) => [`${m.title} (perkiraan)`, money(m.value, c)]),
        ],
    },
    sales_target: {
        build: target,
        sub: (d) => `${d.scope}, penjualan bersih ${d.year}`,
        facts: (d, c) => [
            [d.value >= d.target ? "Melebihi target" : "Kurang", compact(Math.abs(d.target - d.value), "money", c)],
            ["Tahun berjalan", `${d.elapsed}%`],
        ],
        table: (d, c) => [["", "Nilai"], ["Tercapai", money(d.value, c)], ["Target", money(d.target, c)], ["Persentase", `${text(d.percent)}%`], ["Tahun sudah berjalan", `${d.elapsed}%`]],
    },
    split: {
        build: composition,
        sub: (d, period) => period,
        table: (d, c) => [["Kelompok", "Nilai", "Bagian"], ...d.items.map((i) => [i.label, full(i.value, d.kind, c), `${text(i.share)}%`])],
    },
    funnel: {
        build: funnel,
        sub: (d, period) => `Yang masuk: ${period}`,
        table: (d) => [["Tahap", "Jumlah", "Dari yang masuk"], ...d.steps.map((s) => [s.label, text(s.value), share(s.value, d.steps[0].value)])],
    },
    provinces: {
        build: map,
        well: true,
        sub: (d, period) => `${text(d.total)} pengiriman, ${period}`,
        table: (d) => [["Provinsi", "Pengiriman", "Bagian"], ...d.items.map((i) => [i.name, text(i.value), `${text(i.share)}%`]), ...(d.other ? [["Tanpa provinsi Indonesia", text(d.other), share(d.other, d.total)]] : [])],
    },
    order_calendar: {
        build: calendar,
        sub: () => "Kotak: satu hari, makin pekat makin ramai. Batang: jumlah sebulan",
        facts: (d) => [["12 bulan", `${text(d.total)} pesanan`], ["Hari tersibuk", `${text(d.busiest)} pesanan`], ["Rata-rata hari kerja", text(d.average)]],
        heat: true,
        table: (d) => [["Bulan", "Pesanan"], ...d.months.map((m) => [m.title, text(m.value)])],
    },
    order_hours: {
        build: hours,
        sub: (d, period) => `Pesanan per jam, ${period}`,
        legend: () => [["Pagi", 2], ["Siang", 1], ["Sore", 3], ["Malam", 4]],
        table: (d) => [["Jam", "Pesanan"], ...d.hours.map((n, i) => [clock(i), text(n)])],
    },
    goods_flow: {
        build: flow,
        well: true,
        sub: (d, period) => `Jumlah transfer selesai, ${period}`,
        table: (d) => [
            ["Dari → ke", "Transfer"],
            ...d.into.flatMap((row, i) => row.map((n, j) => [`${d.left[i]} → ${d.mid[j]}`, n])),
            ...d.out.flatMap((row, i) => row.map((n, j) => [`${d.mid[i]} → ${d.right[j]}`, n])),
        ].filter((row, i) => !i || row[1]).map((row, i) => (i ? [row[0], text(row[1])] : row)),
    },
    team_scores: {
        build: radar,
        sub: (d) => `${d.name}, skala 100`,
        legend: (d) => [[d.labels[0], 1], ...(d.previous.length ? [[d.labels[1], 3]] : [])],
        table: (d) => [["Ukuran", d.labels[0], ...(d.previous.length ? [d.labels[1]] : [])], ...d.axes.map((name, i) => [name, text(d.current[i]), ...(d.previous.length ? [text(d.previous[i])] : [])])],
    },
};
