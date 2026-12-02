"use strict";

const el = id => document.getElementById(id);
const eps = 1e-9;
const num = value => value.toFixed(2).replace(".", tr(".", ","));
const periodName = key => tr(key, {morning:"утро", daytime:"день", evening:"вечер", night:"ночь"}[key]);
const canvas = el("graph");
const desk = el("desk");
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
let previousRelease = {};
let catalogue, shard, record, scenario, run, mode, trucks, roads, stations;
let minute, truckId, stationId, events, animation, lastEvent;
const byId = list => new Map(list.map(item => [item.id, item]));
const score = result => result.error ? tr("Invalid", "Ошибка") : result.complete ? tr("Complete", "Готово") : tr("Partial", "Частично");
const leg = road => road.from + " → " + road.to;

function node(tag, text = "") {
  const element = document.createElement(tag);
  element.textContent = text;
  return element;
}

function button(label, click) {
  const btn = node("button", label);
  btn.onclick = click;
  return btn;
}

async function asset(file) {
  const response = await fetch("/benchmarks/" + file);
  if (!response.ok) throw new Error(tr("Download failed (", "Ошибка загрузки (") + response.status + ").");
  return response;
}

function filterCases() {
  const text = el("search").value.trim().toLowerCase();
  const rows = catalogue.filter(row => (!el("group").value || row.difficulty === el("group").value)
    && (!el("period").value || row.period === el("period").value) && row.id.includes(text));
  const featured = ["easy_morning_s11", "edge_closure_detour", "easy_daytime_s11", "medium_night_s36", "hard_morning_s11"];
  rows.sort((a, b) => Number(featured.includes(b.id)) - Number(featured.includes(a.id)) || a.id.localeCompare(b.id, "en", {numeric:true}));
  el("found").textContent = tr(rows.length + " cases · ", "Найдено " + rows.length + " · ") + el("method").selectedOptions[0].text;
  el("cases").replaceChildren(...rows.map(row => {
    const result = row.metrics[el("method").value];
    const btn = button(row.id, () => {
      el("catalogue").close();
      loadCase(row);
    });
    btn.append(node("small", result.error ? tr("Invalid", "Ошибка") : score(result) + " · " + num(result.distance_km) + tr(" km", " км")));
    return btn;
  }));
  el("cases").scrollTop = 0;
}

function message(text, retry) {
  el("message").hidden = !text;
  el("message").textContent = text;
  if (retry) el("message").append(" ", button(tr("Retry", "Повторить"), retry));
}

async function loadCase(row) {
  pause();
  desk.hidden = true;
  showCaseResults(false);
  el("method").disabled = el("browse").disabled = true;
  message(tr("Loading ", "Загружаем ") + row.id + "…");
  try {
    if (!shard?.[row.id]) {
      const response = await asset(row.shard);
      const bytes = new Uint8Array(await response.arrayBuffer());
      // Some static hosts decompress gzip before serving the response.
      const stream = new Blob([bytes]).stream();
      shard = await new Response(bytes[0] === 31 ? stream.pipeThrough(new DecompressionStream("gzip")) : stream).json();
    }
    record = shard[row.id];
    scenario = record.case;
    stations = byId(scenario.stations);
    trucks = byId(scenario.trucks);
    roads = byId(scenario.edges);
    stationId = "";
    el("station").replaceChildren(new Option(tr("Follow next stop", "По маршруту"), ""), ...scenario.stations.map(s => new Option(s.id, s.id)));
    reportCase();
    startRun();
    el("method").disabled = false;
  } catch (error) {
    message(tr("Could not open ", "Не удалось открыть ") + row.id + ". " + error.message, () => loadCase(row));
  } finally {
    el("browse").disabled = false;
  }
}

function transfer(v) {
  return [v.drop && tr("Deliver ", "Доставить ") + v.drop, v.pickup && tr("Pick up ", "Забрать ") + v.pickup].filter(Boolean).join(" · ") + tr(" at ", " · ") + v.station_id;
}

