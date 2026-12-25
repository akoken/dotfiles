import sys
from pathlib import Path
from zipfile import ZipFile

import addon_utils
import bpy

archive = Path(sys.argv[-1])
module = "bl_ext.user_default.mcp"
repos = bpy.context.preferences.extensions.repos
repo = next(r for r in repos if r.module == "user_default")
target = Path(repo.directory) / "mcp"

if not target.exists():
    status = bpy.ops.extensions.package_install_files(
        filepath=str(archive), repo=repo.module, enable_on_install=False, overwrite=False
    )
    if status != {"FINISHED"}:
        raise RuntimeError("Blender could not install the MCP extension")

with ZipFile(archive) as package:
    for name in package.namelist():
        if (target / name).read_bytes() != package.read(name):
            raise RuntimeError(f"Different MCP extension at {target}. Refusing to replace it.")

enabled, loaded = addon_utils.check(module)
if not (enabled and loaded):
    if addon_utils.enable(module, default_set=True) is None:
        raise RuntimeError("Cannot load the MCP extension")

prefs = bpy.context.preferences.addons[module].preferences
if not enabled or prefs.use_autostart or prefs.host != "127.0.0.1" or prefs.port != 9876:
    prefs.use_autostart = False
    prefs.host = "127.0.0.1"
    prefs.port = 9876
    if bpy.ops.wm.save_userpref() != {"FINISHED"}:
        raise RuntimeError("Cannot save the manual-start preference")

print(f"Blender MCP bridge: {prefs.host}:{prefs.port}, auto start = {prefs.use_autostart}")
