const get = (id) => document.getElementById(id);
const canvas = get("road-map");
const pen = canvas.getContext("2d");
const roadSelect = get("road-select");
const timeline = get("timeline");
const scenarioSelect = document.getElementById("scenario");
const methods = [...document.querySelectorAll("[data-method]")];
const epsilon = 1e-8;
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
let activeServices = {};
let stockChanges = {};
let closedAt = {};
const blockedVans = new Set();

const view = {
  preset: "morning",
  method: "baseline",
  customEvents: [],
  data: null,
  minute: 0,
  index: 0,
  selectedVan: null,
  selectedRoad: "",
  loading: false,
  playing: false,
  animation: 0,
  renderedFrame: null,
};

const eventTitles = {
  arrive: "Van arrived",
  closure: "Road closure",
  deadline: "Deadline reached",
  depart: "Van departed",
  dropoff: "Scooters dropped off",
  invalid: "Run error",
  pickup: "Scooters picked up",
  reroute: "Remaining route replanned",
  service_start: "Service started",
  unreachable: "Destination unreachable",
};

const roads = {
  open: { color: "#93a9b5", width: 2.5, dash: [] },
  traveled: { color: "#79dcc5", width: 5, dash: [] },
  upcoming: { color: "#ffe297", width: 5, dash: [8, 6] },
  closed: { color: "#ff917e", width: 4, dash: [4, 5] },
};

function node(tag, className = "", content) {
  const element = document.createElement(tag);
  element.className = className;
  if (content !== undefined) element.textContent = content;
  return element;
}

function time(minute) {
  const seconds = Math.floor(minute * 60 + epsilon);
  const mm = String(Math.floor(seconds / 60)).padStart(2, "0");
  return `${mm}:${String(seconds % 60).padStart(2, "0")}`;
}

function measure(number, unit) {
  return `${new Intl.NumberFormat("en", { maximumFractionDigits: 2 }).format(number)} ${unit}`;
}

function nodeName(id) {
  return view.data.scenario.graph.nodes[id]?.label || id;
}

function zoneName(id) {
  const zones = view.data.scenario.zones;
  const zone = zones[id];
  if (!zone) return id;
  const shared = Object.values(zones).some(other => other !== zone && other.node_id === zone.node_id);
  return nodeName(zone.node_id) + (shared ? " · " + id : "");
}

function vanName(id) {
  const number = /^v(\d+)$/i.exec(id)?.[1];
  return number ? `Van ${number}` : id;
}

function actionName(action) {
  return action === "pickup" ? "Pick up" : "Drop off";
}

function lastMinute() {
  return view.data.result.frames.at(-1).minute;
}

function finished() {
  return view.data !== null && view.minute >= lastMinute() - epsilon;
}

function currentFrame() {
  return view.data.result.frames[view.index];
}

function mayCloseRoad() {
  return view.data !== null && !view.loading && !finished() && !view.alternate;
}

async function loadRun({ preset = view.preset, method = view.method, events = view.customEvents, minute = 0, road = "" } = {}) {
  if (view.loading) return;
  pause();
  view.loading = true;
  get("run-error").hidden = true;
  scenarioSelect.value = preset;
  renderControls();
  try {
    const data = await requestRun({ preset, method, events });
    if (!data.result?.frames?.length) throw new Error("The simulator returned no snapshots.");
    view.comparison = null;
    view.alternate = false;
    get("restore").hidden = true;
    get("order").value = "";
    get("import-status").textContent = "";
    Object.assign(view, { data, preset, method, customEvents: events, selectedRoad: road });
    const vans = Object.keys(data.scenario.vans);
    if (!vans.includes(view.selectedVan)) view.selectedVan = vans[0] ?? null;
    const edges = Object.entries(data.scenario.graph.edges);
    const options = edges.map(([id, edge]) => new Option(`${id} · ${nodeName(edge.start)} → ${nodeName(edge.end)} · ${edge.minutes} min`, id));
    roadSelect.replaceChildren(new Option("Select a directed road", ""), ...options);
    roadSelect.value = road;
    const nodeCount = Object.keys(data.scenario.graph.nodes).length;
    get("map").classList.toggle("city-map", nodeCount > 4);
    get("network-summary").textContent = `${nodeCount} nodes · ${edges.length} roads · ${Object.values(data.scenario.zones).reduce((sum, z) => sum + z.stock, 0)} scooters`;
    get("replay-end").textContent = time(lastMinute());
    const drops = data.plan.routes.flatMap(route => route.stops).filter(stop => stop.action === "dropoff");
    const goal = drops.reduce((sum, stop) => sum + stop.quantity, 0);
    const destinations = new Set(drops.map(stop => stop.zone_id)).size;
    get("mission").textContent = drops.length
      ? `Deliver ${goal} scooters to ${destinations} ${destinations === 1 ? "station" : "stations"} within ${data.scenario.deadline_min} minutes.`
      : "Follow the assigned vans and their stops.";
    seek(minute);
  } catch (error) {
    get("notice").textContent = `Could not load the run. ${error.message}`;
    get("run-error").hidden = false;
    get("retry").onclick = () => loadRun({preset, method, events, minute, road});
    if (!view.data) get("network-summary").textContent = "Scenario unavailable.";
  } finally {
    view.loading = false;
    renderControls();
  }
}

function renderControls() {
  const ready = view.data !== null;
  scenarioSelect.disabled = view.loading;
  get("compare").disabled = !ready || view.loading;
  get("restore").disabled = view.loading;
  if (!view.loading) scenarioSelect.value = view.preset;
  for (const button of methods) {
    button.disabled = view.loading;
    button.setAttribute("aria-pressed", !view.alternate && button.dataset.method === view.method);
  }
  get("reset").disabled = view.loading;
  const playButton = get("play");
  playButton.disabled = !ready || view.loading || lastMinute() <= 0;
  playButton.lastElementChild.textContent = view.playing ? "Pause" : finished() ? "Replay" : "Play";
  playButton.firstElementChild.classList.toggle("pause", view.playing);
  get("previous").disabled = !ready || view.loading || view.minute <= 0;
  get("next").disabled = !ready || view.loading || finished();
  timeline.disabled = !ready || view.loading;
  roadSelect.disabled = !mayCloseRoad();
  const blocked = ready ? currentFrame().blocked_edges : [];
  for (const option of roadSelect.options) option.disabled = blocked.includes(option.value);
  get("close-road").disabled = !mayCloseRoad() || !view.selectedRoad || blocked.includes(view.selectedRoad);

  const pill = get("run-state");
  const result = view.data?.result;
  const endStatus = result?.status === "completed" ? "Completed" : result?.status === "partial" ? "Incomplete" : "Invalid";
  const stateLabel = view.loading ? "Loading" : !ready ? "Unavailable" : finished() ? endStatus : view.playing ? "Playing" : "Paused";
  pill.lastElementChild.textContent = stateLabel;
  pill.classList.toggle("problem", (!ready && !view.loading) || (finished() && (!result.deadline_met || result.status !== "completed")));
}