function closure(e) {
  const first = roads.get(e.edge_ids[0]);
  return e.edge_ids.length === 2 ? first.from + " ↔ " + first.to : leg(first);
}

const modes = ["team", "stops", "baseline", "greedy"];
const measures = ["distance_km", "makespan_minutes"];
let averages, completedPairs, allCases = false;

function averageRuns() {
  // Use the same cases for every row, even if a future export has invalid runs.
  const pairs = catalogue.filter(row => modes.every(key => row.metrics[key]?.complete));
  completedPairs = pairs.length;
  averages = {};
  for (const key of modes) {
    averages[key] = {complete: !!completedPairs};
    for (const field of measures) {
      averages[key][field] = completedPairs
        ? pairs.reduce((total, row) => total + row.metrics[key][field], 0) / completedPairs : null;
    }
  }
}

function switchRun(key) {
  if (key === mode) return;
  const position = minute, van = truckId;
  el("method").value = key;
  startRun();
  if (!run.error) {
    if (run.routes.some(r => r.truck_id === van)) truckId = van;
    seek(position);
  }
}

function compareRuns() {
  const labels = {
    team: tr("Relay · adaptive", "Relay · адаптивный"),
    stops: tr("Relay · fixed", "Relay · фиксированный"),
    baseline: tr("Relay · baseline", "Relay · базовый"),
    greedy: tr("Archive · greedy", "Архив · Greedy"),
  };
  const descriptions = {
    team: tr("Relay groups trips to cut distance. After a closure, it can change vans for pending trips and find detours with A*.",
             "Relay распределяет рейсы, чтобы сократить пробег. При перекрытии может передать будущий рейс другому фургону и найти объезд через A*."),
    stops: tr("Hill climbing improves the plan before departure. Assignments stay fixed. The evaluator routes the vans.",
              "Hill climbing улучшает план до выезда. Рейсы остаются у своих фургонов. Дороги выбирает оценщик."),
    baseline: tr("Relay assigns the earliest feasible delivery first. The evaluator chooses roads. No hill climbing.",
                 "Relay назначает первой доставку, которую можно завершить раньше. Без hill climbing. Дороги выбирает оценщик."),
    greedy: tr("Archive greedy serves the largest initial shortages first. The evaluator chooses the roads.",
               "Greedy из архива начинает со станций с наибольшим исходным дефицитом. Дороги выбирает оценщик."),
  };
  if (!averages) averageRuns();
  const scores = allCases ? averages : record;
  const valid = modes.filter(key => scores[key].complete);
  el("scope-all").textContent = tr("All ", "Все ") + catalogue.length;
  el("scope-case").setAttribute("aria-pressed", !allCases);
  el("scope-all").setAttribute("aria-pressed", allCases);
  el("compare-complete").textContent = allCases
    ? tr("Means · all four completed ", "Средние · все планы выполнены в ") + completedPairs + " / " + catalogue.length + tr(" cases", " сценариях")
    : tr("Served in full by deadline · ", "Планы без дефицита к сроку · ") + valid.length + " / 4";
  el("plan-description").textContent = descriptions[mode];
  const body = el("run-table").tBodies[0];
  const focused = body.contains(document.activeElement);
  body.replaceChildren();
  for (const key of modes) {
    const row = body.insertRow(), result = scores[key];
    const pick = node("button", labels[key]);
    pick.dataset.run = key;
    pick.setAttribute("aria-pressed", key === mode);
    pick.disabled = !!record[key].error;
    row.insertCell().append(pick);
    row.onclick = () => { if (!pick.disabled) switchRun(key); };
    if (focused && key === mode) pick.focus({preventScroll:true});
    if (!result.complete) {
      const cell = row.insertCell();
      cell.colSpan = 2;
      cell.textContent = allCases ? "—" : score(result);
      continue;
    }
    for (const field of measures) {
      const value = result[field], values = valid.map(id => scores[id][field]);
      const cell = row.insertCell();
      cell.textContent = num(value);
      cell.classList.toggle("best", value <= Math.min(...values) + eps);
      const bar = node("span");
      bar.className = "bar";
      bar.style.width = (100 * value / (Math.max(...values) || 1)) + "%";
      cell.append(bar);
    }
  }
  const other = mode === "greedy" ? "team" : "greedy";
  const advantage = el("advantage");
  advantage.replaceChildren();
  if (scores[mode].complete && scores[other].complete) {
    advantage.append(other === "greedy" ? tr("vs archive greedy", "Относительно Greedy") : tr("vs adaptive", "Относительно Relay"));
    for (const field of measures) {
      const diff = scores[mode][field] - scores[other][field];
      const unit = field === "distance_km" ? tr(" km", " км") : tr(" min", " мин");
      const tied = Math.abs(diff) < 0.005;
      const value = node("span", (tied ? "0" : (diff < 0 ? "−" : "+") + num(Math.abs(diff))) + unit);
      value.className = tied ? "" : diff < 0 ? "gain" : "loss";
      advantage.append(value);
    }
  }
}

