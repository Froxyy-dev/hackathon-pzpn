"use strict";
const $ = (id) => document.getElementById(id);
const esc = (s) =>
  String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const paths = {
  plus: "M12 5v14M5 12h14",
  download: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  left: "M15 6l-6 6 6 6",
  right: "M9 6l6 6-6 6",
  down: "M6 9l6 6 6-6",
  close: "M6 6l12 12M6 18 18 6",
  arrow: "M3 12h17m-6-6 6 6-6 6",
  swap: "M3 8h17l-4-4M21 16H4l4 4",
  people:
    "M15 20v-2a6 5 0 0 0-12 0v2M12.5 7a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0M16 4q6 3 0 6M18 14q4 1 3 6",
  list: "M8 5h13M8 12h13M8 19h13M3 5h.3M3 12h.3M3 19h.3",
  grid: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  filter:
    "M3 7h3m5 0h10M3 17h10m5 0h3M11 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M18 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0",
  calendar: "M4 5h16v16H4zM8 3v4M16 3v4M4 10h16",
  pitch:
    "M2 5h20v14H2zM12 5v14M2 9h3v6H2M22 9h-3v6h3M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
  tv: "M2 7h20v14H2zM8 3l4 4 4-4",
};
const svg = (k) =>
  `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[k]}"/></svg>`;
document
  .querySelectorAll("[data-icon]")
  .forEach((i) => (i.innerHTML = svg(i.dataset.icon)));
const polish = new Map(
  Object.entries({
    Wisla: "Wisła",
    LKS: "ŁKS",
    Miedz: "Miedź",
    Slask: "Śląsk",
    Pogon: "Pogoń",
    Gornik: "Górnik",
    Rakow: "Raków",
    Zaglebie: "Zagłębie",
  }),
);
const nameOf = (t) => esc(polish.get(t) || t);
const colors = new Map(
  Object.entries({
    Arka: "ffd328 1163b6",
    LKS: "fff d90820",
    Cracovia: "d81728 fff",
    Wisla: "d91128 144baa",
    Gornik: "1653a3 e92b39",
    Legia: "11804b 151922",
    Lech: "1058af fff",
    Miedz: "1560a1 15965e",
    Piast: "184db4 e61432",
    Stal: "fff 229edd",
    Pogon: "78162d 122b58",
    Rakow: "df1026 1d4daa",
    Lechia: "09864a fff",
    Slask: "00804a e22626",
    Korona: "f3c519 d70e20",
    Widzew: "d60818 fff",
    Warta: "087342 fff",
    Termalica: "ff8025 04449e",
    Stomil: "0091db fff",
    Odra: "205bc1 ec2328",
    Chrobry: "ff7315 242424",
    Resovia: "fff d90c19",
    Radomiak: "198149 fff",
    Polonia: "16181c d42439",
    Znicz: "edcf20 b91921",
  }),
);
function crest(t) {
  const [a, b] = (colors.get(t) || "414962 eee").split(" ");
  const symbol =
    t === "Legia"
      ? "L"
      : t === "Wisla"
        ? "★"
        : t === "Widzew"
          ? "W"
          : t === "Lech"
            ? "K"
            : "";
  const pattern = ["Cracovia", "Lechia", "Arka"].includes(t)
    ? "M2 10H30M3 20H29"
    : t.charCodeAt(0) % 2
      ? "M9 4V26M22 4V26"
      : "M1 27L30 5";
  return `<svg width="32" height="36" viewBox="0 0 32 36" aria-hidden="true"><path fill="#${a}" stroke="#16192335" d="M2 4Q16 0 30 4V17Q30 28 16 34Q2 28 2 17Z"/><path clip-path="url(#shield)" stroke="#${b}" stroke-width="5" d="${pattern}"/><path fill="none" stroke="#fff9" stroke-width="1.2" d="M4 6Q16 3 28 6V17Q28 26 16 31Q4 26 4 17Z"/>${symbol ? `<circle cx="16" cy="16" r="9" fill="white"/><text x="16" y="21" font-size="14" text-anchor="middle" fill="#${a}">${symbol}</text>` : ""}</svg>`;
}
const pair = ([, h, a]) => JSON.stringify([h, a].sort());
const diffs = season.removed
  .map((old) => [old, season.after.find((m) => pair(m) === pair(old))])
  .filter((d) => d[1]);
