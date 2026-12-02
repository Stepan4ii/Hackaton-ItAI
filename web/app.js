"use strict";

const byId = (id) => document.getElementById(id);
const canvas = byId("map");
const context = canvas.getContext("2d");
const colours = ["#adf094", "#81d8f2", "#c5acff", "#ffcb74", "#ef9ecd"];
const mapStyles = getComputedStyle(canvas);
const roadColours = {
  closed: mapStyles.getPropertyValue("--map-closed").trim(),
  detour: mapStyles.getPropertyValue("--map-detour").trim(),
  traffic: mapStyles.getPropertyValue("--map-traffic").trim(),
};
const fileKeys = ["case", "solution", "reroutes"];
const format = new Intl.NumberFormat("en-US", {minimumFractionDigits: 2, maximumFractionDigits: 2});
const periodLabels = {morning: "morning", daytime: "daytime", evening: "evening", night: "night"};
const epsilon = 1e-9;
const selected = {};
const presetButtons = new Map();
let activePreset = null;
let model = null;
let viewRows = {trucks: [], events: []};
let minute = 0;
let running = false;
let lastFrame = 0;
let frame = 0;

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

function index(records, name) {
  assert(Array.isArray(records), "Missing list: " + name);
  const map = new Map();
  for (const record of records) {
    assert(typeof record.id === "string" && record.id && !map.has(record.id), "Invalid ID in " + name);
    map.set(record.id, record);
  }
  return map;
}

function readTimeline(scenario, solution, log) {
  assert(scenario.version === 2, "Expected a benchmarks_v2 scenario.");
  assert(Array.isArray(solution.routes), "The solution must contain a routes array.");
  const nodes = index(scenario.nodes, "nodes");
  const roads = index(scenario.edges, "edges");
  const stations = index(scenario.stations, "stations");
  const trucks = index(scenario.trucks, "trucks");
  for (const [id, station] of stations) {
    assert(nodes.has(station.node_id), "Unknown node for station " + id);
    assert(Number.isInteger(station.available) && Number.isInteger(station.target)
      && station.available >= 0 && station.target >= 0, "Invalid scooter count at station " + id);
  }
  const closures = (scenario.events || []).map((event) => ({...event, kind: "closure"}));
  const closedSince = new Map();
  for (const event of closures) {
    for (const id of event.edge_ids) {
      closedSince.set(id, Math.min(event.at_minute, closedSince.get(id) ?? Infinity));
    }
  }
  const network = new Map();
  for (const edge of roads.values()) {
    assert(nodes.has(edge.from) && nodes.has(edge.to), "Unknown node for road " + edge.id);
    const key = JSON.stringify([edge.from, edge.to].sort());
    if (!network.has(key)) network.set(key, []);
    network.get(key).push(edge);
  }
  const plans = new Map();
  for (const route of solution.routes) {
    assert(trucks.has(route.truck_id) && !plans.has(route.truck_id) && Array.isArray(route.stops),
      "Unknown or duplicate van: " + route.truck_id);
    plans.set(route.truck_id, route.stops);
  }

  const visits = [];
  const fleet = Array.from(trucks.values(), (truck, position) => {
    let node = truck.start_node_id;
    let time = 0;
    let load = truck.initial_load;
    let distance = 0;
    const segments = [];
    assert(nodes.has(node), "Unknown starting node: " + node);
    const stops = (plans.get(truck.id) || []).map((stop) => {
      const station = stations.get(stop.station_id);
      assert(station && Array.isArray(stop.edge_ids), "Unknown station or missing edge_ids: " + stop.station_id);
      const start = time;
      for (const id of stop.edge_ids) {
        const edge = roads.get(id);
        assert(edge && edge.from === node && (closedSince.get(id) ?? Infinity) > time + epsilon,
          "Closed or disconnected road: " + id);
        const duration = edge.travel_minutes[scenario.period];
        assert(Number.isFinite(duration) && duration > 0 && Number.isFinite(edge.distance_km)
          && edge.distance_km > 0, "Invalid distance or travel time for road " + id);
        segments.push({edge, start: time, end: time + duration});
        node = edge.to;
        time += duration;
        distance += edge.distance_km;
      }
      assert(node === station.node_id && time <= scenario.deadline_minutes + epsilon,
        "The van did not reach the station on time: " + stop.station_id);
      const drop = stop.drop ?? 0;
      const pickup = stop.pickup ?? 0;
      assert(Number.isInteger(drop) && Number.isInteger(pickup) && drop >= 0 && pickup >= 0 && drop <= load,
        "Invalid pickup or drop-off at station " + stop.station_id);
      load += pickup - drop;
      assert(load <= truck.capacity, "Capacity exceeded for van " + truck.id);
      const visit = {station: stop.station_id, truck: truck.id, drop, pickup, time, load,
        duration: time - start, edges: stop.edge_ids};
      visits.push(visit);
      return visit;
    });
    return {...truck, name: "Van " + (position + 1), finalNode: node, finalLoad: load, segments, stops, time, distance,
      colour: colours[position % colours.length]};
  });
  visits.sort((a, b) => a.time - b.time || (a.truck < b.truck ? -1 : Number(a.truck > b.truck)));
  const stock = new Map(Array.from(stations, ([id, station]) => [id, station.available]));
  for (const visit of visits) {
    const amount = stock.get(visit.station) + visit.drop - visit.pickup;
    assert(amount >= 0, "Too few scooters at station " + visit.station);
    stock.set(visit.station, amount);
  }
  const deficit = Array.from(stations).reduce((total, [id, station]) => total + Math.max(0, station.target - stock.get(id)), 0);

  assert(!log || Array.isArray(log.reroutes), "The log must contain a reroutes array.");
  const reroutes = (log?.reroutes || []).map((event) => {
    assert(trucks.has(event.truck_id) && nodes.has(event.node_id) && stations.has(event.station_id)
      && Number.isFinite(event.at_minute) && Array.isArray(event.new_edge_ids)
      && event.new_edge_ids.every((id) => roads.has(id)), "The reroute log does not match the scenario.");
    return {...event, kind: "reroute"};
  });
  const time = Math.max(0, ...fleet.map((truck) => truck.time));
  const end = Math.max(time, 0, ...closures.map((event) => event.at_minute));
  return {scenario, nodes, roads, network, stations, fleet, visits, closedSince, reroutes, deficit, time, end,
    distance: fleet.reduce((total, truck) => total + truck.distance, 0),
    complete: deficit === 0 && fleet.every((truck) => truck.finalLoad === 0),
    events: [...closures, ...reroutes].sort((a, b) => a.at_minute - b.at_minute)};
}

