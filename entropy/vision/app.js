import "./city.js";
const { createCity } = window;

const $ = (s) => document.querySelector(s),
  all = (s) => [...document.querySelectorAll(s)];
const paths = {
  bolt: "M14 2 4 14h7l-1 8 10-12h-7z",
  alert: "M12 3 2 20h20zM12 9v4m0 3v.2",
  ban: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M5 5l14 14",
  surge: "M3 16l6-6 4 4 8-9m-6 0h6v6M3 21h18",
  cross: "M9 3h6v6h6v6h-6v6H9v-6H3V9h6z",
  grid: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  chart: "M3 3v18h18M7 15l5-6 4 3 5-7",
  help: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4 3c-1 .6-1 1-1 2m0 3v.1",
  down: "M6 9l6 6 6-6",
  cars: "M3 10l2-5h14l2 5M2 11h20v7H2zM5 14h2m10 0h2M5 18v2m14-2v2",
  download: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  expand: "M4 10V4h6m4 0h6v6m0 4v6h-6M4 14v6h6",
  shrink: "M10 4v6H4m16 0h-6V4m0 16v-6h6M4 14h6v6",
  plus: "M12 5v14M5 12h14",
  minus: "M5 12h14",
  fit: "M12 2v4m0 12v4M2 12h4m12 0h4M19 12a7 7 0 1 1-14 0 7 7 0 1 1 14 0",
  layers: "M2 8l10-5 10 5-10 5zM2 12l10 5 10-5M2 16l10 5 10-5",
  play: "M6 4l14 8-14 8z",
  pause: "M6 4h3v16H6zM15 4h3v16h-3z",
  step: "M5 5l11 7-11 7zM19 5v14",
  reset: "M4 5v6h6M4 11a8 8 0 1 1 1 6",
  speed: "M3 18a10 10 0 1 1 18 0zM12 15l5-7",
  link: "M10 14l4-4M8 10l-3 3a4 4 0 0 0 6 6l3-3M10 8l3-3a4 4 0 0 1 6 6l-3 3",
  close: "M6 6l12 12M18 6 6 18",
  arrived: "M5 21V4l14 2v9L5 13",
  halt: "M4 5h16v14H4zM9 9v6m6-6v6",
};
function icon(key) {
  const fill = ["play", "pause"].includes(key) ? "currentColor" : "none";
  return (
    '<svg aria-hidden="true" viewBox="0 0 24 24" stroke="currentColor" fill="' +
    fill +
    '" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="' +
    paths[key] +
    '"/></svg>'
  );
}
const names = {
  fixed_time: "Fixed-time",
  adaptive: "Adaptive",
  dqn: "Centralized DQN",
  marl: "Cooperative MARL",
};
const scenarios = { low: "Low traffic", normal: "Normal traffic", "rush-hour": "Rush hour" };
const fields = {
  active: "Active vehicles",
  mean_speed_mps: "Mean speed (m/s)",
  halted: "Halted vehicles",
  arrivals: "Total arrivals",
  mean_queue_vehicles: "Mean queue per lane",
  waiting_vehicle_s: "Waiting (vehicle-s)",
  co2_kg: "CO₂ (kg)",
};
const kpis = [
  ["active", "Active", "cars"],
  ["mean_speed_mps", "Speed", "speed"],
  ["halted", "Halted", "halt"],
  ["arrivals", "Arrived", "arrived"],
];
const fmt = (n, d = 0) =>
  n == null ? "—" : n.toLocaleString("en-US", { maximumFractionDigits: d, minimumFractionDigits: d });
function clock(t) {
  return [Math.floor(t / 60), Math.floor(t % 60)].map((v) => String(v).padStart(2, "0")).join(":");
}
const preset = $("#preset");
preset.value =
  new URLSearchParams(location.search).get("network") === "berkeley" ? "berkeley" : "default";