function selectRoad(id) {
  view.selectedRoad = id;
  roadSelect.value = id;
  renderControls();
  drawMap();
}

function seek(minute) {
  view.minute = Math.max(0, Math.min(lastMinute(), minute));
  view.index = Math.max(0, view.data.result.frames.findLastIndex((frame) => frame.minute <= view.minute + epsilon));
  get("clock").textContent = time(view.minute);
  const horizon = lastMinute();
  timeline.max = horizon;
  timeline.value = view.minute;
  timeline.style.setProperty("--progress", `${(horizon ? view.minute / horizon : 0) * 100}%`);
  timeline.setAttribute("aria-valuetext", `${time(view.minute)} elapsed`);
  if (view.renderedFrame !== currentFrame() || view.renderedFinish !== finished()) renderSnapshot();
  renderControls();
  drawMap();
}

function pause() {
  view.playing = false;
  cancelAnimationFrame(view.animation);
}

function play() {
  if (view.playing) {
    pause();
    drawMap();
    renderControls();
    return;
  }
  if (finished()) seek(0);
  const started = performance.now();
  const from = view.minute;
  view.playing = true;
  renderControls();
  function advance(now) {
    if (!view.playing) return;
    const minute = from + (now - started) / 1400;
    if (minute >= lastMinute()) pause();
    seek(minute);
    if (view.playing) view.animation = requestAnimationFrame(advance);
  }
  view.animation = requestAnimationFrame(advance);
}

function step(direction) {
  pause();
  const frames = view.data.result.frames;
  const target = direction > 0
    ? frames.find((frame) => frame.minute > view.minute + epsilon)
    : frames.findLast((frame) => frame.minute < view.minute - epsilon);
  seek(target?.minute ?? 0);
}

function renderSnapshot() {
  const frameChanged = view.renderedFrame !== currentFrame();
  view.renderedFrame = currentFrame();
  view.renderedFinish = finished();
  const history = view.data.result.frames.slice(0, view.index + 1).flatMap(
    (frame) => frame.events.map((event) => ({ minute: frame.minute, ...event })),
  );
  const actual = history.filter((event) => event.van_id === view.selectedVan);
  const failed = actual.some((event) => event.kind === "unreachable" || event.kind === "invalid");
  activeServices = {};
  stockChanges = {};
  closedAt = {};
  blockedVans.clear();
  for (const event of history) {
    if (event.kind === "unreachable" || event.kind === "invalid") blockedVans.add(event.van_id);
    if (event.kind === "service_start") activeServices[event.van_id] = event;
    else if (event.kind === "pickup" || event.kind === "dropoff") {
      delete activeServices[event.van_id];
      const id = view.data.scenario.zones[event.zone_id].node_id;
      const previous = stockChanges[id];
      const delta = event.kind === "pickup" ? -event.quantity : event.quantity;
      stockChanges[id] = { minute: event.minute, delta: delta + (previous?.minute === event.minute ? previous.delta : 0) };
    } else if (event.kind === "closure") {
      for (const id of event.edge_ids) closedAt[id] ??= event.minute;
    }
  }
  const frame = currentFrame();
  const delivered = history.reduce((sum, event) => sum + (event.kind === "dropoff" ? event.quantity : 0), 0);
  get("fleet-delivered").textContent = delivered;
  get("fleet-onboard").textContent = Object.values(frame.vans).reduce((sum, van) => sum + van.load, 0);
  get("fleet-shortage").textContent = Object.entries(view.data.scenario.zones).reduce(
    (sum, [id, zone]) => sum + Math.max(0, zone.target - frame.stocks[id]), 0,
  );
  if (frameChanged) renderMapEvents(frame);
  renderUpdate(history);
  renderFleet(failed);
  renderEvents(history);
  renderRoute(actual, failed);
  renderOutcome();
}

function mapCaption(event) {
  const edges = view.data.scenario.graph.edges;
  const location = event.zone_id && zoneName(event.zone_id);
  switch (event.kind) {
    case "depart": return `Heading to ${nodeName(edges[event.edge_id].end)}`;
    case "arrive": return `Arrived at ${nodeName(event.node_id)}`;
    case "pickup":
    case "dropoff": {
      const action = event.kind === "pickup" ? `Picked up ${event.quantity} at` : `Delivered ${event.quantity} to`;
      return `${action} ${location} · ${event.load_before} → ${event.load_after} aboard`;
    }
    case "service_start":
      return `${event.action === "pickup" ? "Loading" : "Unloading"} ${event.quantity} at ${location}`;
    case "closure": {
      const roads = event.edge_ids.map(id => `${nodeName(edges[id].start)} → ${nodeName(edges[id].end)}`);
      return "Closed · " + roads.join(", ");
    }
    case "reroute": {
      const first = edges[event.remaining_edges_after[0]];
      return first ? "Detour via " + nodeName(first.end) : "No detour available";
    }
    case "unreachable": return `Cannot reach ${location}`;
    default: return event.message;
  }
}

function renderMapEvents(frame) {
  const list = get("map-events");
  const count = frame.events.length;
  get("map-time").textContent = time(frame.minute);
  get("map-count").textContent = count === 1 ? "1 event" : `${count} events`;
  const urgent = e => ["unreachable", "invalid", "closure", "reroute"].includes(e.kind);
  const events = [...frame.events].sort((a, b) => Number(urgent(b)) - Number(urgent(a)));
  list.replaceChildren(...events.map(event => {
    const row = node("li", event.kind);
    if (event.van_id) row.append(node("strong", "", vanName(event.van_id) + " · "));
    row.append(mapCaption(event));
    return row;
  }));
  if (!count) list.append(node("li", "", "No activity at this time"));
  get("map-count").setAttribute("aria-expanded", "false");
  list.classList.remove("expanded");
  list.scrollTop = 0;
  updateCaptionControl();
}

