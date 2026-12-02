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
  method: "improved",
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
  arrive: ["Van arrived", "Фургон прибыл"],
  closure: ["Road closure", "Перекрытие"],
  deadline: ["Deadline reached", "Срок истёк"],
  depart: ["Van departed", "Фургон выехал"],
  dropoff: ["Scooters dropped off", "Самокаты доставлены"],
  invalid: ["Run error", "Ошибка"],
  pickup: ["Scooters picked up", "Самокаты забраны"],
  reassign: ["Pending trips revised", "Изменены будущие рейсы"],
  reroute: ["Remaining route replanned", "Маршрут перестроен"],
  service_start: ["Service started", "Начало обслуживания"],
  unreachable: ["Destination unreachable", "Нет пути до станции"],
};

function eventTitle(kind) {
  return eventTitles[kind] && tr(...eventTitles[kind]);
}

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
  return `${new Intl.NumberFormat(document.documentElement.lang, { maximumFractionDigits: 2 }).format(number)} ${tr(unit, unit === "km" ? "км" : "мин")}`;
}

const landmarksRu = {
  "Campus 5": "Кампус 5", University: "Университет", "Robotics Center": "Центр робототехники",
  "Sports Complex": "Спорткомплекс", "Kindergarten 2": "Детсад № 2", "Popov Technopark": "Технопарк Попова",
  "City Park": "Городской парк", "Art Space": "Артспейс", "Tsentralnaya St": "ул. Центральная",
};

const pluralsRu = new Intl.PluralRules("ru");

function countRu(n, one, few, many) {
  return n + " " + ({one, few, many}[pluralsRu.select(n)] || few);
}

function scootersRu(n) {
  return countRu(n, "самокат", "самоката", "самокатов");
}

function eventCount(n) {
  return tr(n === 1 ? "1 event" : n + " events", countRu(n, "событие", "события", "событий"));
}

function nodeName(id) {
  const label = view.data.scenario.graph.nodes[id]?.label || id;
  return tr(label, landmarksRu[label] || label);
}

function zoneName(id) {
  const zones = view.data.scenario.zones;
  const zone = zones[id];
  if (!zone) return id;
  const shared = Object.values(zones).some(other => other !== zone && other.node_id === zone.node_id);
  return nodeName(zone.node_id) + (shared ? " · " + id : "");
}

function localReason(reason) {
  if (!reason || document.documentElement.lang !== "ru") return reason;
  return reason
    .replace(/Van (\S+) cannot reach zone (\S+) from (\w+)\./g,
      (_, van, zone, origin) => `${vanName(van)} · нет пути ${nodeName(origin)} → ${zoneName(zone)}.`)
    .replace(/Deadline reached with a deficit of (\d+) scooters\./, "Срок истёк. Дефицит — $1.")
    .replace(/Target stocks are short by (\d+) scooters\./, "Дефицит на станциях — $1.")
    .replace("Completed after the deadline.", "Задание выполнено с опозданием.")
    .replace("Use each trip number exactly once.", "Укажите номер каждого рейса ровно один раз.");
}

function vanName(id) {
  const number = /^v(\d+)$/i.exec(id)?.[1];
  return number ? `${tr("Van", "Фургон")} ${number}` : id;
}

function actionName(action) {
  return action === "pickup" ? tr("Pick up", "Забрать") : tr("Drop off", "Доставить");
}

function lastMinute() {
  return view.data.result.frames.at(-1).minute;
}

function finished() {
  return view.data !== null && view.minute >= lastMinute();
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
    if (!data.result?.frames?.length) throw new Error(tr("The simulator returned no snapshots.", "Симулятор не вернул кадры."));
    view.comparison = null;
    view.alternate = false;
    get("restore").hidden = true;
    get("order").value = "";
    get("import-status").textContent = "";
    Object.assign(view, { data, preset, method, customEvents: events, selectedRoad: road });
    const vans = Object.keys(data.scenario.vans);
    if (!vans.includes(view.selectedVan)) view.selectedVan = vans[0] ?? null;
    renderScenario();
    seek(minute);
  } catch (error) {
    get("notice").textContent = tr("Could not load the run. ", "Не удалось загрузить сценарий. ") + localReason(error.message);
    get("run-error").hidden = false;
    get("retry").onclick = () => loadRun({preset, method, events, minute, road});
    if (!view.data) get("network-summary").textContent = tr("Scenario unavailable.", "Сценарий недоступен.");
  } finally {
    view.loading = false;
    renderControls();
  }
}

