import { epsilon } from "./model.js";

function theme(canvas) {
  const styles = getComputedStyle(canvas);
  const value = (name, fallback) => styles.getPropertyValue(name).trim() || fallback;
  return {
    grid: value("--map-grid", "rgba(255,255,255,.045)"),
    gridStrong: value("--map-grid-strong", "rgba(255,255,255,.1)"),
    axisText: value("--map-axis-text", "rgba(196,211,199,.52)"),
    road: value("--map-road", "#2b312c"),
    roadActive: value("--map-road-active", "#454f47"),
    node: value("--map-node", "#89978c"),
    nodeCore: value("--map-node-core", "#0d100e"),
    station: value("--map-station", "#171c17"),
    stationBorder: value("--map-station-border", "#343c34"),
    stationText: value("--map-station-text", "#e8ede6"),
    stationGood: value("--map-station-good", "#23382a"),
    stationGoodText: value("--map-station-good-text", "#b7dcc0"),
    stationLow: value("--map-station-low", "#3a2520"),
    stationLowText: value("--map-station-low-text", "#e7b3a4"),
    halo: value("--map-halo", "#0d100e"),
    label: value("--map-label", "#e8ede6"),
    markerCore: value("--map-marker-core", "#0d130e"),
    closed: value("--map-closed", "#e2917e"),
    detour: value("--map-detour", "#b0a1dd"),
    traffic: value("--map-traffic", "#d9b775"),
  };
}

function projection(model, width, height) {
  const entries = Array.from(model.nodes.values());
  const fallback = entries.some((entry) => !Number.isFinite(entry.x_km) || !Number.isFinite(entry.y_km));
  const raw = entries.map((entry, index) => {
    const angle = 2 * Math.PI * index / entries.length - Math.PI / 2;
    return fallback ? [Math.cos(angle), Math.sin(angle)] : [entry.x_km, entry.y_km];
  });
  const xs = raw.map(([x]) => x);
  const ys = raw.map(([, y]) => y);
  const minX = Math.min(...xs);
  const minY = Math.min(...ys);
  const spanX = Math.max(...xs) - minX;
  const spanY = Math.max(...ys) - minY;
  const padX = width < 520 ? 52 : 84;
  const padY = height < 400 ? 64 : 108;
  const scale = Math.min((width - padX) / (spanX || 1), (height - padY) / (spanY || 1));
  const offsetX = (width - spanX * scale) / 2;
  const offsetY = (height - spanY * scale) / 2;
  const positions = new Map(entries.map((entry, index) => [entry.id, [
    offsetX + (xs[index] - minX) * scale,
    offsetY + (ys[index] - minY) * scale,
  ]]));
  return {positions, scale, minX, minY, offsetX, offsetY};
}

function niceStep(scale, targetPixels = 84) {
  const raw = targetPixels / scale;
  const power = 10 ** Math.floor(Math.log10(raw));
  const unit = raw / power;
  const nice = unit <= 1 ? 1 : unit <= 2 ? 2 : unit <= 5 ? 5 : 10;
  return nice * power;
}

function gridLabel(value, step) {
  const decimals = step >= 1 ? 0 : Math.min(2, Math.ceil(-Math.log10(step)));
  const text = value.toFixed(decimals);
  return text === "-0" ? "0" : text;
}

function drawGrid(context, width, height, view, colours) {
  const {scale, minX, minY, offsetX, offsetY} = view;
  const step = niceStep(scale);
  const showYLabels = width >= 620;
  const worldX = (pixels) => (pixels - offsetX) / scale + minX;
  const worldY = (pixels) => (pixels - offsetY) / scale + minY;
  const firstX = Math.ceil(worldX(0) / step);
  const lastX = Math.floor(worldX(width) / step);
  const firstY = Math.ceil(worldY(0) / step);
  const lastY = Math.floor(worldY(height) / step);

  context.save();
  context.font = "500 10px ui-monospace, SFMono-Regular, Menlo, monospace";
  context.lineWidth = 1;
  context.textBaseline = "middle";

  for (let index = firstX; index <= lastX; index += 1) {
    const x = index * step;
    const pixels = offsetX + (x - minX) * scale;
    context.strokeStyle = index === 0 ? colours.gridStrong : colours.grid;
    context.beginPath();
    context.moveTo(pixels, 0);
    context.lineTo(pixels, height);
    context.stroke();
    if (pixels > 16 && pixels < width - 34) {
      context.fillStyle = colours.axisText;
      context.textAlign = "center";
      context.fillText(gridLabel(x, step), pixels, height - 9);
    }
  }

  for (let index = firstY; index <= lastY; index += 1) {
    const y = index * step;
    const pixels = offsetY + (y - minY) * scale;
    context.strokeStyle = index === 0 ? colours.gridStrong : colours.grid;
    context.beginPath();
    context.moveTo(0, pixels);
    context.lineTo(width, pixels);
    context.stroke();
    if (showYLabels && pixels > 14 && pixels < height - 18) {
      context.fillStyle = colours.axisText;
      context.textAlign = "left";
      context.fillText(gridLabel(y, step), 8, pixels);
    }
  }

  context.fillStyle = colours.axisText;
  context.textAlign = "right";
  context.fillText("km", width - 8, height - 9);
  context.restore();
}

