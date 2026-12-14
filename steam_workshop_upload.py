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
"""Enables uploading a mod to the steam workshop.

code based on https://github.com/m00nl1ght-dev/steam-workshop-deploy/ and https://github.com/game-ci/steam-deploy

requires a steam "build" account added as a contributor to your workshop item
account will be used with steamcmd
"""

### Imports ###
import base64
import re
import subprocess
from pathlib import Path

import constants_and_overrides as cao
from methods.input_methods import (
    get_env_variable,
    mod_version_to_dict,
    parse_descriptor_to_dict,
    replace_with_steam_formatting,
    str2bool,
)

timeout_time = 60  # s

### Environment variables, paths ###
# secrets
steam_username = get_env_variable("steam_username", None, debug_level=cao.debug_level)
config_vdf_contents = get_env_variable("configVdf", None, debug_level=cao.debug_level)
# normal env variables
app_id = get_env_variable("appID", None, debug_level=cao.debug_level)
input_stellaris_version = get_env_variable("versionStellaris", None, debug_level=cao.debug_level)
use_changelog = str2bool(get_env_variable("useChangelog", "false", debug_level=cao.debug_level))
repo_github_path = get_env_variable("repoGithubpath", None, debug_level=cao.debug_level)

# dependent on docker container image used to set up steamcmd
home_dir_env_var = get_env_variable("HOME", "/home", debug_level=cao.debug_level)
if home_dir_env_var is None:
    msg = "HOME environment variable is missing - problem with docker image being used that should set this up"
    raise ValueError(msg)
home_dir_path: Path = Path(home_dir_env_var).resolve()

steam_home_env_var = get_env_variable(
    "STEAM_HOME", (home_dir_path / ".local/share/Steam").as_posix(), debug_level=cao.debug_level
)
steam_home_dir_path: Path = Path(steam_home_env_var)

### Errors ###
if not app_id:
    msg = "Steam app ID is missing or incomplete, must have a game to upload mod for"
    raise ValueError(msg)
if not input_stellaris_version:
    msg = "Supported Stellaris version is missing or incomplete, must specify version to support"
    raise ValueError(msg)
if not cao.mod_folder_name:
    msg = "Mod folder name is missing or incomplete, it should be Github repo name, how did you manage that?"
    raise ValueError(msg)
if not steam_username:
    msg = "Steam username is missing or incomplete, must have an account to upload with"
    raise ValueError(msg)
# check SteamGuard authentication
if not config_vdf_contents:
    msg = "Config VDF input file is missing or incomplete, must have configured account to upload with"
    raise ValueError(msg)
if not repo_github_path:
    msg = "Missing Github repository identifier, the last part of link `https://github.com/UserName/RepositoryName`. \
        Need this to construct links."
    raise ValueError(msg)

### Processing ###
# find information from mod files
descriptor_dict = parse_descriptor_to_dict(cao.descriptor_file_path)

if cao.debug_level == "DEBUG":
    print("- Extracted descriptor dictionary: -")
    for key, item in descriptor_dict.items():
        print(f"{key}: {item}")

try:
    item_id = descriptor_dict["remote_file_id"]
except KeyError as err:
    msg = "Published file ID is missing or incomplete, must use an already published workshop object with ID in descriptor"
    raise ValueError(msg) from err

try:
    mod_title = descriptor_dict["name"]
except KeyError as err:
    msg = "Mod name is missing or incomplete, must have name in descriptor"
    raise ValueError(msg) from err

# versioning
try:
    mod_version: str = descriptor_dict["version"]
except KeyError as err:
    msg = "Mod version is missing or incomplete, must have version in descriptor for this tool"
    raise ValueError(msg) from err
try:
    stellaris_version = descriptor_dict["supported_version"]
except KeyError as err:
    msg = "Supported Stellaris version is missing or incomplete, must have supported version in descriptor\
        \nPDX tools should have caught this; how did you even upload this mod in the first place?"
    raise ValueError(msg) from err

# break down into dict with the mod versions
current_semantic_mod_version, using_v_prefix, using_v_with_space_prefix = mod_version_to_dict(
    mod_version,
    use_format_check=False,
    possible_version_types=cao.possible_version_types,
    regex_version_pattern=cao.regex_version_pattern,
)

