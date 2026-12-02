(function () {
  "use strict";

  const ink = {
    background: "#132e30", plate: "#10292b", text: "#eef8ef", muted: "#a9c1bb",
    road: "#3d5d5c", junction: "#799692", gold: "#ffd27b", mint: "#9ce5bd",
    coral: "#ff9f91", balanced: "#bdd4cd", van: "#9fb6b0",
  };
  const control = { A: [0, 0.53], X: [0.40, 0.53], C: [0.66, 0.08], D: [0.73, 0.53], B: [1, 0.78] };
  const font = 'ui-monospace, "SFMono-Regular", Consolas, monospace';
  const canvases = new WeakMap();
  const epsilon = 1e-8;
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  function project(data, width, height) {
    const schematic = data.nodes.every(node => !Number.isFinite(node.x_km));
    const coordinates = data.nodes.map(node => schematic ? control[node.id] : [node.x_km, node.y_km]);
    const xs = coordinates.map(point => point[0]);
    const ys = coordinates.map(point => point[1]);
    const left = Math.min(...xs);
    const top = Math.min(...ys);
    const spanX = Math.max(...xs) - left;
    const spanY = Math.max(...ys) - top;
    const paddingX = Math.min(90, Math.max(27, width * 0.1));
    const paddingY = Math.min(60, Math.max(32, height * 0.10));
    const scale = Math.min((width - paddingX * 2) / (spanX || 1), (height - paddingY * 2) / (spanY || 1));
    const offsetX = (width - spanX * scale) / 2;
    const offsetY = (height - spanY * scale) / 2 - 5;
    const points = new Map(data.nodes.map((node, i) => [node.id, {
      x: offsetX + (xs[i] - left) * scale,
      y: offsetY + (ys[i] - top) * scale,
    }]));
    const roads = new Map();
    const edges = new Map();
    let spacing = Infinity;
    for (const edge of data.edges) {
      const segment = { edge, from: points.get(edge.from), to: points.get(edge.to) };
      const key = [edge.from, edge.to].sort().join("/");
      if (!roads.has(key)) roads.set(key, []);
      roads.get(key).push(segment);
      edges.set(edge.id, segment);
      spacing = Math.min(spacing, Math.hypot(segment.to.x - segment.from.x, segment.to.y - segment.from.y));
    }
    return { points, roads, edges, schematic, scale, spacing };
  }

  function segmentPoint(segment, progress, offset = 0) {
    const { from, to } = segment;
    const angle = Math.atan2(to.y - from.y, to.x - from.x);
    return {
      x: from.x + (to.x - from.x) * progress - Math.sin(angle) * offset,
      y: from.y + (to.y - from.y) * progress + Math.cos(angle) * offset,
      angle,
    };
  }

  function circle(ctx, point, radius, fill, stroke, lineWidth = 1) {
    ctx.beginPath();
    ctx.arc(point.x, point.y, radius, 0, Math.PI * 2);
    if (fill) {
      ctx.fillStyle = fill;
      ctx.fill();
    }
    if (stroke) {
      ctx.strokeStyle = stroke;
      ctx.lineWidth = lineWidth;
      ctx.stroke();
    }
  }

  function line(ctx, from, to, color, width, dash = []) {
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    ctx.setLineDash(dash);
    ctx.beginPath();
    ctx.moveTo(from.x, from.y);
    ctx.lineTo(to.x, to.y);
    ctx.stroke();
    ctx.setLineDash([]);
  }

  function arrow(ctx, at, size, color) {
    ctx.save();
    ctx.translate(at.x, at.y);
    ctx.rotate(at.angle);
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(-size, -size);
    ctx.lineTo(0, 0);
    ctx.lineTo(-size, size);
    ctx.stroke();
    ctx.restore();
  }

  function background(ctx, width, height) {
    ctx.fillStyle = ink.background;
    ctx.fillRect(0, 0, width, height);
    const light = ctx.createRadialGradient(width * 0.48, height * 0.43, 0, width * 0.48, height * 0.43, Math.max(width, height) * 0.56);
    light.addColorStop(0, "rgba(102, 158, 133, .14)");
    light.addColorStop(1, "rgba(3, 18, 19, .22)");
    ctx.fillStyle = light;
    ctx.fillRect(0, 0, width, height);
    ctx.fillStyle = "rgba(174, 218, 198, .13)";
    ctx.beginPath();
    for (let x = 14; x < width; x += 22) {
      for (let y = 14; y < height; y += 22) ctx.rect(x, y, 1, 1);
    }
    ctx.fill();
  }

  function mapScale(ctx, geometry, width, height) {
    const x = width < 460 ? 15 : 21;
    const y = height - 19;
    ctx.fillStyle = ink.muted;
    ctx.textBaseline = "middle";
    ctx.font = "500 10px " + font;
    if (geometry.schematic) {
      ctx.fillText("Schematic layout", x, y);
      return;
    }
    const distance = [2, 1, 0.5, 0.25, 0.1].find(value => value * geometry.scale < Math.min(64, width * 0.18)) ?? 0.1;
    const end = x + distance * geometry.scale;
    line(ctx, { x, y }, { x: end, y }, ink.muted, 1);
    line(ctx, { x, y: y - 2 }, { x, y: y + 2 }, ink.muted, 1);
    line(ctx, { x: end, y: y - 2 }, { x: end, y: y + 2 }, ink.muted, 1);
    ctx.fillText(distance + " km", end + 7, y);
  }

  function replay(data, result, minute, geometry) {
    const stock = new Map(data.stations.map(station => [station.id, station.available]));
    const recent = new Map();
    const routes = new Map((result?.routes ?? []).map(route => [route.truck_id, route]));
    const vans = data.trucks.map(truck => {
      const route = routes.get(truck.id);
      const traversals = route?.traversals ?? [];
      let nextVisit;
      let lastVisit;
      for (const visit of route?.visits ?? []) {
        if (visit.at_minute > minute + epsilon) {
          nextVisit = visit;
          break;
        }
        stock.set(visit.station_id, stock.get(visit.station_id) + visit.drop - visit.pickup);
        const previousFlash = recent.get(visit.station_id);
        if ((visit.pickup || visit.drop) && minute - visit.at_minute < 0.9 &&
            (!previousFlash || previousFlash.at_minute <= visit.at_minute)) {
          recent.set(visit.station_id, { ...visit, truckId: truck.id });
        }
        lastVisit = visit;
      }

      const nextEdge = traversals.findIndex(traversal => traversal.arrive_minute > minute + epsilon);
      const traversal = traversals[nextEdge];
      let point = geometry.points.get(truck.start_node_id);
      let moving = false;
      if (traversal && traversal.depart_minute <= minute + epsilon) {
        const progress = (minute - traversal.depart_minute) / (traversal.arrive_minute - traversal.depart_minute);
        point = segmentPoint(geometry.edges.get(traversal.edge_id), Math.max(0, Math.min(1, progress)));
        moving = true;
      } else {
        const previous = traversals[nextEdge < 0 ? traversals.length - 1 : nextEdge - 1];
        if (previous) point = geometry.edges.get(previous.edge_id).to;
      }
      if (!nextVisit && moving && route.unserved_stops?.length) {
        nextVisit = { station_id: route.unserved_stops[0], edges_traversed: traversals.length };
      }
      return {
        truck, traversals, nextEdge, nextVisit, lastVisit, point, moving,
        load: lastVisit?.load_after ?? truck.initial_load,
      };
    });
    const closed = new Set((data.events ?? [])
      .filter(event => event.at_minute <= minute + epsilon)
      .flatMap(event => event.edge_ids));
    return { stock, recent, vans, closed };
  }

  function upcomingSegment(ctx, segment, active) {
    line(ctx, segment.from, segment.to, ink.plate, active ? 7 : 5);
    line(ctx, segment.from, segment.to, ink.gold, active ? 3.25 : 2, active ? [] : [5, 4]);
    const length = Math.hypot(segment.to.x - segment.from.x, segment.to.y - segment.from.y);
    if (length > 32) arrow(ctx, segmentPoint(segment, active ? 0.77 : 0.66), active ? 4.5 : 3.5, ink.gold);
  }

  function drawLeg(ctx, van, edges, decisions, minute) {
    if (!van?.nextVisit) return;
    const first = van.lastVisit?.edges_traversed ?? 0;
    const end = van.nextVisit.edges_traversed;
    const pending = decisions.find(decision => decision.truck_id === van.truck.id &&
      decision.at_minute > minute + epsilon && decision.at_minute <= (van.nextVisit.at_minute ?? Infinity) + epsilon &&
      decision.previous_edge_ids?.length);
    const rerouteEdge = pending ? van.traversals.findIndex((traversal, index) => index >= first && index < end &&
      Math.abs(traversal.depart_minute - pending.at_minute) <= epsilon &&
      edges.get(traversal.edge_id).edge.from === pending.node_id) : -1;
    for (let index = first; index < (rerouteEdge < 0 ? end : rerouteEdge); index++) {
      const segment = edges.get(van.traversals[index].edge_id);
      if (index < van.nextEdge) {
        line(ctx, segment.from, segment.to, "rgba(255, 210, 123, .49)", 2.5);
      } else {
        upcomingSegment(ctx, segment, index === van.nextEdge);
      }
    }
    if (rerouteEdge >= 0) {
      for (const edgeId of pending.previous_edge_ids) {
        const segment = edges.get(edgeId);
        if (segment) upcomingSegment(ctx, segment, false);
      }
    }
  }

  function closures(ctx, roads, closed, vans, width, height) {
    const marks = [];
    for (const directions of roads.values()) {
      const blocked = directions.filter(segment => closed.has(segment.edge.id));
      if (!blocked.length) continue;
      const allBlocked = blocked.length === directions.length;
      const offset = allBlocked ? 0 : 4;
      const [segment] = blocked;
      const start = segmentPoint(segment, 0.12, offset);
      const end = segmentPoint(segment, 0.88, offset);
      const anchor = segmentPoint(segment, 0.48, offset);
      const radius = allBlocked ? 8 : 6;
      let point = anchor;
      if (vans.some(van => Math.hypot(anchor.x - van.x, anchor.y - van.y) < van.radius + radius + 3)) {
        const clearance = spot => {
          if (spot.x < radius || spot.x > width - radius || spot.y < radius || spot.y > height - radius) return -Infinity;
          return Math.min(...vans.map(van => Math.hypot(spot.x - van.x, spot.y - van.y) - van.radius));
        };
        const left = segmentPoint(segment, 0.48, offset - 26);
        const right = segmentPoint(segment, 0.48, offset + 26);
        point = clearance(left) >= clearance(right) ? left : right;
        line(ctx, anchor, point, ink.coral, 1, [2, 3]);
      }
      line(ctx, start, end, ink.coral, 1.7, [3, 4]);
      circle(ctx, point, radius, ink.plate, ink.coral, 1.1);
      const half = radius * 0.32;
      line(ctx, { x: point.x - half, y: point.y - half }, { x: point.x + half, y: point.y + half }, ink.coral, 1.5);
      line(ctx, { x: point.x - half, y: point.y + half }, { x: point.x + half, y: point.y - half }, ink.coral, 1.5);
      if (!allBlocked) arrow(ctx, segmentPoint(segment, 0.76, offset), 3.4, ink.coral);
      marks.push({ ...point, radius });
    }
    return marks;
  }

  function markerColor(delta) {
    return delta > 0 ? ink.mint : delta < 0 ? ink.coral : ink.balanced;
  }

  function stationMark(ctx, marker, minute, reduceMotion, showNumber) {
    const { point, radius, delta, selected, next, flash } = marker;
    const color = markerColor(delta);
    if (flash) {
      const fade = Math.max(0, 1 - (minute - flash.at_minute) / 0.9);
      ctx.globalAlpha = reduceMotion ? 0.85 : 0.27 + fade * 0.73;
      circle(ctx, point, radius + (reduceMotion ? 7 : 6 + (1 - fade) * 8), null, flash.drop ? ink.mint : ink.coral, 2);
      ctx.globalAlpha = 1;
    }
    if (selected || next) {
      circle(ctx, point, radius + 5.2, next ? "rgba(255, 210, 123, .14)" : null, next ? ink.gold : ink.text, next ? 2 : 1.4);
    }
    circle(ctx, point, radius + 1.7, ink.plate);
    circle(ctx, point, radius, delta > 0 ? "#2a5547" : delta < 0 ? "#5b383a" : "#2c494a", color, 1.3);
    if (showNumber && delta) {
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.font = "700 " + (radius >= 13 ? 11 : 10) + "px " + font;
      ctx.fillStyle = color;
      ctx.fillText(balanceText(delta), point.x, point.y + 0.3);
      ctx.textAlign = "start";
      return;
    }
    const size = radius * 0.41;
    if (delta) {
      line(ctx, { x: point.x - size, y: point.y }, { x: point.x + size, y: point.y }, color, 1.6);
      if (delta > 0) line(ctx, { x: point.x, y: point.y - size }, { x: point.x, y: point.y + size }, color, 1.6);
    } else {
      const middle = { x: point.x - size * 0.27, y: point.y + size * 0.53 };
      line(ctx, { x: point.x - size, y: point.y - size * 0.03 }, middle, color, 1.5);
      line(ctx, middle, { x: point.x + size, y: point.y - size * 0.65 }, color, 1.5);
    }
  }

  function balanceText(delta) {
    return delta > 0 ? "+" + delta : delta < 0 ? "−" + Math.abs(delta) : "";
  }

  function vanPosition(van, existing, stations, width, height) {
    const point = van.point;
    const radius = van.selected ? 14 : 9;
    const otherPoints = [...stations, ...existing];
    const fromStation = Math.min(...stations.map(station => Math.hypot(point.x - station.x, point.y - station.y) - station.radius));
    const atStation = fromStation < (van.moving ? radius : 3);
    const atVan = existing.some(other => Math.hypot(point.x - other.x, point.y - other.y) < other.radius + radius + 3);
    if (!atStation && !atVan) return point;
    const strength = van.moving && !atVan ? Math.min(1, (radius - fromStation) / (radius + 5)) : 1;
    const offset = ((atStation ? 14 : 11) + radius) * strength;
    const choices = [
      [0, -1], [1, 0], [0, 1], [-1, 0], [0.73, -0.73], [0.73, 0.73], [-0.73, 0.73], [-0.73, -0.73],
    ].map(([dx, dy]) => ({ x: point.x + dx * offset, y: point.y + dy * offset }));
    let best = choices[0];
    let bestScore = -Infinity;
    for (const candidate of choices) {
      if (candidate.x < radius + 5 || candidate.x > width - radius - 5 ||
          candidate.y < radius + 5 || candidate.y > height - radius - 25) continue;
      const score = Math.min(28, ...otherPoints.map(item => Math.hypot(candidate.x - item.x, candidate.y - item.y) - item.radius - radius));
      if (score > bestScore) {
        bestScore = score;
        best = candidate;
      }
    }
    return bestScore === -Infinity ? point : best;
  }

  function vanMark(ctx, van, point, radius) {
    const color = van.selected ? ink.gold : ink.van;
    if (point !== van.point) {
      line(ctx, point, van.point, van.selected ? ink.gold : ink.junction, 1, [2, 3]);
      if (van.moving) circle(ctx, van.point, 2.2, color, ink.plate, 1);
    }
    if (van.selected) circle(ctx, point, radius + 4, "rgba(255, 210, 123, .14)", "rgba(255, 210, 123, .39)");
    circle(ctx, point, radius, van.selected ? ink.gold : "#254648", van.selected ? ink.plate : color, 1.5);
    ctx.save();
    ctx.translate(point.x, point.y);
    const scale = van.selected ? 0.82 : 0.59;
    ctx.scale(scale, scale);
    if (van.moving && Math.cos(van.point.angle) < -0.3) ctx.scale(-1, 1);
    ctx.strokeStyle = van.selected ? ink.background : color;
    ctx.lineWidth = 1.65;
    ctx.beginPath();
    ctx.moveTo(-8, 2.5);
    ctx.lineTo(-8, -5.8);
    ctx.lineTo(2, -5.8);
    ctx.lineTo(2, 2.5);
    ctx.moveTo(2, -3.9);
    ctx.lineTo(5.3, -3.9);
    ctx.lineTo(8.7, -0.4);
    ctx.lineTo(8.7, 2.5);
    ctx.lineTo(-8, 2.5);
    ctx.stroke();
    const tire = van.selected ? ink.background : color;
    circle(ctx, { x: -4.5, y: 3.2 }, 2, tire);
    circle(ctx, { x: 5.5, y: 3.2 }, 2, tire);
    ctx.restore();
  }

  function overlap(a, b) {
    return Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x)) *
      Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));
  }

  function label(ctx, item, occupied, width, height) {
    const compact = width < 460;
    const { point, radius, caption, value, color, id } = item;
    const h = compact ? 19 : 23;
    const gap = radius + (item.emphasis ? 8 : 5);
    ctx.font = "650 " + (compact ? 10 : 11) + "px " + font;
    const captionWidth = ctx.measureText(caption).width;
    const w = Math.ceil(captionWidth + (value ? ctx.measureText(value).width + 7 : 0) + 13);
    const top = { x: point.x - w / 2, y: point.y - gap - h, w, h };
    const bottom = { x: point.x - w / 2, y: point.y + gap, w, h };
    const left = { x: point.x - gap - w, y: point.y - h / 2, w, h };
    const right = { x: point.x + gap, y: point.y - h / 2, w, h };
    const choices = point.y < (height - 10) / 2 ? [top, bottom, right, left] : [bottom, top, right, left];
    let best;
    let bestScore = Infinity;
    for (const box of choices) {
      box.x = Math.min(width - box.w - 6, Math.max(6, box.x));
      if (box.y < 6 || box.y + box.h > height - 28) continue;
      const score = occupied.reduce((sum, other) => sum + overlap(box, other), 0);
      if (score < bestScore) {
        bestScore = score;
        best = box;
      }
    }
    if (!best || (bestScore > 0 && !item.emphasis)) return null;
    occupied.push({ x: best.x - 3, y: best.y - 3, w: w + 6, h: h + 6 });
    ctx.beginPath();
    ctx.roundRect(best.x, best.y, w, h, h / 2);
    ctx.fillStyle = ink.plate;
    ctx.fill();
    ctx.strokeStyle = item.emphasis ? color : "#4b6c66";
    ctx.lineWidth = 1;
    ctx.stroke();
    ctx.textBaseline = "middle";
    ctx.fillStyle = item.emphasis ? color : ink.text;
    ctx.fillText(caption, best.x + 7, best.y + h / 2 + 0.5);
    if (value) {
      ctx.fillStyle = item.valueColor ?? color;
      ctx.fillText(value, best.x + 14 + captionWidth, best.y + h / 2 + 0.5);
    }
    return { ...best, id };
  }

  function draw(canvas, data, result, minute = 0, truckId, stationId, decisions = []) {
    const { width, height } = canvas.getBoundingClientRect();
    if (!data?.nodes.length || width < 80 || height < 80) {
      canvases.delete(canvas);
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      return;
    }
    const pixelRatio = Math.min(window.devicePixelRatio || 1, 3);
    const pxWidth = Math.round(width * pixelRatio);
    const pxHeight = Math.round(height * pixelRatio);
    if (canvas.width !== pxWidth || canvas.height !== pxHeight) {
      canvas.width = pxWidth;
      canvas.height = pxHeight;
    }
    const ctx = canvas.getContext("2d");
    ctx.setTransform(pxWidth / width, 0, 0, pxHeight / height, 0, 0);
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    const previous = canvases.get(canvas);
    const geometry = previous?.data === data && previous.width === width && previous.height === height
      ? previous.geometry : project(data, width, height);
    const dense = data.stations.length > 30;
    const sparse = data.stations.length < 10;
    const showNumber = !sparse && geometry.spacing >= 45;
    const radius = sparse ? (width < 460 ? 10 : 13) : showNumber
      ? Math.min(13, geometry.spacing * 0.225) : Math.min(8.5, Math.max(5.5, geometry.spacing * 0.15));
    const { stock, recent, vans, closed } = replay(data, result, minute, geometry);
    const active = vans.find(van => van.truck.id === truckId);
    const nextId = active?.nextVisit?.station_id;
    const stations = data.stations.map(station => {
      const flash = recent.get(station.id);
      return {
        station, point: geometry.points.get(station.node_id), radius,
        delta: stock.get(station.id) - station.target,
        selected: station.id === stationId, next: station.id === nextId, flash,
        flashLabel: flash && (width >= 460 || flash.truckId === truckId),
      };
    });
    const stationMarks = stations.map(({ point, station, radius }) => ({ ...point, radius, id: { stationId: station.id } }));
    const vanMarks = [];
    const sortedVans = active ? [active, ...vans.filter(van => van !== active)] : vans;
    for (const van of sortedVans) {
      van.selected = van === active;
      const spot = vanPosition(van, vanMarks, stationMarks, width, height);
      vanMarks.push({ ...spot, radius: van.selected ? 14 : 9, van, spot, id: { truckId: van.truck.id } });
    }

    background(ctx, width, height);
    mapScale(ctx, geometry, width, height);
    for (const directions of geometry.roads.values()) {
      const [segment] = directions;
      line(ctx, segment.from, segment.to, ink.road, dense ? 1.35 : sparse ? 2.7 : 1.9);
      if (directions.length === 1) arrow(ctx, segmentPoint(segment, 0.62), 3.5, ink.junction);
    }
    drawLeg(ctx, active, geometry.edges, decisions, minute);
    const closureMarks = closures(ctx, geometry.roads, closed, vanMarks, width, height);
    const stationNodes = new Set(data.stations.map(station => station.node_id));
    const junctions = [];
    for (const [id, point] of geometry.points) {
      if (stationNodes.has(id)) continue;
      const radius = sparse ? 3.5 : 2.4;
      circle(ctx, point, radius, ink.junction, ink.plate);
      if (geometry.schematic) junctions.push({ id, point, radius });
    }
    stations.forEach(marker => stationMark(ctx, marker, minute, reducedMotion.matches, showNumber));
    [...vanMarks].reverse().forEach(mark => vanMark(ctx, mark.van, mark.spot, mark.radius));

    const occupied = [...stationMarks, ...vanMarks, ...closureMarks].map(mark => {
      const margin = mark.radius + 4;
      return { x: mark.x - margin, y: mark.y - margin, w: margin * 2, h: margin * 2 };
    });
    const labels = [];
    if (active) {
      const mark = vanMarks[0];
      labels.push(label(ctx, {
        point: mark, radius: mark.radius, caption: active.truck.id.toUpperCase(),
        value: active.load + "/" + active.truck.capacity, color: ink.gold, emphasis: true, id: mark.id,
      }, occupied, width, height));
    }
    const prioritized = [...stations].sort((a, b) => (
      Number(b.next) * 4 + Number(b.selected) * 2 + Number(Boolean(b.flashLabel)) -
      Number(a.next) * 4 - Number(a.selected) * 2 - Number(Boolean(a.flashLabel))
    ));
    for (const marker of prioritized) {
      const { station, point, radius, delta, next, selected, flash, flashLabel } = marker;
      if (!sparse && !next && !selected && !flashLabel) continue;
      let value = showNumber ? "" : balanceText(delta);
      let valueColor = markerColor(delta);
      if (flashLabel) {
        value = [flash.pickup ? "↑" + flash.pickup : "", flash.drop ? "↓" + flash.drop : ""].filter(Boolean).join(" ");
        valueColor = flash.drop ? ink.mint : ink.coral;
      }
      labels.push(label(ctx, {
        point, radius, caption: station.id, value, valueColor,
        color: next ? ink.gold : selected ? ink.text : valueColor,
        emphasis: next || selected || Boolean(flashLabel), id: { stationId: station.id },
      }, occupied, width, height));
    }
    for (const junction of junctions) {
      label(ctx, {
        point: junction.point, radius: junction.radius, caption: junction.id,
        color: ink.muted, emphasis: true,
      }, occupied, width, height);
    }
    canvases.set(canvas, { data, geometry, width, height, labels: labels.filter(Boolean), marks: [...vanMarks, ...stationMarks] });
  }

  function hit(canvas, event) {
    const map = canvases.get(canvas);
    if (!map) return null;
    const rect = canvas.getBoundingClientRect();
    const x = (event.clientX - rect.left) * map.width / rect.width;
    const y = (event.clientY - rect.top) * map.height / rect.height;
    const touch = event.pointerType === "touch" || (!event.pointerType && window.matchMedia("(pointer: coarse)").matches);
    let nearest = null;
    let distance = Infinity;
    for (const mark of map.marks) {
      const away = Math.hypot(x - mark.x, y - mark.y);
      if (away <= mark.radius && away < distance) {
        nearest = mark.id;
        distance = away;
      }
    }
    if (nearest) return nearest;
    for (const box of [...map.labels].reverse()) {
      if (x >= box.x && x <= box.x + box.w && y >= box.y && y <= box.y + box.h) return box.id;
    }
    for (const mark of map.marks) {
      const away = Math.hypot(x - mark.x, y - mark.y);
      if (away <= Math.max(mark.radius + 5, touch ? 22 : 13) && away < distance) {
        nearest = mark.id;
        distance = away;
      }
    }
    return nearest;
  }

  window.drawBenchmarkMap = draw;
  window.benchmarkHit = hit;
}());
