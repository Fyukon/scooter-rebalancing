"use strict";

const el = id => document.getElementById(id);
const eps = 1e-9;
const num = value => value.toFixed(2);
const canvas = el("graph");
const desk = el("desk");
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
let catalogue, shard, record, scenario, run, mode, trucks, roads, stations;
let minute, truckId, stationId, events, animation, lastEvent;
const byId = list => new Map(list.map(item => [item.id, item]));
const score = result => result.error ? "Invalid" : result.complete ? "Complete" : "Partial";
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
  if (!response.ok) throw new Error("Download failed (" + response.status + ").");
  return response;
}

function filterCases() {
  const text = el("search").value.trim().toLowerCase();
  const rows = catalogue.filter(row => (!el("group").value || row.difficulty === el("group").value)
    && (!el("period").value || row.period === el("period").value) && row.id.includes(text));
  const featured = ["edge_closure_detour", "easy_daytime_s11", "medium_night_s36", "hard_morning_s11"];
  rows.sort((a, b) => Number(featured.includes(b.id)) - Number(featured.includes(a.id)) || a.id.localeCompare(b.id, "en", {numeric:true}));
  el("found").textContent = rows.length + " cases · " + el("method").selectedOptions[0].text;
  el("cases").replaceChildren(...rows.map(row => {
    const result = row.metrics[el("method").value];
    const btn = button(row.id, () => {
      el("catalogue").close();
      loadCase(row);
    });
    btn.append(node("small", result.error ? "Invalid" : score(result) + " · " + num(result.distance_km) + " km"));
    return btn;
  }));
  el("cases").scrollTop = 0;
}

function message(text, retry) {
  el("message").hidden = !text;
  el("message").textContent = text;
  if (retry) el("message").append(" ", button("Retry", retry));
}

async function loadCase(row) {
  pause();
  desk.hidden = el("report").hidden = true;
  el("method").disabled = el("browse").disabled = true;
  message("Loading " + row.id + "…");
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
    el("station").replaceChildren(new Option("Follow next stop", ""), ...scenario.stations.map(s => new Option(s.id, s.id)));
    reportCase();
    startRun();
    el("method").disabled = false;
  } catch (error) {
    message("Could not open " + row.id + ". " + error.message, () => loadCase(row));
  } finally {
    el("browse").disabled = false;
  }
}

function transfer(v) {
  return [v.drop && "Deliver " + v.drop, v.pickup && "Pick up " + v.pickup].filter(Boolean).join(" · ") + " at " + v.station_id;
}

function closure(e) {
  const first = roads.get(e.edge_ids[0]);
  return e.edge_ids.length === 2 ? first.from + " ↔ " + first.to : leg(first);
}

