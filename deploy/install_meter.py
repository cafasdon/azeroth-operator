"""Install or verify the optional Forever meter store without replacing files."""
import argparse
import json
import os
from pathlib import Path
import stat
import tempfile

from tools.inspect_client import inspect
from tools.sync_exports import absolute, ordinary

NAME = "AzerothOperatorMeter"
SOURCE = Path(__file__).absolute().parents[1] / "addon" / "meter"
FILES = (NAME + ".toc", "Store.lua")


def contents(folder):
    if not ordinary(folder).is_dir() or {p.name for p in folder.iterdir()} != set(FILES):
        raise ValueError(f"Expected exactly {FILES} in {folder}")
    payload = {}
    for name in FILES:
        path = ordinary(folder / name)
        info = path.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 4096:
            raise ValueError(f"Expected a small regular file with one link at {path}")
        payload[name] = path.read_bytes()
    return payload


def install(client, verify=False):
    client = ordinary(absolute(client))
    identity = inspect(client, "forever", "live")
    if identity["status"] != "identified" or identity["product"] != "wowf":
        raise ValueError("Expected one active Forever build")
    addons = ordinary(client / "Interface" / "AddOns")
    if not addons.is_dir():
        raise ValueError("Expected an existing Interface/AddOns directory")
    target = ordinary(addons / NAME)
    payload = contents(SOURCE)
    created = False
    if not target.exists():
        if verify:
            raise ValueError("Meter is absent")
        if os.name != "nt":
            raise ValueError("Installation needs Windows no-replace rename")
        with tempfile.TemporaryDirectory(dir=addons, prefix=".meter-") as temporary:
            stage = ordinary(Path(temporary)) / NAME
            stage.mkdir()
            for name, data in payload.items():
                with (stage / name).open("xb") as handle:
                    handle.write(data)
            if contents(stage) != payload:
                raise ValueError("Staged meter differs from source")
            # Windows rename fails even if a concurrent installer creates an empty target.
            stage.rename(ordinary(target))
            created = True
    if contents(target) != payload:
        raise ValueError("Installed meter differs from source. Inspect the files before retrying.")
    return {"status": "installed" if created else "verified", "build": identity["build"],
            "verified_files": len(payload), "live_qualified": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(install(args.client, args.verify)))
    except (ValueError, OSError) as error:
        parser.exit(1, f"Meter check failed: {error}\n")