# and we make a version suitable for a github release tag - this should be v1.2.3
# user provided/paradox mod versioning supports a space (v 1.2.3) or completely omitting the v
# this is not valid for github so need to re-make a github tag style version
github_release_tag = "v" + ".".join(current_semantic_mod_version.values())

# version for display in descriptions, change any asterisks to x
# and remove the initial v too (matter of preference)
supported_stellaris_version_display = input_stellaris_version.replace("*", "x")
supported_stellaris_version_display = supported_stellaris_version_display.replace("v", "")

# the link for the earlier generated github release
github_release_link = cao.github_release_link_pattern.format(repo_github_path, github_release_tag)

# fetch workshop description
if not cao.workshop_description_file_path.exists():
    msg = f"File with workshop description '{cao.workshop_description_file_name}' is missing, \
    must have one for workshop upload feature"
    raise ValueError(msg)
workshop_description_file_object = Path.open(cao.workshop_description_file_path)
workshop_description_file_string = workshop_description_file_object.read()
workshop_description_file_string = workshop_description_file_string.replace('"', '\\"')  # deliberately escaping quotes
workshop_description_file_object.close()

# (optional) fetch change note
if use_changelog:
    if not cao.changelog_file_path.exists():
        msg = f"Requested adding changelog to release notes, but no file '{cao.changelog_file_name}' was provided in repository"
        raise FileNotFoundError(msg)

    change_note_file_object = Path.open(cao.changelog_file_path)
    change_note_file_string = change_note_file_object.read()
    change_note_file_object.close()

    # insert reference to current mod version
    versioned_changelog_entry_search_pattern = cao.versioned_changelog_entry_search_pattern.format(mod_version)
    # find the corresponding entry
    if match := re.search(
        versioned_changelog_entry_search_pattern,
        change_note_file_string,
        flags=re.IGNORECASE | re.MULTILINE | re.DOTALL,
    ):
        change_note_entry = match.group(0)
    else:
        msg = f"No changelog entry found for the version {mod_version} in '{cao.changelog_file_name}'"
        raise ValueError(msg)

    change_note_entry = replace_with_steam_formatting(change_note_entry)

    workshop_change_note_template_file_object = Path.open(cao.workshop_change_note_template_file_path)
    workshop_change_note_template_string = workshop_change_note_template_file_object.read()
    workshop_change_note_template_file_object.close()

    workshop_change_note_template_string = workshop_change_note_template_string.format(
        release_url=github_release_link,
        mod_title=mod_title,
        mod_version=mod_version,
        stellaris_version=supported_stellaris_version_display,
    )

    # finally make the full change note to be passed to workshop
    # by replacing the placeholder bit in the template
    # with the extracted change note entry via the provided search pattern
    change_note = re.sub(
        cao.workshop_template_search_pattern,
        change_note_entry,
        workshop_change_note_template_string,
        flags=re.IGNORECASE | re.MULTILINE | re.DOTALL,
    )

    ## maybe this should be a function, for reuse

else:
    change_note = f"""[h2][url={github_release_link}]{mod_title}: [b]{mod_version}[/b][/url][/h2]
    Supports Stellaris version: [b]{supported_stellaris_version_display}[/b]

    Automatically deployed from Github
    """

### Metadata ###
# make manifest file with metadata
manifest_content = f""""workshopitem"
{{
    "appid" "{app_id}"
    "publishedfileid" "{item_id}"
    "contentfolder" "{cao.mod_files_folder_path}"
    "previewfile" "{cao.mod_files_folder_path / "thumbnail.png"}"
    "title" "{mod_title}"
    "description" "{workshop_description_file_string}"
    "changenote" "{change_note}"
}}
"""

# reference file, stellaris
"""
"workshopitem"
{
    "appid"        "281990"
    "contentfolder"        "C:\\Users\\...\\mod_name"
    "previewfile"        "C:\\Users\\...\\mod_name\\thumbnail.png"
    "visibility"        "2"
    "title"        "Example mod uploaded using SteamCmd"
    "description"        "New description."
    "changenote"        "Initial Release."
}
"""

with Path.open(cao.manifest_file_path, "w") as manifest_file_object:
    manifest_file_object.write(manifest_content)