el("scope-case").onclick = () => { allCases = false; compareRuns(); };
el("scope-all").onclick = () => { allCases = true; compareRuns(); };

function startRun() {
  pause();
  mode = el("method").value;
  run = record[mode];
  const url = new URL(location.href);
  url.searchParams.set("case", scenario.id);
  url.searchParams.set("run", mode);
  history.replaceState(null, "", url);
  desk.hidden = Boolean(run.error);
  message(run.error ? scenario.id + tr(" · Invalid submission. ", " · Недопустимый маршрут. ") + run.error : "");
  if (run.error) return;
  compareRuns();
  const end = run.makespan_minutes;
  truckId = (run.routes.find(r => r.visits.length) || run.routes[0]).truck_id;
  events = [];
  function add(t, text, van, station) {
    if (t <= end + eps) events.push({t, text, van, station});
  }
  el("incidents").replaceChildren(...scenario.events.map(e => {
    add(e.at_minute, tr("Road closed · ", "Перекрыта дорога · ") + closure(e));
    const btn = button(num(e.at_minute) + tr(" min · ", " мин · ") + closure(e), () => jump(e.at_minute));
    btn.dataset.minute = e.at_minute;
    if (e.at_minute > end + eps) {
      btn.append(tr(" · After finish", " · После рейса"));
      btn.disabled = true;
    }
    return btn;
  }));
  if (!scenario.events.length) el("incidents").textContent = tr("No scheduled closures.", "Перекрытий нет.");
  const decisions = mode === "team" ? record.decisions
    : run.routes.flatMap(r => r.reroutes.map(d => ({...d, truck_id: r.truck_id})));
  if (decisions.length) truckId = decisions[0].truck_id;
  for (const d of decisions) {
    const source = mode === "team" ? "Relay" : tr("Evaluator", "Оценщик");
    const label = d.truck_id + " · " + source + tr(" reroute at ", " · объезд от ") + d.node_id;
    add(d.at_minute, label + (d.new_edge_ids?.length ? tr(" via ", " через ") + roads.get(d.new_edge_ids[0]).to : tr(" · No path", " · Нет пути")), d.truck_id);
    const btn = button(num(d.at_minute) + tr(" min · ", " мин · ") + label, () => {
      follow(d.truck_id);
      jump(d.at_minute);
    });
    btn.dataset.minute = d.at_minute;
    btn.className = "decision";
    el("incidents").append(btn);
  }
  if (mode === "team") for (const change of record.reassignments ?? []) {
    const t = change.at_minute, label = tripChanges(change);
    events.push({t, text: label, reassignment: true});
    const btn = button(num(t) + tr(" min · ", " мин · ") + label, () => {
      follow(Object.keys(change.after)[0]);
      jump(t);
    });
    btn.dataset.minute = t;
    btn.className = "decision reassignment";
    el("incidents").append(btn);
  }
  const incidents = el("incidents");
  incidents.append(...Array.from(incidents.children).sort((a, b) => a.dataset.minute - b.dataset.minute));
  el("vans").replaceChildren(...run.routes.map(r => {
    for (const v of r.visits) {
      const completed = [v.drop && tr("Delivered ", "Доставил ") + v.drop, v.pickup && tr("Picked up ", "Забрал ") + v.pickup].filter(Boolean).join(" · ");
      add(v.at_minute, r.truck_id + " · " + completed + " · " + v.station_id, r.truck_id, v.station_id);
    }
    const btn = button(r.truck_id, () => follow(r.truck_id));
    btn.append(node("span"));
    return btn;
  }));
  events.sort((a, b) => a.t - b.t);
  el("case-id").textContent = scenario.id;
  el("case-info").textContent = tr(stations.size + " stations · " + roads.size + " directed roads · ",
    "Станций " + stations.size + " · дорог " + roads.size + " · ") +
    periodName(scenario.period) + " · " + (mode === "team" ? "Relay A*" : mode === "greedy" ? tr("Archive / evaluator", "Greedy / оценщик") : mode === "baseline" ? tr("Baseline / evaluator", "Базовый / оценщик") : tr("Relay / evaluator", "Relay / оценщик")) +
    (scenario.difficulty === "edge" ? tr(" · Schematic", " · Схема") : "");
  el("time").max = end;
  el("end").textContent = num(end) + tr(" min", " мин");
  el("play").disabled = el("time").disabled = end === 0;
  el("status").textContent = score(run);
  el("totals").textContent = num(run.distance_km) + tr(" km · ", " км · ") + num(end) + tr(" min", " мин");
  el("score-note").textContent = tr(run.unmet_target + " missing · Deadline " + scenario.deadline_minutes +
    " min · " + decisions.length + (mode === "team" ? " Relay" : " evaluator") + (decisions.length === 1 ? " reroute" : " reroutes"),
    `Дефицит ${run.unmet_target} · Срок ${scenario.deadline_minutes} мин · Объезды (${mode === "team" ? "Relay" : "оценщик"}) — ${decisions.length}`);
  el("outcome").classList.toggle("partial", !run.complete);
  lastEvent = undefined;
  seek(0);
}