function updateCaptionControl() {
  const list = get("map-events");
  get("map-count").disabled = !list.classList.contains("expanded") && list.scrollHeight <= list.clientHeight;
}

get("map-count").addEventListener("click", () => {
  const expanded = get("map-events").classList.toggle("expanded");
  get("map-count").setAttribute("aria-expanded", String(expanded));
  if (expanded && view.playing) play();
  if (!expanded) get("map-events").scrollTop = 0;
});
new ResizeObserver(updateCaptionControl).observe(get("map-events"));

function renderUpdate(history) {
  const frame = currentFrame();
  const van = frame.vans[view.selectedVan];
  const road = view.data.scenario.graph.edges;
  const important = history.filter(e => !e.van_id || e.van_id === view.selectedVan)
    .filter(e => ["closure", "reroute", "unreachable", "invalid", "pickup", "dropoff", "service_start"].includes(e.kind));
  const incident = frame.events.findLast(e => e.kind === "closure");
  const outcome = incident && frame.events.findLast(e =>
    e.van_id === view.selectedVan && ["reroute", "unreachable", "invalid"].includes(e.kind)
  );
  const event = outcome || incident || important.at(-1);
  let title = "Awaiting dispatch";
  let detail = "Step through the route to follow the next event.";
  let tone = "info";
  if (event) {
    title = eventTitles[event.kind];
    detail = event.message;
    if (event.kind === "service_start") {
      title = event.action === "pickup" ? "Loading scooters" : "Unloading scooters";
      detail = `${vanName(event.van_id)} is handling ${event.quantity} scooters at ${zoneName(event.zone_id)}.`;
    } else if (event.kind === "closure") {
      title = "Road closure reported";
      detail = "";
      if (van?.edge_id) detail = "The van can finish the road it already entered.";
      tone = "alert";
    } else if (event.kind === "unreachable" || event.kind === "invalid") {
      title = event.kind === "unreachable" ? "No route to the next stop" : "Plan cannot continue";
      detail = event.kind === "unreachable" && van ? `${vanName(view.selectedVan)} is at ${nodeName(van.node_id)} with ${van.load} scooters onboard.` : event.message;
      tone = "alert";
    } else if (event.kind === "reroute" && event.remaining_edges_after.length) {
      const nodes = event.remaining_edges_after.map(id => nodeName(road[id].end));
      title = "Detour in effect";
      detail = "New route: " + [nodeName(road[event.remaining_edges_after[0]].start), ...nodes].join(" → ") + ".";
    } else if (event.kind === "pickup" || event.kind === "dropoff") {
      title = event.kind === "pickup" ? "Scooters picked up" : "Delivery recorded";
      detail = `${vanName(event.van_id)} ${event.kind === "pickup" ? "collected" : "delivered"} ${event.quantity} scooters at ${zoneName(event.zone_id)}.`;
    }
    if (outcome || event.kind === "closure") {
      const closures = history.filter(e => e.minute === event.minute && e.kind === "closure");
      const closed = [...new Set(closures.flatMap(e => e.edge_ids))].map(id => nodeName(road[id].start) + " → " + nodeName(road[id].end));
      detail = `Closed: ${closed.join(", ")}. ${detail}`.trim();
      tone = "alert";
    }
  }
  get("dispatch-update").dataset.tone = tone;
  const timestamp = event ? `Dispatch · ${time(event.minute)}` : "Dispatch";
  for (const [id, text] of [["update-time", timestamp], ["update-title", title], ["update-detail", detail]]) {
    if (get(id).textContent !== text) get(id).textContent = text;
  }
}

function renderFleet(failed) {
  const { scenario, plan } = view.data;
  const frame = currentFrame();
  const vans = Object.keys(scenario.vans);
  const tabs = get("van-tabs");
  const existingTabs = [...tabs.children];
  tabs.hidden = vans.length < 2;
  if (vans.some((id, index) => existingTabs[index]?.dataset.van !== id) || existingTabs.length !== vans.length) {
    tabs.replaceChildren(...vans.map((id) => {
      const tab = node("button", "", vanName(id));
      tab.dataset.van = id;
      tab.addEventListener("click", () => {
        view.selectedVan = id;
        renderSnapshot();
        drawMap();
      });
      return tab;
    }));
  }
  for (const tab of tabs.children) tab.setAttribute("aria-pressed", tab.dataset.van === view.selectedVan);

  const panel = get("van-status");
  const van = frame.vans[view.selectedVan];
  if (!van) {
    get("map-task").textContent = "No vans assigned";
    panel.replaceChildren(node("p", "empty", "No vans assigned."));
  } else {
    const edge = scenario.graph.edges[van.edge_id];
    const route = plan.routes.find((item) => item.van_id === view.selectedVan);
    const service = activeServices[view.selectedVan];
    const nextStop = route?.stops[van.next_stop_index + (service ? 1 : 0)];
    const capacity = scenario.vans[view.selectedVan].capacity;
    const heading = node("div", "van-heading");
    const headingText = node("div");
    const location = service ? `${service.action === "pickup" ? "Loading" : "Unloading"} ${service.quantity} · ${zoneName(service.zone_id)}` : edge ? `${nodeName(edge.start)} → ${nodeName(edge.end)}` : `At ${nodeName(van.node_id)}`;
    headingText.append(node("h3", "", vanName(view.selectedVan)), node("p", "van-caption", location));
    heading.append(node("i", "vehicle-icon"), headingText);
    const load = node("div", "load");
    const label = node("div", "load-label");
    label.append(node("span", "", "Scooters onboard"), node("strong", "", `${van.load} / ${capacity}`));
    const meter = node("meter");
    meter.max = Math.max(1, capacity);
    meter.value = van.load;
    meter.setAttribute("aria-label", "Van load");
    load.append(label, meter);
    const stop = node("div", "next-stop");
    const stopLabel = nextStop
      ? `${actionName(nextStop.action)} ${nextStop.quantity} · ${zoneName(nextStop.zone_id)}`
      : service ? "Final stop in progress" : route?.stops.length ? "All stops served" : "No stops assigned";
    stop.append(node("span", "", (failed || finished()) && nextStop ? "Unfinished" : "Next stop"), node("strong", "", stopLabel));
    const intent = failed ? "Blocked · " + stopLabel : nextStop ? "Next · " + stopLabel : stopLabel;
    get("map-task").textContent = `${vanName(view.selectedVan)} · ${van.load} scooters aboard · ${intent}`;
    panel.replaceChildren(heading, load, stop);
  }

  const bars = [];
  const maxStock = Math.max(1, ...Object.values(scenario.zones).flatMap(z => [z.stock, z.target]));
  const stockRows = Object.entries(scenario.zones).map(([id, zone]) => {
    const current = frame.stocks[id];
    const row = node("div", "stock-row");
    const status = current < zone.target ? "deficit" : current > zone.target ? "surplus" : "on target";
    const bar = node("div", "balance-bar " + status);
    bar.append(node("strong", "", zoneName(id)), node("span", "", current + " / " + zone.target));
    bar.style.setProperty("--stock", current / maxStock * 100 + "%");
    bar.style.setProperty("--target", zone.target / maxStock * 100 + "%");
    bars.push(bar);
    const dot = node("i", status);
    dot.title = status;
    row.append(dot, node("span", "", zoneName(id) + (current < zone.target ? ` · needs ${zone.target - current}` : current === zone.target ? " · on target" : ` · surplus ${current - zone.target}`)), node("strong", "stock-value", `${current} / ${zone.target}`));
    return row;
  });
  get("bars").replaceChildren(...bars);
  get("stock-values").replaceChildren(...stockRows);
}