if cao.debug_level in ["INFO", "DEBUG"]:
    print("Home contents:", list(home_dir_path.iterdir()))
    print("Steam home contents:", list(steam_home_dir_path.iterdir()))
    print(".steam/steam contents:", list((home_dir_path / ".steam/steam").iterdir()))
    print(".steam/root contents:", list((home_dir_path / ".steam/root").iterdir()))

    print("- Manifest: -")
    print(manifest_content)

### Login ###
# write the login cache file to make login work
(steam_home_dir_path / "config").mkdir(exist_ok=True)
decoded_config_vdf = base64.b64decode(config_vdf_contents)
config_file_path = steam_home_dir_path / "config" / "config.vdf"
with Path.open(config_file_path, "wb") as config_file_object:
    config_file_object.write(decoded_config_vdf)
config_file_path.chmod(0o777)

if cao.debug_level in ["INFO", "DEBUG"]:
    print(f"{config_file_path=}")
    print("Steam/config contents:", list((steam_home_dir_path / "config").iterdir()))


def steamcmd_run(command: str, timeout_time: int = 60) -> int:
    """
    Function to run steamcmd

    Only exists to avoid having to retype error handling twice. That's it.

    As Ruff reports, the subprocess methods here are open to shell injection,
    and by manipulating paths you could in theory execute arbitrary shell commands.
    On the github runner which already allows arbitrary shell commands with untrusted input.

    For the places this script is meant to be run, with a full ubuntu VM, shell access, and a Python script,
    you can already do pretty much whatever you want. A contributor to the repo could use the commands/scripts to print out
    the build account credentials... but they could also just look in the secrets tab on GitHub for that.
    So once again, DO NOT USE YOUR OWN STEAM ACCOUNT FOR THIS ACTION.
    """
    try:
        output = subprocess.run(args=command, shell=True, check=True, timeout=timeout_time)  # noqa: S602
        # steamcmd is weird. it uses + instead of - for arguments, and won't work with subprocess without direct shell access.
        # Yes I've tested it, on the actual github runners.
        print(output)

    except subprocess.TimeoutExpired as err:
        print(f"Error: {err}")
        print("Cached credentials likely invalid, in which case steamcmd falls back to interactive mode, breaking control flow")
        print(output)
        msg = "Timed out, cached credentials likely invalid, this makes steamcmd fall back to interactive mode\
              and break control flow"
        raise subprocess.CalledProcessError(returncode=2, cmd=command, output=msg, stderr=msg) from err

    except subprocess.CalledProcessError as err:
        # In case of error, output logs
        print("Errors during upload:")
        print(err)

        log_dir_path = steam_home_dir_path / "logs"
        log_command = ["ls", "-Ralph", log_dir_path]
        output = subprocess.run(args=log_command, check=False)  # noqa: S603 see function docstring
        print(output)

        if log_dir_path.is_dir():
            for log_filename in log_dir_path.iterdir():
                log_file_path = log_dir_path / log_filename
                with Path.open(log_file_path) as f:
                    print(f"######## {log_filename}")
                    print(f.read())

        # NOTE: Steamcmd via subprocess raising error code 5 seems to be login expired
        # maybe figure out how to parse/pass this properly to raise a "login expired" error specifically
        msg = "Stemcmd failed during upload"
        raise subprocess.CalledProcessError(returncode=3, cmd=command, output=msg, stderr=msg) from err

    # no raised errors
    else:
        return output.returncode


print("Testing login")
login_command = f'steamcmd +login "{steam_username}" +quit'
retcode = steamcmd_run(login_command, timeout_time)

### Upload item ###
upload_command = f'steamcmd +login "{steam_username}" +workshop_build_item "{cao.manifest_file_path}" +quit'
retcode = steamcmd_run(upload_command, timeout_time)

# Output the manifest path
# uses github upload artifact to upload the manifest file for inspection
github_output = get_env_variable("GITHUB_OUTPUT", None, debug_level=cao.debug_level)
if github_output:
    with Path.open(Path(github_output), "a") as gh_output_file:
        gh_output_file.write(f"manifest_path={cao.manifest_file_path}\n")
else:
    msg = f"Error while writing manifest path to github output, env variable 'GITHUB_OUTPUT' was: {github_output}"
    raise ValueError(msg)
