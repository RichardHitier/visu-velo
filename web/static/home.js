// Home page: sums the season's activities (ACTIVITIES, PERIODS set by
// home.html) for the sports and the period chosen, and draws one bar per
// activity. The choice is remembered in localStorage.

const COLORS = { velo: "#1f3a5f", nage: "#2aa6b8", rando: "#3f8f4f" };
const NOUNS = { velo: "sorties", nage: "séances", rando: "randos" };
const MONTHS = ["janv.", "févr.", "mars", "avr.", "mai", "juin",
                "juil.", "août", "sept.", "oct.", "nov.", "déc."];
const CHOICE_KEY = "home.choice";

// "1:05" for 3900 s
function hhmm(seconds) {
    const minutes = Math.round(seconds / 60);
    return `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, "0")}`;
}

function kmText(km) {
    return km < 10 ? km.toFixed(1).replace(".", ",") : String(Math.round(km));
}

function loadChoice() {
    try {
        const saved = JSON.parse(localStorage.getItem(CHOICE_KEY));
        if (saved && saved.sports.length && PERIODS[saved.period]) return saved;
    } catch {
        // storage blocked or old value: default choice
    }
    return { sports: Object.keys(COLORS), period: "saison" };
}

function saveChoice(choice) {
    try {
        localStorage.setItem(CHOICE_KEY, JSON.stringify(choice));
    } catch {
        // private mode: the choice just isn't remembered
    }
}

// SVG histogram: one bar per activity, its height its time, in date order.
function chartSvg(rows) {
    const W = 360, H = 200, LEFT = 34, BOTTOM = 34, TOP = 10;
    const n = Math.max(rows.length, 1);
    const maxMinutes = Math.max(60, ...rows.map((r) => r.seconds / 60));
    const top = Math.ceil(maxMinutes / 30) * 30;
    const tick = top > 240 ? 60 : 30;
    const step = (W - LEFT - 4) / n;
    const barWidth = Math.min(step * 0.7, 40);
    const plotHeight = H - TOP - BOTTOM;
    let svg = "";
    for (let m = 0; m <= top; m += tick) {
        const y = TOP + plotHeight * (1 - m / top);
        svg += `<line x1="${LEFT}" x2="${W}" y1="${y}" y2="${y}" stroke="#e5e0d3"/>`;
        svg += `<text x="${LEFT - 4}" y="${y + 4}" text-anchor="end" font-size="10" fill="#777">${hhmm(m * 60)}</text>`;
    }
    rows.forEach((row, i) => {
        const x = LEFT + 4 + i * step + (step - barWidth) / 2;
        const h = (plotHeight * row.seconds) / 60 / top;
        const [, month, day] = row.date.split("-");
        svg += `<rect x="${x}" y="${H - BOTTOM - h}" width="${barWidth}" height="${h}" rx="2" fill="${COLORS[row.sport]}"><title>${row.name} · ${hhmm(row.seconds)}</title></rect>`;
        if (rows.length <= 31) {
            svg += `<text x="${x + barWidth / 2}" y="${H - BOTTOM + 14}" text-anchor="middle" font-size="10" fill="#555">${+day}</text>`;
        }
        if (i === 0 || rows[i - 1].date.slice(5, 7) !== month) {
            svg += `<text x="${x + barWidth / 2}" y="${H - BOTTOM + 27}" text-anchor="middle" font-size="10" fill="#999">${MONTHS[month - 1]}</text>`;
        }
    });
    if (!rows.length) {
        svg += `<text x="${W / 2}" y="${H / 2}" text-anchor="middle" fill="#999">aucune activité</text>`;
    }
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Durée de chaque activité">${svg}</svg>`;
}

function show(choice) {
    const start = PERIODS[choice.period].start;
    const rows = ACTIVITIES.filter((r) => choice.sports.includes(r.sport) && r.date >= start);
    const seconds = rows.reduce((total, r) => total + r.seconds, 0);
    const km = rows.reduce((total, r) => total + r.km, 0);
    document.getElementById("count").textContent = rows.length;
    document.getElementById("count-label").textContent =
        choice.sports.length === 1 ? NOUNS[choice.sports[0]] : "activités";
    document.getElementById("time").textContent = hhmm(seconds);
    document.getElementById("km").textContent = kmText(km);
    document.getElementById("caption").textContent = PERIODS[choice.period].caption;
    document.getElementById("chart").innerHTML = chartSvg(rows);
    for (const button of document.querySelectorAll("[data-sport]")) {
        button.classList.toggle("on", choice.sports.includes(button.dataset.sport));
    }
    for (const button of document.querySelectorAll("[data-period]")) {
        button.classList.toggle("on", button.dataset.period === choice.period);
    }
}

const choice = loadChoice();

// Sports switch on and off independently, at least one stays on.
for (const button of document.querySelectorAll("[data-sport]")) {
    button.addEventListener("click", () => {
        const sport = button.dataset.sport;
        if (!choice.sports.includes(sport)) choice.sports.push(sport);
        else if (choice.sports.length > 1) choice.sports.splice(choice.sports.indexOf(sport), 1);
        saveChoice(choice);
        show(choice);
    });
}

for (const button of document.querySelectorAll("[data-period]")) {
    button.addEventListener("click", () => {
        choice.period = button.dataset.period;
        saveChoice(choice);
        show(choice);
    });
}

show(choice);