function node(tag, value, className) {
  const element = document.createElement(tag);
  if (value) element.textContent = value;
  if (className) element.className = className;
  return element;
}

function setupDetails() {
  const fleet = byId("fleet");
  const events = byId("events");
  const routes = byId("routes");
  fleet.replaceChildren();
  events.replaceChildren();
  routes.replaceChildren();
  viewRows = {trucks: [], events: []};
  if (!model) return;

  for (const truck of model.fleet) {
    const summary = node("div", "", "truck");
    const label = node("span", truck.name, "truck-name");
    label.style.setProperty("--truck-color", truck.colour);
    const load = node("span", "", "truck-load");
    summary.append(label, load);
    fleet.append(summary);
    viewRows.trucks.push({truck, load});

    const details = node("article", "", "route");
    const metrics = format.format(truck.distance) + " km · " + format.format(truck.time) + " min";
    details.append(node("h3", truck.name + " (" + truck.id + ")"), node("p", metrics));
    if (truck.stops.length) {
      const list = node("ol");
      for (const stop of truck.stops) {
        const actions = [
          stop.pickup ? "Pick up " + stop.pickup : "",
          stop.drop ? "Drop off " + stop.drop : "",
        ].filter(Boolean);
        const title = stop.station + (actions.length ? " · " + actions.join(" / ") : "");
        const item = node("li", title);
        item.append(node("small", (stop.edges.join(" → ") || "At the current node") +
          " · " + format.format(stop.duration) + " min"));
        list.append(item);
      }
      details.append(list);
    } else {
      details.append(node("p", "No trips assigned."));
    }
    routes.append(details);
  }

  if (!model.events.length) events.append(node("li", "No closures or reroutes."));
  for (const event of model.events) {
    let description;
    if (event.kind === "closure") {
      const roads = new Set(event.edge_ids.map((id) => {
        const road = model.roads.get(id);
        return road ? [road.from, road.to].sort().join("–") : id;
      }));
      description = "Road closed at " + Array.from(roads).join(", ");
    } else {
      const van = model.fleet.find((truck) => truck.id === event.truck_id);
      description = van.name + " takes a detour from " + event.node_id;
    }
    const item = node("li");
    item.append(node("span", format.format(event.at_minute) + " min", "event-minute"),
      node("span", description, "event-label"));
    item.dataset.kind = event.kind;
    events.append(item);
    viewRows.events.push({event, item});
  }
}