function renderEvents(history) {
  get("event-count").textContent = `${history.length} ${history.length === 1 ? "event" : "events"}`;
  const rows = [...history].reverse().map((event) => {
    const item = node("li", `event-row ${event.kind}`);
    const timestamp = node("time", "", time(event.minute));
    timestamp.dateTime = `PT${Math.round(event.minute * 60)}S`;
    const detail = node("div");
    const title = eventTitles[event.kind] || event.kind.replaceAll("_", " ");
    detail.append(node("strong", "", event.van_id ? `${title} · ${vanName(event.van_id)}` : title));
    if (event.kind === "reroute") {
      const before = event.remaining_edges_before.join(" → ");
      const after = event.remaining_edges_after.join(" → ");
      detail.append(node("p", "", after ? `Replaced ${before} with ${after}.` : `No alternate route for ${before}.`));
    } else if (event.kind === "pickup" || event.kind === "dropoff") {
      const scooters = event.quantity === 1 ? "scooter" : "scooters";
      detail.append(node("p", "", `${event.quantity} ${scooters} at ${zoneName(event.zone_id)} · onboard ${event.load_before} → ${event.load_after}`));
    } else if (event.kind === "closure" || event.edge_id) {
      const names = (event.edge_ids || [event.edge_id]).map(id => {
        const road = view.data.scenario.graph.edges[id];
        return `${nodeName(road.start)} → ${nodeName(road.end)} · ${id}`;
      });
      detail.append(node("p", "", names.join(", ")));
    } else if (event.kind === "service_start") {
      detail.append(node("p", "", `${actionName(event.action)} ${event.quantity} · ${zoneName(event.zone_id)}`));
    } else if (event.message) {
      detail.append(node("p", "", event.message));
    }
    item.append(timestamp, detail);
    return item;
  });
  get("event-list").replaceChildren(...(rows.length ? rows : [node("li", "empty", "No events yet.")]));
}

function table(headers, rows) {
  const result = node("table");
  const head = result.createTHead().insertRow();
  for (const header of headers) {
    const cell = node("th", "", header);
    cell.scope = "col";
    head.append(cell);
  }
  const body = result.createTBody();
  for (const { values, style } of rows) {
    const row = body.insertRow();
    for (const value of values) row.insertCell().textContent = value;
    if (style) row.lastElementChild.className = style;
  }
  return result;
}

function renderRoute(actual, failed) {
  const panel = get("route-content");
  const van = currentFrame().vans[view.selectedVan];
  if (!van) {
    get("route-van").textContent = "No vans assigned";
    panel.replaceChildren();
    return;
  }
  get("route-van").textContent = vanName(view.selectedVan);
  const stops = view.data.plan.routes.find((route) => route.van_id === view.selectedVan)?.stops ?? [];
  const service = actual.filter((event) => event.kind === "pickup" || event.kind === "dropoff");
  const stopRows = stops.map((stop, index) => {
    const done = service[index];
    const active = !failed && !finished() && index === van.next_stop_index;
    let state = failed || finished() ? "Unserved" : "Planned";
    if (done) state = time(done.service_end_min ?? done.minute);
    else if (active && activeServices[view.selectedVan]) state = stop.action === "pickup" ? "Loading" : "Unloading";
    else if (active) state = "Next";
    return { values: [zoneName(stop.zone_id), `${actionName(stop.action)} ${stop.quantity}`, state], style: done ? "done" : active ? "active" : "" };
  });

  const roadsUsed = [];
  for (const event of actual) {
    if (event.kind === "depart") roadsUsed.push({ id: event.edge_id, entry: event.minute, exit: null });
    if (event.kind === "arrive") {
      const leg = roadsUsed.findLast((road) => road.id === event.edge_id && road.exit === null);
      if (leg) leg.exit = event.minute;
    }
  }
  const legRows = roadsUsed.map((leg) => {
    const road = view.data.scenario.graph.edges[leg.id];
    return {
      values: [`${nodeName(road.start)} → ${nodeName(road.end)} · ${leg.id}`, time(leg.entry), leg.exit === null ? "In transit" : time(leg.exit)],
      style: leg.exit === null ? "active" : "done",
    };
  });
  panel.replaceChildren(
    node("h3", "", "Assigned stops"),
    stopRows.length ? table(["Station", "Action", "Served at"], stopRows) : node("p", "empty", "No stops assigned."),
    node("h3", "", "Actual road legs"),
    legRows.length ? table(["Directed road", "Entered", "Exited"], legRows) : node("p", "empty", "No roads entered yet."),
  );
}

function renderOutcome() {
  const result = view.data.result;
  const end = finished();
  document.querySelector(".outcome").hidden = !end;
  const hint = end ? result.reason || (result.status === "completed" ? "Run completed" : "Run incomplete") : "Available at the end of replay";
  get("outcome-hint").textContent = hint;
  get("distance").textContent = end ? measure(result.distance_km, "km") : "—";
  get("makespan").textContent = end && result.makespan_min != null ? measure(result.makespan_min, "min") : "—";
  get("deadline-status").textContent = end ? result.deadline_met ? "Met" : "Missed" : "—";
  get("deadline-status").classList.toggle("missed", end && !result.deadline_met);
  get("deficit").textContent = end ? `${result.deficit_at_deadline} ${result.deficit_at_deadline === 1 ? "scooter" : "scooters"}` : "—";
}