function startRun() {
  pause();
  mode = el("method").value;
  run = record[mode];
  const url = new URL(location.href);
  url.searchParams.set("case", scenario.id);
  url.searchParams.set("run", mode);
  history.replaceState(null, "", url);
  desk.hidden = Boolean(run.error);
  message(run.error ? scenario.id + " · Invalid submission. " + run.error : "");
  if (run.error) return;
  const end = run.makespan_minutes;
  truckId = (run.routes.find(r => r.visits.length) || run.routes[0]).truck_id;
  events = [];
  function add(t, text, van, station) {
    if (t <= end + eps) events.push({t, text, van, station});
  }
  el("incidents").replaceChildren(...scenario.events.map(e => {
    add(e.at_minute, "Road closed · " + closure(e));
    const btn = button(num(e.at_minute) + " min · " + closure(e), () => jump(e.at_minute));
    if (e.at_minute > end + eps) {
      btn.append(" · After finish");
      btn.disabled = true;
    }
    return btn;
  }));
  if (!scenario.events.length) el("incidents").textContent = "No scheduled closures.";
  const decisions = mode === "team" ? record.decisions
    : run.routes.flatMap(r => r.reroutes.map(d => ({...d, truck_id: r.truck_id})));
  if (decisions.length) truckId = decisions[0].truck_id;
  for (const d of decisions) {
    const source = mode === "team" ? "Relay" : "Evaluator";
    const label = d.truck_id + " · " + source + " reroute at " + d.node_id;
    add(d.at_minute, label + (d.new_edge_ids?.length ? " via " + roads.get(d.new_edge_ids[0]).to : " · No path"), d.truck_id);
    const btn = button(num(d.at_minute) + " min · " + label, () => {
      follow(d.truck_id);
      jump(d.at_minute);
    });
    btn.className = "decision";
    el("incidents").append(btn);
  }
  el("vans").replaceChildren(...run.routes.map(r => {
    for (const v of r.visits) add(v.at_minute, r.truck_id + " · " + transfer(v), r.truck_id, v.station_id);
    const btn = button(r.truck_id, () => follow(r.truck_id));
    btn.append(node("span"));
    return btn;
  }));
  events.sort((a, b) => a.t - b.t);
  el("case-id").textContent = scenario.id;
  el("case-info").textContent = stations.size + " stations · " + roads.size + " directed roads · " +
    scenario.period + " · " + (mode === "team" ? "Relay A*" : mode === "greedy" ? "Archive / evaluator" : "Relay / evaluator") +
    (scenario.difficulty === "edge" ? " · Schematic" : "");
  el("time").max = end;
  el("end").textContent = num(end) + " min";
  el("play").disabled = el("time").disabled = end === 0;
  el("status").textContent = score(run);
  el("totals").textContent = num(run.distance_km) + " km · " + num(end) + " min";
  el("score-note").textContent = run.unmet_target + " missing · Deadline " + scenario.deadline_minutes +
    " min · " + decisions.length + (mode === "team" ? " Relay" : " evaluator") + (decisions.length === 1 ? " reroute" : " reroutes");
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
    btn.setAttribute("aria-label", van.id + " · " + load + " scooters aboard");
    btn.lastElementChild.textContent = load + "/" + van.capacity;
    if (selected) {
      el("following").textContent = "Van " + van.id + " · " + load + " aboard";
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
  el("action").textContent = next ? transfer(next) + " · " + num(next.at_minute) + " min"
    : route.unserved_stops.length ? "Unserved stops" : route.visits.length ? "All stops served" : "No stops assigned";
  el("movement").textContent = road ? leg(roads.get(road.edge_id)) + " · " + num(roads.get(road.edge_id).distance_km) + " km"
    : "Parked · " + (route.traversals.length ? roads.get(route.traversals.at(-1).edge_id).to : trucks.get(truckId).start_node_id);
  const s = stations.get(stationId || next?.station_id || route.visits.at(-1)?.station_id) || scenario.stations[0];
  const diff = stock.get(s.id) - s.target;
  el("station-summary").textContent = s.id + " · " + stock.get(s.id) + " parked / " + s.target + " target · " +
    (diff > 0 ? diff + " spare" : diff < 0 ? -diff + " needed" : "On target");
  el("history").onclick = () => eventList(s.id + " · Recorded visits", events.filter(e => e.station === s.id));
  scenario.events.forEach((e, i) => el("incidents").children[i].classList.toggle("active", e.at_minute <= minute + eps));
}

function eventList(title, list) {
  pause();
  el("detail-title").textContent = title;
  el("detail-body").replaceChildren(...list.map(e => {
    const btn = button(num(e.t) + " min · " + e.text, () => {
      el("details").close();
      if (e.van) truckId = e.van;
      jump(e.t);
    });
    btn.className = "event";
    return btn;
  }));
  if (!list.length) el("detail-body").textContent = "No recorded visits.";
  el("details").showModal();
  el("detail-body").scrollTop = 0;
}

function draw() {
  if (!desk.hidden) drawBenchmarkMap(canvas, scenario, run, minute, truckId, stationId, mode === "team" ? record.decisions : []);
}

function seek(t) {
  minute = Math.max(0, Math.min(run.makespan_minutes, t));
  el("time").value = minute;
  el("clock").textContent = num(minute) + " min";
  const current = events.findLast(e => e.t <= minute + eps) || null;
  if (lastEvent !== current || lastTruck !== truckId) {
    const group = current ? events.filter(e => Math.abs(e.t - current.t) <= eps) : [];
    el("feed").replaceChildren(node("strong", num(current?.t || 0)),
      (group.find(e => !e.van) || group.find(e => e.van === truckId) || group[0])?.text || (run.makespan_minutes ? "Dispatch starts · Follow the gold route." : "No movement required."));
    if (group.length > 1) el("feed").append(button("+" + (group.length - 1) + " more", () => eventList("Simultaneous events", group)));
  }
  const done = minute >= run.makespan_minutes;
  if (done) pause();
  el("prev").disabled = !minute;
  el("next").disabled = done;
  if (!animation) el("play").textContent = done && minute ? "Replay" : "Play";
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
  el("play").textContent = minute && minute >= run?.makespan_minutes ? "Replay" : "Play";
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
    const delta = Math.max(0, now - last) / 1000;
    last = now;
    seek(minute + delta * Number(el("speed").value));
    if (animation) animation = requestAnimationFrame(advance);
  }
  animation = requestAnimationFrame(advance);
  el("play").textContent = "Pause";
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
    list.push({t:s.depart_minute, text:s.edge_id + " · " + num(roads.get(s.edge_id).distance_km) + " km · Arrive " + num(s.arrive_minute) + " min"});
  }
  eventList("Van " + truckId + " · Route sheet", list.sort((a,b) => a.t - b.t));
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