function renderScenario() {
  const {data, selectedRoad: road} = view;
  const edges = Object.entries(data.scenario.graph.edges);
  const options = edges.map(([id, edge]) => new Option(`${id} · ${nodeName(edge.start)} → ${nodeName(edge.end)} · ${edge.minutes} ${tr("min", "мин")}`, id));
  roadSelect.replaceChildren(new Option(tr("Select a directed road", "Выберите направление"), ""), ...options);
  roadSelect.value = road;
  const nodeCount = Object.keys(data.scenario.graph.nodes).length;
  get("map").classList.toggle("city-map", nodeCount > 4);
  const stock = Object.values(data.scenario.zones).reduce((sum, z) => sum + z.stock, 0);
  get("network-summary").textContent = tr(`${nodeCount} nodes · ${edges.length} roads · ${stock} scooters`,
    `${countRu(nodeCount, "узел", "узла", "узлов")} · ${countRu(edges.length, "дорога", "дороги", "дорог")} · ${scootersRu(stock)}`);
  get("replay-end").textContent = time(lastMinute());
  const drops = data.plan.routes.flatMap(route => route.stops).filter(stop => stop.action === "dropoff");
  const goal = drops.reduce((sum, stop) => sum + stop.quantity, 0);
  const destinations = new Set(drops.map(stop => stop.zone_id)).size;
  get("mission").textContent = drops.length
    ? tr(`Deliver ${goal} scooters to ${destinations} ${destinations === 1 ? "station" : "stations"} within ${data.scenario.deadline_min} minutes.`,
      `Доставить ${scootersRu(goal)} на ${countRu(destinations, "станцию", "станции", "станций")} за ${data.scenario.deadline_min} мин.`)
    : tr("Follow the assigned vans and their stops.", "Следите за движением фургонов и их остановками.");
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
  playButton.lastElementChild.textContent = view.playing ? tr("Pause", "Пауза") : finished() ? tr("Replay", "Повтор") : tr("Play", "Старт");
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
  const endStatus = result?.status === "completed" ? tr("Completed", "Готово") : result?.status === "partial" ? tr("Incomplete", "Не завершён") : tr("Invalid", "Ошибка");
  const stateLabel = view.loading ? tr("Loading", "Загрузка") : !ready ? tr("Unavailable", "Недоступен") : finished() ? endStatus : view.playing ? tr("Playing", "Идёт показ") : tr("Paused", "Пауза");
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
  view.index = Math.max(0, view.data.result.frames.findLastIndex((frame) => frame.minute <= view.minute));
  get("clock").textContent = time(view.minute);
  const horizon = lastMinute();
  timeline.max = horizon;
  timeline.value = view.minute;
  timeline.style.setProperty("--progress", `${(horizon ? view.minute / horizon : 0) * 100}%`);
  timeline.setAttribute("aria-valuetext", tr(`${time(view.minute)} elapsed`, `Прошло ${time(view.minute)}`));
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
    ? frames.find((frame) => frame.minute > view.minute)
    : frames.findLast((frame) => frame.minute < view.minute);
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
    case "depart": return `${tr("Heading to", "В пути →")} ${nodeName(edges[event.edge_id].end)}`;
    case "arrive": return `${tr("Arrived at", "Прибыл ·")} ${nodeName(event.node_id)}`;
    case "pickup":
    case "dropoff": {
      const action = event.kind === "pickup" ? `Picked up ${event.quantity} at` : `Delivered ${event.quantity} to`;
      return tr(`${action} ${location} · ${event.load_before} → ${event.load_after} aboard`,
        `${event.kind === "pickup" ? "Забрал" : "Доставил"} ${event.quantity} · ${location} · груз ${event.load_before} → ${event.load_after}`);
    }
    case "service_start":
      return `${event.action === "pickup" ? tr("Loading", "Погрузка") : tr("Unloading", "Разгрузка")} ${event.quantity} ${tr("at", "·")} ${location}`;
    case "closure": {
      const roads = event.edge_ids.map(id => `${nodeName(edges[id].start)} → ${nodeName(edges[id].end)}`);
      return tr("Closed · ", "Перекрыто · ") + roads.join(", ");
    }
    case "reassign": return tripChanges(event, zoneName);
    case "reroute": {
      const first = edges[event.remaining_edges_after[0]];
      return first ? tr("Detour via ", "Объезд через ") + nodeName(first.end) : tr("No detour available", "Нет объезда");
    }
    case "unreachable": return tr(`Cannot reach ${location}`, `Нет пути · ${location}`);
    default: return localReason(event.message);
  }
}