function follow(id) {
  truckId = id;
  el("station").value = stationId = "";
  seek(minute);
}

function currentRoute() {
  return run.routes.find(route => route.truck_id === truckId);
}

function inspect() {
  const stock = new Map(scenario.stations.map(s => [s.id, s.available]));
  let aboard = 0, delivered = 0;
  run.routes.forEach((route, index) => {
    const van = trucks.get(route.truck_id);
    let load = van.initial_load;
    for (const v of route.visits) {
      if (v.at_minute > minute + eps) break;
      load = v.load_after;
      delivered += v.drop;
      stock.set(v.station_id, stock.get(v.station_id) + v.drop - v.pickup);
    }
    aboard += load;
    const selected = truckId === van.id;
    const btn = el("vans").children[index];
    btn.setAttribute("aria-pressed", selected);
    btn.setAttribute("aria-label", van.id + " · " + load + tr(" scooters aboard", " на борту"));
    btn.lastElementChild.textContent = load + "/" + van.capacity;
    if (selected) {
      el("following").textContent = tr("Van ", "Фургон ") + van.id + " · " + load + tr(" aboard", " шт.");
      el("cargo").replaceChildren(...Array.from({length: van.capacity}, (_, i) => {
        const slot = node("i");
        if (i < load) slot.className = "loaded";
        return slot;
      }));
    }
  });
  let missing = 0, initial = 0;
  for (const s of stations.values()) {
    missing += Math.max(0, s.target - stock.get(s.id));
    initial += Math.max(0, s.target - s.available);
  }
  el("missing").textContent = missing;
  el("aboard").textContent = aboard;
  el("delivered").textContent = delivered;
  el("progress").max = initial || 1;
  el("progress").value = initial ? initial - missing : 1;
  const route = currentRoute();
  const next = route.visits.find(v => v.at_minute > minute + eps);
  const road = route.traversals.find(s => s.arrive_minute > minute + eps);
  el("action").textContent = next ? transfer(next) + " · " + num(next.at_minute) + tr(" min", " мин")
    : route.unserved_stops.length ? tr("Unserved stops", "Остались остановки") : route.visits.length ? tr("All stops served", "Рейс завершён") : tr("No stops assigned", "Нет рейсов");
  const previous = route.visits.findLast(v => v.at_minute <= minute + eps);
  const intent = next?.drop && previous?.pickup
    ? tr("Carrying ", "Везёт ") + next.drop + " · " + previous.station_id + " → " + next.station_id
    : next?.pickup ? tr("Going to pick up ", "Едет забрать ") + next.pickup + " → " + next.station_id
    : el("action").textContent;
  const mission = tr("Van ", "Фургон ") + truckId + " · " + intent;
  if (el("mission").textContent !== mission) el("mission").textContent = mission;
  el("movement").textContent = road ? leg(roads.get(road.edge_id)) + " · " + num(roads.get(road.edge_id).distance_km) + tr(" km", " км")
    : tr("Parked · ", "Стоянка · ") + (route.traversals.length ? roads.get(route.traversals.at(-1).edge_id).to : trucks.get(truckId).start_node_id);
  const s = stations.get(stationId || next?.station_id || route.visits.at(-1)?.station_id) || scenario.stations[0];
  const diff = stock.get(s.id) - s.target;
  el("station-summary").textContent = s.id + " · " + tr(stock.get(s.id) + " parked / " + s.target + " target · " +
    (diff > 0 ? diff + " spare" : diff < 0 ? -diff + " needed" : "On target"),
    `стоит ${stock.get(s.id)}, нужно ${s.target} · ` + (diff > 0 ? "лишних " + diff : diff < 0 ? "нужно ещё " + -diff : "норма"));
  el("history").onclick = () => eventList(s.id + tr(" · Recorded visits", " · История станции"), events.filter(e => e.station === s.id));
  for (const btn of el("incidents").children) {
    btn.classList.toggle("active", Number(btn.dataset.minute) <= minute + eps);
  }
}