function line(context, from, to, colour, weight, dashed = false) {
  context.strokeStyle = colour;
  context.lineWidth = weight;
  context.lineCap = "round";
  context.setLineDash(dashed ? [7, 6] : []);
  context.beginPath();
  context.moveTo(...from);
  context.lineTo(...to);
  context.stroke();
  context.setLineDash([]);
}

function accentLine(context, from, to, colour, weight, dashed = false) {
  context.save();
  context.globalAlpha = 0.14;
  line(context, from, to, colour, weight + 4, dashed);
  context.globalAlpha = 1;
  line(context, from, to, colour, weight, dashed);
  context.restore();
}

function dot(context, x, y, radius, colour) {
  context.fillStyle = colour;
  context.beginPath();
  context.arc(x, y, radius, 0, Math.PI * 2);
  context.fill();
}

function mapLabel(context, text, x, y, width, colour, font, halo) {
  context.font = font;
  const textWidth = Math.min(width - 12, context.measureText(text).width);
  const left = Math.min(width - textWidth - 6, Math.max(6, x - textWidth / 2));
  context.lineWidth = 4;
  context.strokeStyle = halo;
  context.fillStyle = colour;
  context.strokeText(text, left, y, textWidth);
  context.fillText(text, left, y, textWidth);
}

function stationLabel(context, theme, name, amount, target, x, y, width, height) {
  const stock = `${amount}/${target}`;
  const belowTarget = amount < target;
  context.font = "600 12px ui-sans-serif, system-ui, sans-serif";
  const stockWidth = context.measureText(stock).width + 14;
  const labelWidth = Math.min(width - 14, context.measureText(name).width + stockWidth + 26);
  const left = Math.min(width - labelWidth - 7, Math.max(7, x - labelWidth / 2));
  const top = Math.min(height - 30, Math.max(8, y - 40));

  context.beginPath();
  context.roundRect(left, top, labelWidth, 26, 6);
  context.fillStyle = theme.station;
  context.fill();
  context.strokeStyle = theme.stationBorder;
  context.lineWidth = 1;
  context.stroke();

  const stockLeft = left + labelWidth - stockWidth - 4;
  context.beginPath();
  context.roundRect(stockLeft, top + 4, stockWidth, 18, 4);
  context.fillStyle = belowTarget ? theme.stationLow : theme.stationGood;
  context.fill();
  context.fillStyle = theme.stationText;
  context.fillText(name, left + 10, top + 17, labelWidth - stockWidth - 20);
  context.fillStyle = belowTarget ? theme.stationLowText : theme.stationGoodText;
  context.fillText(stock, stockLeft + 7, top + 17);
}

