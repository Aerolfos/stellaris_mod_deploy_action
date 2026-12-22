# Expected mod folder structure
TL;DR: Nest the mod files such that you get `Stellaris/mod/mod_name/mod_name/common/`. This [mod template repository](https://github.com/Aerolfos/aero_mod_template) is an example. Matching the files in the example exactly is not necessary.

## Explanation
Why do this? Mainly, because version controlling your mod and making it a git repository ([not the same as GitHub](https://git-scm.com/book/ms/v2/Getting-Started-About-Version-Control)) will put a `.git` folder with associated files along with your mod files. The workshop/paradox launcher will push these to all users, which is unnecessary, can add a lot of file size, and *might* even leak some information you don't necessarily want to leak like developer e-mails.

The last point is an extremely minor consideration, though. The more relevant concern is filesize, for example the [gigastructures](https://github.com/Pouchkinn-s-Gigastructures/Gigastructures/) `.git` folder is over a gigabyte in size.

One solution is to simply manually prune any unnecessary files before releasing a mod update to the workshop. One of the more practical ways to do this is to keep a code development version of the mod somewhere outside of the Stellaris mod folder, and copy over code files (and only code files) to a "release candidate" copy of the mod in the `Stellaris/mod` folder, where it can be tested in-game and released to the workshop. The obvious drawback is needing to make a manual copy every time you make a code change before it shows up in-game, and before a release can be made. Not very practical for iteration and bug-searching/fixing.

Turns out, the [`modname.mod` file](https://stellaris.paradoxwikis.com/Modding#File_and_folder_structure) path argument supports nesting folders, so that instead of the default `path="mod/MyStellarisMod"` one can use `path="mod/MyStellarisMod/MyStellarisMod"`. Files inside the first level folder will be ignored, so only game files from the second level down apply. The mod will function the same as a non-nested mod, and will even be uploaded to the workshop without the intermediary folder, turning it into a classic `path="mod/MyStellarisMod` mod for the users only. Much more convenient for both user and developer.

By doing the nesting, you now also have a natural place to place any dev-only files. Anyone cloning the repository will get the dev files, users will not.

This is very convenient for keeping files like a layers-included version of your thumbnail (`.psd` or `.xcf` for example), a text-file version of the workshop description (these have an annoying tendency to get wiped by the Paradox launcher), a `README.md` which documents the repository on GitHub or GitLab or similar, or even workflows and CI/CD related infrastructure.

Personally I've switched all my mods over to this format, and created a [template repository](https://github.com/Aerolfos/aero_mod_template) for making new mods. This also serves as a reminder to myself of all the various extra files that are useful to have along with a mod project.

## Automation
Another advantage is that given the clean separation between the development version and "actual" mod, it is now much simpler to automate mod releases. Personally, I wanted to make GitHub releases alongside workshop updates[^1], since this means a downloadable version exists for users that are *not* on Steam, and thus can't access the Steam Workshop. GOG, for example.

[^1]: What about Paradox Mods? Every time I've uploaded a mod there, the launcher/website integration breaks and I stop being able to update the mod from the launcher. You can make a new mod, and then after a few updates that one will stop updating too. Sorry Paradox, but GitHub is easier.

However, I did not want to manually go through the GitHub GUI/process in addition to the Paradox Launcher for every update. Since GitHub has an actual API (and Actions), this process can be automated. And that's why the [stellaris_mod_deploy_action](https://github.com/Aerolfos/stellaris_mod_deploy_action) exists.

### Note about descriptors and Irony Mod Manager
As you might know, the `modname.mod` and `descriptor.mod` file are separate. The `modname.mod` lives in your `Stellaris/mod` folder, alongside any mod folders. Meanwhile `descriptor.mod` exists in the actual mod files, inside the mod folder. When downloading from the workshop the Paradox launcher will automatically generate `modname.mod` files *based on the `descriptor.mod`* that was uploaded. These are all the `ugc_1121692237.mod`[^2] files you might see in the `Stellaris/mod` folder.

[^2]: UGC means "user generated content" and is used by Valve in their documentation for Steam Workshop content, the number is the mod ID, found in the link. See [this page about mod IDs][modidlink] for more details.

So, the `modname.mod` only really matters for local mods, and the in-project descriptor should be the true source of mod metadata. [Irony Mod Manager](https://bcssov.github.io/IronyModManager/) makes this explicit, since it auto-generates `modname.mod` files based on the descriptor. For development, it is thus easiest to only worry about the version controlled `descriptor.mod`, and use Irony to manage mods.

This does mean that zipping up and copying the project before sending to someone will have the wrong path in the generated `modname.mod`, since it is based on the descriptor. That is why the deployment tool changes this path before release.

With some automation, there is no need to worry about the difference. Developers can clone a git repo and use Irony, and users download an automatically prepared release or use the workshop.

> [!NOTE]
> Takeaway: Just ignore the `modname.mod` file.

## Notes about changing mod structure
You can do this pretty simply in a git commit. But it will break other branches.

[modidlink]: <../General%20Stellaris%20mod%20support/mod_file_locations.md#mod-id-numbers-explanation>