function eventList(title, list) {
  pause();
  el("detail-title").textContent = title;
  el("detail-body").replaceChildren(...list.map(e => {
    const btn = button(num(e.t) + tr(" min · ", " мин · ") + e.text, () => {
      el("details").close();
      if (e.van) truckId = e.van;
      jump(e.t);
    });
    btn.className = "event";
    return btn;
  }));
  if (!list.length) el("detail-body").textContent = tr("No recorded visits.", "Фургоны сюда не заезжали.");
  el("details").showModal();
  el("detail-body").scrollTop = 0;
}

function draw() {
  if (!desk.hidden) drawBenchmarkMap(canvas, scenario, run, minute, truckId, stationId, mode === "team" ? record.decisions : []);
}

function seek(t) {
  minute = Math.max(0, Math.min(run.makespan_minutes, t));
  el("time").value = minute;
  el("clock").textContent = num(minute) + tr(" min", " мин");
  const current = events.findLast(e => e.t <= minute + eps) || null;
  if (lastEvent !== current || lastTruck !== truckId) {
    const group = current ? events.filter(e => Math.abs(e.t - current.t) <= eps) : [];
    el("feed").replaceChildren(node("strong", num(current?.t || 0)),
      (group.find(e => e.reassignment) || group.find(e => !e.van) || group.find(e => e.van === truckId) || group[0])?.text || (run.makespan_minutes ? tr("Dispatch starts · Follow the gold route.", "Начало рейса · Путь выделен жёлтым.") : tr("No movement required.", "Перевозка не требуется.")));
    if (group.length > 1) el("feed").append(button("+" + (group.length - 1) + tr(" more", " ещё"), () => eventList(tr("Simultaneous events", "Одновременные события"), group)));
  }
  const done = minute >= run.makespan_minutes;
  if (done) pause();
  el("prev").disabled = !minute;
  el("next").disabled = done;
  if (!animation) el("play").textContent = done && minute ? tr("Replay", "Повтор") : tr("Play", "Пуск");
  const road = currentRoute().traversals.find(s => s.arrive_minute > minute + eps);
  const change = !animation || lastEvent !== current || road !== lastRoad || truckId !== lastTruck || stationId !== lastStation;
  if (change) inspect();
  if (change || !reduced.matches) draw();
  lastEvent = current;
  lastRoad = road;
  lastTruck = truckId;
  lastStation = stationId;
}
let lastRoad, lastTruck, lastStation;