let layout = null;

function pointOn(line, fraction) {
  return { x: line.start.x + (line.end.x - line.start.x) * fraction, y: line.start.y + (line.end.y - line.start.y) * fraction };
}

function mapLayout(width, height) {
  const graph = view.data.scenario.graph;
  const nodes = Object.entries(graph.nodes);
  const x = nodes.map(([, point]) => point.x);
  const y = nodes.map(([, point]) => point.y);
  const xMin = Math.min(...x);
  const xMax = Math.max(...x);
  const yMin = Math.min(...y);
  const yMax = Math.max(...y);
  pen.font = "700 12px system-ui";
  const outerLabels = nodes.filter(([, p]) => p.x === xMin || p.x === xMax);
  const labelInset = Math.max(...outerLabels.map(([id]) => pen.measureText(nodeName(id)).width / 2)) + 12;
  const inset = Math.min(width * .12, labelInset);
  const top = get("balance-chart").offsetWidth ? 70 : 154;
  const bottom = height - 60;
  const sx = (width - 2 * inset) / (xMax - xMin || 1);
  const sy = (bottom - top) / (yMax - yMin || 1);
  const project = (x, y) => ({
    x: width / 2 + (x - (xMin + xMax) / 2) * Math.min(sx, sy),
    y: (top + bottom) / 2 + (y - (yMin + yMax) / 2) * Math.min(sx, sy),
  });
  const points = Object.fromEntries(nodes.map(([id, point]) => [id, project(point.x, point.y)]));
  const edges = Object.entries(graph.edges);
  const segments = edges.map(([id, edge]) => {
    const start = points[edge.start];
    const end = points[edge.end];
    const angle = Math.atan2(end.y - start.y, end.x - start.x);
    const reverse = edges.some(([, candidate]) => candidate.start === edge.end && candidate.end === edge.start);
    const offset = reverse ? 9 : 0;
    const dx = -Math.sin(angle) * offset;
    const dy = Math.cos(angle) * offset;
    return { id, edge, angle, start: { x: start.x + dx, y: start.y + dy }, end: { x: end.x + dx, y: end.y + dy } };
  });
  const background = document.createElement("canvas");
  background.width = canvas.width;
  background.height = canvas.height;
  const ctx = background.getContext("2d");
  ctx.scale(canvas.width / width, canvas.height / height);
  if (graph.basemap === "innopolis") {
    const colors = { parks: "#27584a", water: "#236079", buildings: "#476561", streets: "#617b78" };
    for (const [layer, paths] of Object.entries(innopolis)) {
      ctx.strokeStyle = ctx.fillStyle = colors[layer];
      for (const path of paths) {
        ctx.beginPath();
        for (const [x, y] of path) {
          const point = project(x, y);
          ctx.lineTo(point.x, point.y);
        }
        if (layer === "streets") ctx.stroke();
        else ctx.fill();
      }
    }
  }
  return { width, height, top, points, segments, background, scenario: view.data.scenario };
}

function drawMap() {
  if (!view.data) return;
  const { width, height } = canvas.getBoundingClientRect();
  const scale = Math.min(window.devicePixelRatio || 1, Math.sqrt(12000000 / (width * height)));
  const pxWidth = Math.round(width * scale);
  const pxHeight = Math.round(height * scale);
  if (canvas.width !== pxWidth || canvas.height !== pxHeight) {
    layout = null;
    canvas.width = pxWidth;
    canvas.height = pxHeight;
  }
  if (!layout || layout.width !== width || layout.height !== height || layout.scenario !== view.data.scenario) layout = mapLayout(width, height);
  pen.setTransform(scale, 0, 0, scale, 0, 0);
  pen.clearRect(0, 0, width, height);
  pen.drawImage(layout.background, 0, 0, width, height);

  const frame = currentFrame();
  const displayedMinute = reducedMotion.matches && view.playing ? frame.minute : view.minute;
  const vans = view.selectedVan ? [frame.vans[view.selectedVan]] : Object.values(frame.vans);
  const traveled = new Set(vans.flatMap((van) => van.traveled_edges));
  const upcoming = new Set(vans.flatMap((van) => [van.edge_id, ...van.remaining_edges]));
  for (const segment of layout.segments) {
    const color = frame.blocked_edges.includes(segment.id) ? "closed" : upcoming.has(segment.id) ? "upcoming" : traveled.has(segment.id) ? "traveled" : "open";
    drawRoad(segment, color, displayedMinute);
  }
  const route = view.data.plan.routes.find(item => item.van_id === view.selectedVan);
  const selected = frame.vans[view.selectedVan];
  const nextStop = route?.stops[selected.next_stop_index + (activeServices[view.selectedVan] ? 1 : 0)];
  const targetNode = nextStop && view.data.scenario.zones[nextStop.zone_id]?.node_id;
  const balances = new Map();
  for (const [id, zone] of Object.entries(view.data.scenario.zones)) {
    if (!balances.has(zone.node_id)) balances.set(zone.node_id, []);
    balances.get(zone.node_id).push({id, delta: frame.stocks[id] - zone.target});
  }
  const occupied = Object.values(layout.points).map(p => ({ x: p.x - 8, y: p.y - 8, w: 16, h: 16 }));
  for (const segment of layout.segments) {
    if (!frame.blocked_edges.includes(segment.id)) continue;
    const p = pointOn(segment, .55);
    occupied.push({ x: p.x - 11, y: p.y - 11, w: 22, h: 22 });
  }
  for (const [id, point] of Object.entries(layout.points)) {
    occupied.push(drawNode(point, id, balances.get(id), id === targetNode));
  }
  for (const [id, van] of Object.entries(frame.vans)) {
    const line = layout.segments.find((segment) => segment.id === van.edge_id);
    const fraction = line ? Math.max(0, Math.min(1, (displayedMinute - van.entry_min) / (van.exit_min - van.entry_min))) : 0;
    const point = line ? pointOn(line, fraction) : layout.points[van.node_id];
    if (!point) continue;
    const service = activeServices[id];
    if (service) {
      const progress = (displayedMinute - service.service_start_min) / (service.service_end_min - service.service_start_min);
      pen.beginPath();
      pen.strokeStyle = "#9ee3c8";
      pen.lineWidth = 3;
      pen.arc(point.x, point.y, 13, -Math.PI / 2, (2 * progress - .5) * Math.PI);
      pen.stroke();
    }
    drawVan(point, id, van.load, line && Math.cos(line.angle) < -.01, occupied);
  }
}

