# Deploying ENTROPY

Choose the **static case study** for a portfolio link and **Vision** for live experiments. Vision runs local SUMO processes, consumes CPU and writes simulation outputs. It has no authentication or user isolation. Keep it on a trusted host. Never forward its port to the internet. The static bundle contains no server code, checkpoints, credentials or private run directories.

## Private Vision with Docker Compose

Use a Docker engine with Compose supporting `up --wait`, Linux containers and a free localhost port. From the checkout root run

```sh
docker compose up --build -d --wait
docker compose ps
curl -fsS http://127.0.0.1:8765/api/v1/health
```

Open [Vision](http://127.0.0.1:8765/). For a port conflict, export `ENTROPY_PORT=18770` before the Compose commands and use that port in links and probes. The first build downloads a Python base, wheels and Debian runtime libraries. No display, separate SUMO installation or map access is needed at runtime. The bundled OSM source has a [separate data license](../data/README.md).

The image runs as UID/GID 10001. Compose drops Linux capabilities, sets a read-only root filesystem, provides temporary space and mounts a named volume at /app/outputs. The process listens on all interfaces **inside** the container. Compose publishes to 127.0.0.1 only. Keep unrelated workloads off its network. Run the native server without --container. The default listener checks local hostnames and same-origin browser requests. The health endpoint reports HTTP availability and loaded policies. For a real simulator probe use the following command from a local Python environment with aiohttp installed. It needs two free simulation slots and writes four short runs.

```sh
.venv/bin/python scripts/verify_deployment.py --port 8765
```

## Enable all four controllers

A baseline launch offers fixed-time and adaptive. Learned policies require trusted matching checkpoints. To train inside Docker, use the default grid and disjoint training seeds. The following commands share the same runs volume as the service. Training takes time, so run each command to completion and retain its reported folder.

```sh
docker compose run --rm vision python -m entropy train --controller dqn --episodes 30 --training-seed 1001
docker compose run --rm vision python -m entropy train --controller marl --episodes 30 --training-seed 1001
```

Create a dedicated directory. With Vision running, copy the two resulting files using their logged paths in place of the examples.

```sh
mkdir -p checkpoints
docker compose cp vision:/app/outputs/train_TIMESTAMP/dqn.npz checkpoints/dqn.npz
docker compose cp vision:/app/outputs/marl_TIMESTAMP/marl.npz checkpoints/marl.npz
```

Alternatively copy the files from [native training](GUIDE.md#train-cooperative-agents-and-compare-all-four-controllers). Make both files readable to the container user. Mount only this dedicated folder.

```sh
export ENTROPY_MODELS="$PWD/checkpoints"
docker compose -f compose.yaml -f compose.models.yaml up -d --wait
curl -fsS http://127.0.0.1:8765/api/v1/health
```

Check that dqn and marl both report true. The entrypoint checks for dqn.npz and marl.npz separately. Missing files disable their controllers, and malformed checkpoints fail startup. Repeat the two-file Compose command with --force-recreate after replacing either file. Reuse both -f arguments for upgrades with trained policies. Ordinary `docker compose up` returns to baseline mode.

## Operations and rollback

- Inspect recent startup or session errors with `docker compose logs --tail=100 vision`. A few TraCI retries are normal. If a run fails, retain its sumo.log. If the health endpoint works but comparisons fail, run the deployment probe and check disk space.
- Up to four active sessions share one service. Each comparison occupies two. Close unused comparisons or stop individual sessions before starting more. Session IDs and live progress are held in memory. A restart ends those sessions. Use completed run folders for offline replay.
- Monitor storage with `docker compose exec vision du -sh /app/outputs`. Run data accumulates without automatic deletion. Archive outputs before upgrades using `docker compose cp vision:/app/outputs ./outputs/container-backup` after creating the local outputs directory. Keep archives private because runs can include checkpoint copies.
- Stop with `docker compose down`. This preserves the named runs volume. Avoid the volume deletion flag unless you intend to discard the data. For an upgrade, record the current commit and Compose project name, stop after current runs finish, and rebuild from the desired revision in the same directory. To roll back, restore the previous checkout and checkpoint copies, use the same project name and rebuild. Verify health and both maps after the restart.
- For trusted access from a second machine, use a private SSH tunnel to the loopback listener on a host you administer. Keep the browser URL on 127.0.0.1. Public multi-user hosting needs a separate design for authentication, rate and resource limits, isolated output storage and session authorization.

## Publish the static case study

Open [portfolio/index.html](../portfolio/index.html) directly from the checkout. To produce a self-contained file with the embedded replay and three screenshots, run

```sh
python3 scripts/build_portfolio.py
```

Open `dist/entropy.html` locally, attach it to a portfolio submission or upload it as index.html on a static host. The chart uses the [published Berkeley means](DAY9.md). It needs no network requests for images, fonts or data. Outbound links open GitHub and the OpenStreetMap attribution page.

For GitHub Pages, a repository administrator can select GitHub Actions as the Pages source and manually run **Publish static portfolio** on main. That workflow uploads only the bundled HTML. A push alone does not publish the site. The GitHub environment and repository settings control availability.

### Recorded demo

The [public player](https://kuberthegreat.github.io/Entropy/#demo) renders real, recorded SUMO motion with Vision’s Canvas renderer. The default view starts paused at 02:00. Reset for the beginning. Each policy has 601 samples including time zero. Vehicle coordinates are rounded to decimeters, headings to degrees, with a stopped indicator. Signal states, cumulative arrivals and waiting totals are recorded each second. Camera changes and interpolation are illustrative. Changing policies selects a synchronized recording. It does not recompute traffic.

The compressed presentation asset `portfolio/motion.js` contains only grid geometry and those display samples. To refresh it locally, use `.venv/bin/python -m scripts.capture_demo "$ROOT/normal/42"` on a trusted four-controller [grid benchmark](DAY4.md) with its original checkpoints. The capture checks input equality and final summaries. Rebuild the standalone file and verify the portfolio before publishing. Modern browsers need gzip DecompressionStream support. The page sets connect-src to none. Keep the public build independent of live session APIs and never include raw output folders.

To check the published page against the exact local bundle after deployment, run `.venv/bin/python scripts/verify_portfolio.py --url https://kuberthegreat.github.io/Entropy/`. This exercises desktop and emulated mobile playback and checks for unexpected network requests.

## Verification from source

Use the [native setup](GUIDE.md#macos-quick-start) and run the following at the repository root. The optional Chrome checks need an installed Chrome browser. Start Vision with both trained models and no other active sessions for the live checks.

```sh
.venv/bin/python -m pip check
.venv/bin/python -m pytest -q -ra
./scripts/smoke_test.sh
.venv/bin/python -m pip install -r requirements-browser.txt
.venv/bin/python scripts/build_portfolio.py
.venv/bin/python scripts/verify_portfolio.py
.venv/bin/python scripts/verify_deployment.py
.venv/bin/python scripts/verify_api.py
.venv/bin/python scripts/verify_vision.py
.venv/bin/python scripts/verify_chaos.py
.venv/bin/python scripts/verify_corridors.py
.venv/bin/python scripts/verify_loss.py
.venv/bin/python scripts/verify_osm.py
```

[Verify ENTROPY](../.github/workflows/verify.yml) runs Python tests, the smoke simulation and a live container probe on pushes and pull requests. See [release evidence](DAY10.md) for the environments actually exercised.