function setupStress(report) {
  const panel = byId("stress-panel");
  panel.hidden = !report;
  const rows = byId("stress-trials");
  rows.replaceChildren();
  if (!report) return;

  const completed = report.trials.filter((trial) => trial.complete).length;
  const summary = report.trials.length
    ? completed + " of " + report.trials.length + " trials finished within " +
      format.format(report.deadline_minutes) + " min."
    : "The reference routes enter no roads at or after this minute.";
  byId("stress-summary").textContent = "Each trial closes one road direction at minute " +
    format.format(report.at_minute) + " and keeps the original van assignments and stop order. " + summary;
  byId("stress-table").hidden = !report.trials.length;

  const delta = (value, units) => (value > 0 ? "+" : "") + format.format(value) + " " + units;
  for (const trial of report.trials) {
    const row = node("tr");
    const road = model.roads.get(trial.edge_id);
    const label = node("th", road ? road.from + " → " + road.to : trial.edge_id);
    label.scope = "row";
    const outcome = node("td", trial.complete ? "Finished" : "Could not finish");
    if (!trial.complete) outcome.append(node("small", trial.reason));
    row.append(label, outcome,
      node("td", trial.complete ? delta(trial.distance_delta_km, "km") : "—"),
      node("td", trial.complete ? delta(trial.finish_delta_minutes, "min") : "—"));
    rows.append(row);
  }
}

function layout(width, height) {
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
  const scale = Math.min((width - 84) / (spanX || 1), (height - 112) / (spanY || 1));
  return new Map(entries.map((entry, index) => [entry.id, [
    (width - spanX * scale) / 2 + (xs[index] - minX) * scale,
    (height - spanY * scale) / 2 + (ys[index] - minY) * scale,
  ]]));
}

function line(from, to, colour, weight, dashed = false) {
  context.strokeStyle = colour;
  context.lineWidth = weight;
  context.lineCap = "round";
  context.setLineDash(dashed ? [7, 5] : []);
  context.beginPath();
  context.moveTo(...from);
  context.lineTo(...to);
  context.stroke();
  context.setLineDash([]);
}

function dot(x, y, radius, colour) {
  context.fillStyle = colour;
  context.beginPath();
  context.arc(x, y, radius, 0, Math.PI * 2);
  context.fill();
}

function mapLabel(text, x, y, width, colour, font) {
  context.font = font;
  const textWidth = Math.min(width - 12, context.measureText(text).width);
  const left = Math.min(width - textWidth - 6, Math.max(6, x - textWidth / 2));
  context.lineWidth = 4;
  context.strokeStyle = "#112e25";
  context.fillStyle = colour;
  context.strokeText(text, left, y, textWidth);
  context.fillText(text, left, y, textWidth);
}

