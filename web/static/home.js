// Home page: sums the season's activities (ACTIVITIES, PERIODS set by
// home.html) for the sports and the period chosen, and draws their times
// on a day-by-day axis. The choice is remembered in localStorage.

const COLORS = { velo: "#1f3a5f", nage: "#2aa6b8", rando: "#3f8f4f" };
const NOUNS = { velo: "sorties", nage: "séances", rando: "randos" };
const MONTHS = ["janv.", "févr.", "mars", "avr.", "mai", "juin",
                "juil.", "août", "sept.", "oct.", "nov.", "déc."];
const CHOICE_KEY = "home.choice";
const TOP_MINUTES = 4 * 60; // same time axis for every period; longer bars are cut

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

// Day number of an ISO date, in UTC so that DST changes don't shift days.
function dayNumber(iso) {
    const [y, m, d] = iso.split("-").map(Number);
    return Date.UTC(y, m - 1, d) / 86400000;
}

// SVG histogram on a time axis from start to end (ISO dates): one slot per
// day, bar height = activity time (axis 0 to 4 h), activities of the same day side by side.
// Axis: each day named for a week; a tick per day and the Mondays named
// for a month; month names for longer periods; a line before each Monday
// beyond a week.
function chartSvg(rows, start, end) {
    const W = 360, H = 200, LEFT = 34, BOTTOM = 34, TOP = 10;
    const first = dayNumber(start);
    const days = dayNumber(end) - first + 1;
    const top = TOP_MINUTES, tick = 60;
    const plotLeft = LEFT + 4;
    const slot = (W - plotLeft) / days;
    const dayWidth = Math.max(Math.min(slot * 0.8, 40), 1.5);
    const plotHeight = H - TOP - BOTTOM;
    const base = H - BOTTOM;
    let svg = "";
    for (let m = 0; m <= top; m += tick) {
        const y = TOP + plotHeight * (1 - m / top);
        svg += `<line x1="${LEFT}" x2="${W}" y1="${y}" y2="${y}" stroke="#e5e0d3"/>`;
        svg += `<text x="${LEFT - 4}" y="${y + 4}" text-anchor="end" font-size="10" fill="#777">${hhmm(m * 60)}</text>`;
    }
    let monthShown = false; // month name under the first day label only
    for (let i = 0; i < days; i++) {
        const date = new Date((first + i) * 86400000);
        const day = date.getUTCDate(), month = date.getUTCMonth();
        const left = plotLeft + i * slot, middle = left + slot / 2;
        if (days > 7 && date.getUTCDay() === 1 && i > 0) {
            svg += `<line x1="${left}" x2="${left}" y1="${TOP}" y2="${base}" stroke="#eee9dc"/>`;
        }
        if (days > 7 && days <= 31) {
            svg += `<line x1="${middle}" x2="${middle}" y1="${base}" y2="${base + 4}" stroke="#bbb"/>`;
        }
        if (days <= 7 || (days <= 31 && date.getUTCDay() === 1)) {
            svg += `<text x="${middle}" y="${base + 15}" text-anchor="middle" font-size="10" fill="#555">${day}</text>`;
            if (!monthShown) {
                monthShown = true;
                svg += `<text x="${middle}" y="${base + 28}" text-anchor="middle" font-size="10" fill="#999">${MONTHS[month]}</text>`;
            }
        } else if (days > 31 && day === 1) {
            svg += `<line x1="${left}" x2="${left}" y1="${base}" y2="${base + 5}" stroke="#bbb"/>`;
            svg += `<text x="${left + 3}" y="${base + 16}" font-size="10" fill="#555">${MONTHS[month]}</text>`;
        }
    }
    const byDay = new Map();
    for (const row of rows) {
        if (!byDay.has(row.date)) byDay.set(row.date, []);
        byDay.get(row.date).push(row);
    }
    for (const [date, dayRows] of byDay) {
        const i = dayNumber(date) - first;
        const width = dayWidth / dayRows.length;
        dayRows.forEach((row, j) => {
            const x = plotLeft + i * slot + (slot - dayWidth) / 2 + j * width;
            const h = (plotHeight * Math.min(row.seconds / 60, top)) / top;
            svg += `<rect x="${x}" y="${base - h}" width="${width}" height="${h}" rx="${Math.min(2, width / 4)}" fill="${COLORS[row.sport]}"><title>${row.name} · ${hhmm(row.seconds)}</title></rect>`;
        });
    }
    svg += `<line x1="${plotLeft}" x2="${W}" y1="${base}" y2="${base}" stroke="#ccc"/>`;
    if (!rows.length) {
        svg += `<text x="${W / 2}" y="${H / 2}" text-anchor="middle" fill="#999">aucune activité</text>`;
    }
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Durée des activités, jour par jour">${svg}</svg>`;
}

function show(choice) {
    const { start, end } = PERIODS[choice.period];
    const rows = ACTIVITIES.filter(
        (r) => choice.sports.includes(r.sport) && r.date >= start && r.date <= end,
    );
    const seconds = rows.reduce((total, r) => total + r.seconds, 0);
    const km = rows.reduce((total, r) => total + r.km, 0);
    document.getElementById("count").textContent = rows.length;
    document.getElementById("count-label").textContent =
        choice.sports.length === 1 ? NOUNS[choice.sports[0]] : "activités";
    document.getElementById("time").textContent = hhmm(seconds);
    document.getElementById("km").textContent = kmText(km);
    document.getElementById("chart").innerHTML = chartSvg(rows, start, end);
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