function pause() {
  cancelAnimationFrame(animation);
  animation = null;
  el("play").textContent = minute && minute >= run?.makespan_minutes ? tr("Replay", "Повтор") : tr("Play", "Пуск");
}

function jump(t) {
  pause();
  seek(t);
}

el("play").onclick = () => {
  if (animation) return jump(minute);
  if (minute >= run.makespan_minutes) seek(0);
  let last = performance.now();
  function advance(now) {
    const delta = Math.min(80, Math.max(0, now - last)) / 1000;
    last = now;
    seek(minute + delta * Number(el("speed").value));
    if (animation) animation = requestAnimationFrame(advance);
  }
  animation = requestAnimationFrame(advance);
  el("play").textContent = tr("Pause", "Пауза");
};
el("prev").onclick = () => jump(events.findLast(e => e.t < minute - eps)?.t ?? 0);
el("next").onclick = () => jump(events.find(e => e.t > minute + eps)?.t ?? run.makespan_minutes);
el("time").oninput = () => jump(Number(el("time").value));
el("station").onchange = () => { stationId = el("station").value; seek(minute); };
canvas.onclick = e => {
  const hit = benchmarkHit(canvas, e);
  if (hit?.truckId) follow(hit.truckId);
  if (hit?.stationId) {
    el("station").value = stationId = hit.stationId;
    seek(minute);
  }
};
el("route").onclick = () => {
  const list = events.filter(e => e.van === truckId);
  for (const s of currentRoute().traversals) {
    list.push({t:s.depart_minute, text:s.edge_id + " · " + num(roads.get(s.edge_id).distance_km) + tr(" km · Arrive ", " км · Прибытие ") + num(s.arrive_minute) + tr(" min", " мин")});
  }
  eventList(tr("Van ", "Фургон ") + truckId + tr(" · Route sheet", " · Маршрут"), list.sort((a,b) => a.t - b.t));
};
document.addEventListener("visibilitychange", () => { if (document.hidden && animation) jump(minute); });
new ResizeObserver(draw).observe(canvas);

function table(headers, rows) {
  const grid = node("table");
  const head = grid.createTHead().insertRow();
  headers.forEach(title => head.append(node("th", title)));
  const body = grid.createTBody();
  for (const values of rows) {
    const row = body.insertRow();
    values.forEach(v => row.insertCell().textContent = v);
  }
  return grid;
}

function showCaseResults(visible) {
  for (const id of ["team-report", "paired", "download"]) el(id).hidden = !visible;
}