const delta = new Map(
  diffs.flatMap(([x, y]) => [
    [x, [x, y]],
    [y, [x, y]],
  ]),
);
const prior = season.after.filter((m) => !delta.has(m)).concat(season.removed);
let source = null;
let games = season.after,
  teams = [],
  round = 13,
  count = 25,
  bonus = false,
  matrix = false,
  local = false,
  custom = false;
const team = $("team"),
  kind = $("kind"),
  dialog = document.querySelector("dialog");
const active = (id, on) => {
  $(id).classList.toggle("active", on);
  $(id).setAttribute("aria-pressed", on);
};
const duo = (m) => nameOf(m[1]) + " – " + nameOf(m[2]);
const options = (node, values) =>
  node.replaceChildren(...values.map(([id, text]) => new Option(text, id)));
const changed = (m) => delta.has(m);
function load(data, isCustom = false, allTeams = []) {
  custom = isCustom;
  games = data;
  count = Math.max(...games.map((m) => m[0]));
  teams = [
    ...new Set([...allTeams, ...games.flatMap((m) => m.slice(1, 3))]),
  ].sort((a, b) => a.localeCompare(b, "pl"));
  const current = team.value,
    filter = kind.value;
  options(team, [
    ["", innerWidth < 370 ? "Drużyny" : "Wszystkie drużyny"],
    ...teams.map((t) => [t, polish.get(t) || t]),
  ]);
  options(kind, [
    ["", innerWidth < 370 ? "Mecze" : "Wszystkie mecze"],
    ["tv", "Transmisje TV"],
    ...(custom ? [] : [["changes", "Tylko zmiany"]]),
  ]);
  if (teams.includes(current)) team.value = current;
  if (!custom) kind.value = filter;
  render();
}
function fitRail() {
  const rail = $("rounds");
  if (!rail.clientWidth) return;
  const visible = Math.min(
    count,
    Math.max(
      1,
      Math.floor((rail.clientWidth + 6) / (innerWidth > 1100 ? 36 : 39)),
    ),
  );
  const step = (rail.clientWidth + 6) / visible;
  rail.style.setProperty("--width", step - 6 + "px");
  rail.scrollLeft = Math.max(0, round - 1 - Math.floor(visible / 2)) * step;
}
$("whole").onclick = () => {
  round = 0;
  render();
};
new ResizeObserver(fitRail).observe($("rounds"));
function plural(n, one, few, many) {
  return n === 1
    ? one
    : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14)
      ? few
      : many;
}
function render() {
  $("calendar").hidden = bonus;
  $("changes").hidden = !bonus;
  $("variant").hidden = custom;
  $("restore").hidden = !custom;
  active("schedule", !bonus);
  active("bonus", bonus);
  active("matrix", matrix);
  active("list", !matrix);
  active("after", games === season.after);
  active("before", games === prior);
  document.querySelector("h1").textContent = bonus ? "8 zmian" : "Terminarz";
  const stats = bonus
    ? [
        [11, "cel PZPN"],
        [8, "minimum"],
        [285, "meczów"],
      ]
    : [
        [
          teams.length,
          plural(teams.length, "drużyna", "drużyny", "drużyn"),
          "people",
        ],
        [count, plural(count, "kolejka", "kolejki", "kolejek"), "calendar"],
        [
          games.length,
          plural(games.length, "mecz", "mecze", "meczów"),
          "pitch",
        ],
      ];
  $("stats").innerHTML = stats
    .map(
      ([n, s, k]) =>
        `<span>${k ? svg(k) : ""}<strong>${n}</strong> ${s}</span>`,
    )
    .join("");
  if (bonus) return;
  $("title").textContent = matrix
    ? "Dom i wyjazd"
    : round
      ? "Kolejka " + round
      : "Cały sezon";
  $("kindBox").hidden = matrix;
  $("rail").hidden = matrix;
  $("prev").disabled = round <= 1;
  $("next").disabled = !round || round === count;
  active("whole", round === 0);
  const rail = $("rounds");
  rail.innerHTML = Array.from(
    { length: count },
    (_, i) =>
      `<button aria-label="Kolejka ${i + 1}" aria-pressed="${round === i + 1}" class="${round === i + 1 ? "active" : ""}" data-round="${i + 1}">${String(i + 1).padStart(2, "0")}</button>`,
  ).join("");
  fitRail();
  const rounds = Array.from({ length: count }, (_, i) => i + 1);
  const filtered = teams.filter((t) => !team.value || team.value === t);
  let html = "";
  if (matrix) {
    html =
      '<p class="note">D · Dom &nbsp; W · Wyjazd &nbsp; – · Bez meczu &nbsp; Czerwone podkreślenie oznacza powtórzenie roli.</p><div class="scroll"><table><thead><tr><th>Drużyna</th>' +
      rounds.map((n) => "<th>" + n + "</th>").join("") +
      "</tr></thead><tbody>";
    for (const t of filtered) {
      const roles = rounds.map((n) => {
        const m = games.find(([r, h, a]) => r === n && (h === t || a === t));
        return !m ? "–" : m[1] === t ? "D" : "W";
      });
      html +=
        "<tr><th>" +
        nameOf(t) +
        "</th>" +
        roles
          .map(
            (v, i) =>
              `<td class="${v === "D" ? "home" : ""} ${v !== "–" && roles[i - 1] === v ? "repeat" : ""}">${v}</td>`,
          )
          .join("") +
        "</tr>";
    }
    html += "</tbody></table></div>";
  } else {
    for (const n of round ? [round] : rounds) {
      const all = games.filter((m) => m[0] === n);
      const matches = all
        .filter(
          (m) =>
            (!team.value || m.slice(1, 3).includes(team.value)) &&
            (!kind.value || (kind.value === "tv" ? m[3] : changed(m))),
        )
        .sort((a, b) => (b[3] || 0) - (a[3] || 0) || +changed(b) - changed(a));
      const bye = filtered.filter(
        (t) =>
          !all.some((m) => m.slice(1, 3).includes(t)) &&
          !(games === season.after && n > 10 && t === "Lech"),
      );
      if (!matches.length && (kind.value || !bye.length)) continue;
      if (!round) html += "<h3>Kolejka " + n + "</h3>";
      html +=
        '<div class="grid">' +
        matches
          .map(
            (m) =>
              `<button class="fixture" data-game="${games.indexOf(m)}">${m[3] ? "<em>TV</em>" : ""}<span class="club">${nameOf(m[1])}${crest(m[1])}</span><span class="vs">VS</span><span class="club">${crest(m[2])}${nameOf(m[2])}</span>${changed(m) ? '<i title="Zmiana">' + svg("swap") + "</i>" : ""}</button>`,
          )
          .join("") +
        "</div>";
      if (!kind.value && bye.length)
        html +=
          '<p class="note">Pauza · ' + bye.map(nameOf).join(", ") + "</p>";
    }
    if (!html)
      html =
        '<div class="panel">' +
        (team.value === "Lech" && games === season.after && round > 10
          ? "Lech wycofał się po 10. kolejce."
          : "Brak meczów dla tych filtrów.") +
        '<button id="reset">Pokaż cały sezon</button></div>';
    else
      html +=
        '<p class="note">Gospodarz po lewej · Gość po prawej' +
        (custom ? "" : " · ⇄ Zmiana w bonusie") +
        "</p>";
  }
  if (team.value) {
    const home = games.filter((m) => m[1] === team.value).length;
    const away = games.filter((m) => m[2] === team.value).length;
    html =
      '<p class="note"><strong>' +
      nameOf(team.value) +
      "</strong> · Cały sezon · Dom " +
      home +
      " · Wyjazd " +
      away +
      "</p>" +
      html;
  }
  $("games").innerHTML = html;
}
function modal(title, html) {
  $("caption").textContent = title;
  $("content").innerHTML = html;
  if (!dialog.open) dialog.showModal();
}
function editTV(m) {
  const picks = source.tv_picks || [];
  const existing = picks.find(
    (p) => p.round === m[0] && pair([0, ...p.teams]) === pair(m),
  );
  let id = existing?.id || "TV" + (picks.length + 1);
  if (!existing) while (picks.some((p) => p.id === id)) id += "a";
  modal(
    "Transmisja TV",
    "<h3>" +
      duo(m) +
      '</h3><p>Wskaż kolejkę i gospodarza. Pozostałe warunki ligi zostaną zachowane.</p><label><select aria-label="Kolejka" id="slot"></select></label><br><label><select aria-label="Gospodarz" id="host"></select></label><button class="primary" id="apply">Przelicz terminarz</button><p id="status" role="status"></p>',
  );
  options(
    $("slot"),
    Array.from({ length: count }, (_, i) => [i + 1, "Kolejka " + (i + 1)]),
  );
  $("slot").value = m[0];
  options(
    $("host"),
    [m[1], m[2]].map((t) => [t, "Gospodarz · " + (polish.get(t) || t)]),
  );
  $("apply").onclick = () =>
    processData(() => ({
      ...source,
      tv_picks: [
        ...picks.filter((p) => p !== existing),
        {
          id,
          round: +$("slot").value,
          teams: m.slice(1, 3),
          home: $("host").value,
        },
      ],
    }));
}
function details(m) {
  const d = delta.get(m);
  modal(
    "Kolejka " + m[0],
    `<h3>${duo(m)}</h3><p>Gospodarz · ${nameOf(m[1])}<br>Gość · ${nameOf(m[2])}${m[3] ? "<br>Transmisja TV" : ""}</p>` +
      (d
        ? `<p>Przed · K${d[0][0]} · ${duo(d[0])}<br>Po · K${d[1][0]} · ${duo(d[1])}</p>`
        : games === prior && season.removed.includes(m)
          ? "<p>Odwołany po wycofaniu Lecha.</p>"
          : "") +
      [1, 2]
        .map((i) => `<button data-side="${i}">Sezon · ${nameOf(m[i])}</button>`)
        .join(""),
  );
  if (custom && source && source.mode !== "in_season") {
    $("content").insertAdjacentHTML(
      "beforeend",
      '<button class="primary" id="editTV">' +
        (m[3] ? "Zmień" : "Dodaj") +
        " transmisję TV</button>",
    );
    $("editTV").onclick = () => editTV(m);
  }
  $("content")
    .querySelectorAll("[data-side]")
    .forEach(
      (b) =>
        (b.onclick = () => {
          team.value = m[b.dataset.side];
          round = 0;
          kind.value = "";
          dialog.close();
          render();
        }),
    );
}
function show(data, n, isCustom = false, allTeams = []) {
  bonus = matrix = false;
  round = n;
  team.value = kind.value = "";
  dialog.close();
  load(data, isCustom, allTeams);
  window.scrollTo(0, 0);
}
$("changes").innerHTML =
  `<article class="panel"><h2>Lech wycofuje się po 10. kolejce</h2>
<p>Pierwsze 10 kolejek zostaje bez zmian. Wykreślamy 15 przyszłych meczów Lecha. W 13. kolejce Arka ma przyjąć ŁKS na potrzeby transmisji TV, a stadion Resovii jest zamknięty.</p>
<details><summary>Dlaczego 7 zmian nie wystarczy?</summary><p>Przeniesienie meczu Arka – ŁKS wypiera z 13. kolejki spotkania Arka – Stal i Widzew – ŁKS. Zamknięcie stadionu wymusza czwartą korektę, w parze Resovia – Miedź.</p><p>Po sprawdzeniu dostępnych kolejek 11–25 i obu gospodarzy dla tych par oraz kolejnych wymuszonych zmian zostają 64 warianty. Każdy wymaga już 7 zmian. W 59 wariantach klub gra cztery razy z rzędu w tej samej roli. W dwóch jednocześnie goszczą Legia i Polonia, a w trzech Arka i ŁKS. Wszystkie odpadają. Ten plan spełnia warunki przy 8 zmianach.</p></details></article>
<h3>Porównanie terminarzy</h3><div class="panel"><div class="diff"><b>Przed</b><span></span><b>Po zmianach</b></div>
${diffs.map(([x, y], i) => `<button class="diff" data-diff="${i}"><span><small>K${x[0]}</small>${duo(x)}</span><i>${svg("arrow")}</i><span><small>K${y[0]}</small>${duo(y)}</span></button>`).join("")}
<p class="note">Wybierz parę, aby otworzyć nową kolejkę. Zmiana terminu i gospodarza tej samej pary liczy się raz. Odwołane mecze Lecha nie zwiększają kosztu.</p></div>`;
$("changes").onclick = (e) => {
  const b = e.target.closest("[data-diff]");
  if (b) {
    const m = diffs[b.dataset.diff][1];
    show(season.after, m[0]);
    team.value = m[1];
    render();
  }
};
$("games").onclick = (e) => {
  const b = e.target.closest("[data-game]");
  if (b) details(games[b.dataset.game]);
  if (e.target.id === "reset") {
    team.value = kind.value = "";
    round = 0;
    render();
  }
};
$("rounds").onclick = (e) => {
  if (e.target.dataset.round) {
    round = +e.target.dataset.round;
    render();
    $("rounds").querySelector(".active").focus({ preventScroll: true });
  }
};
$("prev").onclick = () => {
  round--;
  render();
};
$("next").onclick = () => {
  round++;
  render();
};
$("before").onclick = () => load(prior);
$("after").onclick = () => load(season.after);
$("start").onclick = $("restore").onclick = () => show(season.after, 13);
$("bonus").onclick = () => {
  bonus = true;
  render();
};
$("schedule").onclick = () => {
  bonus = false;
  render();
};
$("list").onclick = () => {
  matrix = false;
  render();
};
$("matrix").onclick = () => {
  matrix = true;
  render();
};
team.onchange = kind.onchange = render;
$("close").onclick = () => dialog.close();
dialog.onclick = (e) => {
  if (e.target === dialog) {
    const r = dialog.getBoundingClientRect();
    if (
      e.clientX < r.left ||
      e.clientX > r.right ||
      e.clientY < r.top ||
      e.clientY > r.bottom
    )
      dialog.close();
  }
};
$("export").onclick = () => {
  const data = bonus ? season.after : games;
  modal(
    "Eksport terminarza",
    "<p>Pełny plan · " +
      data.length +
      " " +
      (data === prior ? "meczów przed zmianami" : "meczów") +
      '</p><button id="json">Pobierz JSON</button><button id="csv">Pobierz CSV</button>',
  );
  function download(format, body) {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(
      new Blob([body], {
        type: format === "json" ? "application/json" : "text/csv;charset=utf-8",
      }),
    );
    link.download = "terminarz." + format;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    dialog.close();
  }
  $("json").onclick = () =>
    download(
      "json",
      JSON.stringify(
        {
          status: "FEASIBLE",
          matches: data.map(([round, home, away]) => ({ round, home, away })),
        },
        null,
        2,
      ),
    );
  const quote = (s) =>
    '"' +
    String(s)
      .replace(/^[\s]*[=+@-]/, "'$&")
      .replaceAll('"', '""') +
    '"';
  $("csv").onclick = () =>
    download(
      "csv",
      "\uFEFFKolejka;Gospodarz;Gość;TV\r\n" +
        data
          .map(([r, h, a, t]) => [r, h, a, t ? "TV" : ""].map(quote).join(";"))
          .join("\r\n"),
    );
};
function result(answer, input = {}) {
  if (
    !answer ||
    !Array.isArray(answer.matches) ||
    !answer.matches.length ||
    answer.matches.length > 1000
  )
    throw Error("Brak prawidłowej listy matches.");
  const names = new Set(),
    slots = new Set();
  const fixtures = answer.matches.map((m) => {
    const { round: r, home: h, away: a } = m || {};
    if (!Number.isInteger(r) || r < 1 || r > 100 || h === a)
      throw Error("Sprawdź numery kolejek i pary.");
    for (const t of [h, a]) {
      if (
        typeof t !== "string" ||
        !t.trim() ||
        t.length > 120 ||
        slots.has(r + "/" + t)
      )
        throw Error("Błędna nazwa drużyny lub dwa mecze w jednej kolejce.");
      names.add(t);
      slots.add(r + "/" + t);
    }
    const tv = [...(input.tv_picks || []), ...(input.new_tv_picks || [])].some(
      (p) => p.round === r && p.teams?.includes(h) && p.teams?.includes(a),
    );
    return [r, h, a, tv];
  });
  if (names.size > 25) throw Error("Maksymalnie 25 drużyn.");
  source = input.teams ? input : null;
  if (!source) {
    for (const plan of [prior, season.after]) {
      if (
        plan.length === fixtures.length &&
        fixtures.every(([r, h, a]) =>
          plan.some((m) => m[0] === r && m[1] === h && m[2] === a),
        )
      )
        return show(plan, 13);
    }
  }
  show(fixtures, 1, true, input.teams);
}
async function request(path, config) {
  const res = await fetch("./" + path, {
    ...config,
    signal: AbortSignal.timeout(60000),
  });
  const body = await res.json();
  if (!res.ok) throw Error(body.error || "Błąd serwera.");
  return body;
}
let busy = false;
async function processData(getData) {
  if (busy) {
    $("status").textContent =
      "Poczekaj na zakończenie poprzedniego obliczenia.";
    return;
  }
  busy = true;
  $("suggest")?.remove();
  const status = $("status");
  status.textContent = "Przetwarzanie…";
  try {
    const data = await getData();
    if (!dialog.open || !status.isConnected) return;
    if (data?.matches) return result(data);
    if (!local)
      throw Error(
        "W wersji demonstracyjnej wczytaj gotowy wynik z listą matches. Układanie z danych wejściowych wymaga serwera lokalnego.",
      );
    if (!Array.isArray(data?.teams)) throw Error("Brak listy drużyn.");
    status.textContent = "Układam terminarz…";
    const answer = await request("solve", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    if (!dialog.open || !status.isConnected) return;
    if (answer.status === "FEASIBLE") result(answer, data);
    else
      status.textContent = [
        answer.status === "INFEASIBLE_PROVEN"
          ? "Sprzeczne warunki."
          : "Nie udało się ułożyć terminarza.",
        answer.explanation,
        answer.reason,
        answer.conflict?.join(", "),
      ]
        .filter(Boolean)
        .join(" ");
    if (answer.suggestion && answer.status === "INFEASIBLE_PROVEN") {
      const pick = answer.suggestion;
      const btn = document.createElement("button");
      btn.id = "suggest";
      btn.textContent =
        "Zastosuj propozycję · " +
        pick.id +
        " · K" +
        pick.round +
        (pick.home ? " · " + pick.home + " u siebie" : "");
      btn.onclick = () =>
        processData(() => ({
          ...data,
          tv_picks: data.tv_picks.map((p) => (p.id === pick.id ? pick : p)),
        }));
      status.after(btn);
    }
  } catch (e) {
    status.textContent =
      e instanceof SyntaxError ? "Sprawdź format JSON." : e.message;
  } finally {
    busy = false;
  }
}
$("open").onclick = () => {
  modal(
    local ? "Ułóż terminarz" : "Wczytaj terminarz",
    `<p>${local ? "Wybierz przykład do przeliczenia lub wczytaj plik JSON z danymi ligi albo gotowym wynikiem." : "Wybierz plik JSON z listą matches. Każdy mecz powinien mieć pola round, home i away. Dane zostają w przeglądarce."}</p>
 ${local ? '<button id="league" class="primary">Ułóż ligę · 16 drużyn</button><button id="example">Ułóż mały przykład</button>' : ""}
 <button id="upload">Wybierz plik JSON</button><input id="file" type="file" accept=".json,application/json" hidden><p role="status" id="status"></p><button id="demo">Otwórz demo bonusowe</button>`,
  );
  if (local)
    for (const path of ["league", "example"])
      $(path).onclick = () => processData(() => request(path));
  $("demo").onclick = $("start").onclick;
  $("upload").onclick = () => $("file").click();
  $("file").onchange = (e) => {
    const file = e.target.files[0];
    e.target.value = "";
    if (file)
      processData(async () => {
        if (file.size > 1048576) throw Error("Plik przekracza 1 MiB.");
        return JSON.parse(await file.text());
      });
  };
};
load(games);
if (
  /^https?:$/.test(location.protocol) &&
  ["localhost", "127.0.0.1", "[::1]", "0.0.0.0"].includes(location.hostname)
)
  request("capabilities")
    .then((c) => {
      if (c.solve === true) {
        local = true;
        $("openText").textContent = "Ułóż terminarz";
      }
    })
    .catch(() => {});

// Stitched panels are the faces of a truncated icosahedron projected onto a sphere.
function drawBall() {
  const canvas = document.querySelector("canvas"),
    ctx = canvas.getContext("2d");
  const size = canvas.width,
    img = ctx.createImageData(size, size);
  const vertices = [],
    phi = (1 + Math.sqrt(5)) / 2;
  for (const i of [-1, 1])
    for (const j of [-phi, phi]) vertices.push([0, i, j], [j, 0, i], [i, j, 0]);
  let seed = 13;
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) {
      const u = (2 * x + 1) / size - 1,
        v = (2 * y + 1) / size - 1,
        z = Math.sqrt(1 - u * u - v * v);
      if (!z) continue;
      const X = 0.96 * u + 0.28 * z,
        Y = v * 0.8 - (z * 0.96 - u * 0.28) * 0.6,
        Z = v * 0.6 + (z * 0.96 - u * 0.28) * 0.8;
      let a = -3,
        b = -3,
        c = -3,
        d = -3;
      for (let i = 0; i < 12; i++) {
        const p = vertices[i],
          k = p[0] * X + p[1] * Y + p[2] * Z;
        if (k > a) {
          d = c;
          c = b;
          b = a;
          a = k;
        } else if (k > b) {
          d = c;
          c = b;
          b = k;
        } else if (k > c) {
          d = c;
          c = k;
        } else if (k > d) d = k;
      }
      const edge = a - (a + b + c) * 0.4472135955;
      const seam = edge > 0 ? edge : Math.min(-edge, (c - d) * 0.25);
      seed = (seed * 16807) % 2147483647;
      const light = Math.max(
        0,
        Math.min(
          1,
          0.46 +
            0.56 * z -
            0.4 * u -
            0.55 * v +
            (seed / 2147483647 - 0.5) * 0.11,
        ),
      );
      const white = edge < 0,
        shade = Math.min(1, 0.45 + seam * 100);
      const idx = 4 * (y * size + x);
      img.data[idx] = (white ? 174 + 81 * light : 105 + 121 * light) * shade;
      img.data[idx + 1] = (white ? 6 + 246 * light : 5 + 8 * light) * shade;
      img.data[idx + 2] = (white ? 35 + 219 * light : 25 + 10 * light) * shade;
      img.data[idx + 3] = 255;
    }
  ctx.putImageData(img, 0, 0);
}
drawBall();
