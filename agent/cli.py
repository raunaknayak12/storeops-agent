import argparse
from datetime import date
from pathlib import Path

import httpx

from agent.analysis import Window
from agent.client import Store
from agent.orchestrator import investigate
from agent.tracing import Trace


def arguments():
    parser = argparse.ArgumentParser(
        description="Investigate daily revenue and review store changes"
    )
    parser.add_argument("--url", default="http://127.0.0.1:8100")
    parser.add_argument("--trace-dir", type=Path, default=Path("traces"))
    parser.add_argument(
        "--simulate",
        action="store_true",
        help="Use deterministic recommendations. Approved writes still run.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Never prompt or write")
    for name in ["start", "transition", "end", "warning", "target"]:
        default = getattr(Window(), name)
        parser.add_argument(
            "--" + name,
            default=default,
            type=date.fromisoformat if isinstance(default, date) else int,
        )
    return parser.parse_args()


def main():
    args = arguments()
    trace = Trace()
    counts = dict.fromkeys(["verified", "blocked", "declined", "skipped", "failed", "unknown"], 0)
    code = 1
    try:
        window = Window(args.start, args.transition, args.end, args.warning, args.target)
        trace.log("start", simulation=args.simulate, dry_run=args.dry_run)
        with httpx.Client(base_url=args.url, timeout=5, trust_env=False) as http:
            code = investigate(Store(http, trace), window, args.simulate, args.dry_run, counts)
    except KeyboardInterrupt:
        trace.log("interrupted")
        print("Interrupted. Check any in-flight change before retrying.")
        code = 130
    except (ValueError, httpx.InvalidURL):
        print("Invalid configuration. Check dates, thresholds and store URL.")
        trace.log("invalid_configuration")
    finally:
        print("\nSummary  " + "  ".join(f"{key} {value}" for key, value in counts.items()))
        trace.log("summary", counts=counts, exit_code=code)
        try:
            print(f"Trace {trace.save(args.trace_dir).resolve()}")
        except OSError:
            print("ERROR - trace could not be saved.")
            code = 1
    return code


if __name__ == "__main__":
    raise SystemExit(main())
