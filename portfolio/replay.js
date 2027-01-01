// The replay only reads the embedded, compressed display samples.
async function mountReplay() {
  const get = (id) => document.getElementById(id);
  const bytes = Uint8Array.from(atob(entropyMotion), (c) => c.charCodeAt(0));
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
  const { geometry, tracks } = await new Response(stream).json();
  const junctions = Object.keys(geometry.junctions).sort();
  const views = ["A", "B"].map((side, i) => {
    const view = get("view").content.firstElementChild.cloneNode(true);
    const select = view.querySelector("select"),
      canvas = view.querySelector("canvas");
    select.value = i ? "marl" : "fixed_time";
    select.ariaLabel = "Controller " + side;
    canvas.ariaLabel = "Map " + side + ". Press Enter to inspect junctions.";
    view.querySelector("b").textContent = side;
    get("twins").append(view);
    return { select, canvas, totals: view.querySelector(".totals") };
  });
  let selected,
    timer,
    tick = 120,
    playing = false;
  const city = window.createCity(
    views.map((v) => v.canvas),
    (key) => {
      selected = key;
      describe();
    },
  );
  city.network(geometry);
  const sample = (i) => tracks[views[i].select.value][tick];
  function describe() {
    const index = junctions.indexOf(selected);
    get("readout").textContent =
      index < 0
        ? "Select a junction to compare signals. Drag to pan. Both cameras move together."
        : "Junction " +
          selected +
          " · " +
          views
            .map((view, i) => {
              const lights = sample(i)[1][index];
              const active = lights.search(/[Gy]/);
              if (active < 0) return "AB"[i] + " all red";
              const lane = geometry.controlled_lanes[selected][active];
              const [x, y] = geometry.lanes[lane][0],
                [u, v] = geometry.junctions[selected];
              const side =
                Math.abs(x - u) > Math.abs(y - v)
                  ? x > u
                    ? "east"
                    : "west"
                  : y > v
                  ? "north"
                  : "south";
              return "AB"[i] + " " + side + " approach " + (lights[active] === "G" ? "green" : "yellow");
            })
            .join(" · ");
  }
  function draw(ms = 0) {
    get("seek").value = tick;
    get("time").textContent = [Math.floor(tick / 60), tick % 60]
      .map((n) => String(n).padStart(2, "0"))
      .join(":");
    const states = views.map((view, i) => {
      const [cars, lights, arrived, wait] = sample(i);
      const vehicles = {};
      let halted = 0;
      for (const [id, x, y, angle, stopped] of cars) {
        vehicles[id] = { position: [x / 10, y / 10], angle, speed: stopped ? 0 : 1 };
        halted += stopped;
      }
      view.totals.innerHTML =
        "<span>Stopped <b>" +
        halted +
        "</b></span><span>Arrived <b>" +
        arrived +
        "</b></span><span>Wait <b>" +
        wait.toLocaleString("en-US") +
        " s</b></span>";
      return {
        frame: { signals: Object.fromEntries(junctions.map((k, j) => [k, lights[j]])), vehicles },
      };
    });
    city.update(states, ms);
    describe();
  }
  function pause() {
    clearTimeout(timer);
    playing = false;
    get("play").textContent = tick === 600 ? "Replay" : "Play";
    draw();
  }
  function advance() {
    if (tick === 600) return pause();
    const ms = 1000 / Number(get("rate").value);
    tick++;
    draw(ms);
    timer = setTimeout(advance, ms);
  }
  const choices = views.map((v) => v.select.value);
  views.forEach(({ select }, i) => {
    select.onchange = () => {
      const other = views[1 - i].select;
      if (other.value === select.value) other.value = choices[i];
      choices[i] = select.value;
      choices[1 - i] = other.value;
      draw();
    };
  });
  get("play").onclick = () => {
    if (playing) return pause();
    if (tick === 600) {
      tick = 0;
      draw();
    }
    playing = true;
    get("play").textContent = "Pause";
    advance();
  };
  get("seek").oninput = (e) => {
    tick = Number(e.target.value);
    pause();
  };
  get("restart").onclick = () => {
    tick = 0;
    pause();
  };
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) pause();
  });
  pause();
  get("play").disabled = false;
}
mountReplay().catch((err) => {
  document.getElementById("readout").textContent =
    "Replay unavailable. Try a current browser or explore the benchmark below.";
  console.error(err);
});
