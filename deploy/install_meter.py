"""Install or verify the optional Forever meter or rewards store without replacing files."""
import argparse
import json
import os
from pathlib import Path
import stat
import tempfile
import time

from tools.inspect_client import inspect
from tools.sync_exports import absolute, ordinary

SOURCE = Path(__file__).absolute().parents[1] / "addon"


def contents(folder, addon):
    files = (addon + ".toc", "Store.lua")
    if not ordinary(folder).is_dir() or {p.name for p in folder.iterdir()} != set(files):
        raise ValueError(f"Expected exactly {files} in {folder}")
    payload = {}
    for name in files:
        path = ordinary(folder / name)
        info = path.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 4096:
            raise ValueError(f"Expected a small regular file with one link at {path}")
        payload[name] = path.read_bytes()
    return payload


def install(client, verify=False, rewards=False):
    client = ordinary(absolute(client))
    identity = inspect(client, "forever", "live")
    if identity["status"] != "identified" or identity["product"] != "wowf":
        raise ValueError("Expected one active Forever build")
    addons = ordinary(client / "Interface" / "AddOns")
    if not addons.is_dir():
        raise ValueError("Expected an existing Interface/AddOns directory")
    store = "rewards" if rewards else "meter"
    addon = "AzerothOperator" + store.capitalize()
    target = ordinary(addons / addon)
    payload = contents(SOURCE / store, addon)
    created = False
    if not target.exists():
        if verify:
            raise ValueError(f"{store.capitalize()} store is absent")
        if os.name != "nt":
            raise ValueError("Installation needs Windows no-replace rename")
        with tempfile.TemporaryDirectory(dir=addons, prefix=f".{store}-") as temporary:
            stage = ordinary(Path(temporary)) / addon
            stage.mkdir()
            for name, data in payload.items():
                with (stage / name).open("xb") as handle:
                    handle.write(data)
            # A Windows reader can briefly hold a new file open without delete sharing.
            # Recheck both paths and bytes after each wait. Never replace a concurrent install.
            delays = (0, .05, .15, .3)
            for attempt, delay in enumerate(delays, 1):
                if delay:
                    time.sleep(delay)
                if ordinary(target).exists():
                    raise FileExistsError(target)
                if contents(stage, addon) != payload:
                    raise ValueError(f"Staged {store} store differs from source")
                try:
                    stage.rename(ordinary(target))
                    break
                except PermissionError as error:
                    if getattr(error, "winerror", None) not in (5, 32) or attempt == len(delays) or ordinary(target).exists():
                        raise
            created = True
    if contents(target, addon) != payload:
        raise ValueError(f"Installed {store} store differs from source. Inspect the files before retrying.")
    return {"status": "installed" if created else "verified", "build": identity["build"],
            "verified_files": len(payload), "live_qualified": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", required=True)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--rewards", action="store_true", help="Select the separate rewards store")
    args = parser.parse_args()
    try:
        print(json.dumps(install(args.client, args.verify, rewards=args.rewards)))
    except (ValueError, OSError) as error:
        label = "Rewards" if args.rewards else "Meter"
        parser.exit(1, f"{label} check failed: {error}\n")
