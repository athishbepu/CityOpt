// ---------------------------------------------------------------------------
// CityOpt frontend — talks to the Flask API and renders every chart with
// Plotly.js. No build step: plain ES2017, loaded directly by index.html.
// ---------------------------------------------------------------------------

let META = null;      // zone colors/names + building->category map (from /api/meta)
let LAST_DATA = null; // last /api/generate response
let CURRENT_NETWORK = "road";

const CATEGORY_COLOR_PALETTE = [
  "#8dd3c7", "#ffffb3", "#bebada", "#fb8072", "#80b1d3", "#fdb462",
  "#b3de69", "#fccde5", "#d9d9d9", "#bc80bd", "#ccebc5", "#ffed6f",
];

function categoryColor(category) {
  if (!META) return "#888";
  const idx = META.category_order.indexOf(category);
  return CATEGORY_COLOR_PALETTE[idx % CATEGORY_COLOR_PALETTE.length];
}

function buildZoneColorscale() {
  // ZONE_COLORS keys are "0".."9" (JSON object keys are strings)
  const n = 9;
  const scale = [];
  for (let i = 0; i <= n; i++) {
    scale.push([i / n, META.zone_colors[String(i)]]);
  }
  return scale;
}

function edgesToXY(edges) {
  // edges: [[[r0,c0],[r1,c1]], ...]  ->  Plotly line trace x/y with null breaks
  const xs = [];
  const ys = [];
  for (const [a, b] of edges) {
    xs.push(a[1], b[1], null);
    ys.push(a[0], b[0], null);
  }
  return { xs, ys };
}

function fmtMoney(v) {
  if (v >= 1e9) return "$" + (v / 1e9).toFixed(2) + "B";
  if (v >= 1e6) return "$" + (v / 1e6).toFixed(1) + "M";
  return "$" + Math.round(v).toLocaleString();
}

// ---------------------------------------------------------------------------
// Form wiring
// ---------------------------------------------------------------------------
function wireRangeOutputs() {
  document.querySelectorAll('input[type="range"]').forEach((el) => {
    const out = document.getElementById(el.id + "_out");
    if (out) {
      out.textContent = el.value;
      el.addEventListener("input", () => (out.textContent = el.value));
    }
  });
}

function collectPayload() {
  const val = (id) => document.getElementById(id).value;
  const checked = (id) => document.getElementById(id).checked;
  return {
    city_name: val("city_name"),
    resolution: parseInt(val("resolution"), 10),
    land_area_km2: parseFloat(val("land_area_km2")),
    population: parseInt(val("population"), 10),
    growth_pct: parseFloat(val("growth_pct")),
    budget: parseFloat(val("budget")),
    rainfall: parseFloat(val("rainfall")),
    avg_temp: parseFloat(val("avg_temp")),
    water_availability: parseFloat(val("water_availability")),
    wind_availability: parseFloat(val("wind_availability")),
    solar_potential: parseFloat(val("solar_potential")),
    sustainability: {
      green_energy: parseFloat(val("green_energy")),
      low_pollution: parseFloat(val("low_pollution")),
      water_conservation: parseFloat(val("water_conservation")),
      public_health: parseFloat(val("public_health")),
      economic_development: parseFloat(val("economic_development")),
    },
    existing_features: {
      river: checked("river"),
      lake: checked("lake"),
      forest: checked("forest"),
      mountain: checked("mountain"),
      highway: checked("highway"),
      railway: checked("railway"),
    },
    run_pareto: checked("run_pareto"),
  };
}

// ---------------------------------------------------------------------------
// Tabs
// ---------------------------------------------------------------------------
function wireTabs() {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById("tab-" + btn.dataset.tab).classList.add("active");
      // Plotly needs a resize nudge when a hidden panel becomes visible
      window.dispatchEvent(new Event("resize"));
    });
  });
}

