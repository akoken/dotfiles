import hashlib
import json
import subprocess
import tempfile
import tomllib
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
HOME = Path.home()
VERSION = "1.0.3"
RELEASE = f"https://projects.blender.org/lab/blender_mcp/releases/download/v{VERSION}"
SERVER = HOME / ".local/share/agent-mcp/blender" / VERSION
PLUGIN = HOME / ".claude/skills/blender-lab"
BLENDER = Path("/Applications/Blender.app/Contents/MacOS/Blender")


def run(*argv):
    subprocess.run(argv, check=True)


def download(directory, name, digest):
    path = directory / name
    run("curl", "-q", "-fsSL", "--proto", "=https", "--retry", "2", "--max-time", "120",
        f"{RELEASE}/{name}", "-o", path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise RuntimeError(f"SHA-256 mismatch for {name}")
    return path


def check_setup():
    if not BLENDER.is_file() or not (HOME / "bin/blender-mcp").is_file():
        raise SystemExit("Install Blender and link the dotfiles before setup.")
    if PLUGIN.parent.is_symlink() or PLUGIN.parent.parent.is_symlink():
        raise SystemExit("Claude home and skills must be real directories.")
    if (PLUGIN.exists() or PLUGIN.is_symlink()) and PLUGIN.resolve() != HERE / PLUGIN.name:
        raise SystemExit(f"Conflicting plugin at {PLUGIN}")
    settings = json.loads((HOME / ".claude/settings.json").read_text())
    if settings.get("enabledPlugins", {}).get("blender-lab@skills-dir") is not False:
        raise SystemExit("Set blender-lab@skills-dir to false in Claude settings first.")
    codex = tomllib.loads((HOME / ".codex/config.toml").read_text())
    if codex.get("mcp_servers", {}).get("blender", {}).get("enabled") is not False:
        raise SystemExit("Apply the disabled [mcp_servers.blender] config in Codex first.")


def install_server(directory):
    bundle = download(directory, f"blender-{VERSION}.mcpb",
                      "d6fe04dd17767f7c7fb452142f1f0e6787db575db49f3976a166142683b5b97e")
    source = directory / "source"
    with ZipFile(bundle) as package:
        package.extractall(source)
    venv = directory / "venv"
    python = venv / "bin/python"
    run("uv", "--no-config", "venv", "--no-project", "--relocatable", "--python", "3.13", venv)
    install = ("uv", "--no-config", "pip", "install", "--python", python)
    run(*install, "--only-binary", ":all:", "--require-hashes", "-r", HERE / "requirements.txt")
    run(*install, "--offline", "--no-deps", "--no-build-isolation", source)
    run("uv", "--no-config", "pip", "check", "--python", python)
    run(python, "-I", "-c", "import blmcp")
    venv.rename(SERVER)


def main():
    check_setup()
    SERVER.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=SERVER.parent) as temp:
        directory = Path(temp)
        addon = download(directory, f"mcp-{VERSION}.zip",
                         "a7a9da816192502e5a0a202a396444e266b47d8fc4f74ad4698048bd43040707")
        if not SERVER.exists():
            install_server(directory)
        run(SERVER / "bin/python", "-I", "-c",
            "import blmcp, importlib.metadata as m, sys; sys.exit(m.version('blender-mcp') != sys.argv[1])",
            VERSION)
        run(BLENDER, "--background", "--offline-mode", "--disable-autoexec",
            "--python-exit-code", "1", "--python", HERE / "addon.py", "--", addon)
    PLUGIN.parent.mkdir(parents=True, exist_ok=True)
    if not PLUGIN.is_symlink():
        PLUGIN.symlink_to(HERE / PLUGIN.name)
    print(f"Installed Blender Lab MCP {VERSION}. Both clients are disabled.")


if __name__ == "__main__":
    main()
