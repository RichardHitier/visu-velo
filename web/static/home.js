// Home page: sums the activities (ACTIVITIES, PERIODS set by home.html)
// for the sports and the period chosen, and draws their times on a
// day-by-day axis. PERIODS holds every week, month and season, oldest
// first: the arrows step through them, the current one is shown first.
// The sports and the kind of period are remembered in localStorage.

const COLORS = { velo: "#1f3a5f", nage: "#2aa6b8", rando: "#3f8f4f" };
const NOUNS = { velo: "sorties", nage: "séances", rando: "randos" };
const MONTHS = ["janv.", "févr.", "mars", "avr.", "mai", "juin",
                "juil.", "août", "sept.", "oct.", "nov.", "déc."];
const CHOICE_KEY = "home.choice";
const TOP_MINUTES = 4 * 60; // time axis of a week or a month; longer bars are cut
const WEEK_TOP_MINUTES = 12 * 60; // time axis of a season, one bar per week
// Computer (as in home.html): the chart is drawn twice as wide, so it fills
// the column without getting taller
const WIDE = window.matchMedia("(min-width: 601px)");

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

// SVG histogram on a time axis from start to end (ISO dates), one slot per
// day. Up to a month: one bar per activity, height = its time (0 to 4 h),
// activities of the same day side by side; each day named for a week; a
// tick per day, the Mondays named and a line before them for a month.
// Longer (a season): one bar per week, its sports stacked (0 to 12 h),
// month names.
function chartSvg(rows, start, end) {
    const W = WIDE.matches ? 720 : 360, H = 200, LEFT = 34, BOTTOM = 34, TOP = 10;
    const first = dayNumber(start);
    const days = dayNumber(end) - first + 1;
    const weekly = days > 31;
    const top = weekly ? WEEK_TOP_MINUTES : TOP_MINUTES, tick = weekly ? 120 : 60;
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
        if (days > 7 && !weekly && date.getUTCDay() === 1 && i > 0) {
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
        } else if (weekly && day === 1) {
            svg += `<line x1="${left}" x2="${left}" y1="${base}" y2="${base + 5}" stroke="#bbb"/>`;
            svg += `<text x="${left + 3}" y="${base + 16}" font-size="10" fill="#555">${MONTHS[month]}</text>`;
        }
    }
    svg += weekly
        ? weekBars(rows, first, days, plotLeft, slot, base, plotHeight, top)
        : dayBars(rows, first, plotLeft, slot, dayWidth, base, plotHeight, top);
    svg += `<line x1="${plotLeft}" x2="${W}" y1="${base}" y2="${base}" stroke="#ccc"/>`;
    if (!rows.length) {
        svg += `<text x="${W / 2}" y="${H / 2}" text-anchor="middle" fill="#999">aucune activité</text>`;
    }
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Durée des activités">${svg}</svg>`;
}

// One bar per activity, side by side within their day's slot.
function dayBars(rows, first, plotLeft, slot, dayWidth, base, plotHeight, top) {
    let svg = "";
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
    return svg;
}

// One bar per week (Monday to Sunday, cut to the axis), its sports'
// times stacked in the order of COLORS.
function weekBars(rows, first, days, plotLeft, slot, base, plotHeight, top) {
    const weeks = new Map(); // Monday's day number -> {sport: seconds}
    for (const row of rows) {
        const day = dayNumber(row.date);
        const monday = day - ((new Date(day * 86400000).getUTCDay() + 6) % 7);
        if (!weeks.has(monday)) weeks.set(monday, {});
        const sums = weeks.get(monday);
        sums[row.sport] = (sums[row.sport] || 0) + row.seconds;
    }
    let svg = "";
    for (const [monday, sums] of weeks) {
        const from = Math.max(monday, first), to = Math.min(monday + 7, first + days);
        const room = (to - from) * slot, width = room * 0.8;
        const x = plotLeft + (from - first) * slot + (room - width) / 2;
        const date = new Date(monday * 86400000);
        const total = Object.values(sums).reduce((a, b) => a + b, 0);
        const title = `semaine du ${date.getUTCDate()} ${MONTHS[date.getUTCMonth()]} · ${hhmm(total)}`;
        let below = 0; // minutes already stacked
        for (const sport of Object.keys(COLORS)) {
            if (!sums[sport]) continue;
            const low = Math.min(below, top), high = Math.min(below + sums[sport] / 60, top);
            below += sums[sport] / 60;
            const y = base - (plotHeight * high) / top, h = (plotHeight * (high - low)) / top;
            svg += `<rect x="${x}" y="${y}" width="${width}" height="${h}" fill="${COLORS[sport]}"><title>${title}</title></rect>`;
        }
    }
    return svg;
}

const choice = loadChoice();

// Index of the period shown in PERIODS[choice.period]: the latest one.
let shown = PERIODS[choice.period].length - 1;

function show(choice) {
    const list = PERIODS[choice.period];
    const { start, end, label } = list[shown];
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
    document.getElementById("period-label").textContent = label;
    document.getElementById("previous").disabled = shown === 0;
    document.getElementById("next").disabled = shown === list.length - 1;
    document.getElementById("chart").innerHTML = chartSvg(rows, start, end);
    for (const button of document.querySelectorAll("[data-sport]")) {
        button.classList.toggle("on", choice.sports.includes(button.dataset.sport));
    }
    for (const button of document.querySelectorAll("[data-period]")) {
        button.classList.toggle("on", button.dataset.period === choice.period);
    }
}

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

// Another kind of period: the one holding the last day of the period
// shown (the latest one when that day is to come), so a week of last
// November becomes last November, then its season.
for (const button of document.querySelectorAll("[data-period]")) {
    button.addEventListener("click", () => {
        const end = PERIODS[choice.period][shown].end;
        const list = PERIODS[button.dataset.period];
        choice.period = button.dataset.period;
        shown = Math.max(0, list.findLastIndex((p) => p.start <= end));
        saveChoice(choice);
        show(choice);
    });
}

for (const [id, step] of [["previous", -1], ["next", 1]]) {
    document.getElementById(id).addEventListener("click", () => {
        shown = Math.min(Math.max(shown + step, 0), PERIODS[choice.period].length - 1);
        show(choice);
    });
}

// Redrawn at the width of the screen when it crosses 600px
WIDE.addEventListener("change", () => show(choice));

show(choice);