function renderMapEvents(frame) {
  const list = get("map-events");
  const count = frame.events.length;
  get("map-time").textContent = time(frame.minute);
  get("map-count").textContent = eventCount(count);
  const urgent = e => ["unreachable", "invalid", "closure", "reassign", "reroute"].includes(e.kind);
  const events = [...frame.events].sort((a, b) => Number(urgent(b)) - Number(urgent(a)));
  list.replaceChildren(...events.map(event => {
    const row = node("li", event.kind);
    if (event.van_id) row.append(node("strong", "", vanName(event.van_id) + " · "));
    row.append(mapCaption(event));
    return row;
  }));
  if (!count) list.append(node("li", "", tr("No activity at this time", "Событий нет")));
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
    .filter(e => ["closure", "reassign", "reroute", "unreachable", "invalid", "pickup", "dropoff", "service_start"].includes(e.kind));
  const incident = frame.events.findLast(e => e.kind === "closure");
  const outcome = incident && frame.events.findLast(e =>
    e.van_id === view.selectedVan && ["reroute", "unreachable", "invalid"].includes(e.kind)
  );
  const event = outcome || frame.events.find(e => e.kind === "reassign") || incident || important.at(-1);
  let title = tr("Awaiting dispatch", "Ожидаем отправки");
  let detail = tr("Step through the route to follow the next event.", "Перейдите к следующему событию на маршруте.");
  let tone = "info";
  if (event) {
    title = eventTitle(event.kind);
    detail = event.kind === "reassign" ? tripChanges(event, zoneName) : localReason(event.message);
    if (event.kind === "service_start") {
      title = event.action === "pickup" ? tr("Loading scooters", "Погрузка самокатов") : tr("Unloading scooters", "Разгрузка самокатов");
      detail = tr(`${vanName(event.van_id)} is handling ${event.quantity} scooters at ${zoneName(event.zone_id)}.`,
        `${vanName(event.van_id)} ${event.action === "pickup" ? "забирает" : "выгружает"} ${scootersRu(event.quantity)} · ${zoneName(event.zone_id)}.`);
    } else if (event.kind === "closure") {
      title = tr("Road closure reported", "Дорога перекрыта");
      detail = "";
      if (van?.edge_id) detail = tr("The van can finish the road it already entered.", "Фургон может проехать до конца участка, на который уже въехал.");
      tone = "alert";
    } else if (event.kind === "unreachable" || event.kind === "invalid") {
      title = event.kind === "unreachable" ? tr("No route to the next stop", "Нет пути до следующей остановки") : tr("Plan cannot continue", "Невозможно продолжить рейс");
      detail = event.kind === "unreachable" && van ? tr(`${vanName(view.selectedVan)} is at ${nodeName(van.node_id)} with ${van.load} scooters onboard.`,
        `${vanName(view.selectedVan)} остановился · ${nodeName(van.node_id)} · в кузове ${scootersRu(van.load)}.`) : localReason(event.message);
      tone = "alert";
    } else if (event.kind === "reroute" && event.remaining_edges_after.length) {
      const nodes = event.remaining_edges_after.map(id => nodeName(road[id].end));
      title = tr("Detour in effect", "Фургон едет в объезд");
      detail = tr("New route: ", "Новый путь — ") + [nodeName(road[event.remaining_edges_after[0]].start), ...nodes].join(" → ") + ".";
    } else if (event.kind === "pickup" || event.kind === "dropoff") {
      title = event.kind === "pickup" ? tr("Scooters picked up", "Самокаты забраны") : tr("Delivery recorded", "Самокаты доставлены");
      detail = tr(`${vanName(event.van_id)} ${event.kind === "pickup" ? "collected" : "delivered"} ${event.quantity} scooters at ${zoneName(event.zone_id)}.`,
        `${vanName(event.van_id)} ${event.kind === "pickup" ? "забрал" : "доставил"} ${scootersRu(event.quantity)} · ${zoneName(event.zone_id)}.`);
    }
    if (outcome || event.kind === "closure") {
      const closures = history.filter(e => e.minute === event.minute && e.kind === "closure");
      const closed = [...new Set(closures.flatMap(e => e.edge_ids))].map(id => nodeName(road[id].start) + " → " + nodeName(road[id].end));
      detail = `${tr("Closed:", "Перекрыто ·")} ${closed.join(", ")}. ${detail}`.trim();
      tone = "alert";
    }
  }
  get("dispatch-update").dataset.tone = tone;
  const timestamp = event ? `${tr("Dispatch", "Диспетчер")} · ${time(event.minute)}` : tr("Dispatch", "Диспетчер");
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
    get("map-task").textContent = tr("No vans assigned", "Фургоны не назначены");
    panel.replaceChildren(node("p", "empty", tr("No vans assigned.", "Фургоны не назначены.")));
  } else {
    const edge = scenario.graph.edges[van.edge_id];
    const route = (frame.routes || plan.routes).find((item) => item.van_id === view.selectedVan);
    const service = activeServices[view.selectedVan];
    const nextStop = route?.stops[van.next_stop_index + (service ? 1 : 0)];
    const capacity = scenario.vans[view.selectedVan].capacity;
    const heading = node("div", "van-heading");
    const headingText = node("div");
    const location = service ? `${service.action === "pickup" ? tr("Loading", "Погрузка") : tr("Unloading", "Разгрузка")} ${service.quantity} · ${zoneName(service.zone_id)}` : edge ? `${nodeName(edge.start)} → ${nodeName(edge.end)}` : `${tr("At", "Стоянка ·")} ${nodeName(van.node_id)}`;
    headingText.append(node("h3", "", vanName(view.selectedVan)), node("p", "van-caption", location));
    heading.append(node("i", "vehicle-icon"), headingText);
    const load = node("div", "load");
    const label = node("div", "load-label");
    label.append(node("span", "", tr("Scooters onboard", "Самокатов в фургоне")), node("strong", "", `${van.load} / ${capacity}`));
    const meter = node("meter");
    meter.max = Math.max(1, capacity);
    meter.value = van.load;
    meter.setAttribute("aria-label", tr("Van load", "Загрузка фургона"));
    load.append(label, meter);
    const stop = node("div", "next-stop");
    const stopLabel = nextStop
      ? `${actionName(nextStop.action)} ${nextStop.quantity} · ${zoneName(nextStop.zone_id)}`
      : service ? tr("Final stop in progress", "Последняя остановка") : route?.stops.length ? tr("All stops served", "Все остановки пройдены") : tr("No stops assigned", "Нет остановок");
    stop.append(node("span", "", (failed || finished()) && nextStop ? tr("Unfinished", "Не выполнено") : tr("Next stop", "Следующая остановка")), node("strong", "", stopLabel));
    const intent = failed ? tr("Blocked · ", "Нет пути · ") + stopLabel : nextStop ? tr("Next · ", "") + stopLabel : stopLabel;
    get("map-task").textContent = `${vanName(view.selectedVan)} · ${tr(van.load + " scooters aboard", "в кузове " + scootersRu(van.load))} · ${intent}`;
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
    dot.title = tr(status, current < zone.target ? "Дефицит" : current > zone.target ? "Избыток" : "В норме");
    row.append(dot, node("span", "", zoneName(id) + (current < zone.target ? ` · ${tr("needs", "нужно")} ${zone.target - current}` : current === zone.target ? tr(" · on target", " · в норме") : ` · ${tr("surplus", "лишних")} ${current - zone.target}`)), node("strong", "stock-value", `${current} / ${zone.target}`));
    return row;
  });
  get("bars").replaceChildren(...bars);
  get("stock-values").replaceChildren(...stockRows);
}

