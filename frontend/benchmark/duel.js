"use strict";

const families = [["stops","greedy","baseline"], ["team","previous"]];
const family = key => families.find(keys => keys.includes(key));
let pair = ["stops","greedy"], view = "map", oldFiles, oldShard;
let raceFrame, raceMinute = 0, finish = 0, lanes = [], raceRequest = 0;

function initDuel() {
  const query = new URLSearchParams(location.search);
  view = ["compare","race"].includes(query.get("view")) ? query.get("view") : "map";
  const a = query.get("a"), b = query.get("b");
  if (a !== b && family(a)?.includes(b)) pair = [a,b];
  if ([...el("scope").options].some(o => o.value === query.get("scope"))) el("scope").value = query.get("scope");
  for (const tab of el("views").children) tab.onclick = () => {
    pause();
    view = tab.dataset.view;
    updateDuel();
    if (view === "map") draw();
  };
  ["side-a","side-b"].forEach((id,i) => {
    el(id).onchange = () => {
      const chosen = el(id).value, other = 1-i;
      if (chosen === pair[other]) pair.reverse();
      else {
        pair[i] = chosen;
        if (!family(chosen).includes(pair[other])) pair[other] = family(chosen).find(k => k !== chosen);
      }
      updateDuel();
    };
  });
  el("swap").onclick = () => { pair.reverse(); updateDuel(true); };
  el("scope").onchange = () => updateDuel();
  el("race-play").onclick = playRace;
  el("race-time").oninput = () => { pauseRace(); drawRace(Number(el("race-time").value)); };
  document.addEventListener("visibilitychange", () => { if (document.hidden) pauseRace(); });
  new ResizeObserver(() => { if (lanes.length) drawRace(raceMinute); }).observe(el("tracks"));
  updateDuel();
}

function updateDuel(keepTime = false) {
  const position = keepTime ? raceMinute : 0;
  stopRace();
  document.body.dataset.screen = view;
  for (const tab of el("views").children) tab.setAttribute("aria-pressed",tab.dataset.view === view);
  const scope = el("scope").value;
  document.body.classList.toggle("specific",scope === "case");
  const url = new URL(location.href);
  for (const [k,v] of Object.entries({view,a:pair[0],b:pair[1],scope})) {
    if (view !== "map" && v) url.searchParams.set(k,v);
    else url.searchParams.delete(k);
  }
  history.replaceState(null,"",url);
  el("duel").hidden = view === "map";
  if (view === "map") return;

  const names = {
    stops:"Relay · Hill climbing", greedy:tr("Archive · Greedy","Архив · Greedy"),
    baseline:tr("Relay · Baseline","Relay · Базовый"),
    team:tr("Relay · Adaptive","Relay · Адаптивный"),
    previous:tr("Relay · Previous","Relay · Прежний"),
  };
  const rules = [tr("Evaluator routing","Дороги оценщика"),tr("Relay A*","Relay A*")];
  ["side-a","side-b"].forEach((id,i) => {
    const select = el(id);
    select.replaceChildren(...families.map((keys,j) => {
      const group = node("optgroup");
      group.label = rules[j];
      group.append(...keys.map(k => new Option(names[k],k)));
      return group;
    }));
    select.value = pair[i];
  });
  const rule = rules[families.indexOf(family(pair[0]))];
  el("scope-wrap").hidden = el("stats").hidden = view === "race";
  if (view === "compare") {
    const rows = catalogue.filter(r => !scope || (scope === "case" ? r.id === scenario?.id : r.difficulty === scope));
    const scores = rows.map(r => pair.map(k => k === "previous" ? previousRelease[r.id] : r.metrics[k]))
      .filter(values => values.every(s => s?.complete));
    el("pair-caption").textContent = rule + "   ·   " + tr("Both complete","Оба выполнили") + " " + scores.length + " / " + rows.length;
    el("stats").replaceChildren();
    if (!scores.length) return;
    measures.forEach((field,index) => {
      const values = pair.map((_,i) => scores.reduce((s,row) => s + row[i][field],0) / scores.length);
      drawMetric(values,index);
    });
  } else if (record && !el("method").disabled) {
    startRace(rule,position);
  }
}

function drawMetric(values,index) {
  const title = index ? tr("Last van finishes","Финиш последнего фургона") : tr("Fleet distance","Общий пробег");
  const unit = index ? tr("min","мин") : tr("km","км");
  const row = node("section"), max = Math.max(...values);
  row.append(node("h2",title));
  values.forEach((v,i) => {
    const panel = node("div"), line = node("strong",num(v));
    line.append(node("small"," "+unit));
    const rail = node("div"), fill = node("span");
    fill.style.width = (max ? v/max*100 : 0)+"%";
    rail.append(fill);
    panel.append(line,rail);
    if (v < max-eps) {
      panel.className = "ahead";
      const pct = 100*(max-v)/max;
      panel.append(node("b","↓ "+(pct < 0.005 ? "<"+num(0.01) : num(pct))+"%"));
    } else if (Math.abs(values[0]-values[1]) <= eps) panel.append(node("b","="));
    row.append(panel);
  });
  el("stats").append(row);
}