function stationLabel(name, amount, target, x, y, width) {
  const stock = amount + "/" + target;
  const belowTarget = amount < target;
  context.font = "600 12px system-ui";
  const stockWidth = context.measureText(stock).width + 13;
  const labelWidth = Math.min(width - 14, context.measureText(name).width + stockWidth + 24);
  const left = Math.min(width - labelWidth - 7, Math.max(7, x - labelWidth / 2));
  const top = y - 38;

  context.beginPath();
  context.roundRect(left, top, labelWidth, 24, 7);
  context.fillStyle = "#173a2d";
  context.fill();
  context.strokeStyle = "#577a66";
  context.lineWidth = 1;
  context.stroke();

  const stockLeft = left + labelWidth - stockWidth - 4;
  context.beginPath();
  context.roundRect(stockLeft, top + 3, stockWidth, 18, 5);
  context.fillStyle = belowTarget ? "#5d3930" : "#315b43";
  context.fill();
  context.fillStyle = "#f2faf3";
  context.fillText(name, left + 9, top + 16, labelWidth - stockWidth - 19);
  context.fillStyle = belowTarget ? "#ffd0bc" : "#d8f5b5";
  context.fillText(stock, stockLeft + 6, top + 16);
}

function drawMap() {
  const {width, height} = canvas.getBoundingClientRect();
  const ratio = window.devicePixelRatio || 1;
  if (canvas.width !== Math.round(width * ratio) || canvas.height !== Math.round(height * ratio)) {
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
  }
  context.setTransform(ratio, 0, 0, ratio, 0, 0);
  context.clearRect(0, 0, width, height);
  if (!model) return;
  const positions = layout(width, height);
  const highlighted = new Set(model.reroutes.filter((event) => event.at_minute <= minute + epsilon)
    .flatMap((event) => event.new_edge_ids));
  const congested = new Set(activePreset?.congestedEdgeIds);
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
    const colour = closed ? roadColours.closed : detour ? roadColours.detour : traffic ? roadColours.traffic
      : active >= 0 ? model.fleet[active].colour : null;
    line(start, finish, colour ? "#315747" : "#628776", colour ? 6 : 2);
    if (colour) line(start, finish, colour, 3, closed);
  }
  const parked = new Map(Array.from(model.stations, ([id, station]) => [id, station.available]));
  for (const visit of model.visits) {
    if (visit.time > minute + epsilon) break;
    parked.set(visit.station, parked.get(visit.station) + visit.drop - visit.pickup);
  }
  const labelled = new Set();
  for (const [id, station] of model.stations) {
    const [x, y] = positions.get(station.node_id);
    dot(x, y, 7, "#c8e8d1");
    dot(x, y, 4, "#244e3b");
    labelled.add(station.node_id);
    if (model.stations.size <= 24) {
      stationLabel(id, parked.get(id), station.target, x, y, width);
    }
  }
  for (const [id, [x, y]] of positions) {
    if (labelled.has(id)) continue;
    dot(x, y, 3.5, "#a9c5b4");
    if (model.nodes.size <= 10) mapLabel(id, x, y - 11, width, "#c0d8c8", "600 11px system-ui");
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
    const positionKey = Math.round(x / 8) + ":" + Math.round(y / 8);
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
      dot(markerX, y, 9.5, "#102e23");
      dot(markerX, y, 7, item.truck.colour);
      dot(markerX, y, 2, "#143429");
    }
    const label = group.length === 1 ? truck.name : group.length + " vans";
    const labelOffset = width < 420 ? 32 : 23;
    mapLabel(label, center, y + labelOffset, width, "#edf8ed", "700 11px system-ui");
  }
}

function render() {
  byId("clock").textContent = format.format(minute) + " / " + format.format(model?.end || 0) + " min";
  byId("seek").value = minute;
  for (const {truck, load} of viewRows.trucks) {
    const previous = truck.stops.findLast((stop) => stop.time <= minute + epsilon);
    const amount = previous ? previous.load : truck.initial_load;
    const state = !truck.stops.length ? "Idle" : minute >= truck.time ? "Finished"
      : minute === 0 ? "Ready" : "En route";
    load.textContent = amount + "/" + truck.capacity + " on board · " + state;
  }
  for (const {event, item} of viewRows.events) {
    item.dataset.active = String(event.at_minute <= minute + epsilon);
  }
  drawMap();
}

function stopPlayback() {
  running = false;
  cancelAnimationFrame(frame);
  byId("play").textContent = "Play";
}

function tick(now) {
  if (!running) return;
  minute = Math.min(model.end, minute + (now - lastFrame) / 1000 * Number(byId("speed").value));
  lastFrame = now;
  render();
  if (minute >= model.end) stopPlayback();
  else frame = requestAnimationFrame(tick);
}

