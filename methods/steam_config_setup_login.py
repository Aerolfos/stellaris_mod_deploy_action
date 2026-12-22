#!/usr/bin/env python
#
# stellaris_mod_deploy_action is a custom tool to aid in updating Stellaris mods.
# Copyright (C) 2024 Aerolfos
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU General Public License
# as published by the Free Software Foundation, either version 3 of the License,
# or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY;
# without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
# See the GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License along with this program.
# If not, see https://www.gnu.org/licenses/.
"""Small Python script which fetches a steamcmd config file from env variable, decodes, and sets up for steamcmd login

Run the actual login in actual bash/terminal directly, steamcmd is annoying to use with subprocess
Intended for a GitHub runner with the steamcmd docker image, hence paths
"""

import base64
import os
from pathlib import Path

steam_home_dir_path = Path("/github/home/.local/share/Steam")
(steam_home_dir_path / "config").mkdir(exist_ok=True)
config_vdf_contents = os.getenv("configVdf", None)  # noqa: SIM112
if config_vdf_contents is not None:
    decoded_config_vdf = base64.b64decode(config_vdf_contents)
else:
    msg = "No config file saved in environment variables"
    raise ValueError(msg)
config_file_path = steam_home_dir_path / "config" / "config.vdf"
with Path.open(config_file_path, "wb") as config_file_object:
    config_file_object.write(decoded_config_vdf)
config_file_path.chmod(0o777)

# >> steamcmd +login ${{ secrets.STEAM_DEPLOYMENT_USERNAME }} +quit