// ---------------------------------------------------------------------------
// Rendering: dashboard metric cards
// ---------------------------------------------------------------------------
function renderDashboard(cityName, dash) {
  document.getElementById("dashboard-title").textContent = "📊 Dashboard — " + cityName;
  const cards = [
    ["Sustainability Score", dash.sustainability_score + "/100"],
    ["Total Cost", fmtMoney(dash.total_cost), dash.budget_used_pct + "% of budget"],
    ["Total Buildings", Math.round(dash.total_buildings).toLocaleString()],
    ["Total Roads", dash.total_roads_km.toFixed(1) + " km"],
    ["Renewable Energy", dash.renewable_pct + "%"],
    ["Water Efficiency", dash.water_efficiency_pct + "%"],
    ["Pollution Index", dash.pollution_index + "/100"],
    ["Green Area", dash.green_area_pct + "%"],
    ["Traffic Index", dash.traffic_index + "/100"],
    ["Healthcare Coverage", dash.healthcare_coverage_pct + "%"],
    ["Emergency Response", dash.emergency_response_min ? dash.emergency_response_min + " min" : "N/A"],
    ["Carbon Footprint", Math.round(dash.carbon_footprint_tons).toLocaleString() + " t"],
  ];
  const grid = document.getElementById("metric-grid");
  grid.innerHTML = cards
    .map(
      ([label, value, sub]) => `
      <div class="metric-card">
        <div class="label">${label}</div>
        <div class="value">${value}</div>
        ${sub ? `<div class="sub">${sub}</div>` : ""}
      </div>`
    )
    .join("");
}

// ---------------------------------------------------------------------------
// Rendering: city map
// ---------------------------------------------------------------------------
function renderCategoryToggles(placements) {
  const container = document.getElementById("category-toggles");
  const activeCats = new Set(["Healthcare", "Education", "Energy", "Water", "Emergency", "Green"]);
  container.innerHTML = META.category_order
    .map((cat) => `<button class="chip ${activeCats.has(cat) ? "active" : ""}" data-cat="${cat}">${cat}</button>`)
    .join("");
  container.querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      chip.classList.toggle("active");
      renderMap(placements);
    });
  });
}

function activeCategories() {
  return Array.from(document.querySelectorAll("#category-toggles .chip.active")).map((c) => c.dataset.cat);
}

function renderMap(placements) {
  const grid = LAST_DATA.city.grid;
  const traces = [
    { z: grid, type: "heatmap", colorscale: buildZoneColorscale(), zmin: 0, zmax: 9, showscale: false, hoverinfo: "skip" },
  ];
  const active = new Set(activeCategories());
  for (const cat of META.category_order) {
    if (!active.has(cat)) continue;
    const rs = [];
    const cs = [];
    const texts = [];
    for (const [building, category] of Object.entries(META.building_categories)) {
      if (category !== cat) continue;
      const coords = placements[building];
      if (!coords) continue;
      for (const [r, c] of coords) {
        rs.push(r);
        cs.push(c);
        texts.push(building.replace(/_/g, " "));
      }
    }
    if (rs.length) {
      traces.push({
        x: cs, y: rs, mode: "markers", type: "scatter", name: cat,
        marker: { size: 6, color: categoryColor(cat), line: { width: 0.5, color: "white" } },
        text: texts, hovertemplate: "%{text}<br>(%{x}, %{y})<extra></extra>",
      });
    }
  }
  const layout = {
    height: 620, margin: { l: 10, r: 10, t: 10, b: 10 },
    yaxis: { autorange: "reversed", scaleanchor: "x", visible: false },
    xaxis: { visible: false }, legend: { orientation: "h", y: -0.05 },
  };
  Plotly.newPlot("chart-map", traces, layout, { responsive: true });
}

function renderZoneLegend() {
  const el = document.getElementById("zone-legend");
  el.innerHTML = Object.entries(META.zone_names)
    .map(([code, name]) => `<div><span class="legend-swatch" style="background:${META.zone_colors[code]}"></span>${name}</div>`)
    .join("");
}

// ---------------------------------------------------------------------------
// Rendering: land & budget pies
// ---------------------------------------------------------------------------
function renderLandBudget(landAllocation, costByCategory) {
  Plotly.newPlot(
    "chart-land-pie",
    [{ labels: Object.keys(landAllocation), values: Object.values(landAllocation), type: "pie", hole: 0.35 }],
    { title: "Land Allocation (LP-optimized)", height: 420, margin: { t: 50 } },
    { responsive: true }
  );
  Plotly.newPlot(
    "chart-budget-pie",
    [{ labels: Object.keys(costByCategory), values: Object.values(costByCategory), type: "pie", hole: 0.35 }],
    { title: "Construction Budget Distribution", height: 420, margin: { t: 50 } },
    { responsive: true }
  );
}