function drawRoad(segment, state, displayedMinute) {
  const { start, end, angle } = segment;
  const style = roads[state];
  pen.lineCap = "round";
  pen.beginPath();
  pen.moveTo(start.x, start.y);
  pen.lineTo(end.x, end.y);
  pen.lineWidth = 12;
  pen.strokeStyle = "#132b38";
  pen.stroke();
  if (segment.id === view.selectedRoad) {
    pen.lineWidth = 9;
    pen.strokeStyle = "#ffffff";
    pen.stroke();
  }
  pen.lineWidth = style.width;
  pen.strokeStyle = style.color;
  pen.lineDashOffset = state === "upcoming" && !reducedMotion.matches ? -view.minute * 14 : 0;
  pen.setLineDash(style.dash);
  pen.stroke();
  pen.setLineDash([]);
  pen.lineDashOffset = 0;

  const middle = pointOn(segment, .55);
  pen.save();
  pen.translate(middle.x, middle.y);
  pen.lineWidth = 2;
  if (state === "closed") {
    const age = displayedMinute - closedAt[segment.id];
    if (age >= 0 && age < 1 && !reducedMotion.matches) {
      pen.save();
      pen.globalAlpha = 1 - age;
      pen.strokeStyle = "#ffb294";
      pen.beginPath();
      pen.arc(0, 0, 11 + age * 13, 0, 2 * Math.PI);
      pen.stroke();
      pen.restore();
    }
    pen.fillStyle = "#452a30";
    pen.beginPath();
    pen.arc(0, 0, 9.5, 0, Math.PI * 2);
    pen.fill();
    pen.beginPath();
    pen.moveTo(-3.6, -3.6);
    pen.lineTo(3.6, 3.6);
    pen.moveTo(3.6, -3.6);
    pen.lineTo(-3.6, 3.6);
  } else {
    pen.rotate(angle);
    pen.beginPath();
    pen.moveTo(-2, -4);
    pen.lineTo(3, 0);
    pen.lineTo(-2, 4);
  }
  pen.stroke();
  pen.restore();

  if (state !== "closed" && layout.width >= 520 && layout.segments.length <= 12) {
    const box = pointOn(segment, .37);
    const text = `${segment.edge.minutes} min`;
    pen.font = "600 11px system-ui";
    const width = pen.measureText(text).width + 10;
    pen.fillStyle = "#18323c";
    pen.fillRect(box.x - width / 2, box.y - 20, width, 16);
    pen.fillStyle = "#e3efef";
    pen.textAlign = "center"; pen.textBaseline = "middle";
    pen.fillText(text, box.x, box.y - 12);
  }
}

function balanceColor(delta) {
  return delta < 0 ? "#ff9d9d" : delta > 0 ? "#87e7ca" : "#ceeca0";
}

function drawNode(point, id, zones = [], target) {
  const station = zones.length > 0;
  // Show each station separately. A surplus cannot cancel a neighbor's shortage.
  zones.sort((a, b) => a.id.localeCompare(b.id, "en"));
  const color = !station ? "#c2dade" : balanceColor(zones.some(z => z.delta < 0) ? -1 : Math.max(...zones.map(z => z.delta)));
  pen.beginPath();
  pen.fillStyle = color;
  pen.strokeStyle = target ? "#ffe4a8" : "#132b38";
  pen.lineWidth = target ? 4 : 2;
  pen.arc(point.x, point.y, station ? 8 : 5, 0, Math.PI * 2);
  pen.fill();
  pen.stroke();

  let label = nodeName(id);
  if (layout.width < 520) label = label.replace(/ (Center|Complex|Technopark|St)$/, "");
  const lines = zones.map(({id, delta}) => {
    const status = delta < 0 ? "Needs " + -delta : delta > 0 ? "Extra " + delta : "✓ Balanced";
    return {text: (zones.length > 1 ? id + " · " : "") + status, color: balanceColor(delta)};
  });
  const size = layout.width < 450 ? 11 : 13;
  pen.font = `${station ? 700 : 550} ${size}px system-ui`;
  const widths = lines.map(line => pen.measureText(line.text).width);
  const w = Math.max(pen.measureText(label).width, ...widths) + 14;
  const offset = station && Math.abs(point.x - layout.width / 2) > 48
    ? Math.sign(point.x - layout.width / 2) * (w / 2 - 11) : 0;
  const x = Math.max(w / 2 + 4, Math.min(point.x + offset, layout.width - w / 2 - 4));
  const h = size + 8 + lines.length * (size + 4);
  const y = zones.length > 1 && point.y + 14 + h > layout.height ? point.y - h - 14 : point.y + 14;
  const change = stockChanges[id];
  const flash = change && view.minute - change.minute < .9 && change.delta !== 0;
  pen.fillStyle = flash ? (change.delta > 0 ? "#b9edb7" : "#ffd691") : "#122b31";
  pen.beginPath();
  pen.roundRect(x - w / 2, y, w, h, 6);
  pen.fill();
  pen.lineWidth = target ? 2 : 1;
  pen.strokeStyle = target ? "#ffe4a8" : "#587675";
  pen.stroke();
  pen.textAlign = "center";
  pen.textBaseline = "middle";
  pen.fillStyle = flash ? "#142c31" : "#f1f6f3";
  pen.fillText(label, x, y + 4 + size / 2);
  lines.forEach((line, index) => {
    pen.fillStyle = flash ? "#142c31" : line.color;
    pen.fillText(line.text, x, y + 4 + size / 2 + (index + 1) * (size + 4), w - 10);
  });
  return { x: x - w / 2, y, w, h };
}