export function drawMap(canvas, {model, minute, congestedEdgeIds}) {
  const {width, height} = canvas.getBoundingClientRect();
  if (!width || !height) return;
  const ratio = window.devicePixelRatio || 1;
  if (canvas.width !== Math.round(width * ratio) || canvas.height !== Math.round(height * ratio)) {
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
  }
  const context = canvas.getContext("2d");
  context.setTransform(ratio, 0, 0, ratio, 0, 0);
  context.clearRect(0, 0, width, height);
  if (!model) return [];

  const colours = theme(canvas);
  const targets = [];
  const view = projection(model, width, height);
  const positions = view.positions;
  drawGrid(context, width, height, view, colours);

  const highlighted = new Set(
    model.reroutes
      .filter((event) => event.at_minute <= minute + epsilon)
      .flatMap((event) => event.new_edge_ids),
  );
  const congested = new Set(congestedEdgeIds);
  const activeSegments = model.fleet.map((truck) =>
    truck.segments.find((segment) => segment.start <= minute && minute < segment.end));

  for (const edges of model.network.values()) {
    const {from, to} = edges[0];
    const closed = edges.some((edge) => model.closedSince.get(edge.id) <= minute + epsilon);
    const detour = edges.some((edge) => highlighted.has(edge.id));
    const traffic = edges.some((edge) => congested.has(edge.id));
    const active = activeSegments.findIndex((segment) => segment && edges.includes(segment.edge));
    const start = positions.get(from);
    const finish = positions.get(to);
    line(context, start, finish, colours.road, 2);
    const colour = closed ? colours.closed : detour ? colours.detour : traffic ? colours.traffic
      : active >= 0 ? model.fleet[active].colour : null;
    if (colour) accentLine(context, start, finish, colour, 3, closed);
    else line(context, start, finish, colours.roadActive, 1);
  }

  const parked = new Map(Array.from(model.stations, ([id, station]) => [id, station.available]));
  for (const visit of model.visits) {
    if (visit.time > minute + epsilon) break;
    parked.set(visit.station, parked.get(visit.station) + visit.drop - visit.pickup);
  }
  const labelled = new Set();
  for (const [id, station] of model.stations) {
    const [x, y] = positions.get(station.node_id);
    const node = model.nodes.get(station.node_id);
    dot(context, x, y, 7, colours.node);
    dot(context, x, y, 3.5, colours.nodeCore);
    labelled.add(station.node_id);
    targets.push({
      key: `node:${station.node_id}`, x, y, radius: 14, title: id,
      lines: [`Station · node ${station.node_id}`, `Stock ${parked.get(id)} / ${station.target}`],
      coords: coordinateLine(node?.x_km, node?.y_km),
    });
    if (model.stations.size <= 24) {
      stationLabel(context, colours, id, parked.get(id), station.target, x, y, width, height);
    }
  }
  for (const [id, [x, y]] of positions) {
    if (labelled.has(id)) continue;
    const node = model.nodes.get(id);
    dot(context, x, y, 3, colours.node);
    targets.push({
      key: `node:${id}`, x, y, radius: 10, title: id,
      lines: ["Network node"], coords: coordinateLine(node?.x_km, node?.y_km),
    });
    if (model.nodes.size <= 10) {
      mapLabel(context, id, x, y - 11, width, colours.label, "600 11px ui-sans-serif, system-ui, sans-serif",
        colours.halo);
    }
  }

  const groupedVans = new Map();
  for (const [index, truck] of model.fleet.entries()) {
    const active = activeSegments[index];
    let [x, y] = positions.get(minute < truck.time ? truck.start_node_id : truck.finalNode);
    if (active) {
      const from = positions.get(active.edge.from);
      const to = positions.get(active.edge.to);
      const part = (minute - active.start) / (active.end - active.start);
      x = from[0] + (to[0] - from[0]) * part;
      y = from[1] + (to[1] - from[1]) * part;
    }
    const positionKey = `${Math.round(x / 8)}:${Math.round(y / 8)}`;
    const group = groupedVans.get(positionKey) || [];
    group.push({truck, x, y});
    groupedVans.set(positionKey, group);
  }
  for (const group of groupedVans.values()) {
    const {x, y, truck} = group[0];
    const halfSpan = (group.length - 1) * 8;
    const center = Math.min(width - 10 - halfSpan, Math.max(10 + halfSpan, x));
    for (const [index, item] of group.entries()) {
      const markerX = center - halfSpan + index * 16;
      dot(context, markerX, y, 9.5, colours.halo);
      dot(context, markerX, y, 7, item.truck.colour);
      dot(context, markerX, y, 2, colours.markerCore);
      const lastStop = item.truck.stops.findLast
        ? item.truck.stops.findLast((stop) => stop.time <= minute + epsilon)
        : [...item.truck.stops].reverse().find((stop) => stop.time <= minute + epsilon);
      const load = lastStop ? lastStop.load : item.truck.initial_load;
      const status = !item.truck.stops.length ? "Idle"
        : minute >= item.truck.time ? "Finished" : minute === 0 ? "Ready" : "En route";
      targets.push({
        key: `truck:${item.truck.id}`, x: markerX, y, radius: 13, title: item.truck.name,
        lines: [`${item.truck.id} · ${load}/${item.truck.capacity} on board`, status],
        coords: coordinateLine(
          (markerX - view.offsetX) / view.scale + view.minX,
          (y - view.offsetY) / view.scale + view.minY,
        ),
      });
    }
    const label = group.length === 1 ? truck.name : `${group.length} vans`;
    const labelOffset = width < 420 ? 32 : 23;
    mapLabel(context, label, center, y + labelOffset, width, colours.label,
      "700 11px ui-sans-serif, system-ui, sans-serif", colours.halo);
  }
  return targets;
}

function coordinateLine(x, y) {
  const parts = [x, y].map((value) => Number.isFinite(value) ? value.toFixed(2) : "—");
  return `x ${parts[0]} · y ${parts[1]} km`;
}