// ---------------------------------------------------------------------------
// Rendering: buildings tab
// ---------------------------------------------------------------------------
function renderBuildings(countsByBuilding, placements) {
  const sorted = [...countsByBuilding].sort((a, b) => b.count - a.count);
  Plotly.newPlot(
    "chart-building-counts",
    [{
      x: sorted.map((d) => d.building.replace(/_/g, " ")),
      y: sorted.map((d) => d.count),
      type: "bar",
      marker: { color: sorted.map((d) => categoryColor(d.category)) },
    }],
    { title: "Building Counts", height: 460, margin: { t: 50, b: 120 }, xaxis: { tickangle: -45 } },
    { responsive: true }
  );

  const energySources = ["solar_farm", "wind_farm", "battery_storage"];
  Plotly.newPlot(
    "chart-energy",
    [{
      x: ["Solar Farms", "Wind Farms", "Battery Storage"],
      y: energySources.map((k) => (placements[k] || []).length),
      type: "bar", marker: { color: "#f4c542" },
    }],
    { title: "Energy Infrastructure", height: 360, margin: { t: 50 } },
    { responsive: true }
  );

  const wasteSources = ["recycling_plant", "waste_collection_center", "landfill"];
  Plotly.newPlot(
    "chart-waste",
    [{
      x: ["Recycling Plants", "Collection Centers", "Landfills"],
      y: wasteSources.map((k) => (placements[k] || []).length),
      type: "bar", marker: { color: "#8d6e63" },
    }],
    { title: "Waste Management", height: 360, margin: { t: 50 } },
    { responsive: true }
  );

  const traces = [];
  for (const cat of META.category_order) {
    const xs = [];
    const ys = [];
    for (const [building, category] of Object.entries(META.building_categories)) {
      if (category !== cat) continue;
      for (const [r, c] of placements[building] || []) {
        xs.push(c);
        ys.push(r);
      }
    }
    if (xs.length) traces.push({ x: xs, y: ys, mode: "markers", type: "scatter", name: cat, marker: { size: 5, color: categoryColor(cat) } });
  }
  Plotly.newPlot(
    "chart-building-scatter",
    traces,
    { title: "Building Coordinate Scatter Plot", height: 560, yaxis: { autorange: "reversed" }, margin: { t: 50 } },
    { responsive: true }
  );
}

// ---------------------------------------------------------------------------
// Rendering: heatmaps
// ---------------------------------------------------------------------------
function renderHeatmapMain(name) {
  const z = LAST_DATA.heatmaps[name];
  Plotly.newPlot(
    "chart-heatmap-main",
    [{ z, type: "heatmap", colorscale: "Viridis" }],
    { title: name.replace(/_/g, " "), height: 560, margin: { t: 50 } },
    { responsive: true }
  );
}

function renderHeatmapGrid() {
  const container = document.getElementById("heatmap-grid");
  container.innerHTML = "";
  Object.keys(LAST_DATA.heatmaps).forEach((name) => {
    const div = document.createElement("div");
    div.className = "chart";
    div.id = "mini-heat-" + name;
    container.appendChild(div);
    Plotly.newPlot(
      div.id,
      [{ z: LAST_DATA.heatmaps[name], type: "heatmap", colorscale: "Viridis", showscale: false }],
      { title: name.replace(/_/g, " "), height: 220, margin: { t: 30, b: 10, l: 10, r: 10 } },
      { responsive: true }
    );
  });
}

function renderHeatmapSelect() {
  const select = document.getElementById("heatmap-select");
  select.innerHTML = Object.keys(LAST_DATA.heatmaps)
    .map((name) => `<option value="${name}">${name.replace(/_/g, " ")}</option>`)
    .join("");
  select.onchange = () => renderHeatmapMain(select.value);
  renderHeatmapMain(select.value);
}

