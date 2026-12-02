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
  selectedVanFailed: false,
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
  return nodeName(view.data.scenario.zones[id]?.node_id) || id;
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
  return view.data !== null && !view.loading && !finished();
}

async function loadRun({ preset = view.preset, method = view.method, events = view.customEvents, minute = 0, road = "" } = {}) {
  if (view.loading) return;
  pause();
  view.loading = true;
  get("notice").hidden = true;
  get("retry").hidden = true;
  scenarioSelect.value = preset;
  renderControls();
  try {
    const data = await requestRun({ preset, method, events });
    if (!data.result?.frames?.length) throw new Error("The simulator returned no snapshots.");
    if (preset !== view.preset) setZoom(1);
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
    get("notice").hidden = false;
    get("retry").onclick = () => loadRun({preset, method, events, minute, road});
    get("retry").hidden = false;
    if (!view.data) get("network-summary").textContent = "Scenario unavailable.";
  } finally {
    view.loading = false;
    renderControls();
  }
}

function renderControls() {
  const ready = view.data !== null;
  scenarioSelect.disabled = view.loading;
  if (!view.loading) scenarioSelect.value = view.preset;
  for (const button of methods) {
    button.disabled = view.loading;
    button.setAttribute("aria-pressed", button.dataset.method === view.method);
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
  view.renderedFrame = currentFrame();
  view.renderedFinish = finished();
  const history = view.data.result.frames.slice(0, view.index + 1).flatMap(
    (frame) => frame.events.map((event) => ({ minute: frame.minute, ...event })),
  );
  const actual = history.filter((event) => event.van_id === view.selectedVan);
  const failed = actual.some((event) => event.kind === "unreachable" || event.kind === "invalid");
  view.selectedVanFailed = failed;
  activeServices = {};
  stockChanges = {};
  closedAt = {};
  for (const event of history) {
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
  renderMapEvents(frame);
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
    case "pickup": return `Picked up ${event.quantity} at ${location}`;
    case "dropoff": return `Delivered ${event.quantity} to ${location}`;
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
    panel.replaceChildren(heading, load, stop);
  }

  const stockRows = Object.entries(scenario.zones).map(([id, zone]) => {
    const current = frame.stocks[id];
    const row = node("div", "stock-row");
    const status = current < zone.target ? "deficit" : current > zone.target ? "surplus" : "on target";
    const dot = node("i", status);
    dot.title = status;
    row.append(dot, node("span", "", zoneName(id) + (current < zone.target ? ` · needs ${zone.target - current}` : current === zone.target ? " · on target" : ` · surplus ${current - zone.target}`)), node("strong", "stock-value", `${current} / ${zone.target}`));
    return row;
  });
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
  const zoom = Number(get("map-zoom").value);
  const inset = Math.min(width * .12, labelInset * zoom);
  const top = 166 * zoom;
  const bottom = height - 64 * zoom;
  const sx = (width - 2 * inset) / (xMax - xMin || 1);
  const sy = (bottom - top) / (yMax - yMin || 1);
  const project = (x, y) => ({
    x: width / 2 + (x - (xMin + xMax) / 2) * Math.min(sx, sy * 2.25),
    y: (top + bottom) / 2 + (y - (yMin + yMax) / 2) * Math.min(sy, sx * 1.6),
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
  return { width, height, points, segments, background, scenario: view.data.scenario };
}

function drawMap() {
  if (!view.data) return;
  const { width, height } = canvas.getBoundingClientRect();
  const scale = Math.min(window.devicePixelRatio || 1, 3000 / Math.max(width, height));
  const pxWidth = Math.round(width * scale);
  const pxHeight = Math.round(height * scale);
  if (canvas.width !== pxWidth || canvas.height !== pxHeight) {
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
  const stationNodes = new Set(Object.values(view.data.scenario.zones).map((zone) => zone.node_id));
  for (const [id, point] of Object.entries(layout.points)) {
    drawNode(point, nodeName(id), stationNodes.has(id));
    if (id === targetNode) drawDestination(point, nextStop, finished() || view.selectedVanFailed);

    const change = stockChanges[id];
    if (!change || change.delta === 0) continue;
    const age = view.minute - change.minute;
    if (age < 0 || age > .9) continue;
    pen.save();
    pen.globalAlpha = reducedMotion.matches ? 1 : Math.min(1, (1 - age) * 3);
    const y = point.y - 20 - (reducedMotion.matches ? 0 : age * 10);
    const x = point.x + 23;
    pen.font = "bold 12px system-ui";
    const text = change.delta > 0 ? "+" + change.delta : String(change.delta);
    const width = pen.measureText(text).width + 10;
    pen.fillStyle = change.delta > 0 ? "#b9edb7" : "#ffd691";
    pen.beginPath();
    pen.roundRect(x - width / 2, y - 9, width, 18, 8);
    pen.fill();
    pen.fillStyle = "#15342e";
    pen.textAlign = "center"; pen.textBaseline = "middle";
    pen.fillText(text, x, y);
    pen.restore();
  }
  const positions = new Map();
  for (const [id, van] of Object.entries(frame.vans)) {
    const line = layout.segments.find((segment) => segment.id === van.edge_id);
    const fraction = line ? Math.max(0, Math.min(1, (displayedMinute - van.entry_min) / (van.exit_min - van.entry_min))) : 0;
    const point = line ? pointOn(line, fraction) : layout.points[van.node_id];
    if (!point) continue;
    const key = `${Math.round(point.x / 16)},${Math.round(point.y / 16)}`;
    if (!positions.has(key)) positions.set(key, []);
    positions.get(key).push({ point, id, facingLeft: line && Math.cos(line.angle) < -.01 });
  }
  for (const group of positions.values()) {
    const spacing = 44;
    const span = (group.length - 1) * spacing;
    const left = Math.max(22, Math.min(group[0].point.x - span / 2, width - 22 - span));
    group.forEach(({ point, id, facingLeft }, index) => {
      const service = activeServices[id];
      if (service) {
        const progress = (displayedMinute - service.service_start_min) / (service.service_end_min - service.service_start_min);
        pen.beginPath();
        pen.strokeStyle = "#9ee3c8";
        pen.lineWidth = 3;
        pen.arc(point.x, point.y, 13, -Math.PI / 2, (2 * progress - .5) * Math.PI);
        pen.stroke();
      }
      drawVan(left + spacing * index, point.y - (service ? 19 : 8), id, facingLeft);
    });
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

function drawNode(point, label, station) {
  pen.beginPath();
  pen.fillStyle = station ? "#fff0c3" : "#c2dade";
  pen.strokeStyle = "#1c3640";
  pen.lineWidth = station ? 3 : 2;
  pen.arc(point.x, point.y, station ? 8 : 5, 0, Math.PI * 2);
  pen.fill();
  pen.stroke();

  if (layout.width < 520) label = label.replace(/ (Center|Complex|Technopark|St)$/, "");
  const size = layout.width < 450 ? 11 : 13;
  pen.font = `${station ? 700 : 550} ${size}px system-ui, "Segoe UI", Arial, sans-serif`;
  const maxWidth = layout.width / 2 - 16;
  const labelWidth = Math.min(pen.measureText(label).width, maxWidth) + 12;
  const x = Math.max(labelWidth / 2 + 4, Math.min(point.x, layout.width - labelWidth / 2 - 4));
  pen.fillStyle = "#152d38";
  pen.beginPath();
  pen.roundRect(x - labelWidth / 2, point.y + 13, labelWidth, size + 8, 4);
  pen.fill();
  pen.textAlign = "center";
  pen.textBaseline = "middle";
  pen.fillStyle = station ? "#fff2cc" : "#e5f1ee";
  pen.fillText(label, x, point.y + 17 + size / 2, maxWidth);
}

function drawDestination(point, stop, unfinished) {
  pen.save();
  pen.strokeStyle = "#ffda88";
  pen.lineWidth = 2;
  for (let quarter = 0; quarter < 4; quarter++) {
    pen.beginPath();
    const start = quarter * Math.PI / 2 + .12;
    pen.arc(point.x, point.y, 13, start, start + .98);
    pen.stroke();
  }
  const action = unfinished ? "Unserved" : actionName(stop.action);
  const text = `${action} ${stop.quantity}`;
  pen.font = "650 11px system-ui";
  pen.textAlign = "center";
  pen.textBaseline = "middle";
  const w = pen.measureText(text).width + 12;
  pen.fillStyle = "#ffe4a8";
  pen.beginPath();
  const x = Math.max(w / 2 + 4, Math.min(point.x, layout.width - w / 2 - 4));
  pen.roundRect(x - w / 2, point.y + 38, w, 17, 4);
  pen.fill();
  pen.fillStyle = "#312b1d";
  pen.fillText(text, x, point.y + 46);
  pen.restore();
}

function drawVan(x, y, id, facingLeft) {
  pen.save();
  pen.translate(x, y);
  if (id === view.selectedVan) {
    pen.strokeStyle = "#fff0bc";
    pen.lineWidth = 2;
    pen.beginPath();
    pen.roundRect(-19, -20, 38, 22, 6);
    pen.stroke();
  }
  pen.save();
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
  pen.font = "bold 11px system-ui";
  pen.textAlign = "center"; pen.fillStyle = "#fff4d4";
  pen.fillText(vanName(id), 0, -28);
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
const mapWindow = get("map-window");
function setZoom(zoom) {
  const centerX = (mapWindow.scrollLeft + mapWindow.clientWidth / 2) / mapWindow.scrollWidth;
  const centerY = (mapWindow.scrollTop + mapWindow.clientHeight / 2) / mapWindow.scrollHeight;
  layout = null;
  get("map-zoom").value = zoom;
  mapWindow.classList.toggle("zoomed", zoom > 1);
  canvas.style.width = canvas.style.height = `${zoom * 100}%`;
  mapWindow.scrollLeft = mapWindow.scrollWidth * centerX - mapWindow.clientWidth / 2;
  mapWindow.scrollTop = mapWindow.scrollHeight * centerY - mapWindow.clientHeight / 2;
  drawMap();
}
get("map-zoom").addEventListener("change", event => setZoom(Number(event.target.value)));

let drag;
canvas.addEventListener("pointerdown", event => {
  drag = null;
  if (event.pointerType !== "mouse" || event.button !== 0 || !mapWindow.classList.contains("zoomed")) return;
  drag = { x: event.clientX, y: event.clientY, left: mapWindow.scrollLeft, top: mapWindow.scrollTop };
  canvas.setPointerCapture(event.pointerId);
});
canvas.addEventListener("click", (event) => {
  if (drag?.moved) return;
  const road = mayCloseRoad() ? roadAt(event) : null;
  if (road) selectRoad(road.id);
});
canvas.addEventListener("pointermove", (event) => {
  if (drag && canvas.hasPointerCapture(event.pointerId)) {
    const dx = event.clientX - drag.x;
    const dy = event.clientY - drag.y;
    if (Math.hypot(dx, dy) > 4) drag.moved = true;
    if (drag.moved) mapWindow.scrollTo(drag.left - dx, drag.top - dy);
    return;
  }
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
