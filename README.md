# Hanoch

A Half-Life 2 singleplayer mod. Frank Cain, a citizen of the Combine city of Hanoch.

## Layout

- `sp/src/` - game code (C++), based on [Mapbase](https://github.com/mapbase-source/source-sdk-2013) (upstream commit `aa8ea106951985ecd578dc781718e4858389b077`), which is built on Valve's Source SDK 2013 Singleplayer.
- `sp/game/hanoch/` - the mod folder that goes into `steamapps/sourcemods/hanoch/`.
- `.github/workflows/build-hanoch.yml` - builds `client.dll` and `server.dll` on Windows for every push to `main`.

## First-time setup

This repository holds only Hanoch's own files at first. Double-click `setup-mapbase.bat` once: it downloads the pinned Mapbase version and fills in the rest of the Source SDK code without touching Hanoch's files. Then commit everything.

## Test map

`mapsrc/hanoch_scanner_test.vmf` is a small room with three citizens (IDs 1 to 3). Open it in Hammer++, compile it (F9) into `sp/game/hanoch/maps/`, then in game open the console and type `map hanoch_scanner_test`. Left-click with the scanner on a citizen to read their ID.

Citizen IDs are set in Hammer on any NPC with the keyvalue `ResponseContext` = `citizenid:<number>`.

## Getting a build

1. Open the repository's **Actions** tab, pick the latest green **Build Hanoch** run.
2. Download the **hanoch-mod** artifact and unzip it into `...\Steam\steamapps\sourcemods\hanoch\`.
3. Make sure **Source SDK Base 2013 Singleplayer** is installed in Steam (Library, Tools), and Half-Life 2 plus Episode Two are owned and installed.
4. Restart Steam and launch **Hanoch**.

## Building locally (optional)

Visual Studio 2022 with the "Desktop development with C++" workload. Then follow the steps in the workflow file.

## License

Code is under the Source SDK license (see `LICENSE`) with Mapbase's credits in `README` and `thirdpartylegalnotices.txt`.
