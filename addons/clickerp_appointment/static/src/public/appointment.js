(function () {
    "use strict";
    function rpc(path, params) {
        return fetch(path, {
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
    function el(id) { return document.getElementById(id); }
    function show(text, ok) {
        var msg = el("msg");
        msg.className = "msg " + (ok ? "ok" : "err");
        msg.textContent = text;
    }
    function parseUtc(s) { return new Date(s.replace(" ", "T") + "Z"); }

    // --- halaman pemesanan
    if (window.APPT_ID) {
        var base = "/appointment/" + window.APPT_ID;
        var chosen = null;
        var dateInput = el("date");
        dateInput.min = window.APPT_MIN;
        dateInput.max = window.APPT_MAX;
        function loadSlots() {
            if (!dateInput.value) { return; }
            var guests = el("guests") ? el("guests").value : 1;
            rpc(base + "/slots", { date_from: dateInput.value, days: 1, guests: guests }).then(function (res) {
                var box = el("slots");
                box.innerHTML = "";
                if (!res.ok) { box.textContent = res.error; return; }
                if (!res.slots.length) { box.textContent = "Tidak ada waktu tersedia pada tanggal ini."; return; }
                res.slots.forEach(function (slot) {
                    var d = parseUtc(slot.start);
                    var label = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
                    var targets = res.choose ? slot.assignees : [{ id: null, name: "" }];
                    targets.forEach(function (target) {
                        var b = document.createElement("button");
                        b.type = "button"; b.className = "slot";
                        b.textContent = label + (target.name ? " · " + target.name : "");
                        b.addEventListener("click", function () {
                            box.querySelectorAll("button").forEach(function (x) { x.classList.remove("sel"); });
                            b.classList.add("sel");
                            chosen = { start: slot.start, assignee: target.id };
                            el("chosen").textContent = "Waktu dipilih: " + d.toLocaleString("id-ID", { dateStyle: "full", timeStyle: "short" });
                            el("form").style.display = "";
                        });
                        box.appendChild(b);
                    });
                });
            });
        }
        dateInput.addEventListener("change", loadSlots);
        if (el("guests")) { el("guests").addEventListener("change", loadSlots); }
        el("book").addEventListener("click", function () {
            if (!chosen) { show("Pilih waktu terlebih dahulu.", false); return; }
            var answers = {};
            document.querySelectorAll("[data-q]").forEach(function (q) { answers[q.dataset.q] = q.value; });
            el("book").disabled = true;
            rpc(base + "/book", {
                start: chosen.start, assignee_id: chosen.assignee, name: el("name").value, email: el("email").value,
                phone: el("phone").value, guests: el("guests") ? el("guests").value : 1, answers: answers,
            }).then(function (res) {
                if (res.ok) { window.location = "/appointment/booking/" + res.token; }
                else { show(res.error, false); el("book").disabled = false; }
            }).catch(function (e) { show(e.message, false); el("book").disabled = false; });
        });
    }

    // --- halaman pemesanan (batalkan)
    if (window.BOOKING_TOKEN && el("cancel")) {
        el("cancel").addEventListener("click", function () {
            if (!window.confirm("Batalkan janji temu ini?")) { return; }
            rpc("/appointment/booking/" + window.BOOKING_TOKEN + "/cancel").then(function (res) {
                if (res.ok) { window.location.reload(); } else { show(res.error, false); }
            });
        });
    }
})();