function renderEvents(history) {
  get("event-count").textContent = eventCount(history.length);
  const rows = [...history].reverse().map((event) => {
    const item = node("li", `event-row ${event.kind}`);
    const timestamp = node("time", "", time(event.minute));
    timestamp.dateTime = `PT${Math.round(event.minute * 60)}S`;
    const detail = node("div");
    const title = eventTitle(event.kind) || event.kind.replaceAll("_", " ");
    detail.append(node("strong", "", event.van_id ? `${title} · ${vanName(event.van_id)}` : title));
    if (event.kind === "reroute") {
      const before = event.remaining_edges_before.join(" → ");
      const after = event.remaining_edges_after.join(" → ");
      detail.append(node("p", "", after
        ? tr(`Replaced ${before} with ${after}.`, `Было ${before}. Стало ${after}.`)
        : tr(`No alternate route for ${before}.`, `Нет объезда для ${before}.`)));
    } else if (event.kind === "pickup" || event.kind === "dropoff") {
      const scooters = event.quantity === 1 ? "scooter" : "scooters";
      detail.append(node("p", "", tr(`${event.quantity} ${scooters} at ${zoneName(event.zone_id)} · onboard ${event.load_before} → ${event.load_after}`,
        `${zoneName(event.zone_id)} · ${scootersRu(event.quantity)} · в кузове ${event.load_before} → ${event.load_after}`)));
    } else if (event.kind === "closure" || event.edge_id) {
      const names = (event.edge_ids || [event.edge_id]).map(id => {
        const road = view.data.scenario.graph.edges[id];
        return `${nodeName(road.start)} → ${nodeName(road.end)} · ${id}`;
      });
      detail.append(node("p", "", names.join(", ")));
    } else if (event.kind === "service_start") {
      detail.append(node("p", "", `${actionName(event.action)} ${event.quantity} · ${zoneName(event.zone_id)}`));
    } else if (event.kind === "reassign") {
      detail.append(node("p", "", tripChanges(event, zoneName)));
    } else if (event.message) {
      detail.append(node("p", "", localReason(event.message)));
    }
    item.append(timestamp, detail);
    return item;
  });
  get("event-list").replaceChildren(...(rows.length ? rows : [node("li", "empty", tr("No events yet.", "Пока нет событий."))]));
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
    get("route-van").textContent = tr("No vans assigned", "Фургоны не назначены");
    panel.replaceChildren();
    return;
  }
  get("route-van").textContent = vanName(view.selectedVan);
  const stops = (currentFrame().routes || view.data.plan.routes).find((route) => route.van_id === view.selectedVan)?.stops ?? [];
  const service = actual.filter((event) => event.kind === "pickup" || event.kind === "dropoff");
  const stopRows = stops.map((stop, index) => {
    const done = service[index];
    const active = !failed && !finished() && index === van.next_stop_index;
    let state = failed || finished() ? tr("Unserved", "Не выполнено") : tr("Planned", "По плану");
    if (done) state = time(done.service_end_min ?? done.minute);
    else if (active && activeServices[view.selectedVan]) state = stop.action === "pickup" ? tr("Loading", "Погрузка") : tr("Unloading", "Разгрузка");
    else if (active) state = tr("Next", "Далее");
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
      values: [`${nodeName(road.start)} → ${nodeName(road.end)} · ${leg.id}`, time(leg.entry), leg.exit === null ? tr("In transit", "В пути") : time(leg.exit)],
      style: leg.exit === null ? "active" : "done",
    };
  });
  panel.replaceChildren(
    node("h3", "", tr("Assigned stops", "План остановок")),
    stopRows.length ? table([tr("Station", "Станция"), tr("Action", "Действие"), tr("Served at", "Выполнено")], stopRows) : node("p", "empty", tr("No stops assigned.", "Нет остановок.")),
    node("h3", "", tr("Actual road legs", "Пройденные участки")),
    legRows.length ? table([tr("Directed road", "Направление"), tr("Entered", "Въезд"), tr("Exited", "Выезд")], legRows) : node("p", "empty", tr("No roads entered yet.", "Фургон ещё не выехал.")),
  );
}

