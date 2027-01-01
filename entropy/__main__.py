import argparse
import logging
from pathlib import Path
import subprocess

import yaml

from entropy.benchmark import benchmark
from entropy.training import train, train_marl
from entropy.experiment import run
from entropy.replay import describe
from entropy.simulation import demand, network
from entropy.utils.config import load
from entropy.utils.logging import event


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="Run the local HTTP and WebSocket API")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--container", action="store_true", help="Bind inside an isolated container only")
    serve.add_argument("--dqn-model", type=Path)
    serve.add_argument("--marl-model", type=Path)
    generate = commands.add_parser("generate")
    simulate = commands.add_parser("simulate")
    replay = commands.add_parser("replay")
    bench = commands.add_parser("benchmark")
    training = commands.add_parser("train")
    training.add_argument("--controller", choices=["dqn", "marl"], default="dqn")
    training.add_argument("--episodes", type=int, default=30)
    training.add_argument("--training-seed", type=int, default=1001)
    for command in (generate, simulate, bench, training, serve):
        command.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    for command in (generate, simulate):
        command.add_argument("--seed", type=int)
    for command in (simulate, replay, bench):
        command.add_argument("--model", type=Path)
    for command in (simulate, replay):
        command.add_argument("--gui", action="store_true")
        command.add_argument("--delay-ms", type=int, default=200)
        command.add_argument("--auto-close", action="store_true")
        command.add_argument("--controller", choices=["fixed_time", "adaptive", "dqn", "marl"])
    scenarios = ["low", "normal", "rush-hour"]
    simulate.add_argument("--scenario", choices=scenarios, default="normal")
    replay.add_argument("source", type=Path)
    bench.add_argument("--marl-model", type=Path)
    bench.add_argument("--seeds", nargs="+", type=int, default=[11, 23, 42, 67, 89])
    bench.add_argument("--scenario", choices=scenarios)
    args = parser.parse_args()
    try:
        if args.command == "replay":
            cfg = load(args.source/"config.yaml")
            scenario = describe(args.source)["scenario"]
            if args.controller is None and (args.source/"run.yaml").exists():
                args.controller = yaml.safe_load((args.source/"run.yaml").read_text())["controller"]
        else:
            cfg = load(args.config, getattr(args, "seed", None))
            scenario = getattr(args, "scenario", None)
        if args.command == "serve":
            from aiohttp import web
            from entropy.api import create_app

            if not 1 <= args.port <= 65535:
                parser.error("port must be between 1 and 65535")
            app = create_app(cfg, args.dqn_model, args.marl_model)
            web.run_app(app, host="0.0.0.0" if args.container else "127.0.0.1", port=args.port)
        elif args.command in ("simulate", "replay"):
            if args.model and args.controller not in ("dqn", "marl"):
                parser.error("Use --controller dqn or marl with --model")
            if args.delay_ms < 0:
                parser.error("--delay-ms must be nonnegative")
            run(cfg, scenario, args.gui, policy=args.controller or "fixed_time",
                source=getattr(args, "source", None), delay=args.delay_ms, auto_close=args.auto_close, model=args.model)
        elif args.command == "train":
            trainer = train_marl if args.controller == "marl" else train
            trainer(cfg, args.episodes, args.training_seed)
        elif args.command == "benchmark":
            benchmark(cfg, [scenario] if scenario else scenarios, args.seeds, args.model, args.marl_model)
        else:
            g = cfg["grid"]
            folder = Path("scenarios") / f"grid_{g['rows']}x{g['columns']}"
            if "osm" in cfg:
                folder = Path(cfg["output_dir"])/"osm"/cfg["osm"]["sha256"][:12]
            net = network.generate(cfg, folder / "grid.net.xml")
            for scenario in cfg["vehicles_per_hour"]:
                path = folder / f"{scenario}_{cfg['seed']}.rou.xml"
                count = demand.generate(net, cfg, scenario, path)
                event("generated", path=path, planned=count, signals=len(net.getTrafficLights()))
    except (ValueError, OSError, yaml.YAMLError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