preset.onchange = () => (location.search = preset.value === "default" ? "" : "?network=berkeley");
function theater(on) {
  document.body.classList.toggle("theater", on);
  $("#theater").setAttribute("aria-pressed", String(on));
  $("#theater span").textContent = on ? "Exit large maps" : "Large maps";
  $("#theater i").innerHTML = icon(on ? "shrink" : "expand");
}
const panels = ["A", "B"].map((letter) => {
  const el = $("#panel").content.firstElementChild.cloneNode(true);
  el.querySelector("strong").textContent = letter;
  el.querySelector("select").ariaLabel = "Controller " + letter;
  el.querySelector("canvas").ariaLabel = "Network " + letter + ". Press Enter to cycle junctions.";
  const expand = el.querySelector(".expand");
  expand.title = expand.ariaLabel = "Expand " + letter;
  expand.onclick = () => {
    const wide = $(".duo").classList.toggle("focus");
    theater(wide);
    for (const p of panels) p.hidden = wide && p !== el;
    expand.title = expand.ariaLabel = (wide ? "Restore pair from " : "Expand ") + letter;
    expand.innerHTML = icon(wide ? "shrink" : "expand");
  };
  el.querySelector(".kpis").innerHTML = kpis
    .map(([, label, key]) => "<div><small><i>" + icon(key) + "</i>" + label + "</small><b>—</b></div>")
    .join("");
  $(".duo").append(el);
  return el;
});
all("[data-icon]").forEach((el) => (el.innerHTML = icon(el.dataset.icon)));
const selects = all(".controller");
let config,
  net,
  ws,
  states,
  selected,
  history = [],
  mode = "loading",
  timer,
  inflight = false,
  analytics = false;
const city = createCity(all(".map canvas"), (id) => {
  selected = id;
  if (id && !$("#deck").hidden) {
    const outgoing = Object.keys(net.roads).find((k) => net.roads[k].start === id);
    if (outgoing) {
      $("#edge").value = outgoing;
      target();
    }
  }
  inspect();
});
const speed = () => Number($("#speed").value);
const period = () => (1000 * config.step_s) / speed();
const policy = (i) => names[selects[i].value];
const error = (msg) => {
  $("#error").hidden = !msg;
  $("#error").textContent = msg || "";
};
const status = {
  loading: "Loading network",
  idle: "Ready",
  starting: "Preparing identical traffic…",
  running: "Running",
  paused: "Paused",
  done: "Completed",
  stopping: "Closing sessions…",
  offline: "Offline",
};
// The server applies one queued command before the next matched interval.
let kind = "ambulance",
  queued,
  awaitingEvent = false,
  events = [];
