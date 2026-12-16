"""Local deterministic test package. Distribution publishing remains a separate gate."""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def talent_reference():
    """AT1 uses these exact class node orders for ranks and path indices."""
    def pinned(name, digest):
        raw = (ROOT / 'clients/forever' / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError('Changed AT1 talent reference')
        return json.loads(raw)

    rules = pinned('talent-rules.json', 'f864f3f2fc197c9844004ee56de4b69818fdd6c123c886e9ce5daf5cf9245d34')
    labels = pinned('talent-labels.json', '80d381a1104aa54b2b85fd80a421c67942cbf928ce26bdcefa7157b093004e93')
    lines = ['local pathRules={']
    for token, trees in sorted(rules['classes'].items()):
        lines.append(token.upper()+'={')
        offset = 0
        for tree, names in zip(trees, labels[token], strict=True):
            for node in tree:
                key, parent = node['definition_id'], node['prerequisite']
                lines.append('{id=%d,cap=%d,row=%d,parent=%s,tree=%s,name=%s},' % (
                    key, node['max_rank'], node['row'], 'nil' if parent is None else offset+parent+1,
                    json.dumps(names['name']), json.dumps(names['labels'][str(key)])))
            offset += len(tree)
        lines.append('},')
    return '\n'.join(lines+['}', ''])


def render_entries(family, variant, interface, version):
    if family not in {"retail", "classic", "forever"}:
        raise ValueError("Unknown family")
    for value in (variant, version):
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}", value):
            raise ValueError("Invalid variant/version")
    if type(interface) is not int or not 1 <= interface <= 999999:
        raise ValueError("Invalid interface")
    adapter = f'local _, AO = ...\nAO.family = "{family}"\nAO.variant = "{variant}"\nAO.interface = {interface}\n'
    # The live adapter has local, player-reviewed gear controls. Keep the
    # external operation importer and its SavedVariables out of Forever.
    if family == "forever" and variant == "live" and interface != 16001:
        raise ValueError("Unsupported Forever live interface")
    gear_panel = family == "forever" and variant == "live" and interface == 16001
    if gear_panel:
        adapter += talent_reference()
        for module in ("ForeverGear.lua","ForeverAchievements.lua","ForeverFightEvents.lua","ForeverMeter.lua","ForeverRoutes.lua"):
            adapter += (ROOT / "addon" / module).read_text(encoding="utf-8")+"\n"
    local_only = family == "forever"
    notes = "Read-only character export" if local_only else "Character export and player-applied macros"
    if gear_panel:
        notes = "Character export and player-reviewed gear swaps"
    saved = "AzerothOperatorExport" if local_only else "AzerothOperatorExport, AzerothOperatorOperations"
    toc = f"""## Interface: {interface}
## Title: Azeroth Operator
## Notes: {notes}; development build, not live-qualified
## Author: cafasdon
## Version: {version}
## SavedVariables: {saved}
Adapter.lua
Collectors.lua
Core.lua
"""
    if gear_panel:
        toc = toc.replace("Adapter.lua\n","## OptionalDeps: AzerothOperatorMeter, AzerothOperatorRewards\n## SavedVariablesPerCharacter: AzerothOperatorAutoStart\nAdapter.lua\n")
    if not local_only:
        toc += """MacroOperations.lua
BindingOperations.lua
BindingImport.lua
EquipmentOperations.lua
EquipmentImport.lua
BagCompatibility.lua
BagOperations.lua
BagImport.lua
BagSwap.lua
BagSwapImport.lua
TalentOperations.lua
TalentImport.lua
TalentMetadata.lua
TalentMetadataImport.lua
TalentCreate.lua
TalentCreateImport.lua
TalentImportValidation.lua
TalentImportEntries.lua
TalentImportExecute.lua
TalentImportDecode.lua
ActionOperations.lua
ActionImport.lua
EquipmentSetOperations.lua
EquipmentSetUse.lua
EquipmentSetImport.lua
EquipmentSetSpec.lua
EquipmentSetSpecImport.lua
EquipmentSetSaveState.lua
EquipmentSetSave.lua
EquipmentSetSaveImport.lua
MacroImport.lua
MacroUI.lua
"""
    entries = {"Adapter.lua": adapter.encode(), "AzerothOperator.toc": toc.encode()}
    for name in toc.splitlines():
        if name and not name.startswith("#") and name != "Adapter.lua":
            entries[name] = (ROOT / "addon" / name).read_text(encoding="utf-8").encode()
    return entries


def package(family, variant, interface, version, destination):
    entries = render_entries(family, variant, interface, version)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    archive = destination / f"AzerothOperator-{version}-{family}-{variant}.zip"
    # Stable timestamps/order for repeatable archives; no repository-wide glob.
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as output:
        for name, data in sorted(entries.items()):
            info = zipfile.ZipInfo("AzerothOperator/" + name, (2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            output.writestr(info, data)
    with zipfile.ZipFile(archive) as check:
        assert check.testzip() is None
        assert set(check.namelist()) == {"AzerothOperator/" + name for name in entries}
        for name, data in entries.items():
            assert check.read("AzerothOperator/" + name) == data
    receipt = {"archive": archive.name, "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
               "family": family, "variant": variant, "interface": interface,
               "version": version, "qualification": "development_only",
               "files": {name: hashlib.sha256(data).hexdigest() for name, data in entries.items()}}
    archive.with_suffix(".manifest.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return archive, receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--family", required=True, choices=["retail", "classic", "forever"])
    parser.add_argument("--variant", required=True)
    parser.add_argument("--interface", required=True, type=int)
    parser.add_argument("--version", required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    archive, receipt = package(args.family, args.variant, args.interface, args.version, args.output)
    print(json.dumps(receipt, indent=2))
