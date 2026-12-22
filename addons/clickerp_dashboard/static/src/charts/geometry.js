/** Kurva kubik monoton: halus, tetapi tidak pernah melewati nilai titik (tidak ada puncak atau lembah palsu). */
export function smoothPath(points) {
    const n = points.length;
    if (!n) {
        return "";
    }
    if (n === 1) {
        return `M${points[0][0]},${points[0][1]}`;
    }
    const slope = [];
    for (let i = 0; i < n - 1; i++) {
        slope.push((points[i + 1][1] - points[i][1]) / (points[i + 1][0] - points[i][0] || 1));
    }
    const tangent = points.map((_, i) => {
        if (i === 0) {
            return slope[0];
        }
        if (i === n - 1) {
            return slope[n - 2];
        }
        const [a, b] = [slope[i - 1], slope[i]];
        return a * b <= 0 ? 0 : (2 * a * b) / (a + b);
    });
    let path = `M${round(points[0][0])},${round(points[0][1])}`;
    for (let i = 0; i < n - 1; i++) {
        const [x0, y0] = points[i];
        const [x1, y1] = points[i + 1];
        const third = (x1 - x0) / 3;
        path += `C${round(x0 + third)},${round(y0 + tangent[i] * third)} ${round(x1 - third)},${round(y1 - tangent[i + 1] * third)} ${round(x1)},${round(y1)}`;
    }
    return path;
}

export function round(v) {
    return Math.round(v * 100) / 100;
}

/** Angka sumbu yang bulat (1, 2, 2,5, 5 × 10^n) dan selalu memuat nol. */
export function niceScale(min, max, count = 5, integer = false) {
    const low = Math.min(0, min);
    const high = Math.max(0, max) || (low < 0 ? 0 : 1);
    const raw = (high - low) / count;
    const power = Math.pow(10, Math.floor(Math.log10(raw)));
    let step = [1, 2, 2.5, 5, 10].find((m) => m * power >= raw - power * 1e-9) * power;
    if (integer) {
        step = Math.max(1, Math.ceil(step));
    }
    const from = Math.floor(low / step) * step;
    const to = Math.ceil(high / step) * step;
    const ticks = [];
    for (let v = from; v <= to + step / 2; v += step) {
        ticks.push(Math.abs(v) < step / 1e6 ? 0 : v);
    }
    return { from, to, ticks };
}

/** Busur donat dari sudut a ke b (radian, 0 = atas, searah jarum jam). */
export function arcPath(cx, cy, outer, inner, a, b) {
    const at = (r, t) => `${round(cx + r * Math.sin(t))},${round(cy - r * Math.cos(t))}`;
    if (b - a >= Math.PI * 2 - 1e-6) {
        const ring = (r, sweep) => `M${at(r, 0)}A${r},${r} 0 1 ${sweep} ${at(r, Math.PI)}A${r},${r} 0 1 ${sweep} ${at(r, 0)}Z`;
        return ring(outer, 1) + ring(inner, 0);
    }
    const large = b - a > Math.PI ? 1 : 0;
    return `M${at(outer, a)}A${outer},${outer} 0 ${large} 1 ${at(outer, b)}L${at(inner, b)}A${inner},${inner} 0 ${large} 0 ${at(inner, a)}Z`;
}