// ---------------------------------------------------------------------------
// Rendering: networks
// ---------------------------------------------------------------------------
function renderNetwork(kind) {
  const edgesKey = { road: "road_edges", water: "water_edges", electric: "electric_edges" }[kind];
  const edges = LAST_DATA.city[edgesKey] || [];
  const { xs, ys } = edgesToXY(edges);
  const grid = LAST_DATA.city.grid;
  const traces = [
    { z: grid, type: "heatmap", colorscale: buildZoneColorscale(), zmin: 0, zmax: 9, showscale: false, hoverinfo: "skip" },
    { x: xs, y: ys, mode: "lines", type: "scatter", line: { width: 1, color: "#222" }, hoverinfo: "skip" },
  ];
  Plotly.newPlot(
    "chart-network",
    traces,
    { height: 600, margin: { l: 10, r: 10, t: 10, b: 10 }, yaxis: { autorange: "reversed", scaleanchor: "x", visible: false }, xaxis: { visible: false } },
    { responsive: true }
  );

  const d = LAST_DATA.city.dashboard;
  const metricsEl = document.getElementById("network-metrics");
  if (kind === "road") {
    metricsEl.innerHTML = metricCards([
      ["Total Road Length", d.total_roads_km.toFixed(1) + " km"],
      ["Road Segments", edges.length.toLocaleString()],
    ]);
  } else if (kind === "water") {
    metricsEl.innerHTML = metricCards([
      ["Total Pipeline Length", d.water_pipeline_km.toFixed(1) + " km"],
      ["Water Efficiency", d.water_efficiency_pct + "%"],
    ]);
  } else {
    metricsEl.innerHTML = metricCards([
      ["Total Cable Length", d.electric_grid_km.toFixed(1) + " km"],
      ["Renewable Share", d.renewable_pct + "%"],
    ]);
  }
}

function metricCards(pairs) {
  return pairs.map(([label, value]) => `<div class="metric-card"><div class="label">${label}</div><div class="value">${value}</div></div>`).join("");
}

function wireNetworkToggle() {
  document.querySelectorAll("#network-toggle .chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.querySelectorAll("#network-toggle .chip").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      CURRENT_NETWORK = chip.dataset.net;
      renderNetwork(CURRENT_NETWORK);
    });
  });
}

// ---------------------------------------------------------------------------
// Rendering: optimization / pareto
// ---------------------------------------------------------------------------
function renderPareto(pareto) {
  const optSection = document.getElementById("tab-opt");
  if (!pareto) {
    document.getElementById("chart-pareto").innerHTML = "";
    document.getElementById("pareto-summary").innerHTML =
      "<p class='hint'>Enable 'Run multi-objective search' in the sidebar and regenerate to see this.</p>";
    return;
  }
  const samples = pareto.samples;
  const paretoPts = samples.filter((s) => s.is_pareto);
  const dominatedPts = samples.filter((s) => !s.is_pareto);
  const trace = (pts, name, color) => ({
    x: pts.map((s) => s.cost), y: pts.map((s) => s.sustainability), mode: "markers", type: "scatter",
    name, marker: { size: pts.map((s) => 8 + s.pollution / 5), color, opacity: 0.8 },
    text: pts.map((s) => "Pollution: " + s.pollution.toFixed(1)), hovertemplate: "Cost: %{x:$,.0f}<br>Sustainability: %{y}<br>%{text}<extra></extra>",
  });
  Plotly.newPlot(
    "chart-pareto",
    [trace(dominatedPts, "Dominated", "#c7c7c7"), trace(paretoPts, "Pareto-efficient", "#2f6f4f")],
    { title: "Pareto Front — Cost vs. Sustainability (bubble size = pollution index)", height: 560, xaxis: { title: "Total Cost ($)" }, yaxis: { title: "Sustainability Score" } },
    { responsive: true }
  );

  const cards = [];
  for (const name of ["economic", "eco", "balanced"]) {
    const dash = pareto[name];
    if (!dash) continue;
    cards.push(`
      <div class="metric-card">
        <div class="label">${name.toUpperCase()} LAYOUT</div>
        <div class="value">${fmtMoney(dash.total_cost)}</div>
        <div class="sub">Sustainability ${dash.sustainability_score}/100 · Pollution ${dash.pollution_index}/100</div>
      </div>`);
  }
  document.getElementById("pareto-summary").innerHTML = cards.join("");
}

// ---------------------------------------------------------------------------
// Rendering: trends + radar
// ---------------------------------------------------------------------------
function radarValues(dash) {
  return [
    dash.sustainability_score,
    100 - Math.min(100, dash.budget_used_pct),
    dash.water_efficiency_pct,
    dash.renewable_pct,
    100 - dash.pollution_index,
    dash.healthcare_coverage_pct,
    dash.accessibility_score,
  ];
}

