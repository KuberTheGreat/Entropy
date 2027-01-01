// Orthographic twin in SUMO world coordinates. Static scenery is cached per view.
window.createCity = function createCity(canvases, inspect) {
  const tau = Math.PI * 2;
  const light = { G: "#57ffb0", g: "#57ffb0", y: "#ffce59", r: "#ff5364" };
  const clamp = (n, min, max) => Math.max(min, Math.min(n, max));
  const mix = (a, b, t) => a + (b - a) * t;

  let net, cx, cy, dx, dy, bounds, layers, selection, frames, old, start, length;
  const flat = (n) => [...new Set(n)].sort((a, b) => a - b);
  const cam = { zoom: 1, x: 0, y: 0, plan: false };
  const colors = ["#ff854c", "#46ebf5"];
  let animation, preview;
  let carScale = 1;

  function project(x, y, h = 0) {
    const a = x - cx,
      b = y - cy;
    return cam.plan ? [a, -b] : [(a + b) * 0.7071, (a - b) * 0.43 - h * 0.8];
  }

  function network(data) {
    net = data;
    const points = net.osm ? net.paths.flat() : Object.values(net.junctions);
    const xs = flat(points.map((p) => p[0])),
      ys = flat(points.map((p) => p[1]));
    cx = (xs[0] + xs.at(-1)) / 2;
    cy = (ys[0] + ys.at(-1)) / 2;
    dx = xs[1] - xs[0];
    dy = ys[1] - ys[0];
    if (net.osm) dx = dy = 50;
    const projected = points.map((p) => project(...p));
    bounds = [0, 1].map((i) => 2 * Math.max(...projected.map((p) => Math.abs(p[i]))));
    redraw();
  }

  function build(canvas, index) {
    const width = canvas.clientWidth,
      height = canvas.clientHeight;
    if (!width || !height) return null;
    const ratio = Math.min(2, window.devicePixelRatio || 1);
    canvas.width = width * ratio;
    canvas.height = height * ratio;
    const bg = document.createElement("canvas");
    bg.width = canvas.width;
    bg.height = canvas.height;
    const c = bg.getContext("2d");
    const scale = cam.zoom * Math.min(width / (bounds[0] + dx * 1.08), height / (bounds[1] + dy * 0.86));
    const ox = (0.5 + cam.x) * width,
      oy = (0.5 + cam.y) * height;
    c.scale(ratio, ratio);
    c.fillStyle = "#0b121c";
    c.fillRect(0, 0, width, height);
    c.translate(ox, oy);
    c.scale(scale, scale);
    const color = colors[index];
    function poly(points, fill, stroke, line = 0.75) {
      c.beginPath();
      points.forEach((p) => c.lineTo(...p));
      c.closePath();
      c.fillStyle = fill;
      c.fill();
      if (stroke) {
        c.lineWidth = line;
        c.strokeStyle = stroke;
        c.stroke();
      }
    }
    const rect = (x, y, w, d, h = 0) =>
      [
        [x, y],
        [x + w, y],
        [x + w, y + d],
        [x, y + d],
      ].map((p) => project(...p, h));
    function block(x, y, w, d, h, roof, left, right) {
      const top = rect(x, y, w, d, h),
        base = rect(x, y, w, d);
      if (!cam.plan) {
        poly([base[0], base[1], top[1], top[0]], left);
        poly([base[1], base[2], top[2], top[1]], right);
      }
      poly(top, roof, "#91afcc44", 0.85);
    }
    // Deterministic visual context only. Never used for vehicle or signal data.
    let seed = 719;
    function rand() {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      return seed / 4294967296;
    }
    const xs = flat(Object.values(net.junctions).map((p) => p[0]));
    const ys = flat(Object.values(net.junctions).map((p) => p[1]));
    const lots = [];
    const road = net.osm ? 18 : Math.min(36, dx * 0.27, dy * 0.27);
    if (net.osm) {
      c.lineCap = "round";
      c.lineJoin = "round";
      const drawPath = (line, width, tint) => {
        c.beginPath();
        for (const pt of line) c.lineTo(...project(...pt));
        c.lineWidth = width;
        c.strokeStyle = tint;
        c.stroke();
      };
      for (let n = -900; n <= 900; n += 50) {
        drawPath(
          [
            [cx + n, cy - 900],
            [cx + n, cy + 900],
          ],
          0.65,
          "#1a2637",
        );
        drawPath(
          [
            [cx - 900, cy + n],
            [cx + 900, cy + n],
          ],
          0.65,
          "#1a2637",
        );
      }
      for (const [w, tint] of [
        [16, "#364b63"],
        [13, "#26384d"],
        [10, "#152435"],
      ]) {
        for (const line of net.paths) drawPath(line, w, tint);
      }
      c.setLineDash([5, 6]);
      for (const line of Object.values(net.lanes)) drawPath(line, 1, "#8197b277");
      c.setLineDash([]);
    } else {
      for (let i = -1; i < xs.length; i++)
        for (let j = -1; j < ys.length; j++) {
          const x = xs[0] + dx * i + road * 0.58,
            y = ys[0] + dy * j + road * 0.58;
          const w = dx - road * 1.16,
            d = dy - road * 1.16;
          poly(rect(x - 3, y - 3, w + 6, d + 6), "#2c3a4b", "#46576d");
          poly(rect(x, y, w, d), "#172334", "#53657a");
          const cols = 4;
          for (let u = 0; u < cols; u++)
            for (let v = 0; v < cols; v++) {
              const a = x + (u * w) / cols,
                b = y + (v * d) / cols;
              const sw = w / cols,
                sd = d / cols;
              const park = rand() < 0.22;
              poly(rect(a + 1, b + 1, sw - 2, sd - 2), park ? "#163234" : "#233144", "#344255");
              const height = (rand() ** 2 * 47 + 7) * Math.min(1, sw / 37);
              const edge = u === cols - 1 || v === 0;
              lots.push({ a, b, sw, sd, h: edge ? Math.min(height, 21) : height, park });
            }
        }
      // Group reciprocal lanes along their true center lines to widen the display.
      const roads = new Map();
      for (const line of Object.values(net.lanes)) {
        const [x, y] = line[0],
          [u, v] = line.at(-1),
          hor = Math.abs(x - u) > Math.abs(y - v);
        const nearest = (vals, n) => vals.reduce((a, b) => (Math.abs(b - n) < Math.abs(a - n) ? b : a));
        const main = hor ? nearest(ys, y) : nearest(xs, x);
        const low = hor ? Math.min(x, u) : Math.min(y, v),
          high = hor ? Math.max(x, u) : Math.max(y, v);
        const span = hor ? dx : dy;
        const mid = Math.round(((low + high) / 2 - (hor ? xs[0] : ys[0])) / span - 0.5);
        const from = (hor ? xs[0] : ys[0]) + mid * span;
        roads.set(
          [hor, main, mid].join(),
          hor ? [from, main, from + span, main] : [main, from, main, from + span],
        );
      }
      c.save();
      if (cam.plan) c.transform(1, 0, 0, -1, -cx, cy);
      else c.transform(0.7071, 0.43, 0.7071, -0.43, -0.7071 * (cx + cy), -0.43 * (cx - cy));
      function strip(coords, col, size) {
        c.beginPath();
        c.moveTo(...coords.slice(0, 2));
        c.lineTo(...coords.slice(2));
        c.strokeStyle = col;
        c.lineWidth = size;
        c.stroke();
      }
      c.lineCap = "square";
      for (const [w, tint] of [
        [road + 4, "#526378"],
        [road + 1, "#8798ac"],
        [road, "#202b3b"],
        [road - 5, "#111b28"],
      ]) {
        for (const path of roads.values()) strip(path, tint, w);
      }
      c.lineCap = "butt";
      for (const [x, y, u, v] of roads.values()) {
        c.save();
        c.translate(x, y);
        c.rotate(Math.atan2(v - y, u - x));
        const len = Math.hypot(u - x, v - y);
        const end = road * 0.81;
        c.setLineDash([7, 6]);
        strip([end, 0, len - end, 0], "#90a1af", 1.25);
        c.setLineDash([]);
        for (const sign of [-1, 1]) {
          const offset = sign * (road / 2 - 2);
          strip([end, offset, len - end, offset], color + "66", 1);
          const entry = sign === 1 ? len - road * 0.72 : road * 0.72;
          for (let n = -4; n <= 4; n++)
            strip([entry - 2, (n * road) / 11, entry + 2, (n * road) / 11], "#c2cedbb0", road / 21);
          strip([entry - sign * 5, 0, entry - sign * 5, sign * road * 0.42], "#e5edf988", 1.6);
        }
        c.restore();
      }
      c.restore();
      lots.sort((a, b) => a.a - a.b - b.a + b.b);
      for (const { a, b, sw, sd, h, park } of lots) {
        if (park) {
          for (let i = 0; i < 8; i++) {
            const [x, y] = project(a + (rand() * 0.7 + 0.15) * sw, b + (rand() * 0.7 + 0.15) * sd);
            const r = (3 + rand() * 4) * Math.min(1, sw / 36);
            for (const [f, k] of [
              ["#101f28", 1],
              ["#224448", 0.84],
              ["#39605c", 0.58],
            ]) {
              c.beginPath();
              c.arc(x, y + k * r, r * k, 0, tau);
              c.fillStyle = f;
              c.fill();
            }
          }
          continue;
        }
        const x = a + sw * 0.13,
          y = b + sd * 0.13,
          w = sw * (0.54 + rand() * 0.29),
          d = sd * (0.53 + rand() * 0.3);
        const roofs = ["#3b4a60", "#42546b", "#324256", "#52637a", "#3c5066"];
        block(x, y, w, d, h, roofs[Math.floor(rand() * roofs.length)], "#233348", "#172438");
        if (rand() > 0.21)
          block(x + w * 0.24, y + d * 0.22, w * 0.47, d * 0.42, h + 3, "#566981", "#354457", "#273547");
        if (!cam.plan) {
          for (let r = 4; r < h - 1; r += 5)
            for (let f = 3; f < w - 2; f += 5) {
              const fill = rand() < 0.19 ? (rand() < 0.48 ? "#ffd89cbb" : "#abdfffad") : "#122336";
              poly(
                [
                  project(x + f, y, r),
                  project(x + f + 2.6, y, r),
                  project(x + f + 2.6, y, r + 2),
                  project(x + f, y, r + 2),
                ],
                fill,
              );
              poly(
                [
                  project(x + w, y + f, r),
                  project(x + w, y + f + 2, r),
                  project(x + w, y + f + 2, r + 2),
                  project(x + w, y + f, r + 2),
                ],
                rand() < 0.1 ? "#8fbde897" : "#253751",
              );
            }
        }
      }
    }
    c.setTransform(ratio, 0, 0, ratio, 0, 0);
    const shade = c.createRadialGradient(
      width / 2,
      height / 2,
      Math.min(width, height) * 0.22,
      width / 2,
      height / 2,
      Math.hypot(width, height) * 0.53,
    );
    shade.addColorStop(0, "#080e1600");
    shade.addColorStop(0.72, "#080e1633");
    shade.addColorStop(1, "#080e16db");
    c.fillStyle = shade;
    c.fillRect(0, 0, width, height);
    const screen = (x, y) => {
      const [u, v] = project(x, y);
      return [ox + u * scale, oy + v * scale];
    };
    const nodes = Object.entries(net.junctions).map(([id, p]) => ({ id, p, xy: screen(...p) }));
    return { bg, scale, screen, nodes, ratio, color, road };
  }

  function paint(t) {
    layers?.forEach((layer, i) => {
      if (!layer) return;
      const { bg, scale, screen, nodes, ratio, color, road } = layer;
      const c = canvases[i].getContext("2d");
      c.setTransform(1, 0, 0, 1, 0, 0);
      c.drawImage(bg, 0, 0);
      c.scale(ratio, ratio);
      const frame = frames?.[i]?.frame;
      const chaos = frame?.chaos;
      const ambulance = chaos?.ambulance;
      function markRoute(event, tint, preview = false) {
        const route = net.roads[event.edge];
        const full = ["surge", "ambulance"].includes(event.kind);
        const points = full ? route.points : [net.junctions[route.start], net.junctions[route.end]];
        const [x, y] = screen(...points[0]),
          [u, v] = screen(...points.at(-1));
        const len = Math.hypot(u - x, v - y);
        c.save();
        c.translate(x, y);
        c.rotate(Math.atan2(v - y, u - x));
        c.strokeStyle = tint;
        c.fillStyle = tint;
        c.globalAlpha = preview ? 0.55 : 1;
        c.shadowColor = tint;
        c.shadowBlur = 7 * ratio;
        c.beginPath();
        c.moveTo(0, 0);
        c.lineTo(len, 0);
        c.lineWidth = Math.max(6, scale * 13);
        c.globalAlpha *= 0.24;
        c.stroke();
        c.globalAlpha = preview ? 0.65 : 1;
        c.lineWidth = 2;
        if (preview || event.kind === "surge") c.setLineDash([6, 6]);
        c.stroke();
        c.setLineDash([]);
        for (let j = 0; j < points.length - 1; j++) {
          c.save();
          c.translate((len * (j + 0.5)) / (points.length - 1), 0);
          c.beginPath();
          if (event.kind === "closure" && !preview) {
            c.fillStyle = "#ff4b61";
            c.arc(0, 0, 9, 0, tau);
            c.fill();
            c.fillStyle = "white";
            c.fillRect(-5, -1.4, 10, 2.8);
          } else {
            c.moveTo(-4, -6);
            c.lineTo(4, 0);
            c.lineTo(-4, 6);
            c.lineWidth = 3;
            c.stroke();
          }
          c.restore();
        }
        c.restore();
      }
      if (
        preview &&
        !(preview.kind === "ambulance" && ambulance) &&
        !(preview.kind === "surge" && chaos?.surge) &&
        !((preview.kind === "incident" || preview.kind === "closure") && chaos?.road)
      )
        markRoute(preview, "#f4f6ff", true);
      if (chaos?.surge) markRoute(chaos.surge, "#c489ff");
      if (ambulance && ambulance.status !== "arrived")
        markRoute(ambulance, ambulance.priority ? "#52f3ac" : "#b5c7da");
      if (chaos?.road) markRoute(chaos.road, chaos.road.kind === "closure" ? "#ff5269" : "#ffc650");
      for (const key of chaos?.requested || []) {
        const [x, y] = screen(...net.junctions[key]);
        c.save();
        c.strokeStyle = "#65ffc1";
        c.lineWidth = 2;
        c.shadowColor = c.strokeStyle;
        c.shadowBlur = 6 * ratio;
        c.beginPath();
        c.arc(x, y, Math.max(13, road * scale * 0.67), 0, tau);
        c.stroke();
        c.restore();
      }

      for (const {
        id,
        p,
        xy: [x, y],
      } of nodes) {
        const size = clamp(scale * road * 0.39, 7, 17);
        c.save();
        if (frame) {
          const agent = frame.decision?.agents?.[id];
          if (agent?.missing.length) {
            c.strokeStyle = agent.fallback ? "#ff646d" : "#ffbd50";
            c.lineWidth = 2;
            c.setLineDash(agent.fallback ? [] : [3, 3]);
            c.beginPath();
            c.arc(x, y, Math.max(10, road * scale * 0.48), 0, tau);
            c.stroke();
            c.setLineDash([]);
          }
          const seen = new Set();
          net.controlled_lanes[id].forEach((lane, k) => {
            const [u, v] = net.lanes[lane].at(-1);
            const angle = net.osm
              ? Math.round(Math.atan2(v - p[1], u - p[0]) * 3) / 3
              : (Math.round(Math.atan2(v - p[1], u - p[0]) / (Math.PI / 2)) * Math.PI) / 2;
            if (seen.has(angle)) return;
            seen.add(angle);
            const offset = net.osm ? Math.max(9 / scale, Math.hypot(u - p[0], v - p[1])) : road * 0.62;
            const [a, b] = screen(p[0] + Math.cos(angle) * offset, p[1] + Math.sin(angle) * offset);
            c.fillStyle = light[frame.signals[id][k]] || "#ff5364";
            c.shadowColor = c.fillStyle;
            c.shadowBlur = 6 * ratio;
            c.beginPath();
            c.arc(a, b, clamp(scale * 3.1, 2.3, 5), 0, tau);
            c.fill();
          });
        }
        if (!frame || selection === id) {
          c.strokeStyle = color;
          c.lineWidth = 1.6;
          c.fillStyle = "#0b1424e8";
          c.shadowColor = color;
          c.shadowBlur = 9 * ratio;
          c.beginPath();
          c.arc(x, y, size, 0, tau);
          c.fill();
          c.stroke();
          c.shadowBlur = 0;
          c.fillStyle = color;
          c.beginPath();
          c.arc(x, y, 2.6, 0, tau);
          c.fill();
        }
        c.restore();
      }
      if (!frame) return;
      const prev = old?.[i]?.frame.vehicles;
      const vehicles = Object.entries(frame.vehicles).filter(([key]) => key !== "ambulance");
      if (frame.vehicles.ambulance) vehicles.push(["ambulance", frame.vehicles.ambulance]);
      const poses = [],
        approaches = new Map();
      for (const [id, car] of vehicles) {
        const before = prev?.[id]?.position || car.position;
        const a = (car.angle * Math.PI) / 180;
        const forward = Math.sin(a),
          north = Math.cos(a);
        const offset = net.osm ? 1.8 : road * 0.18;
        const x = mix(before[0], car.position[0], t) + offset * north;
        const y = mix(before[1], car.position[1], t) - offset * forward;
        // SUMO positions the nose. Expand the approach to the painted stop bar,
        // easing back to native positions through the crossing and mid-block.
        const pose = {
          id,
          car,
          forward,
          north,
          x,
          y,
          shift: 0,
          z: clamp(scale, net.osm ? 0.73 : 0.88, 2.4) * carScale,
        };
        poses.push(pose);
        if (net.osm) continue;
        for (const { p, id: junction } of nodes) {
          const along = (p[0] - x) * forward + (p[1] - y) * north;
          const across = (p[0] - x) * north - (p[1] - y) * forward;
          if (Math.abs(across) > road / 2 || along <= 0 || along >= Math.min(dx, dy) * 0.87) continue;
          const bar = road * 0.72 + 7;
          pose.shift = (bar - 7) * Math.max(0, Math.min(along / 7, 1, (95 - along) / 88));
          pose.distance = along;
          const key = junction + ":" + Math.round(car.angle / 90);
          if (!approaches.has(key)) approaches.set(key, []);
          approaches.get(key).push(pose);
          break;
        }
      }
      // Keep projected bumpers apart. Shrink dense queues to fit the block.
      for (const queue of approaches.values()) {
        queue.sort((a, b) => a.distance - b.distance);
        const pixelsPerMeter = scale * (cam.plan ? 1 : 0.827);
        const limit = Math.min(dx, dy) * 0.87;
        let rear = 0;
        queue.forEach((pose, i) => {
          const nose = Math.max(rear, pose.distance + pose.shift);
          pose.shift = nose - pose.distance;
          const space = (limit - nose) / (queue.length - i);
          pose.z = Math.min(pose.z, Math.max(0.3, (space * pixelsPerMeter) / 16));
          rear = nose + (16 * pose.z) / pixelsPerMeter;
        });
      }
      for (const { id, car, x, y, shift, forward, north, z } of poses) {
        const [u, v] = screen(x - shift * forward, y - shift * north),
          [xx, yy] = screen(x + (1 - shift) * forward, y + (1 - shift) * north);
        if (id === "ambulance") {
          c.save();
          c.translate(u, v);
          c.fillStyle = "#116bf5";
          c.strokeStyle = "#fff";
          c.lineWidth = 2;
          c.shadowColor = "#138aff";
          c.shadowBlur = 12 * ratio;
          c.beginPath();
          c.arc(0, 0, 10, 0, tau);
          c.fill();
          c.stroke();
          c.fillStyle = "white";
          c.fillRect(-6, -2, 12, 4);
          c.fillRect(-2, -6, 4, 12);
          c.restore();
          continue;
        }
        c.save();
        c.translate(u, v);
        const angle = Math.atan2(yy - v, xx - u);
        c.scale(z, z);
        // Screen-vertical extrusion keeps the roof above the chassis in both directions.
        const layer = (height, fill, x, y, w, h, r) => {
          c.save();
          c.translate(0, cam.plan ? 0 : -height);
          c.rotate(angle);
          c.fillStyle = fill;
          c.beginPath();
          c.roundRect(x, y, w, h, r);
          c.fill();
          c.restore();
        };
        layer(-1, "#02060bd9", -12, -3.6, 12.5, 7.2, 2);
        layer(0.2, color, -12, -3.3, 12, 6.6, 1.6);
        layer(0.3, "#09132d88", -12, -3.3, 12, 6.6, 1.6);
        layer(1.9, color, -12, -3.3, 12, 6.6, 1.6);
        layer(2.4, "#102439", -9.8, -2.8, 7.3, 5.6, 1.3);
        layer(3.6, color, -8.7, -2.45, 4.5, 4.9, 1);
        layer(3.7, "#ffffff80", -8.5, -2.3, 4, 1, 0.4);
        for (const side of [-2.5, 1.2]) {
          layer(2, "#fffde3", -1.4, side, 1.3, 1.4, 0.4);
          layer(1.7, car.speed < 0.1 ? "#ff4545" : "#ac3543", -12, side, 1.1, 1.4, 0.3);
        }
        c.restore();
      }
    });
  }
  function tick(now) {
    const t = length ? clamp((now - start) / length, 0, 1) : 1;
    paint(t);
    if (t < 1) animation = requestAnimationFrame(tick);
  }
  function redraw() {
    if (!net) return;
    layers = canvases.map(build);
    paint(1);
  }
  function select(id) {
    selection = id;
    inspect(id);
    paint(1);
  }
  function zoom(f) {
    cam.zoom = clamp(cam.zoom * f, 0.85, 5.5);
    redraw();
  }
  function reset() {
    Object.assign(cam, { x: 0, y: 0, zoom: 1 });
    redraw();
  }
  canvases.forEach((canvas, i) => {
    const root = canvas.parentElement;
    root.querySelector(".plus").onclick = () => zoom(1.22);
    root.querySelector(".minus").onclick = () => zoom(1 / 1.22);
    root.querySelector(".carScale").onclick = () => {
      carScale = carScale === 2 ? 1 : carScale + 0.5;
      for (const view of canvases)
        view.parentElement.querySelector(".carScale span").textContent = carScale + "×";
      paint(1);
    };
    root.querySelector(".fit").onclick = reset;
    root.querySelector(".projection").onclick = () => {
      cam.plan = !cam.plan;
      document
        .querySelectorAll(".projection span")
        .forEach((el) => (el.textContent = cam.plan ? "2D" : "3D"));
      if (net) network(net);
    };
    canvas.onwheel = (e) => {
      if (canvas.dataset.scroll === "page") return;
      e.preventDefault();
      zoom(e.deltaY > 0 ? 0.9 : 1.11);
    };
    let drag;
    canvas.onpointerdown = (e) => {
      drag = [e.clientX, e.clientY, cam.x, cam.y];
      canvas.setPointerCapture(e.pointerId);
    };
    canvas.onpointermove = (e) => {
      if (!drag) return;
      cam.x = clamp(drag[2] + (e.clientX - drag[0]) / canvas.clientWidth, -1, 1);
      cam.y = clamp(drag[3] + (e.clientY - drag[1]) / canvas.clientHeight, -1, 1);
      redraw();
    };
    canvas.onpointercancel = () => (drag = null);
    canvas.onpointerup = (e) => {
      if (drag && Math.hypot(e.clientX - drag[0], e.clientY - drag[1]) < 5) {
        const dist = (n) => Math.hypot(e.offsetX - n.xy[0], e.offsetY - n.xy[1]);
        const node = layers?.[i]?.nodes.filter((n) => dist(n) < 21).sort((a, b) => dist(a) - dist(b))[0];
        select(node?.id);
      }
      drag = null;
    };
    canvas.onkeydown = (e) => {
      if (!net) return;
      const ids = Object.keys(net.junctions);
      if (e.key === "Enter") select(ids[(ids.indexOf(selection) + 1) % ids.length]);
      if (e.key === "Escape") select(null);
    };
    new ResizeObserver(redraw).observe(canvas);
  });
  return {
    network,
    preview(value) {
      preview = value;
      paint(1);
    },
    select,
    redraw,
    update(states, ms = 0) {
      old = frames;
      frames = states;
      start = performance.now();
      length = ms;
      cancelAnimationFrame(animation);
      tick(start);
    },
  };
};