// Keep cargo tags apart when vans share a junction. A leader marks the actual position.
function vanBox(point, w, occupied) {
  const h = 41;
  let best, least = Infinity;
  for (const dy of [-56, -36, -78, 12, 57, -104]) {
    for (const dx of [0, -w * .68, w * .68, -w - 5, w + 5]) {
      const x = Math.max(4, Math.min(point.x + dx - w / 2, layout.width - w - 4));
      const y = point.y + dy;
      if (y < layout.top - 58 || y + h > layout.height - 4) continue;
      let overlap = 0;
      for (const box of occupied) {
        const sharedX = Math.min(x + w, box.x + box.w + 4) - Math.max(x, box.x - 4);
        const sharedY = Math.min(y + h, box.y + box.h + 4) - Math.max(y, box.y - 4);
        if (sharedX > 0 && sharedY > 0) overlap += sharedX * sharedY;
      }
      if (overlap < least) {
        best = { x, y, w, h };
        least = overlap;
        if (!overlap) return best;
      }
    }
  }
  return best;
}

function drawVan(point, id, load, facingLeft, occupied) {
  const service = activeServices[id];
  const activity = service ? (service.action === "pickup" ? "Loading" : "Unloading") : "";
  const blocked = blockedVans.has(id);
  const title = blocked ? vanName(id) + " · Blocked" : service
    ? `${vanName(id)} · ${activity} ${service.quantity}` : vanName(id);
  pen.font = "bold 11px system-ui";
  const box = vanBox(point, Math.max(83, pen.measureText(title).width + 12), occupied);
  occupied.push(box);
  const color = blocked ? "#ff9d9d" : id === view.selectedVan ? "#ffda86" : "#deeeef";
  pen.save();
  pen.beginPath();
  pen.moveTo(point.x, point.y);
  pen.lineTo(box.x + box.w / 2, box.y + box.h / 2);
  pen.strokeStyle = color;
  pen.lineWidth = 2;
  pen.stroke();
  pen.beginPath();
  pen.arc(point.x, point.y, 4, 0, Math.PI * 2);
  pen.fillStyle = color;
  pen.fill();
  pen.translate(box.x + box.w / 2, box.y);
  pen.beginPath();
  pen.roundRect(-box.w / 2, 0, box.w, box.h, 8);
  pen.fill();
  pen.fillStyle = "#132c31";
  pen.textAlign = "center";
  pen.textBaseline = "middle";
  pen.fillText(title, 0, 10);
  pen.font = "bold 14px system-ui";
  pen.fillText(String(load), 27, 28);
  // Scooter silhouette beside the live load count.
  pen.strokeStyle = "#132c31";
  pen.lineWidth = 1.7;
  pen.beginPath();
  pen.moveTo(1, 31); pen.lineTo(11, 31); pen.lineTo(9, 21); pen.lineTo(5, 21);
  pen.stroke();
  for (const x of [0, 12]) {
    pen.beginPath(); pen.arc(x, 33, 2, 0, Math.PI * 2); pen.fill();
  }
  pen.translate(-21, 36);
  if (facingLeft) pen.scale(-1, 1);
  pen.fillStyle = id === view.selectedVan ? "#ffcf70" : "#c2d4d7";
  pen.strokeStyle = "#152a33";
  pen.lineWidth = 2;
  pen.beginPath();
  pen.roundRect(-15, -16, 20, 13, 3);
  pen.roundRect(4, -13, 10, 10, [2, 5, 2, 0]);
  pen.fill(); pen.stroke();
  pen.fillStyle = "#193747";
  pen.fillRect(6, -11, 5, 4);
  for (const wheel of [-9, 8]) {
    pen.beginPath(); pen.arc(wheel, -3, 3, 0, Math.PI * 2); pen.fill();
    pen.strokeStyle = "#fff2c6"; pen.lineWidth = 1; pen.stroke();
  }
  pen.restore();
}

function roadAt(event) {
  const rect = canvas.getBoundingClientRect();
  const point = { x: event.clientX - rect.left, y: event.clientY - rect.top };
  let closest = null;
  let distance = 15;
  for (const segment of layout?.segments ?? []) {
    const dx = segment.end.x - segment.start.x;
    const dy = segment.end.y - segment.start.y;
    if (dx === 0 && dy === 0) continue;
    const projected = ((point.x - segment.start.x) * dx + (point.y - segment.start.y) * dy) / (dx * dx + dy * dy);
    if (projected < .12 || projected > .88 || currentFrame().blocked_edges.includes(segment.id)) continue;
    const onLine = pointOn(segment, projected);
    const separation = Math.hypot(onLine.x - point.x, onLine.y - point.y);
    if (separation >= distance) continue;
    closest = segment;
    distance = separation;
  }
  return closest;
}

scenarioSelect.addEventListener("change", () => loadRun({preset: scenarioSelect.value, events: []}));
for (const button of methods) {
  button.addEventListener("click", () => loadRun({ method: button.dataset.method, minute: view.minute, road: view.selectedRoad }));
}
get("reset").addEventListener("click", () => loadRun({ events: [] }));
get("play").addEventListener("click", play);
get("previous").addEventListener("click", () => step(-1));
get("next").addEventListener("click", () => step(1));
timeline.addEventListener("input", () => {
  pause();
  seek(Number(timeline.value));
});
roadSelect.addEventListener("change", () => selectRoad(roadSelect.value));
get("road-control").addEventListener("submit", (event) => {
  event.preventDefault();
  if (!mayCloseRoad() || get("close-road").disabled) return;
  const id = `manual-${view.customEvents.length + 1}`;
  const command = { id, minute: view.minute, edges: [view.selectedRoad] };
  loadRun({ events: [...view.customEvents, command], minute: view.minute, road: view.selectedRoad });
});
const network = document.querySelector(".network");
const fullMap = get("full-map");

function syncFullscreen() {
  const active = document.fullscreenElement === network || network.classList.contains("expanded-map");
  const fallback = network.classList.contains("expanded-map");
  for (const item of document.querySelectorAll(".topbar, .dispatch > :not(.deck), .fleet")) {
    item.inert = fallback;
  }
  if (fullMap.getAttribute("aria-pressed") !== String(active)) {
    layout = null;
    drawMap();
  }
  fullMap.setAttribute("aria-pressed", String(active));
  fullMap.textContent = active ? "Exit full screen" : "Full screen";
}
document.addEventListener("fullscreenchange", syncFullscreen);
fullMap.addEventListener("click", async () => {
  if (document.fullscreenElement === network) return document.exitFullscreen();
  if (network.classList.contains("expanded-map")) {
    network.classList.remove("expanded-map");
  } else {
    try {
      await network.requestFullscreen();
    } catch {
      // Embedded browsers and some phones only support filling the page viewport.
      network.classList.add("expanded-map");
    }
  }
  syncFullscreen();
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && !get("comparison").open && network.classList.contains("expanded-map")) fullMap.click();
});
canvas.addEventListener("click", (event) => {
  const road = mayCloseRoad() ? roadAt(event) : null;
  if (road) selectRoad(road.id);
});
canvas.addEventListener("pointermove", (event) => {
  canvas.style.cursor = mayCloseRoad() && roadAt(event) ? "pointer" : "";
});
const narrowLayout = matchMedia("(max-width: 760px)");
function placePlayback() {
  const playback = document.querySelector(".playback");
  if (narrowLayout.matches) {
    get("map").before(playback);
  } else {
    document.querySelector(".telemetry").after(playback);
  }
}
narrowLayout.addEventListener("change", placePlayback);
placePlayback();
new ResizeObserver(drawMap).observe(canvas);
loadRun();