function reportSuite() {
  el("report").hidden = false;
  showCaseResults(false);
  el("group-means").replaceChildren();
  reportPairs();
  const own = catalogue.map(row => ({team: row.metrics.team, previous: previousRelease[row.id]}))
    .filter(p => p.team.complete && p.previous?.complete);
  el("previous-note").textContent = own.length
    ? tr("Versus previous hill climbing · ", "Относительно прежнего hill climbing · ") + own.length + tr(" completed pairs", " завершённых сценариев")
    : tr("Previous scores unavailable", "Прошлые результаты недоступны");
  el("previous-counts").replaceChildren();
  if (own.length) comparePairs(own, "team", "previous", "previous-counts");
  const teams = catalogue.map(row => row.metrics.team);
  const valid = teams.filter(r => !r.error);
  const full = valid.filter(r => r.complete);
  el("results-link").textContent = full.length + " / " + teams.length + tr(" complete · Results & method ↓", " выполнено · Итоги ↓");
  el("suite-summary").textContent = tr("Relay’s explicit routes passed validation on ", "Маршруты Relay прошли проверку в ") + valid.length + tr(" of ", " из ") +
    teams.length + tr(" cases. ", " сценариях. ") + full.length + tr(" complete · ", " выполнено · ") + (valid.length - full.length) + tr(" partial · ", " частично · ") +
    (teams.length - valid.length) + tr(" invalid.", " с ошибками.");
  const groups = ["edge", "easy", "medium", "hard"].map(key => {
    const rows = catalogue.filter(row => row.difficulty === key).map(row => row.metrics.team);
    const complete = rows.filter(r => r.complete);
    const mean = metric => complete.length ? num(complete.reduce((sum, r) => sum + r[metric], 0) / complete.length) : "—";
    return [tr(key === "edge" ? "Controls" : key, {edge:"Контроль",easy:"Лёгкие",medium:"Средние",hard:"Сложные"}[key]), complete.length + " / " + rows.length, mean("distance_km"), mean("makespan_minutes")];
  });
  el("group-means").append(node("p", tr("Averages for complete runs only", "Средние значения для полных решений")), table([tr("Group", "Группа"), tr("Complete", "Готово"), tr("Avg km", "Ср. км"), tr("Avg min", "Ср. мин")], groups));
}

el("opponent").onchange = reportPairs;

function reportPairs() {
  const opponent = el("opponent").value;
  el("pair-counts").replaceChildren();
  const pairs = catalogue.map(row => row.metrics).filter(p => p.stops.complete && p[opponent].complete);
  el("paired-note").textContent = tr("Both completed · ", "Оба плана выполнены · ") + pairs.length;
  comparePairs(pairs, "stops", opponent, "pair-counts");
}

function comparePairs(pairs, method, opponent, container) {
  function compare(metric) {
    const deltas = pairs.map(p => p[method][metric] - p[opponent][metric]);
    return [deltas.filter(v => v < -eps).length, deltas.filter(v => Math.abs(v) <= eps).length, deltas.filter(v => v > eps).length];
  }
  for (const [label, key] of [[tr("Distance", "Пробег"), "distance_km"], [tr("Finish time", "Время рейсов"), "makespan_minutes"]]) {
    const [lower, tied, higher] = compare(key);
    const row = node("div");
    row.className = "comparison";
    const sum = method => pairs.reduce((total, p) => total + p[method][key], 0);
    const reference = sum(opponent);
    const change = reference ? 100 * (sum(method) / reference - 1) : null;
    const delta = change === null ? "—" : (change > 0 ? "+" : "") + change.toFixed(2).replace(".", tr(".", ",")) + "%";
    row.append(node("b", label + tr(" · mean ", " · в среднем ") + delta), node("span", lower + tr(" lower · ", " меньше · ") + tied + tr(" tied · ", " поровну · ") + higher + tr(" higher", " больше")));
    const bar = node("div");
    for (const count of [lower, tied, higher]) {
      const part = node("i");
      part.style.flex = count;
      bar.append(part);
    }
    row.append(bar);
    el(container).append(row);
  }
}