function renderTrends(payload, dash, placements) {
  const years = [0, 4, 8, 12, 16, 20];
  const population = payload.population;
  const growthPct = payload.growth_pct;
  const popSeries = years.map((y) => population * Math.pow(1 + growthPct / 100, y / 20));
  const renewableUnits = Math.max(1, (placements.solar_farm || []).length + (placements.wind_farm || []).length);
  const energySeries = years.map((y) => renewableUnits * (1 + 0.03 * y) * 1000);
  const waterSeries = years.map((y) => population * 0.00015 * Math.pow(1 + growthPct / 100, y / 20));

  Plotly.newPlot(
    "chart-pop-trend",
    [{ x: years, y: popSeries, mode: "lines+markers", type: "scatter", line: { color: "#2f6f4f" } }],
    { title: "Population Growth Projection", height: 380, xaxis: { title: "Year" }, margin: { t: 50 } },
    { responsive: true }
  );
  Plotly.newPlot(
    "chart-resource-trend",
    [
      { x: years, y: energySeries, mode: "lines+markers", type: "scatter", name: "Energy Consumption (MWh)" },
      { x: years, y: waterSeries, mode: "lines+markers", type: "scatter", name: "Water Consumption (ML)" },
    ],
    { title: "Resource Consumption Projection", height: 380, xaxis: { title: "Year" }, margin: { t: 50 } },
    { responsive: true }
  );

  const radarCategories = ["Sustainability", "Economy", "Water", "Energy", "Pollution (inv.)", "Health", "Accessibility"];
  const closeLoop = (arr) => arr.concat([arr[0]]);
  const closeCats = radarCategories.concat([radarCategories[0]]);
  const traces = [{ type: "scatterpolar", r: closeLoop(radarValues(dash)), theta: closeCats, fill: "toself", name: "Current" }];
  const pareto = LAST_DATA.pareto;
  if (pareto) {
    for (const name of ["economic", "eco", "balanced"]) {
      const d2 = pareto[name];
      if (d2) traces.push({ type: "scatterpolar", r: closeLoop(radarValues(d2)), theta: closeCats, fill: "toself", name: name[0].toUpperCase() + name.slice(1), opacity: 0.5 });
    }
  }
  Plotly.newPlot(
    "chart-radar",
    traces,
    { polar: { radialaxis: { visible: true, range: [0, 100] } }, height: 560, title: "Radar Comparison" },
    { responsive: true }
  );
}

// ---------------------------------------------------------------------------
// Orchestration
// ---------------------------------------------------------------------------
function renderAll(data) {
  LAST_DATA = data;
  const { city, heatmaps, pareto, city_name } = data;

  renderDashboard(city_name, city.dashboard);
  renderCategoryToggles(city.placements);
  renderMap(city.placements);
  renderZoneLegend();
  renderLandBudget(city.land_allocation, city.cost_by_category);
  renderBuildings(city.counts_by_building, city.placements);
  renderHeatmapSelect();
  renderHeatmapGrid();
  renderNetwork(CURRENT_NETWORK);
  renderPareto(pareto);
  renderTrends(LAST_PAYLOAD, city.dashboard, city.placements);

  document.getElementById("empty-state").classList.add("hidden");
  document.getElementById("results").classList.remove("hidden");
}

let LAST_PAYLOAD = null;

async function handleGenerate(e) {
  e.preventDefault();
  const payload = collectPayload();
  LAST_PAYLOAD = payload;

  const btn = document.getElementById("generate-btn");
  const loading = document.getElementById("loading");
  const loadingText = document.getElementById("loading-text");
  btn.disabled = true;
  loading.classList.remove("hidden");
  loadingText.textContent = payload.run_pareto
    ? "Solving land-allocation LP, zoning, placing facilities, routing networks, and evaluating candidate layouts (Pareto search)…"
    : "Solving land-allocation LP, zoning via Voronoi partition, placing facilities, and routing networks…";

  try {
    const res = await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error("Server error " + res.status);
    const data = await res.json();
    renderAll(data);
  } catch (err) {
    alert("Failed to generate city: " + err.message);
    console.error(err);
  } finally {
    btn.disabled = false;
    loading.classList.add("hidden");
  }
}

async function init() {
  wireRangeOutputs();
  wireTabs();
  wireNetworkToggle();
  document.getElementById("input-form").addEventListener("submit", handleGenerate);

  const res = await fetch("/api/meta");
  META = await res.json();
}

document.addEventListener("DOMContentLoaded", init);