function reportSuite() {
  const teams = catalogue.map(row => row.metrics.team);
  const valid = teams.filter(r => !r.error);
  const full = valid.filter(r => r.complete);
  el("results-link").textContent = full.length + " / " + teams.length + " complete · Results & method ↓";
  el("suite-summary").textContent = "Relay’s explicit routes passed validation on " + valid.length + " of " +
    teams.length + " cases. " + full.length + " complete · " + (valid.length - full.length) + " partial · " +
    (teams.length - valid.length) + " invalid.";
  const pairs = catalogue.map(row => row.metrics).filter(p => p.stops.complete && p.greedy.complete);
  function compare(metric) {
    const deltas = pairs.map(p => p.stops[metric] - p.greedy[metric]);
    return [deltas.filter(v => v < -eps).length, deltas.filter(v => Math.abs(v) <= eps).length, deltas.filter(v => v > eps).length];
  }
  el("paired-note").textContent = "Across " + pairs.length + " cases completed by both, Relay compared with archive greedy";
  for (const [label, key] of [["Distance", "distance_km"], ["Finish time", "makespan_minutes"]]) {
    const [lower, tied, higher] = compare(key);
    const row = node("div");
    row.className = "comparison";
    const sum = method => pairs.reduce((total, p) => total + p[method][key], 0);
    const delta = sum("greedy") ? (100 * (sum("stops") / sum("greedy") - 1)).toFixed(1) + "%" : "—";
    row.append(node("b", label + " · mean " + delta), node("span", lower + " lower · " + tied + " tied · " + higher + " higher"));
    const bar = node("div");
    for (const count of [lower, tied, higher]) {
      const part = node("i");
      part.style.flex = count;
      bar.append(part);
    }
    row.append(bar);
    el("paired-note").parentElement.append(row);
  }
  const groups = ["edge", "easy", "medium", "hard"].map(key => {
    const rows = catalogue.filter(row => row.difficulty === key).map(row => row.metrics.team);
    const complete = rows.filter(r => r.complete);
    const mean = metric => complete.length ? num(complete.reduce((sum, r) => sum + r[metric], 0) / complete.length) : "—";
    return [key === "edge" ? "Controls" : key, complete.length + " / " + rows.length, mean("distance_km"), mean("makespan_minutes")];
  });
  el("download").after(node("p", "Averages for complete runs only"), table(["Group", "Complete", "Avg km", "Avg min"], groups));
}

function reportCase() {
  const headers = ["Plan", "Status", "Missing", "km", "min"];
  function metrics(label, result) {
    return [label, score(result), result.unmet_target ?? "—",
      result.error ? "—" : num(result.distance_km), result.error ? "—" : num(result.makespan_minutes)];
  }
  el("team-report").replaceChildren(node("p", scenario.id), table(headers, [metrics("Relay", record.team)]));
  el("paired").replaceChildren(node("p", scenario.id), table(headers, [metrics("Relay", record.stops), metrics("Greedy", record.greedy)]));
  el("download").disabled = !record.solution || !!record.team.error;
  el("report").hidden = false;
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
  el("expand").textContent = active ? "Exit full screen" : "Full screen";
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

async function init() {
  try {
    catalogue = await (await asset("index.json")).json();
    reportSuite();
    const query = new URLSearchParams(location.search);
    el("method").value = ["team","stops","greedy"].includes(query.get("run")) ? query.get("run") : "team";
    const id = query.get("case") || "medium_night_s36";
    const row = catalogue.find(row => row.id === id);
    if (row) return loadCase(row);
    el("browse").disabled = false;
    message("Scenario unavailable. Choose a case from the catalogue.");
  } catch (error) {
    message("Could not load the catalogue. " + error.message, init);
  }
}
init();
