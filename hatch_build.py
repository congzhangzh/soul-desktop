"""With SOUL_CORE_DIR (what packaging/core.sh made), the wheel is for Linux x86_64 and carries the core."""
import os

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class Core(BuildHookInterface):
    def initialize(self, version, build_data):
        core = os.environ.get("SOUL_CORE_DIR")
        if not core or self.target_name != "wheel" or version == "editable":
            return
        build_data["force_include"][f"{core}/libsoul.so"] = "soul_desktop/libsoul.so"
        build_data["force_include"][f"{core}/licenses"] = "soul_desktop/licenses"
        build_data["pure_python"] = False
        build_data["tag"] = "py3-none-manylinux_2_34_x86_64"