function setStatus(message, error = false) {
  const status = byId("status");
  status.textContent = message;
  status.toggleAttribute("data-error", error);
}

function refresh() {
  stopPlayback();
  minute = 0;
  model = null;
  byId("clear-log").hidden = Boolean(activePreset) || !selected.reroutes;
  if (selected.case && selected.solution) {
    try {
      model = readTimeline(selected.case, selected.solution, selected.reroutes);
      setStatus("");
    } catch (error) {
      setStatus(error.message, true);
    }
  } else {
    setStatus("Select the scenario and solution JSON files.");
  }
  const canPlay = Boolean(model?.end);
  byId("play").disabled = byId("reset").disabled = byId("seek").disabled = !canPlay;
  byId("seek").max = model?.end || 0;
  byId("case-meta").hidden = !model;
  byId("case-period").textContent = model ? periodLabels[model.scenario.period] || model.scenario.period : "";
  byId("case-deadline").textContent = model ? model.scenario.deadline_minutes + " min" : "";
  byId("scenario").textContent = activePreset?.description ?? (model
    ? "Imported scenario " + model.scenario.id
    : "Choose an example or import a scenario and solution from disk.");
  byId("traffic-legend").hidden = !activePreset?.congestedEdgeIds.length;
  const result = byId("plan-result");
  result.hidden = !model;
  result.textContent = model?.complete ? "Complete plan" : "Incomplete plan";
  result.toggleAttribute("data-incomplete", model && !model.complete);
  byId("distance").textContent = model ? format.format(model.distance) + " km" : "—";
  byId("makespan").textContent = model ? format.format(model.time) + " min" : "—";
  byId("deficit").textContent = model ? String(model.deficit) : "—";
  byId("reroute-count").textContent = model && selected.reroutes ? String(model.reroutes.length) : "—";
  setupDetails();
  setupStress(model && activePreset?.stress);
  render();
}

function loadPreset(preset) {
  activePreset = preset;
  for (const [item, button] of presetButtons) {
    button.setAttribute("aria-pressed", String(item === preset));
  }
  for (const key of fileKeys) {
    byId(key).value = "";
    selected[key] = preset[key];
  }
  byId("import-panel").open = false;
  refresh();
}

function setupPresets() {
  if (typeof demoPresets === "undefined" || !demoPresets.length) {
    setStatus("Could not load the built-in demo. Select the scenario and solution JSON files.", true);
    return;
  }
  for (const preset of demoPresets) {
    const button = node("button", preset.label);
    button.type = "button";
    button.addEventListener("click", () => loadPreset(preset));
    presetButtons.set(preset, button);
    byId("presets").append(button);
  }
  loadPreset(demoPresets[0]);
}

for (const key of fileKeys) {
  byId(key).addEventListener("change", async (event) => {
    const file = event.target.files[0];
    if (!file) return;
    if (activePreset) {
      activePreset = null;
      for (const button of presetButtons.values()) button.setAttribute("aria-pressed", "false");
      for (const key of fileKeys) delete selected[key];
      refresh();
    }
    try {
      const content = await file.text();
      if (event.target.files[0] !== file) return;
      selected[key] = JSON.parse(content.replace(/^\uFEFF/, ""));
      refresh();
    } catch {
      if (event.target.files[0] !== file) return;
      delete selected[key];
      refresh();
      setStatus("Could not read JSON: " + file.name, true);
    }
  });
}
byId("clear-log").addEventListener("click", () => {
  delete selected.reroutes;
  byId("reroutes").value = "";
  refresh();
});
byId("play").addEventListener("click", () => {
  if (running) {
    stopPlayback();
    return;
  }
  if (minute >= model.end) minute = 0;
  running = true;
  byId("play").textContent = "Pause";
  lastFrame = performance.now();
  frame = requestAnimationFrame(tick);
});
byId("reset").addEventListener("click", () => {
  stopPlayback();
  minute = 0;
  render();
});
byId("seek").addEventListener("input", (event) => {
  minute = Number(event.target.value);
  render();
});
new ResizeObserver(drawMap).observe(canvas);
setupPresets();