async function previousRecord(id) {
  if (!oldShard?.[id]) {
    oldFiles ??= await (await asset("cde789e-shards.json")).json();
    const stem = catalogue.find(r => r.id === id).shard.split(".")[0].split("-").slice(0,2).join("-");
    oldShard = await loadShard(oldFiles[stem]);
  }
  return oldShard[id];
}

async function startRace(rule,position) {
  const request = raceRequest, caption = el("pair-caption");
  caption.textContent = tr("Loading…","Загружаем…");
  try {
    const old = pair.includes("previous") ? await previousRecord(scenario.id) : null;
    if (request !== raceRequest) return;
    const runs = pair.map(k => k === "previous" ? old.team : record[k]);
    if (!runs.every(r => r.complete)) throw new Error(tr("Two complete runs required","Нужны два полных прогона"));
    caption.textContent = scenario.id + "   ·   " + rule;
    const tracks = el("tracks");
    tracks.replaceChildren();
    const debt = scenario.stations.reduce((s,v) => s+Math.max(0,v.target-v.available),0);
    lanes = runs.map((result,i) => {
      const panel = node("section"), label = node("strong"), bar = node("progress"), map = node("canvas");
      bar.max = debt || 1;
      map.setAttribute("aria-label",el(i ? "side-b":"side-a").selectedOptions[0].textContent);
      panel.append(map,label,bar);
      tracks.append(panel);
      const decisions = pair[i] === "previous" ? old.decisions : pair[i] === "team" ? record.decisions : [];
      const lane = {map,result,decisions,label,bar,debt};
      map.onclick = event => {
        const hit = benchmarkHit(map,event);
        lane.truck = hit?.truckId;
        lane.station = hit?.stationId;
        drawRace(raceMinute);
      };
      return lane;
    });
    finish = Math.max(...runs.map(r => r.makespan_minutes));
    el("race").hidden = false;
    el("race-time").max = finish;
    el("race-play").disabled = el("race-time").disabled = !finish;
    drawRace(position);
  } catch (error) {
    if (request === raceRequest) caption.replaceChildren(error.message," ",button(tr("Retry","Повторить"),()=>updateDuel()));
  }
}

function drawRace(t) {
  raceMinute = Math.min(t,finish);
  const unit = tr(" min"," мин");
  el("race-clock").textContent = num(raceMinute)+unit;
  el("race-time").value = raceMinute;
  for (const {map,result,decisions,label,bar,debt,truck,station} of lanes) {
    const end = result.makespan_minutes;
    const done = raceMinute+eps >= end;
    const route = result.routes.find(r => r.minutes > raceMinute) ?? result.routes[0];
    drawBenchmarkMap(map,scenario,result,Math.min(raceMinute,end),truck || route.truck_id,station,decisions);
    // These recorded methods only drop at deficit stations.
    let delivered = 0;
    for (const r of result.routes) for (const v of r.visits) {
      if (v.at_minute > raceMinute+eps) break;
      delivered += v.drop;
    }
    bar.value = debt ? delivered : 1;
    const text = done ? tr("✓ Finished","✓ Финиш")+" · "+num(end)+unit+" · "+num(result.distance_km)+tr(" km"," км")
      : tr("Delivered","Доставлено")+" · "+delivered+" / "+debt;
    if (label.textContent !== text) label.textContent = text;
    label.classList.toggle("first",done && end < finish-eps);
  }
  if (raceMinute >= finish || !raceFrame) pauseRace();
}

function pauseRace() {
  cancelAnimationFrame(raceFrame);
  raceFrame = null;
  el("race-play").textContent = finish && raceMinute >= finish ? tr("↻ Replay","↻ Повтор") : tr("▶ Play","▶ Пуск");
}
function stopRace() {
  raceRequest++;
  pauseRace();
  lanes = [];
  el("race").hidden = true;
}
function playRace() {
  if (raceFrame) return pauseRace();
  if (raceMinute >= finish) drawRace(0);
  let last = performance.now();
  function step(now) {
    drawRace(raceMinute + Math.max(0,Math.min(100,now-last))*Number(el("race-speed").value)/1000);
    last = now;
    if (raceFrame) raceFrame = requestAnimationFrame(step);
  }
  el("race-play").textContent = tr("Ⅱ Pause","Ⅱ Пауза");
  raceFrame = requestAnimationFrame(step);
}
