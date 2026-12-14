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
"""
Support for override functionality in script

Used for example to allow user to override what is written to `descriptor.mod` file or override regex search patterns
"""

from pathlib import Path
from typing import overload

from methods.input_methods import parse_descriptor_to_dict


class OverrideClass:
    """Class to set up and support user overriding parameters/filenames/search patterns, etc."""

    def __init__(self, mod_github_folder_path: Path, debug_level: str = "INFO") -> None:
        """Fetch all user-specified overrides from a file `OVERRIDE.txt`"""
        # file for potential overrides
        # makes no sense to change name, filename MUST be this
        override_file_name = "OVERRIDE.txt"
        # file must be provided by user, must thus be with user's github repo
        override_file_path = mod_github_folder_path / override_file_name

        # if there are overrides, we parse them - use same structure as a paradox descriptor because we have the parser already
        self.overrides_enabled: bool = False
        """Class instance top-level setting, whether overrides were found"""

        self.override_dict: dict[str, str | list[str]] = {}
        """Output dict from the overrides parsing, contains all current override values for this class instance

        Creating this dict double dips on the parser, so that users can use the descriptor.mod format for overrides.
        The possible keys are in `.github/overrideable_parameters.json`.
        """

        if override_file_path.exists():
            self.overrides_enabled = True
            # reuse descriptor.mod format
            self.override_dict = parse_descriptor_to_dict(  # ty: ignore[invalid-assignment]
                override_file_path,
                debug_level=debug_level,
            )

        self.overriden_params: dict[str, bool] = {}
        """
        Book-keeping dict of parameter names and whether they were overriden or not.

        This will correspond to all overrides that were tried *outside* of the class by surrounding script.
        """

        if debug_level == "DEBUG":
            print("- Overrides: -")
            print(f"Override setting: {self.overrides_enabled}")
            if self.overrides_enabled:
                for key, item in self.override_dict.items():
                    print(f"{key}: {item}")
            else:
                print("No overrides")

    @overload
    def get_parameter(self, parameter_name: str, parameter_default: str) -> str: ...
    @overload
    def get_parameter(self, parameter_name: str, parameter_default: list) -> list: ...
    @overload
    def get_parameter(self, parameter_name: str, parameter_default: bool) -> bool: ...  # noqa: FBT001 we want bool overload
    @overload
    def get_parameter(self, parameter_name: str, parameter_default: Path) -> Path: ...
    @overload
    def get_parameter(self, parameter_name: str, parameter_default: None) -> str | None: ...

    def get_parameter(self, parameter_name: str, parameter_default):
        """
        Check if parameter has an override and return, otherwise return specified fallback value

        skip entirely if no overrides

        uses overload system to specify types of values
        """
        if not self.overrides_enabled:
            self.overriden_params[parameter_name] = False
            return parameter_default
        else:
            try:
                # error handling included, dict indexing will work
                parameter: str | list[str] = self.override_dict[f"{parameter_name}_override"]
                self.overriden_params[parameter_name] = True
                # convert str read in from file to appropriate python type based on what the default param is supplied as
                # must supply python compatible values in file or conversion fails, which is as expected
                if isinstance(parameter_default, list):
                    parameter: list[str] = list(parameter)
                elif isinstance(parameter_default, bool):
                    parameter: bool = bool(parameter)
                elif isinstance(parameter_default, Path):
                    if isinstance(parameter, list):
                        msg = (
                            f"Tried to use default {parameter_default} of type `Path` with parameter {parameter} of type `list`"
                        )
                        raise TypeError(msg)

                    parameter: Path = Path(parameter)
                # if None do nothing
            except KeyError:
                self.overriden_params[parameter_name] = False
                parameter: str | list[str] | bool = parameter_default

            return parameter
