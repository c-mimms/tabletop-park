# Tabletop Park

RollerCoaster Tycoon as a 3D park on your table, in mixed reality on a Quest 3 or 3S. You see your room, and the park
stands in it. Walk around it, lean in, build rides and open the gates. The headset runs it alone.

The game underneath is [OpenRCT2](https://openrct2.io). This project adds the 3D shapes, the drawing and the headset app.

**You need your own copies of the games.** Nothing here contains their art, sound or parks. The app reads them from the
copy you own.

## What it looks like

Recorded on the headset.

**The park at table size**

https://github.com/user-attachments/assets/2aa796b8-2ef1-4484-9340-8537f6ab4c18

<table>
<tr>
<td width="50%">

**A wooden coaster up close**

https://github.com/user-attachments/assets/e0b56acf-d91b-4875-a691-0e878f346f70

</td>
<td width="50%">

**Drawing a path, with the ground hidden**

https://github.com/user-attachments/assets/66bcfe52-0049-4964-b7af-0e3d41f6ba26

</td>
</tr>
<tr>
<td width="50%">

**Building a log flume**

https://github.com/user-attachments/assets/3769cc8e-c019-4662-bec6-777b4fd3b268

</td>
<td width="50%">

**Down at guest level**

https://github.com/user-attachments/assets/ce5d2a50-53ea-4e85-97fd-8832c788f63c

</td>
</tr>
</table>

## Install

You need a Mac, a USB cable that carries data, and an installed copy of RollerCoaster Tycoon 2. RollerCoaster Tycoon 1 is
optional and adds its parks and many of its rides.

1. Download `tabletop-park.zip` from the [latest release](../../releases/latest) and unpack it. The green Code button
   gives you the source, not the app.
2. Turn on developer mode for your headset. [The setup guide](setup/README.txt) says how.
3. Connect the headset to the Mac.
4. Open Terminal, type `zsh` and a space, drag `setup.sh` from the unpacked folder into the window, and press Return.

The setup finds your games or asks where they are, installs the app, copies the files and checks each one. Run it again
to update. It keeps your saved parks.

There is no setup for Windows yet.

The setup guide also lists the controls.

## State

This is a hobby project. Most of the first game's early rides, stalls and scenery have hand-made shapes. Objects without
one are drawn from the original flat pictures. Expect rough edges on loops, some steep track and unusual scenery.

## Build it yourself

You need a Mac with an Apple chip, [Homebrew](https://brew.sh), and the Android SDK with platform 35 and build tools
35.0.0, both of which Android Studio can install.

```bash
brew install cmake ninja openjdk@17 nlohmann-json sdl2-compat
```

Fetch OpenRCT2, zstd, the Android NDK and the OpenXR loader (about 900 MB to download, 4 GB on disk):

```bash
zsh quest/fetch.sh
```

Build `out/tabletop-park.apk`:

```bash
zsh quest/build.sh
```

To install your build, copy it over the one in the unpacked release, then run `setup.sh` from there. A build of your own
has its own signing key, so remove the released app from the headset first. That also removes its saved parks.

| Folder | What it holds |
|---|---|
| `engine` | OpenRCT2 without its own window, and the code that turns a park into 3D |
| `quest` | The headset app |
| `shapes`, `rigs` | The hand-made shapes. [How to make one](shapes/README.md) |
| `tools` | Python tools that compile shapes and fit them to the game's pictures |
| `setup` | The setup for players, and the script that packs a release |

## Similar efforts

Other people are bringing 3D to these games. This project does not use their code.

- [CS3D Renderer](https://github.com/Vision-Mods/CS3D-Renderer): places the original sprites of OpenRCT2 and OpenLoco in 3D, with VR announced as coming soon.
- [RCT23D](https://github.com/Fabiusmaia/RCT23D): an experimental 3D rendering mode for OpenRCT2.

I knew about RCT23D when I started. I did not know about CS3D Renderer until I was getting ready to share this.

## Licence

GNU General Public License, version 3, the same as OpenRCT2. See [LICENSE](LICENSE). RollerCoaster Tycoon belongs to its
owners, who have no part in this project.