const labels = {
  loss: "Message loss",
  ambulance: "Ambulance",
  surge: "Traffic surge",
  incident: "Incident",
  closure: "Closure",
  clear: "Clear disruptions",
};
const effects = all("[data-kind]");
function updateDeck() {
  const outage = kind === "loss";
  const available = selects.some((el) => el.value === "marl");
  $("#edge").parentElement.hidden = outage;
  $("#lossBox").hidden = !outage;
  const rescue = kind === "ambulance";
  const a = states?.[0].frame.chaos;
  const road = net?.roads?.[$("#edge").value];
  $("#priorityBox").hidden = !rescue;
  $("#durationBox").hidden = rescue;
  $("#apply").classList.toggle("dispatch", rescue);
  const unavailable = awaitingEvent || queued || !["idle", "paused", "running"].includes(mode);
  $("#apply").disabled = !!(
    unavailable ||
    (!road && !outage) ||
    (outage ? !available || a?.fault : rescue ? a?.ambulance : kind === "surge" ? a?.surge : a?.road)
  );
  $("#apply").textContent =
    queued || awaitingEvent
      ? "Applying…"
      : rescue
      ? a?.ambulance
        ? "Dispatched"
        : "Dispatch"
      : outage
      ? "Apply to MARL"
      : "Apply to both";
  $("#clear").disabled = !!(unavailable || !(a?.road || a?.surge || a?.fault));
  $("#log").disabled = !events.length;
  $("#log").textContent = "Event log (" + events.length + ")";
  const hints = {
    loss: available
      ? "Select a junction to inspect messages and Q scores. Isolated agents use local control."
      : "Choose Cooperative MARL on one side to simulate message loss.",
    ambulance: "Dispatch once per run along the highlighted route. Priority respects clearance phases.",
    incident: "Simulate an accident with a temporary 2 m/s speed limit on this directed road.",
    closure: "Close this direction to passenger traffic and reroute affected trips.",
    surge: "Add one car every 3 seconds along the highlighted route.",
  };
  $("#hint").textContent =
    mode === "done" ? "Comparison finished. Reset to apply new events." : hints[kind];
  const active = [];
  for (const event of [a?.road, a?.surge]) {
    if (!event) continue;
    const r = net.roads[event.edge];
    active.push(
      labels[event.kind] +
        " · " +
        r.start +
        " → " +
        r.end +
        " · " +
        Math.ceil(event.until_s - states[0].time_s) +
        " s left",
    );
  }
  if (a?.fault)
    active.push(
      a.fault.percent + "% loss · " + Math.ceil(a.fault.until_s - states[0].time_s) + " s left",
    );
  const agents = states?.find((s) => s.frame.decision?.agents)?.frame.decision.agents;
  if (
    agents &&
    (a?.fault ||
      (kind === "loss" && !$("#deck").hidden) ||
      Object.values(agents).some((d) => d.missing.length))
  ) {
    const list = Object.values(agents);
    const got = list.reduce((n, d) => n + d.received.length, 0);
    const total = list.reduce((n, d) => n + d.missing.length, got);
    active.push(
      "MARL · " +
        got +
        "/" +
        total +
        " messages · " +
        list.filter((d) => d.fallback).length +
        " local fallback",
    );
  }
  if (a?.injected || a?.road)
    active.push(
      "Added " +
        a.injected +
        " per side · Rerouted A " +
        a.rerouted +
        " / B " +
        states[1].frame.chaos.rerouted,
    );
  const bar = $("#activeEvents");
  bar.hidden = !active.length;
  bar.replaceChildren(
    ...active.map((text) => {
      const el = document.createElement("span");
      el.textContent = text;
      return el;
    }),
  );
  panels.forEach((panel, i) => {
    const box = panel.querySelector(".rescue"),
      chaos = states?.[i].frame.chaos,
      m = chaos?.ambulance;
    box.hidden = !m;
    if (!m) return;
    const heading = document.createElement("b");
    const elapsed = m.travel_s ?? states[i].time_s - (m.departure_s ?? m.dispatch_s);
    heading.textContent =
      (m.teleported
        ? "Teleported"
        : m.status === "arrived"
        ? "Arrived"
        : m.status === "queued"
        ? "Awaiting entry"
        : "En route") +
      " · " +
      fmt(elapsed, config.step_s < 1 ? 1 : 0) +
      " s";
    box.replaceChildren(
      heading,
      "Wait " +
        fmt(m.waiting_s, config.step_s < 1 ? 1 : 0) +
        " s · " +
        (!m.priority
          ? "Priority off"
          : chaos.requested.length
          ? "Request " + chaos.requested.join(" / ")
          : "Priority on"),
    );
  });
}
function target() {
  const road = net?.roads?.[$("#edge").value];
  city.preview(!$("#deck").hidden && road && kind !== "loss" ? { kind, edge: $("#edge").value } : null);
  updateDeck();
}
$("#chaos").onclick = () => {
  $("#deck").hidden = !$("#deck").hidden;
  $("#chaos").setAttribute("aria-expanded", String(!$("#deck").hidden));
  target();
};
effects.forEach(
  (b) =>
    (b.onclick = () => {
      kind = b.dataset.kind;
      for (const tab of effects) tab.setAttribute("aria-pressed", String(tab === b));
      target();
    }),
);
$("#edge").onchange = target;
function intervene(request) {
  error();
  if (mode === "idle") {
    if (!$("#seed").reportValidity()) return;
    start(false, request);
    return;
  }
  queued = request;
  updateDeck();
  if (!inflight) {
    clearTimeout(timer);
    advance();
  }
}
$("#apply").onclick = () =>
  intervene({
    kind,
    ...(kind === "loss" ? { percent: Number($("#loss").value) } : { edge: $("#edge").value }),
    ...(kind === "ambulance"
      ? { priority: $("#priority").checked }
      : { duration_s: Number($("#duration").value) }),
  });