function reportCase() {
  const headers = [tr("Plan", "План"), tr("Status", "Итог"), tr("Missing", "Дефицит"), tr("km", "км"), tr("min", "мин")];
  function metrics(label, result) {
    return [label, score(result), result.unmet_target ?? "—",
      result.error ? "—" : num(result.distance_km), result.error ? "—" : num(result.makespan_minutes)];
  }
  const own = [metrics(tr("Now", "Сейчас"), record.team)];
  if (previousRelease[scenario.id]) own.push(metrics(tr("Previous", "Раньше"), previousRelease[scenario.id]));
  el("team-report").replaceChildren(node("p", scenario.id), table(headers, own));
  el("paired").replaceChildren(node("p", scenario.id), table(headers, [metrics("Hill climbing", record.stops), metrics(tr("Baseline", "Базовый"), record.baseline), metrics("Greedy", record.greedy)]));
  el("download").disabled = !record.solution || !!record.team.error;
  showCaseResults(true);
}

el("download").onclick = () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(record.solution, null, 2)], {type: "application/json"}));
  const link = node("a");
  link.href = url;
  link.download = scenario.id + ".relay.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};

function syncFullscreen() {
  const fallback = desk.classList.contains("expanded");
  const active = fallback || document.fullscreenElement === desk;
  for (const item of document.querySelectorAll(".top,.intro,#report")) item.inert = fallback;
  el("expand").setAttribute("aria-pressed", active);
  el("expand").textContent = active ? tr("Exit full screen", "Свернуть") : tr("Full screen", "На весь экран");
}
document.addEventListener("fullscreenchange", syncFullscreen);
el("expand").onclick = async () => {
  if (document.fullscreenElement === desk) return document.exitFullscreen();
  if (desk.classList.contains("expanded")) desk.classList.remove("expanded");
  else {
    try { await desk.requestFullscreen(); }
    catch { desk.classList.add("expanded"); }
  }
  syncFullscreen();
};
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && desk.classList.contains("expanded") && !el("details").open) el("expand").click();
});
el("browse").onclick = () => {
  pause();
  filterCases();
  el("catalogue").showModal();
};
el("method").onchange = startRun;
for (const id of ["search", "period", "group"]) el(id).oninput = filterCases;
for (const btn of document.querySelectorAll("[data-close]")) btn.onclick = () => btn.closest("dialog").close();

window.refreshLanguage = () => {
  if (catalogue) reportSuite();
  if (!record || el("method").disabled) {
    if (catalogue && !el("browse").disabled && !el("message").querySelector("button")) {
      message(tr("Scenario unavailable. Choose a case from the catalogue.", "Сценарий не найден. Выберите другой из списка."));
    }
    return;
  }
  const position = minute;
  const selectedTruck = truckId;
  const playing = Boolean(animation);
  el("station").options[0].textContent = tr("Follow next stop", "По маршруту");
  reportCase();
  startRun();
  if (run.error) return;
  truckId = selectedTruck;
  seek(position);
  if (playing) el("play").click();
};

async function init() {
  message(tr("Loading verified replays…", "Загружаем проверенные маршруты…"));
  try {
    [catalogue, previousRelease] = await Promise.all([
      asset("index.json?v=adaptive1").then(r => r.json()),
      asset("cde789e.json").then(r => r.json()).catch(() => ({})),
    ]);
    reportSuite();
    const query = new URLSearchParams(location.search);
    el("method").value = modes.includes(query.get("run")) ? query.get("run") : "team";
    const id = query.get("case") || "easy_morning_s11";
    const row = catalogue.find(row => row.id === id);
    if (row) return loadCase(row);
    el("browse").disabled = false;
    message(tr("Scenario unavailable. Choose a case from the catalogue.", "Сценарий не найден. Выберите другой из списка."));
  } catch (error) {
    message(tr("Could not load the catalogue. ", "Не удалось загрузить список. ") + error.message, init);
  }
}
init();
