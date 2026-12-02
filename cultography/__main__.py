"""Offline command-line entry point."""
import argparse
import json
import sys
from pathlib import Path

from .oracle import ModelError
from .receipt import canonical, run, run_propagation, run_discourse, run_consistency, run_masks, run_echo, run_emergence, verify

MAX_INPUT_BYTES = 16 * 1024 * 1024


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ModelError("duplicate JSON key: " + key)
        result[key] = value
    return result


def reject_number(value):
    raise ModelError("floating point and nonfinite JSON numbers are forbidden: " + value)


def load(path):
    with Path(path).open("rb") as stream:
        data = stream.read(MAX_INPUT_BYTES + 1)
    if len(data) > MAX_INPUT_BYTES:
        raise ModelError("input byte limit exceeded")
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique_object,
                      parse_float=reject_number, parse_constant=reject_number)


def main(argv=None):
    parser = argparse.ArgumentParser(description="CULTography finite inference")
    parser.add_argument("command", choices=("run", "propagate", "discourse", "audit", "masks", "echo", "emerge", "verify"))
    parser.add_argument("file")
    parser.add_argument("--max-rounds", type=int, default=None)
    args = parser.parse_args(argv)
    if args.max_rounds is not None and args.command != "propagate":
        parser.error("--max-rounds is only valid with propagate")
    try:
        data = load(args.file)
        if args.command in ("run", "propagate", "discourse", "audit", "masks", "echo", "emerge"):
            if args.command == "run":
                receipt = run(data)
            elif args.command == "discourse":
                receipt = run_discourse(data)
            elif args.command == "audit":
                receipt = run_consistency(data)
            elif args.command == "masks":
                receipt = run_masks(data)
            elif args.command == "echo":
                receipt = run_echo(data)
            elif args.command == "emerge":
                receipt = run_emergence(data)
            else:
                receipt = run_propagation(data, 16 if args.max_rounds is None else args.max_rounds)
            encoded = canonical(receipt)
            if len(encoded) + 1 > MAX_INPUT_BYTES:
                raise ModelError("receipt exceeds replay input limit")
            print(encoded.decode("ascii"))
        else:
            if not verify(data):
                print("receipt verification failed", file=sys.stderr)
                return 1
            print("receipt verified")
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
