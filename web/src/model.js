const TRUCK_COLORS = ["#4fae7c", "#4b8fb5", "#8a72c9", "#b88936", "#b5608a"];

export const epsilon = 1e-9;

export const periodLabels = {morning: "morning", daytime: "daytime", evening: "evening", night: "night"};

export const formatNumber = new Intl.NumberFormat("en-US", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
}).format;

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

function index(records, name) {
  assert(Array.isArray(records), `Missing list: ${name}`);
  const map = new Map();
  for (const record of records) {
    assert(typeof record.id === "string" && record.id && !map.has(record.id), `Invalid ID in ${name}`);
    map.set(record.id, record);
  }
  return map;
}

export function readTimeline(scenario, solution, log) {
  assert(scenario.version === 2, "Expected a benchmarks_v2 scenario.");
  assert(Array.isArray(solution.routes), "The solution must contain a routes array.");
  const nodes = index(scenario.nodes, "nodes");
  const roads = index(scenario.edges, "edges");
  const stations = index(scenario.stations, "stations");
  const trucks = index(scenario.trucks, "trucks");
  for (const [id, station] of stations) {
    assert(nodes.has(station.node_id), `Unknown node for station ${id}`);
    assert(
      Number.isInteger(station.available) && Number.isInteger(station.target)
        && station.available >= 0 && station.target >= 0,
      `Invalid scooter count at station ${id}`,
    );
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
    assert(nodes.has(edge.from) && nodes.has(edge.to), `Unknown node for road ${edge.id}`);
    const key = JSON.stringify([edge.from, edge.to].sort());
    if (!network.has(key)) network.set(key, []);
    network.get(key).push(edge);
  }
  const plans = new Map();
  for (const route of solution.routes) {
    assert(
      trucks.has(route.truck_id) && !plans.has(route.truck_id) && Array.isArray(route.stops),
      `Unknown or duplicate van: ${route.truck_id}`,
    );
    plans.set(route.truck_id, route.stops);
  }

  const visits = [];
  const fleet = Array.from(trucks.values(), (truck, position) => {
    let node = truck.start_node_id;
    let time = 0;
    let load = truck.initial_load;
    let distance = 0;
    const segments = [];
    assert(nodes.has(node), `Unknown starting node: ${node}`);
    const stops = (plans.get(truck.id) || []).map((stop) => {
      const station = stations.get(stop.station_id);
      assert(station && Array.isArray(stop.edge_ids), `Unknown station or missing edge_ids: ${stop.station_id}`);
      const start = time;
      for (const id of stop.edge_ids) {
        const edge = roads.get(id);
        assert(
          edge && edge.from === node && (closedSince.get(id) ?? Infinity) > time + epsilon,
          `Closed or disconnected road: ${id}`,
        );
        const duration = edge.travel_minutes[scenario.period];
        assert(
          Number.isFinite(duration) && duration > 0 && Number.isFinite(edge.distance_km) && edge.distance_km > 0,
          `Invalid distance or travel time for road ${id}`,
        );
        segments.push({edge, start: time, end: time + duration});
        node = edge.to;
        time += duration;
        distance += edge.distance_km;
      }
      assert(
        node === station.node_id && time <= scenario.deadline_minutes + epsilon,
        `The van did not reach the station on time: ${stop.station_id}`,
      );
      const drop = stop.drop ?? 0;
      const pickup = stop.pickup ?? 0;
      assert(
        Number.isInteger(drop) && Number.isInteger(pickup) && drop >= 0 && pickup >= 0 && drop <= load,
        `Invalid pickup or drop-off at station ${stop.station_id}`,
      );
      load += pickup - drop;
      assert(load <= truck.capacity, `Capacity exceeded for van ${truck.id}`);
      const visit = {
        station: stop.station_id,
        truck: truck.id,
        drop,
        pickup,
        time,
        load,
        duration: time - start,
        edges: stop.edge_ids,
      };
      visits.push(visit);
      return visit;
    });
    return {
      ...truck,
      name: `Van ${position + 1}`,
      finalNode: node,
      segments,
      stops,
      time,
      distance,
      colour: TRUCK_COLORS[position % TRUCK_COLORS.length],
    };
  });
  visits.sort((a, b) => a.time - b.time || (a.truck < b.truck ? -1 : Number(a.truck > b.truck)));
  const stock = new Map(Array.from(stations, ([id, station]) => [id, station.available]));
  for (const visit of visits) {
    const amount = stock.get(visit.station) + visit.drop - visit.pickup;
    assert(amount >= 0, `Too few scooters at station ${visit.station}`);
    stock.set(visit.station, amount);
  }
  const deficit = Array.from(stations).reduce(
    (total, [id, station]) => total + Math.max(0, station.target - stock.get(id)),
    0,
  );

  assert(!log || Array.isArray(log.reroutes), "The log must contain a reroutes array.");
  const reroutes = (log?.reroutes || []).map((event) => {
    assert(
      trucks.has(event.truck_id) && nodes.has(event.node_id) && stations.has(event.station_id)
        && Number.isFinite(event.at_minute) && Array.isArray(event.new_edge_ids)
        && event.new_edge_ids.every((id) => roads.has(id)),
      "The reroute log does not match the scenario.",
    );
    return {...event, kind: "reroute"};
  });
  const time = Math.max(0, ...fleet.map((truck) => truck.time));
  const end = Math.max(time, 0, ...closures.map((event) => event.at_minute));
  return {
    scenario,
    nodes,
    roads,
    network,
    stations,
    fleet,
    visits,
    closedSince,
    reroutes,
    deficit,
    time,
    end,
    distance: fleet.reduce((total, truck) => total + truck.distance, 0),
    events: [...closures, ...reroutes].sort((a, b) => a.at_minute - b.at_minute),
  };
}
