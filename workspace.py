"""Kirby's Python workspace: edit these dictionaries, run, inspect and export."""
from cultography.lab import execute, save_receipt, verify

COMMAND = "emerge"
MODEL = {
    "kind": "population",
    "agents": {
        "A": {"private": -1, "public": 0, "pinned": True},
        "B": {"private": 1, "public": 0, "pinned": True},
    },
    "edges": [],
    "steps": 8,
    "private_rate": 0,
    "anchor_rate": 0,
    "social_rate": 0,
    "join": "1/2",
    "leave": 1,
    "basis": "public",
}


def main():
    result = execute(COMMAND, MODEL)
    if not verify(result):
        raise RuntimeError("receipt replay failed")
    save_receipt("workspace-receipt.json", result)
    print(result["payload"]["result"])
    print("Verified receipt: workspace-receipt.json")


if __name__ == "__main__":
    main()