const dialog = get("comparison");

function planName(key) {
  if (key === "ours") {
    const method = methods.find(button => button.dataset.method === view.method);
    return `Ours (${method.textContent})`;
  }
  return key === "reference" ? "Reference" : "Imported";
}

function replayPlan(key, close = true) {
  const { plan, result } = view.comparison[key];
  pause();
  view.alternate = key === "ours" ? false : key;
  get("restore").hidden = !view.alternate;
  get("restore").textContent = `${planName(key)} · Back to ${planName("ours")}`;
  Object.assign(view.data, {plan, result});
  get("replay-end").textContent = time(lastMinute());
  seek(0);
  if (close) dialog.close();
}

function showComparison() {
  const plans = Object.values(view.comparison);
  const keys = Object.keys(view.comparison);
  const { ours, reference } = view.comparison;
  get("compare-results").hidden = false;
  get("compare-status").textContent = reference.trials === 1
    ? "One transfer, one possible order. Try Morning rush or Evening for more choices."
    : "Best of " + reference.trials + " orders of the same trips on open roads · Same closures in replay.";
  const same = ours.order.join() === reference.order.join();
  get("compare-summary").textContent = same
    ? "Our plan matches the reference."
    : "The reference changes who carries which trip or when. Replay either plan to see the difference.";
  const assignments = keys.map(key => {
    const group = node("section");
    group.append(node("h3", "", planName(key)));
    const {order, plan} = view.comparison[key];
    let index = 0;
    for (const route of plan.routes) {
      for (let i = 0; i < route.stops.length; i += 2) {
        const from = route.stops[i];
        const to = route.stops[i + 1];
        group.append(node("p", "", `${vanName(route.van_id)} · #${order[index++]} · ${from.quantity} scooters · ${zoneName(from.zone_id)} → ${zoneName(to.zone_id)}`));
      }
    }
    return group;
  });
  get("assignments").replaceChildren(...assignments);
  const rows = [];
  const add = (label, value) => rows.push({values: [label, ...plans.map(value)]});
  add("Planning · ms", p => p.planning_ms == null ? "Unknown" : p.planning_ms < .1 ? "<0.1" : p.planning_ms.toFixed(1));
  add("Trip order", p => p.order.join("·"));
  add("Extra trials", p => p.trials ?? "Unknown");
  for (const [phase, label] of [["forecast", "Open roads"], ["result", "Replay"]]) {
    add(label + " · status", p => p[phase].status);
    rows.at(-1).style = "phase";
    if (plans.some(p => p[phase].reason)) add(label + " · reason", p => p[phase].reason || "—");
    add(label + " · deadline", p => p[phase].deadline_met ? "Met" : "Missed");
    add("Missing at deadline", p => p[phase].deficit_at_deadline);
    add("Distance · km", p => p[phase].distance_km);
    add("Finish · min", p => p[phase].makespan_min ?? "Incomplete");
  }
  get("compare-table").replaceChildren(table(["Metric", ...keys.map(planName)], rows));
  get("compare-play").replaceChildren(...keys.map(key => {
    const button = node("button", "button secondary", "Replay " + planName(key).toLowerCase());
    button.onclick = () => replayPlan(key);
    return button;
  }));
  const { graph, zones, vans, deadline_min, service_minutes_per_scooter } = view.data.scenario;
  get("prompt").value = "Reassign trips to vans. Each consecutive pickup/dropoff pair is a trip, numbered from 1 across routes in listed order. Keep each van's number of trips. Return only a JSON array of trip numbers in the new order, filling the first van's slots, then the next. Vans start simultaneously at minute zero. Use fastest directed paths (shortest km breaks ties), respecting loads and capacities. Both pickup and dropoff take service_minutes_per_scooter times quantity. No return trip. Meet the deadline first, then minimize shortage at deadline, prefer completion, minimize total km, then finish time.\n" +
    JSON.stringify({edges: graph.edges, zones, vans, deadline_min, service_minutes_per_scooter, routes: ours.plan.routes});
}

async function comparePlans(importing = false) {
  if (view.loading) return;
  pause();
  drawMap();
  if (!importing) {
    dialog.showModal();
    if (view.comparison) {
      renderControls();
      return showComparison();
    }
    get("compare-results").hidden = true;
  }
  const status = get(importing ? "import-status" : "compare-status");
  status.textContent = importing ? "Checking trip order…" : "Testing trip orders on open roads…";
  view.loading = true;
  get("import").disabled = true;
  get("compare-play").inert = true;
  renderControls();
  try {
    const order = importing ? JSON.parse(get("order").value) : undefined;
    if (importing && !Array.isArray(order)) throw new Error("Paste a JSON array of trip numbers.");
    const response = await requestRun({preset: view.preset, method: view.method, events: view.customEvents, compare: true, order});
    view.comparison = {...view.comparison, ...response};
    if (importing && view.alternate === "imported") replayPlan("ours", false);
    if (importing) status.textContent = "Evaluated " + order.join(" → ") + ". Source unverified.";
    showComparison();
    dialog.scrollTop = 0;
  } catch (error) {
    status.textContent = error.message;
  } finally {
    view.loading = false;
    get("import").disabled = false;
    get("compare-play").inert = false;
    renderControls();
  }
}

get("restore").onclick = () => replayPlan("ours");
get("compare").onclick = () => comparePlans();
get("import").onclick = () => comparePlans(true);
get("copy-prompt").onclick = async () => {
  get("prompt").select();
  try {
    await navigator.clipboard.writeText(get("prompt").value);
    get("import-status").textContent = "Task copied.";
  } catch {
    get("import-status").textContent = "Copy the selected text.";
  }
};
