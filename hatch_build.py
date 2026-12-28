"""With SOUL_CORE_DIR (what packaging/core.sh made), the wheel is for Linux x86_64 and carries the core."""
import os

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class Core(BuildHookInterface):
    def initialize(self, version, build_data):
        if version == "editable":
            os.makedirs(f"{self.root}/dist", exist_ok=True)
            with open(f"{self.root}/dist/checkout", "w", encoding="utf-8") as f:
                f.write(self.root)
            build_data["force_include_editable"] = {
                f"{self.root}/cli.py": "soul_desktop/cli.py", f"{self.root}/dist/checkout": "soul_desktop/checkout"}
            return
        core = os.environ.get("SOUL_CORE_DIR")
        if not core:
            return
        for name in ("libsoul.so", "libsoul-session.so"):
            build_data["force_include"][f"{core}/{name}"] = f"soul_desktop/{name}"
        build_data["force_include"][f"{core}/licenses"] = "soul_desktop/licenses"
        build_data["pure_python"] = False
        build_data["tag"] = "py3-none-manylinux_2_34_x86_64"