function renderOutcome() {
  const result = view.data.result;
  const end = finished();
  document.querySelector(".outcome").hidden = !end;
  const hint = end ? localReason(result.reason) || (result.status === "completed" ? tr("Run completed", "Задание выполнено") : tr("Run incomplete", "Задание выполнено частично")) : tr("Available at the end of replay", "Результаты появятся в конце");
  get("outcome-hint").textContent = hint;
  get("distance").textContent = end ? measure(result.distance_km, "km") : "—";
  get("makespan").textContent = end && result.makespan_min != null ? measure(result.makespan_min, "min") : "—";
  get("deadline-status").textContent = end ? result.deadline_met ? tr("Met", "Соблюдён") : tr("Missed", "Пропущен") : "—";
  get("deadline-status").classList.toggle("missed", end && !result.deadline_met);
  get("deficit").textContent = end ? tr(`${result.deficit_at_deadline} ${result.deficit_at_deadline === 1 ? "scooter" : "scooters"}`,
    scootersRu(result.deficit_at_deadline)) : "—";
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
  const inset = width < 520 ? 16 : labelInset;
  const top = get("balance-chart").offsetWidth ? 86 : 168;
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
    drawRoad(segment, color);
  }
  const route = (currentFrame().routes || view.data.plan.routes).find(item => item.van_id === view.selectedVan);
  const selected = frame.vans[view.selectedVan];
  const nextStop = route?.stops[selected.next_stop_index + (activeServices[view.selectedVan] ? 1 : 0)];
  const targetNode = nextStop && view.data.scenario.zones[nextStop.zone_id]?.node_id;
  const balances = new Map();
  for (const [id, zone] of Object.entries(view.data.scenario.zones)) {
    if (!balances.has(zone.node_id)) balances.set(zone.node_id, []);
    balances.get(zone.node_id).push({id, delta: frame.stocks[id] - zone.target});
  }
  const occupied = Object.values(layout.points).map(p => ({ x: p.x - 8, y: p.y - 8, w: 16, h: 16 }));
  for (const [id, point] of Object.entries(layout.points)) {
    occupied.push(drawNode(point, id, balances.get(id), id === targetNode, occupied));
  }
  if (layout.result !== view.data.result) {
    layout.result = view.data.result;
    layout.cargo = placeCargo(occupied);
  }
  const from = layout.cargo[view.index];
  const to = layout.cargo[view.index + 1];
  const duration = to && layout.result.frames[view.index + 1].minute - frame.minute;
  const progress = duration ? Math.max(0, Math.min(1, (displayedMinute - frame.minute) / duration)) : 0;
  for (const [id, van] of Object.entries(frame.vans)) {
    const point = vanPosition(van, displayedMinute);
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
    const box = from[id];
    const position = to?.[id] ? pointOn({start: box, end: to[id]}, progress) : box;
    drawVan(point, id, van.load, {...box, ...position});
  }
  for (const segment of layout.segments) {
    if (frame.blocked_edges.includes(segment.id)) drawClosure(segment, displayedMinute);
  }
}

function drawRoad(segment, state) {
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

  if (state === "closed") return;
  const middle = pointOn(segment, .55);
  pen.save();
  pen.translate(middle.x, middle.y);
  pen.lineWidth = 2;
  pen.rotate(angle);
  pen.beginPath();
  pen.moveTo(-2, -4);
  pen.lineTo(3, 0);
  pen.lineTo(-2, 4);
  pen.stroke();
  pen.restore();

  if (layout.width >= 520 && layout.segments.length <= 12) {
    const box = pointOn(segment, .37);
    const text = `${segment.edge.minutes} ${tr("min", "мин")}`;
    pen.font = "600 11px system-ui";
    const width = pen.measureText(text).width + 10;
    pen.fillStyle = "#18323c";
    pen.fillRect(box.x - width / 2, box.y - 20, width, 16);
    pen.fillStyle = "#e3efef";
    pen.textAlign = "center"; pen.textBaseline = "middle";
    pen.fillText(text, box.x, box.y - 12);
  }
}

function drawClosure(segment, displayedMinute) {
  const marker = segment.marker;
  const age = displayedMinute - closedAt[segment.id];
  pen.save();
  pen.translate(marker.x, marker.y);
  pen.lineWidth = 2;
  if (age >= 0 && age < 1 && !reducedMotion.matches) {
    pen.globalAlpha = 1 - age;
    pen.strokeStyle = "#ffb294";
    pen.beginPath();
    pen.arc(0, 0, 15 + age * 14, 0, Math.PI * 2);
    pen.stroke();
    pen.globalAlpha = 1;
  }
  pen.fillStyle = "#452a30";
  pen.strokeStyle = roads.closed.color;
  pen.beginPath();
  pen.arc(0, 0, 11, 0, Math.PI * 2);
  pen.fill();
  pen.stroke();
  pen.lineWidth = 3;
  pen.lineCap = "round";
  pen.beginPath();
  pen.moveTo(-4, -4); pen.lineTo(4, 4);
  pen.moveTo(4, -4); pen.lineTo(-4, 4);
  pen.stroke();
  pen.restore();
}

function balanceColor(delta) {
  return delta < 0 ? "#ff9d9d" : delta > 0 ? "#87e7ca" : "#ceeca0";
}