$("#clear").onclick = () => intervene({ kind: "clear" });
$("#log").onclick = () => {
  $("#timeline ol").replaceChildren(
    ...events.map((e) => {
      const li = document.createElement("li"),
        when = document.createElement("time"),
        r = net.roads[e.edge];
      when.textContent = String(e.time_s) + " s";
      li.append(
        when,
        labels[e.kind] +
          (e.kind === "loss" ? " · " + e.percent + "% · " + e.duration_s + " s" : "") +
          (r
            ? " · " +
              r.start +
              " → " +
              r.end +
              " · " +
              (e.duration_s ? e.duration_s + " s" : e.priority ? "Priority on" : "Priority off")
            : ""),
      );
      return li;
    }),
  );
  $("#timeline").showModal();
};
$("#timeline .icon").onclick = () => $("#timeline").close();
$("#saveLog").onclick = () => {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob(
      [
        JSON.stringify(
          {
            events,
            results: states.map((s) => ({
              run: s.run,
              controller: s.controller,
              time_s: s.time_s,
              ...s.frame.chaos,
            })),
          },
          null,
          2,
        ),
      ],
      { type: "application/json" },
    ),
  );
  link.download = "entropy-events.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 5000);
};

function phase(value) {
  mode = value;
  updateDeck();
  $("#phase").textContent = status[value];
  $("#phase").classList.toggle("live", value === "running");
  const locked = !["idle", "offline"].includes(value);
  [...selects, preset, $("#scenario"), $("#seed")].forEach((el) => (el.disabled = locked));
  $("#run").disabled = !["idle", "running", "paused", "done"].includes(value);
  $("#step").disabled = !["idle", "paused"].includes(value) || inflight;
  $("#reset").disabled = ["idle", "loading", "offline", "stopping"].includes(value);
  $("#run i").innerHTML = icon(value === "running" ? "pause" : value === "done" ? "reset" : "play");
  $("#run span").textContent =
    { running: "Pause", paused: "Resume", done: "Run again", starting: "Starting…" }[value] ||
    "Run simulation";
  $("#export").disabled = !history.length;
}
function inspect() {
  panels.forEach((panel, i) => {
    const box = panel.querySelector(".inspect");
    box.hidden = !selected;
    if (!selected) return;
    const f = states?.[i].frame;
    const lanes = [...new Set(net.controlled_lanes?.[selected] || [])];
    const count = (key) => lanes.reduce((v, l) => v + f.lanes[l][key], 0);
    const sig = f?.signals[selected] || "";
    const rule = f?.decision?.rules;
    const action = typeof rule === "object" ? rule?.[selected] : rule;
    const label = sig.includes("G") ? "Green" : sig.includes("y") ? "Yellow" : "All red";
    const text = f
      ? [label, count("count") + " incoming", count("queue") + " halted"].join(" · ")
      : "Start to inspect live signals";
    box.innerHTML =
      '<button aria-label="Close inspector">' + icon("close") + "</button><b></b><span></span>";
    const short = (id) => (net.osm ? "S" + (Object.keys(net.junctions).sort().indexOf(id) + 1) : id);
    box.querySelector("b").textContent = "Junction " + short(selected);
    box.querySelector("b").title = selected;
    box.querySelector("span").textContent = text;
    if (action != null) {
      box.append(
        document.createElement("br"),
        "Rule " +
          action +
          " · " +
          ["Hold while occupied", "Clear moving approach", "Compare demand"][action],
      );
    }
    const d = f?.decision?.agents?.[selected];
    if (d) {
      const line = (value, style = "") => {
        const el = document.createElement("div");
        el.className = style;
        el.textContent = value;
        box.append(el);
      };
      line(
        (d.fallback ? "Local fallback · model proposed " + d.proposed : "Model choice · highest Q") +
          " at " +
          f.decision.time_s +
          " s",
        d.fallback ? "fallback" : "learned",
      );
      line("Served " + d.active + " · halted " + d.halted + " · opposing queue " + d.opposing);
      line(
        "Received " +
          (d.received.map(short).join(", ") || "none") +
          (d.missing.length ? " · lost " + d.missing.map(short).join(", ") : ""),
      );
      if (!d.fallback)
        line(
          "Neighbor mean · " +
            d.neighbor_volume.toFixed(1) +
            " cars · " +
            d.neighbor_queue.toFixed(1) +
            " halted",
        );
      const ranking = document.createElement("div");
      ranking.className = "ranking";
      d.scores.forEach((value, i) => {
        const score = document.createElement("span");
        score.textContent = "Q" + i + " " + value.toFixed(3);
        score.title = ["Hold while occupied", "Clear moving approach", "Compare demand"][i];
        if (i === d.proposed) score.className = "best";
        ranking.append(score);
      });
      box.append(ranking);
    }
    box.querySelector("button").onclick = () => city.select(null);
  });
}
function refresh() {
  const time = states?.[0].time_s || 0;
  $("#clock").textContent =
    clock(time) +
    (config.step_s < 1
      ? time
          .toFixed(3)
          .slice(-4)
          .replace(/0{0,2}$/, "")
      : "");
  $("progress").value = time;
  $("#matched").textContent = states ? "Matched traffic" : "Linked views";
  panels.forEach((p, i) => {
    p.querySelectorAll(".kpis b").forEach((el, j) => {
      const value = history.at(-1)?.[i]?.[kpis[j][0]];
      el.innerHTML = fmt(value, j === 1 ? 1 : 0) + (j === 1 ? "<em>m/s</em>" : "");
    });
  });
  $("#export").disabled = !history.length;
  inspect();
  updateDeck();
  if (analytics) chart();
}
function clear() {
  clearTimeout(timer);
  inflight = false;
  states = null;
  queued = null;
  awaitingEvent = false;
  events = [];
  history = [];
  city.update(null);
  city.select(null);
  refresh();
  phase("idle");
}
function reset() {
  error();
  clearTimeout(timer);
  if (ws && ws.readyState < 2) {
    phase("stopping");
    if (ws.readyState === 1) ws.send("stop");
    else ws.close();
  } else clear();
}
function requestStep() {
  if (inflight || !ws || ws.readyState !== 1) return;
  inflight = true;
  $("#step").disabled = true;
  if (queued) {
    ws.send(JSON.stringify({ event: queued }));
    queued = null;
    awaitingEvent = true;
  } else ws.send("step");
}
let sent;
function advance() {
  sent = performance.now();
  requestStep();
}
function start(single = false, firstEvent = null) {
  if (!$("#seed").reportValidity() || !$("#seed").value) return;
  if (selects[0].value === selects[1].value) {
    error("Choose two different controllers.");
    return;
  }
  clear();
  error();
  queued = firstEvent;
  phase("starting");
  const socket = new WebSocket("ws://" + location.host + "/api/v1/compare");
  ws = socket;
  socket.onopen = () =>
    socket.send(
      JSON.stringify({
        network: preset.value,
        controllers: selects.map((el) => el.value),
        seed: Number($("#seed").value),
        scenario: $("#scenario").value,
      }),
    );
  socket.onmessage = (e) => {
    if (socket !== ws || mode === "stopping") return;
    const msg = JSON.parse(e.data);
    if (msg.type === "rejected") {
      inflight = false;
      awaitingEvent = false;
      phase("paused");
      error(msg.error);
      return;
    }
    if (msg.event) {
      events.push(msg.event);
      awaitingEvent = false;
    }
    if (msg.error) {
      error(msg.error);
      return;
    }
    states = msg.states;
    if (msg.type === "ready") {
      net = msg.network;
      city.network(net);
      city.update(states);
      refresh();
      phase(single ? "paused" : "running");
      advance();
      return;
    }
    const prev = history.at(-1);
    history.push(
      states.map(({ frame }, i) => ({
        ...frame.metrics,
        event: msg.event?.kind || "",
        event_edge: msg.event?.edge || "",
        ambulance_s: frame.chaos?.ambulance?.travel_s ?? null,
        ambulance_wait_s: frame.chaos?.ambulance?.waiting_s ?? null,
        injected: frame.chaos?.injected ?? 0,
        rerouted: frame.chaos?.rerouted ?? 0,
        arrivals: (prev?.[i].arrivals || 0) + frame.metrics.arrived,
        co2_kg: frame.metrics.co2_mg / 1e6,
      })),
    );
    inflight = false;
    const finished = states.every((s) => s.status === "completed");
    if (finished) {
      queued = null;
      phase("done");
    }
    city.update(states, mode === "running" ? Math.min(period(), 450) : 0);
    refresh();
    $("#step").disabled = mode !== "paused";
    if (queued) advance();
    else if (mode === "running")
      timer = setTimeout(advance, Math.max(0, period() - (performance.now() - sent)));
  };
  socket.onclose = () => {
    if (socket !== ws) return;
    ws = null;
    if (mode === "done") return;
    if (mode !== "stopping" && $("#error").hidden)
      error("Connection lost. Check the server and start a new comparison.");
    clear();
  };
}
function run() {
  if (mode === "idle" || mode === "done") start();
  else if (mode === "running") {
    clearTimeout(timer);
    phase("paused");
  } else if (mode === "paused") {
    phase("running");
    if (!inflight) advance();
  }
}
$("#theater").onclick = () => {
  if ($(".duo.focus")) $(".duo article:not([hidden]) .expand").click();
  else theater(!document.body.classList.contains("theater"));
};
$("#run").onclick = run;
$("#reset").onclick = reset;
$("#step").onclick = () => (mode === "idle" ? start(true) : advance());
$("#speed").onchange = () => {
  if (mode === "running" && !inflight) {
    clearTimeout(timer);
    advance();
  }
};
$("#seed").required = true;
$("#seed").oninput = (e) => (e.target.style.width = Math.max(4, e.target.value.length + 1) + "ch");
$("#help").onclick = () => $("dialog").showModal();
$(".close").onclick = () => $("dialog").close();
window.addEventListener("pagehide", () => ws?.close());
window.addEventListener("keydown", (e) => {
  if (
    $("dialog[open]") ||
    e.target.matches("input, select") ||
    (e.key === " " && e.target.matches("button")) ||
    e.metaKey ||
    e.ctrlKey ||
    e.altKey
  )
    return;
  if (
    !analytics &&
    !e.repeat &&
    (e.key.toLowerCase() === "f" || (e.key === "Escape" && document.body.classList.contains("theater")))
  )
    $("#theater").click();
  const button = { " ": "#run", ArrowRight: "#step", r: "#reset", R: "#reset" }[e.key];
  if (button && !e.repeat) {
    e.preventDefault();
    $(button).click();
  }
});
function chart() {
  const key = $("#metric").value,
    canvas = $("#chart"),
    c = canvas.getContext("2d");
  const w = canvas.clientWidth,
    h = canvas.clientHeight;
  canvas.width = w * 2;
  canvas.height = h * 2;
  c.scale(2, 2);
  $("#series").innerHTML = [0, 1].map((i) => "<span>● " + policy(i) + "</span>").join("");
  $("#no-data").hidden = !!history.length;
  if (history.length) {
    const stride = Math.max(1, Math.floor(history.length / w));
    let max = 1;
    for (const pair of history) max = Math.max(max, pair[0][key] || 0, pair[1][key] || 0);
    const left = 60,
      top = 21,
      ww = w - left - 20,
      hh = h - 50;
    c.strokeStyle = "#303947";
    c.fillStyle = "#a0acbf";
    c.font = "11px monospace";
    c.textAlign = "right";
    for (let i = 0; i <= 4; i++) {
      const y = top + (hh * i) / 4;
      c.beginPath();
      c.moveTo(left, y);
      c.lineTo(left + ww, y);
      c.stroke();
      c.fillText(fmt((max * (4 - i)) / 4, max < 10 ? 2 : 0), left - 10, y + 4);
    }
    c.textAlign = "center";
    for (let i = 0; i <= 4; i++)
      c.fillText(clock((history.at(-1)[0].time_s * i) / 4), left + (ww * i) / 4, h - 8);
    ["#ff7745", "#48d5dc"].forEach((color, i) => {
      c.beginPath();
      c.strokeStyle = color;
      c.lineWidth = 2;
      for (let j = 0; j < history.length; j += stride) {
        const val = history[j][i][key];
        if (val != null) c.lineTo(left + ((j + 1) * ww) / history.length, top + hh * (1 - val / max));
      }
      c.stroke();
    });
  }
  $("thead").innerHTML =
    "<tr><th>Current metric</th><th>" + policy(0) + "</th><th>" + policy(1) + "</th><th>B − A</th></tr>";
  $("tbody").innerHTML = Object.entries(fields)
    .map(([k, name]) => {
      const [a, b] = [0, 1].map((i) => history.at(-1)?.[i][k]),
        d = ["active", "halted", "arrivals", "waiting_vehicle_s"].includes(k) ? 0 : 2;
      const diff = a == null || b == null ? null : b - a;
      return (
        "<tr><td>" +
        name +
        "</td><td>" +
        fmt(a, d) +
        "</td><td>" +
        fmt(b, d) +
        "</td><td>" +
        (diff > 0 ? "+" : "") +
        fmt(diff, d) +
        "</td></tr>"
      );
    })
    .join("");
}
for (const [k, label] of Object.entries(fields)) $("#metric").add(new Option(label, k));
$("#metric").value = "waiting_vehicle_s";
$("#metric").onchange = chart;
function view(stats) {
  analytics = stats;
  $("#theater").hidden = stats;
  $("#simulation").hidden = stats;
  $("#analytics").hidden = !stats;
  $("#stats").setAttribute("aria-pressed", String(stats));
  $("#sim").setAttribute("aria-pressed", String(!stats));
  $("h1").textContent = stats ? "Performance analytics" : "Controller comparison";
  if (stats) chart();
  else city.redraw();
}
$("#stats").onclick = () => view(true);
$("#sim").onclick = () => view(false);
window.onresize = () => {
  if (analytics) chart();
};
$("#export").onclick = () => {
  const keys = Object.keys(history[0][0]);
  const lines = [["side", "controller", "scenario", "seed", ...keys].join(",")];
  for (const pair of history)
    pair.forEach((row, i) => {
      const { controller, scenario, seed } = states[i];
      lines.push([i ? "B" : "A", controller, scenario, seed, ...keys.map((k) => row[k])].join(","));
    });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([lines.join("\n") + "\n"], { type: "text/csv" }));
  a.download = "entropy-" + states[0].scenario + "-" + states[0].seed + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
};
async function init() {
  phase("loading");
  try {
    const results = await Promise.all(
      ["health", "vision"].map(async (path) => {
        const response = await fetch(
          "/api/v1/" + path + (path === "vision" ? "?network=" + preset.value : ""),
        );
        if (!response.ok) throw Error("Service unavailable");
        return response.json();
      }),
    );
    const health = results[0];
    config = results[1];
    net = config.geometry;
    if (net.osm) {
      if (preset.value === "default") preset.options[0].textContent = "Configured OSM";
      for (const credit of all(".credit")) credit.hidden = false;
      for (const button of effects) button.hidden = button.dataset.kind !== "loss";
      effects.find((b) => b.dataset.kind === "loss").click();
    }
    const edges = Object.entries(net.roads);
    for (const [edge, r] of edges) $("#edge").add(new Option(r.start + " → " + r.end, edge));
    if (net.roads.A1B1) $("#edge").value = "A1B1";
    $("#chaos").disabled = false;
    $("#health").classList.add("online");
    $("#health span").textContent = "SUMO online";
    $("#seed").value = config.seed;
    $("#seed").dispatchEvent(new Event("input"));
    for (const [k, name] of Object.entries(scenarios)) $("#scenario").add(new Option(name, k));
    $("#scenario").value = "normal";
    selects.forEach((select, i) => {
      for (const [k, label] of Object.entries(names)) {
        const option = new Option(label + (health.controllers[k] ? "" : " · unavailable"), k);
        option.disabled = !health.controllers[k];
        select.add(option);
      }
      select.value = i ? (health.controllers.marl ? "marl" : "adaptive") : "fixed_time";
      select.onchange = () => {
        error();
        if (selects[1 - i].value === select.value) selects[1 - i].value = select.dataset.last;
        selects.forEach((el) => (el.dataset.last = el.value));
        updateDeck();
        if (analytics) chart();
      };
      select.dataset.last = select.value;
    });
    $("#end").textContent = clock(config.duration_s);
    $("progress").max = config.duration_s;
    $("#network").textContent =
      Object.keys(net.junctions).length +
      " junctions  ·  " +
      Object.keys(net.lanes).length +
      " lanes  ·  " +
      config.step_s +
      " s step";
    city.network(net);
    clear();
  } catch (e) {
    phase("offline");
    error("Unable to load the SUMO network. Check the server, then reload.");
    $("#health span").textContent = "Offline";
    console.error(e);
  }
}
init();
