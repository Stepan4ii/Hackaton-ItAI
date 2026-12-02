"use strict";

const byId = (id) => document.getElementById(id);
const canvas = byId("map");
const context = canvas.getContext("2d");
const colours = ["#6de0bd", "#f7c476", "#b8a7fa", "#82bdff", "#f9a6c2"];
const format = new Intl.NumberFormat("en-US", {minimumFractionDigits: 2, maximumFractionDigits: 2});
const periodLabels = {morning: "morning", daytime: "daytime", evening: "evening", night: "night"};
const epsilon = 1e-9;
const selected = {};
let model = null;
let viewRows = {trucks: [], events: []};
let minute = 0;
let running = false;
let lastFrame = 0;
let frame = 0;
let revision = 0;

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
    return {...truck, finalNode: node, finalLoad: load, segments, stops, time, distance,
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
  return {scenario, nodes, network, stations, fleet, visits, closedSince, reroutes, deficit, time, end,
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
    const label = node("span", truck.id, "truck-name");
    label.style.setProperty("--truck-color", truck.colour);
    const load = node("span", "", "truck-load");
    summary.append(label, load);
    fleet.append(summary);
    viewRows.trucks.push({truck, load});

    const details = node("article", "", "route");
    const metrics = format.format(truck.distance) + " km · " + format.format(truck.time) + " min";
    details.append(node("h3", truck.id), node("p", metrics));
    if (truck.stops.length) {
      const list = node("ol");
      for (const stop of truck.stops) {
        const actions = [stop.pickup ? "+" + stop.pickup : "", stop.drop ? "−" + stop.drop : ""].filter(Boolean);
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

  if (!model.events.length) events.append(node("li", "No events in this scenario."));
  for (const event of model.events) {
    const description = event.kind === "closure"
      ? "Closure: " + event.edge_ids.join(", ")
      : event.truck_id + " · rerouted from " + event.node_id + ": " + event.new_edge_ids.join(" → ");
    const item = node("li", format.format(event.at_minute) + " min · " + description);
    item.dataset.kind = event.kind;
    events.append(item);
    viewRows.events.push({event, item});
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
  const scale = Math.min((width - 72) / (spanX || 1), (height - 72) / (spanY || 1));
  return new Map(entries.map((entry, index) => [entry.id, [
    (width - spanX * scale) / 2 + (xs[index] - minX) * scale,
    (height - spanY * scale) / 2 + (ys[index] - minY) * scale,
  ]]));
}

function line(from, to, colour, weight, dashed = false) {
  context.strokeStyle = colour;
  context.lineWidth = weight;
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
  const highlighted = new Set(model.reroutes.filter((event) => event.at_minute <= minute &&
    event.at_minute + 2.5 >= minute).flatMap((event) => event.new_edge_ids));
  for (const edges of model.network.values()) {
    const {from, to} = edges[0];
    const closed = edges.some((edge) => model.closedSince.get(edge.id) <= minute + epsilon);
    const detour = edges.some((edge) => highlighted.has(edge.id));
    const colour = closed ? "#ff8b79" : detour ? "#77dcf7" : "#526579";
    line(positions.get(from), positions.get(to), colour, closed || detour ? 2.5 : 1.5, closed);
  }
  const parked = new Map(Array.from(model.stations, ([id, station]) => [id, station.available]));
  for (const visit of model.visits) {
    if (visit.time > minute + epsilon) break;
    parked.set(visit.station, parked.get(visit.station) + visit.drop - visit.pickup);
  }
  const labelled = new Set();
  for (const [id, station] of model.stations) {
    const [x, y] = positions.get(station.node_id);
    dot(x, y, 5, "#a9bac7");
    labelled.add(station.node_id);
    if (model.stations.size <= 24) {
      context.font = "12px system-ui";
      context.fillStyle = "#eef4f7";
      const label = id + "  " + parked.get(id) + "/" + station.target;
      const labelWidth = context.measureText(label).width;
      const labelX = x + labelWidth + 12 <= width ? x + 8 : Math.max(4, x - labelWidth - 8);
      context.fillText(label, labelX, y - 8, width - labelX - 4);
    }
  }
  for (const [id, [x, y]] of positions) {
    if (!labelled.has(id)) dot(x, y, 3, "#718398");
  }
  for (const truck of model.fleet) {
    const active = truck.segments.find((segment) => segment.start <= minute && minute < segment.end);
    let [x, y] = positions.get(minute < truck.time ? truck.start_node_id : truck.finalNode);
    if (active) {
      const from = positions.get(active.edge.from);
      const to = positions.get(active.edge.to);
      const part = (minute - active.start) / (active.end - active.start);
      x = from[0] + (to[0] - from[0]) * part;
      y = from[1] + (to[1] - from[1]) * part;
    }
    dot(x, y, 8, "#101922");
    dot(x, y, 6, truck.colour);
    context.font = "bold 12px system-ui";
    context.fillStyle = truck.colour;
    context.fillText(truck.id, x + 9, y + 13);
  }
}

function render() {
  byId("clock").textContent = format.format(minute) + " min";
  byId("seek").value = minute;
  for (const {truck, load} of viewRows.trucks) {
    const previous = truck.stops.findLast((stop) => stop.time <= minute + epsilon);
    const amount = previous ? previous.load : truck.initial_load;
    const state = !truck.stops.length ? "Idle" : minute >= truck.time ? "Finished" : "En route";
    load.textContent = amount + "/" + truck.capacity + " · " + state;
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
  byId("clear-log").hidden = !selected.reroutes;
  if (selected.case && selected.solution) {
    try {
      model = readTimeline(selected.case, selected.solution, selected.reroutes);
      setStatus(model.complete ? "Plan complete. Every station reached its target." : "The plan leaves rebalancing incomplete.",
        !model.complete);
    } catch (error) {
      setStatus(error.message, true);
    }
  } else {
    setStatus("Select the scenario and solution JSON files.");
  }
  const canPlay = Boolean(model?.end);
  byId("play").disabled = byId("reset").disabled = byId("seek").disabled = !canPlay;
  byId("seek").max = model?.end || 0;
  byId("scenario").textContent = model
    ? model.scenario.id + " · " + (periodLabels[model.scenario.period] || model.scenario.period) +
      " · deadline " + model.scenario.deadline_minutes + " min"
    : "Load a scenario and a solution to view the routes.";
  byId("distance").textContent = model ? format.format(model.distance) + " km" : "—";
  byId("makespan").textContent = model ? format.format(model.time) + " min" : "—";
  byId("deficit").textContent = model ? String(model.deficit) : "—";
  byId("reroute-count").textContent = model && selected.reroutes ? String(model.reroutes.length) : "—";
  setupDetails();
  render();
}

async function loadDemo() {
  const version = ++revision;
  try {
    const keys = ["case", "solution", "reroutes"];
    const data = await Promise.all(keys.map(async (key) => {
      const response = await fetch("demo/" + key + ".json");
      if (!response.ok) throw new Error("Could not load the demo.");
      return response.json();
    }));
    if (version !== revision) return;
    keys.forEach((key, index) => {
      byId(key).value = "";
      selected[key] = data[index];
    });
    refresh();
  } catch {
    if (version === revision) setStatus("To load the built-in demo, use the local server or select the three JSON files from web/demo.", true);
  }
}

for (const key of ["case", "solution", "reroutes"]) {
  byId(key).addEventListener("change", async (event) => {
    revision += 1;
    const file = event.target.files[0];
    if (!file) return;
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
byId("demo").addEventListener("click", loadDemo);
byId("clear-log").addEventListener("click", () => {
  revision += 1;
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
if (location.protocol !== "file:") loadDemo();