function drawNode(point, id, zones = [], target, occupied) {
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
  if (layout.width < 520) {
    label = label.replace(/ (Center|Complex|Technopark|St)$/, "")
      .replace("Центр робототехники", "Робоцентр").replace("Спорткомплекс", "Спорт")
      .replace("Технопарк Попова", "Попова").replace("Городской парк", "Парк")
      .replace("ул. Центральная", "Центральная");
  }
  const lines = zones.map(({id, delta}) => {
    const status = delta < 0 ? tr("Needs ", "Нужно ") + -delta
      : delta > 0 ? tr("Extra ", "Лишних ") + delta : tr("✓ Balanced", "✓ Норма");
    return {text: (zones.length > 1 ? id + " · " : "") + status, color: balanceColor(delta)};
  });
  const size = layout.width < 450 ? 12 : 14;
  pen.font = `${station ? 700 : 550} ${size}px system-ui`;
  const widths = zones.map(z => 6 * size + (zones.length > 1 ? pen.measureText(z.id + " · ").width : 0));
  const w = Math.max(pen.measureText(label).width, ...widths) + 14;
  const offset = station && Math.abs(point.x - layout.width / 2) > 48
    ? Math.sign(point.x - layout.width / 2) * (w / 2 - 11) : 0;
  let x = Math.max(w / 2 + 4, Math.min(point.x + offset, layout.width - w / 2 - 4));
  const h = size + 8 + lines.length * (size + 4);
  const y = zones.length > 1 && point.y + 14 + h > layout.height ? point.y - h - 14 : point.y + 14;
  if (!station) {
    for (const other of occupied) {
      if (!overlap({x: x - w / 2, y, w, h}, other)) continue;
      const shifted = x < other.x + other.w / 2 ? other.x - w / 2 - 4 : other.x + other.w + w / 2 + 4;
      if (Math.abs(shifted - point.x) < w / 2) x = shifted;
    }
  }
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

function vanPosition(van, minute) {
  const line = layout.segments.find(s => s.id === van.edge_id);
  if (!line) return layout.points[van.node_id];
  const t = Math.max(0, Math.min(1, (minute - van.entry_min) / (van.exit_min - van.entry_min)));
  const a = layout.points[line.edge.start];
  const b = layout.points[line.edge.end];
  const point = pointOn({start: a, end: b}, t);
  // Ease into the offset lane from the junction so consecutive roads meet.
  const ramp = Math.min(1, Math.min(t, 1 - t) * Math.hypot(b.x - a.x, b.y - a.y) / 24);
  const lane = ramp * ramp * (3 - 2 * ramp);
  return {x: point.x + lane * (line.start.x - a.x), y: point.y + lane * (line.start.y - a.y)};
}

function overlap(a, b) {
  const dx = Math.min(a.x + a.w, b.x + b.w + 3) - Math.max(a.x, b.x - 3);
  const dy = Math.min(a.y + a.h, b.y + b.h + 3) - Math.max(a.y, b.y - 3);
  return Math.max(0, dx) * Math.max(0, dy);
}

// Anchor tags at recorded frames, then interpolate. Position is independent of seek history.
function placeCargo(fixed) {
  const closed = new Set(layout.result.frames.flatMap(frame => frame.blocked_edges));
  const markerBounds = p => ({x: p.x - 12, y: p.y - 12, w: 24, h: 24});
  for (const line of layout.segments) {
    if (!closed.has(line.id)) continue;
    const options = [.55, .45, .65, .35, .75, .25].map(t => pointOn(line, t));
    line.marker = options.find(p => !fixed.some(box => overlap(markerBounds(p), box))) ?? options[0];
    fixed.push({...markerBounds(line.marker), protect: true});
  }
  let previous = {};
  return layout.result.frames.map((frame, index) => {
    const boxes = {};
    const occupied = [...fixed];
    const dt = index ? frame.minute - layout.result.frames[index - 1].minute : 0;
    for (const [id, van] of Object.entries(frame.vans)) {
      const point = vanPosition(van, frame.minute);
      if (!point) continue;
      const box = vanBox(point, occupied, previous[id], dt);
      occupied.push({...box, protect: true, previous: previous[id]});
      boxes[id] = box;
    }
    previous = boxes;
    return boxes;
  });
}

function vanBox(point, occupied, previous, dt) {
  const w = layout.width < 520 ? 98 : 112;
  const h = 54;
  const protectedBoxes = occupied.filter(o => o.protect);
  function cost(box) {
    const distance = Math.hypot(box.x + w / 2 - point.x, box.y + h / 2 - point.y);
    let score = distance * distance / 100 + occupied.reduce((sum, o) => sum + overlap(box, o), 0);
    if (!previous) return score;
    const movement = Math.hypot(box.x - previous.x, box.y - previous.y);
    score += movement * movement / (180 * dt);
    // Sample intermediate positions so tags can pass one another and road signs.
    for (const o of protectedBoxes) {
      for (const t of [.2, .4, .6, .8, 1]) {
        const a = pointOn({start: previous, end: box}, t);
        const b = o.previous ? pointOn({start: o.previous, end: o}, t) : o;
        score += (o.previous ? 1 : 12) * overlap({x: a.x, y: a.y, w, h}, {x: b.x, y: b.y, w: o.w, h: o.h});
      }
    }
    return score;
  }
  let best = previous, least = best ? cost(best) : Infinity;
  for (const dy of [-h - 13, -h + 2, -h / 2, -6, 14, -h - 38, 38, 57, -2 * h - 14, -2 * h - 48]) {
    for (const dx of [0, -.35, .35, -.64, .64, -1, 1]) {
      const x = Math.max(4, Math.min(point.x + w * (dx - .5), layout.width - w - 4));
      const y = Math.max(layout.top - 72, Math.min(point.y + dy, layout.height - h - 4));
      const box = {x, y, w, h};
      const score = cost(box);
      if (score < least) {
        best = box;
        least = score;
      }
    }
  }
  return best;
}

function drawVan(point, id, load, box) {
  const service = activeServices[id];
  const blocked = blockedVans.has(id);
  const activity = blocked ? tr("Blocked", "Нет пути") : service
    ? (service.action === "pickup" ? tr("Loading ", "Загрузка ") : tr("Unloading ", "Выгрузка ")) + service.quantity
    : "";
  const name = blocked ? vanName(id) : id.replace(/^v/i, "");
  const title = activity ? name + " · " + activity : vanName(id);
  const color = blocked ? "#ffaaa2" : id === view.selectedVan ? "#ffda86" : "#deeeef";
  pen.save();
  pen.beginPath();
  pen.moveTo(point.x, point.y);
  pen.lineTo(box.x + box.w / 2, box.y + box.h / 2);
  pen.strokeStyle = color;
  pen.lineWidth = 2;
  pen.stroke();
  pen.beginPath();
  pen.arc(point.x, point.y, 5, 0, Math.PI * 2);
  pen.fillStyle = color;
  pen.fill();
  pen.translate(box.x + box.w / 2, box.y);
  pen.beginPath();
  pen.roundRect(-box.w / 2, 0, box.w, box.h, 11);
  pen.fill();
  pen.strokeStyle = "#132c31";
  pen.stroke();
  pen.fillStyle = "#132c31";
  pen.textAlign = "center";
  pen.textBaseline = "middle";
  pen.font = "700 13px system-ui";
  pen.fillText(title, 0, 12, box.w - 8);
  pen.font = "750 17px system-ui";
  pen.fillText(String(load), 33, 35);
  // Keep the icon facing the same way across turns. Road arrows show direction.
  pen.lineJoin = pen.lineCap = "round";
  pen.beginPath();
  pen.moveTo(1, 39); pen.lineTo(16, 39); pen.lineTo(13, 26); pen.lineTo(8, 26);
  pen.stroke();
  for (const x of [1, 17]) {
    pen.beginPath(); pen.arc(x, 42, 2.5, 0, Math.PI * 2); pen.fill();
  }
  pen.beginPath();
  pen.roundRect(-42, 25, 25, 17, 4);
  pen.roundRect(-19, 29, 14, 13, [2, 6, 2, 0]);
  pen.fill();
  pen.fillStyle = color;
  pen.fillRect(-16, 31, 6, 4);
  for (const x of [-34, -12]) {
    pen.beginPath();
    pen.arc(x, 41, 3, 0, Math.PI * 2);
    pen.fill(); pen.stroke();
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
  fullMap.textContent = active ? tr("Exit full screen", "Свернуть") : tr("Full screen", "На весь экран");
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
    return `${tr("Ours", "Наш план")} (${method.textContent})`;
  }
  return key === "reference" ? tr("Reference", "Эталон") : tr("Imported", "Импорт");
}

function updateRestore() {
  if (!view.alternate) return;
  get("restore").textContent = tr(`${planName(view.alternate)} · Back to ${planName("ours")}`,
    `${planName(view.alternate)} · Вернуться к нашему плану`);
}

function replayPlan(key, close = true) {
  const { plan, result } = view.comparison[key];
  pause();
  view.alternate = key === "ours" ? false : key;
  get("restore").hidden = !view.alternate;
  updateRestore();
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
    ? tr("One transfer, one possible order. Try Morning rush or Evening for more choices.", "Одна перевозка даёт только один вариант. Для сравнения выберите утренний или вечерний сценарий.")
    : tr("Best of " + reference.trials + " orders of the same trips on open roads · Same closures in replay.",
      `Лучший из ${reference.trials} вариантов на открытых дорогах. При проверке перекрытия одинаковы.`);
  const same = ours.order.join() === reference.order.join();
  get("compare-summary").textContent = same
    ? tr("Our plan matches the reference.", "Наш план совпал с эталоном.")
    : tr("The reference changes who carries which trip or when. Replay either plan to see the difference.", "В эталоне изменились назначения или порядок рейсов. Сравните оба плана на карте.");
  const assignments = keys.map(key => {
    const group = node("section");
    group.append(node("h3", "", planName(key)));
    const {order, plan} = view.comparison[key];
    let index = 0;
    for (const route of plan.routes) {
      for (let i = 0; i < route.stops.length; i += 2) {
        const from = route.stops[i];
        const to = route.stops[i + 1];
        group.append(node("p", "", `${vanName(route.van_id)} · #${order[index++]} · ${tr(from.quantity + " scooters", scootersRu(from.quantity))} · ${zoneName(from.zone_id)} → ${zoneName(to.zone_id)}`));
      }
    }
    return group;
  });
  get("assignments").replaceChildren(...assignments);
  const rows = [];
  const add = (label, value) => rows.push({values: [label, ...plans.map(value)]});
  const decimal = value => tr(value, String(value).replace(".", ","));
  add(tr("Planning · ms", "Расчёт · мс"), p => p.planning_ms == null ? tr("Unknown", "Нет данных")
    : decimal(p.planning_ms < .1 ? "<0.1" : p.planning_ms.toFixed(1)));
  add(tr("Trip order", "Порядок рейсов"), p => p.order.join("·"));
  add(tr("Extra trials", "Доп. проверки"), p => p.trials ?? tr("Unknown", "Нет данных"));
  for (const [phase, label] of [["forecast", tr("Open roads", "Без перекрытий")], ["result", tr("Replay", "Прогон")]]) {
    add(label + tr(" · status", " · итог"), p => tr(p[phase].status, {completed: "Выполнен", partial: "Частично", invalid: "Ошибка"}[p[phase].status]));
    rows.at(-1).style = "phase";
    if (plans.some(p => p[phase].reason)) add(label + tr(" · reason", " · причина"), p => localReason(p[phase].reason) || "—");
    add(label + tr(" · deadline", " · срок"), p => p[phase].deadline_met ? tr("Met", "Соблюдён") : tr("Missed", "Пропущен"));
    add(tr("Missing at deadline", "Дефицит к сроку"), p => p[phase].deficit_at_deadline);
    add(tr("Distance · km", "Пробег · км"), p => decimal(p[phase].distance_km));
    add(tr("Finish · min", "Время · мин"), p => p[phase].makespan_min == null ? tr("Incomplete", "Не завершён") : decimal(p[phase].makespan_min));
  }
  get("compare-table").replaceChildren(table([tr("Metric", "Показатель"), ...keys.map(planName)], rows));
  get("compare-play").replaceChildren(...keys.map(key => {
    const button = node("button", "button secondary", tr("Replay ", "Показать · ") + planName(key).toLowerCase());
    button.onclick = () => replayPlan(key);
    return button;
  }));
  const { graph, zones, vans, deadline_min, service_minutes_per_scooter } = view.data.scenario;
  get("prompt").value = tr("Reassign trips to vans. Each consecutive pickup/dropoff pair is a trip, numbered from 1 across routes in listed order. Keep each van's number of trips. Return only a JSON array of trip numbers in the new order, filling the first van's slots, then the next. Vans start simultaneously at minute zero. Use fastest directed paths (shortest km breaks ties), respecting loads and capacities. Both pickup and dropoff take service_minutes_per_scooter times quantity. No return trip. Meet the deadline first, then minimize shortage at deadline, prefer completion, minimize total km, then finish time.\n",
    "Распределите рейсы между фургонами. Каждая пара pickup/dropoff — один рейс. Нумерация начинается с 1 и продолжается по порядку во всех маршрутах. Сохраните число рейсов каждого фургона. Верните только JSON-массив номеров в новом порядке, сначала для первого фургона, затем для второго и так далее. Все выезжают в минуту 0. Учитывайте груз и вместимость. Выбирайте самый быстрый путь по направленным дорогам, при равном времени — кратчайший. Погрузка и разгрузка занимают по service_minutes_per_scooter на самокат. Возвращаться на базу не нужно. Приоритеты по убыванию — соблюсти срок, минимизировать дефицит к сроку, завершить задание, минимизировать общий пробег, затем время выполнения.\n") +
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
  status.textContent = importing ? tr("Checking trip order…", "Проверяем порядок рейсов…") : tr("Testing trip orders on open roads…", "Перебираем варианты на открытых дорогах…");
  view.loading = true;
  get("import").disabled = true;
  get("compare-play").inert = true;
  renderControls();
  try {
    const order = importing ? JSON.parse(get("order").value) : undefined;
    if (importing && !Array.isArray(order)) throw new Error(tr("Paste a JSON array of trip numbers.", "Вставьте номера рейсов в формате JSON-массива."));
    const response = await requestRun({preset: view.preset, method: view.method, events: view.customEvents, compare: true, order});
    view.comparison = {...view.comparison, ...response};
    if (importing && view.alternate === "imported") replayPlan("ours", false);
    if (importing) status.textContent = tr("Evaluated ", "Проверен порядок ") + order.join(" → ") + tr(". Source unverified.", ". Источник не подтверждён.");
    showComparison();
    dialog.scrollTop = 0;
  } catch (error) {
    status.textContent = importing && error instanceof SyntaxError
      ? tr(error.message, "Проверьте формат JSON. Нужен список номеров рейсов.") : localReason(error.message);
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
    get("import-status").textContent = tr("Task copied.", "Задание скопировано.");
  } catch {
    get("import-status").textContent = tr("Copy the selected text.", "Скопируйте выделенный текст.");
  }
};

window.refreshLanguage = () => {
  syncFullscreen();
  renderControls();
  if (!view.data) return;
  layout = null;
  renderScenario();
  get("van-tabs").replaceChildren();
  updateRestore();
  get("import-status").textContent = "";
  view.renderedFrame = null;
  seek(view.minute);
  if (view.comparison) showComparison();
};
