(function () {
    "use strict";
    var token = window.SIGN_TOKEN;
    var msg = document.getElementById("msg");

    function show(text, ok) {
        msg.className = "msg " + (ok ? "ok" : "err");
        msg.textContent = text;
    }
    function rpc(path, params) {
        return fetch("/sign/" + token + path, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ jsonrpc: "2.0", method: "call", params: params || {} }),
        })
            .then(function (r) { return r.json(); })
            .then(function (j) {
                if (j.error) { throw new Error((j.error.data && j.error.data.message) || j.error.message); }
                return j.result;
            });
    }

    // --- kanvas tanda tangan
    var drawn = {};
    document.querySelectorAll("canvas[data-item]").forEach(function (canvas) {
        var ctx = canvas.getContext("2d");
        ctx.lineWidth = 2; ctx.lineCap = "round"; ctx.strokeStyle = "#111";
        var down = false;
        function pos(e) {
            var rect = canvas.getBoundingClientRect();
            return { x: (e.clientX - rect.left) * canvas.width / rect.width, y: (e.clientY - rect.top) * canvas.height / rect.height };
        }
        canvas.addEventListener("pointerdown", function (e) {
            down = true; var p = pos(e); ctx.beginPath(); ctx.moveTo(p.x, p.y); canvas.setPointerCapture(e.pointerId);
        });
        canvas.addEventListener("pointermove", function (e) {
            if (!down) { return; } var p = pos(e); ctx.lineTo(p.x, p.y); ctx.stroke(); drawn[canvas.dataset.item] = true;
        });
        ["pointerup", "pointercancel"].forEach(function (n) { canvas.addEventListener(n, function () { down = false; }); });
    });
    document.querySelectorAll("[data-clear]").forEach(function (btn) {
        btn.addEventListener("click", function () {
            var c = document.querySelector('canvas[data-item="' + btn.dataset.clear + '"]');
            c.getContext("2d").clearRect(0, 0, c.width, c.height); delete drawn[btn.dataset.clear];
        });
    });
    function typedImage(text) {
        var c = document.createElement("canvas"); c.width = 420; c.height = 140;
        var ctx = c.getContext("2d"); ctx.fillStyle = "#111"; ctx.font = "italic 56px 'Brush Script MT', cursive, serif";
        ctx.textBaseline = "middle"; ctx.fillText(text, 12, 70, 396);
        return c.toDataURL("image/png");
    }

    function collect() {
        var values = {};
        document.querySelectorAll("[data-item]").forEach(function (el) {
            var id = el.dataset.item, type = el.dataset.type;
            if (el.tagName === "CANVAS") {
                var typed = document.querySelector('[data-typed="' + id + '"]');
                if (drawn[id]) { values[id] = el.toDataURL("image/png"); }
                else if (typed && typed.value.trim()) { values[id] = typedImage(typed.value.trim()); }
            } else if (type === "checkbox") {
                values[id] = el.checked ? "true" : "false";
            } else {
                values[id] = el.value;
            }
        });
        return values;
    }

    // --- tanda tangan tersimpan: hanya di peramban ini, hanya bila penandatangan mencentangnya
    var KEY = "clickerp_sign_saved";
    function saved() {
        try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch { return {}; }
    }
    function store(data) {
        try {
            if (Object.keys(data).length) { localStorage.setItem(KEY, JSON.stringify(data)); } else { localStorage.removeItem(KEY); }
        } catch { /* penyimpanan peramban dimatikan: fitur ini dilewati */ }
    }
    function useSaved(canvas, image) {
        var img = new Image();
        img.onload = function () {
            var ctx = canvas.getContext("2d");
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
            drawn[canvas.dataset.item] = true;
        };
        img.src = image;
    }
    var remember = document.getElementById("remember");
    document.querySelectorAll("canvas[data-item]").forEach(function (canvas) {
        var image = saved()[canvas.dataset.type];
        if (typeof image !== "string" || image.indexOf("data:image/png;base64,") !== 0) { return; }
        var use = document.createElement("button"), drop = document.createElement("button");
        use.type = drop.type = "button"; use.className = drop.className = "secondary";
        use.textContent = "Pakai yang tersimpan"; drop.textContent = "Lupakan yang tersimpan";
        use.addEventListener("click", function () { useSaved(canvas, image); });
        drop.addEventListener("click", function () {
            store({}); document.querySelectorAll("[data-saved]").forEach(function (b) { b.remove(); });
        });
        use.dataset.saved = drop.dataset.saved = "1";
        canvas.after(use, drop);
    });
    function rememberSignatures(values) {
        if (!remember || !remember.checked) { return; }
        var data = saved();
        document.querySelectorAll("canvas[data-item]").forEach(function (c) {
            if (values[c.dataset.item]) { data[c.dataset.type] = values[c.dataset.item]; }
        });
        store(data);
    }

    var submit = document.getElementById("submit");
    if (submit) {
        submit.addEventListener("click", function () {
            submit.disabled = true;
            var values = collect();
            rpc("/submit", { values: values }).then(function (res) {
                if (res.ok) { rememberSignatures(values); document.getElementById("form").innerHTML = '<div class="msg ok">Terima kasih, tanda tangan Anda tersimpan. Salinan dokumen akan dikirim lewat email setelah semua pihak selesai.</div>'; }
                else { show(res.error, false); submit.disabled = false; }
            }).catch(function (e) { show(e.message, false); submit.disabled = false; });
        });
    }
    var decline = document.getElementById("decline");
    if (decline) {
        decline.addEventListener("click", function () {
            var reason = window.prompt("Alasan menolak menandatangani:");
            if (!reason) { return; }
            rpc("/decline", { reason: reason }).then(function (res) {
                if (res.ok) { document.getElementById("form").innerHTML = '<div class="msg err">Anda menolak menandatangani dokumen ini.</div>'; }
                else { show(res.error, false); }
            });
        });
    }
    // --- OTP email
    if (window.SIGN_NEEDS_OTP) {
        var form = document.getElementById("form");
        form.style.display = "none";
        document.getElementById("otp-send").addEventListener("click", function () {
            rpc("/otp/send").then(function () { alert("Kode dikirim ke email Anda."); });
        });
        document.getElementById("otp-check").addEventListener("click", function () {
            rpc("/otp/verify", { code: document.getElementById("otp-code").value }).then(function (res) {
                if (res.ok) { document.getElementById("otp").style.display = "none"; form.style.display = ""; }
                else { alert(res.error); }
            });
        });
    }
})();
