# Kestrel 2.0

Kestrel is a mod shelf for rooted Android and Quest headsets, plus the catalog it reads from. This repository holds the launcher UI (`app/`), the catalog website (`index.html`), the Android app (`android/`), the catalog (`games.json`) and the upload tools.

Kestrel 2.0 is a full look-and-flow remake. It does not use the old launcher layout or screens.

## What changed in 2.0

- **New look:** a warm paper-and-ember theme. Serif headlines (Georgia), cream text on dark umber, chunky letterpress buttons, dashed "ticket" chips, paper "polaroid" frames for covers and a warm hatch background. No navy/cyan glass panels, no cold glow.
- **New navigation:** one bottom cream dock with three tabs: **Home**, **Games**, **System**. There is no left rail and no old-style top bar; one slim brand row holds the name and the Root chip.
- **New flow:** the app opens straight on the shelf.
  - Home: a spotlight card for the picked game and an "On the shelf" grid with search and All / Installed / Updates filters.
  - Games: the full catalog grid with search and filters.
  - Game stage: framed cover, serif title, meta tickets, the Launch / Stop button, **Pack files** as cards and **Editions** as ticket cards with a Select button.
  - System: Superuser, Catalog, Device and Kestrel panels.
- **No welcome gate, no boot screen.** There is no "Launch" start screen and no step-by-step boot animation.
- **Root is asked when it is needed:** pressing Launch on a game opens a paper side sheet from the right ("Let Kestrel in?"). The same sheet shows the waiting, refused (Open manager / Try again / Close) and error states (stuck, missing files, bad pack, failed). The root chip in the top-right shows Root on / Root off; it updates when you come back from another app.
- **New icon:** cream-and-ember K-wing on a warm umber background.
- **Same bridge and pack protocol:** the page still talks to `window.KestrelNative` (`info`, `requestRoot`, `openManager`, `checkRoot`, `task`, `stop`) and packs still report with `armed` / `starting` / `injection` then `injection ok` / `injected`. Existing packs keep working.
- **Same package:** `com.kestrel.loader`, version 2.0.0 (versionCode 2).

## Repository and setup

This repository is live at https://github.com/CKestral/Kestral (branch `main`). It holds the complete Kestrel 2.0 files: the launcher UI (`app/`), the website (`index.html`), the catalog (`games.json`, `games/`), the Android project (`android/`), the upload worker (`worker/`), the GitHub Actions build and the screenshots.

- `app/config.js` points at `CKestral/Kestral`, so the app and the local preview read the catalog from `https://raw.githubusercontent.com/CKestral/Kestral/main/games.json`.
- Do not rename `games.json` or move files in `games/`. The launcher reads them, and `tools/add_game.py` and the upload page write to them.
- `worker/wrangler.toml` also points at `CKestral/Kestral`.

Done on GitHub:

- **GitHub Pages is on.** The website is live at https://ckestral.github.io/Kestral/ and reads the catalog from `games.json` in this repository.
- **The app build is published.** Release `app-v2.0.0` holds `kestrel-2.0.0.apk` (SHA-256 `8f0c09f9d50f378d30eca4fcfc665043ceda9c8404bfa4a4ac0cd0ef89ed91e9`), and `games.json` lists it under `app`, so the website shows "Download the app v2.0.0". Install it on the headset with `adb install`, or copy the APK to the headset.
- **All mod zips live here.** Every game version in `games.json` points at a release in this repository: `gorilla-tag-v1.0.3`, `gorilla-tag-v1.0.1`, `gorilla-tag-v1.0.0`, `lethal-ape-v1.0.0`, `animal-company-v1.0.4`, `animal-company-v1.0.3`, `animal-company-v1.0.2`. The catalog no longer links to any other repository.

Still to do once (optional):

- **Upload page:** the worker in `worker/` needs a free Cloudflare account; see "Upload page" below. Without it, add mods with `tools/add_game.py`.

To ship a new app build: bump the version in `android/app/build.gradle`, `app/config.js`, `../kestrelapk/src/assets/app/config.js` and `../kestrelapk/src/AndroidManifest.xml` (`versionName` and `versionCode`), rebuild with `bash kestrelapk/build.sh`, then publish the APK on the upload page (**App update** tab) and push. Pushing a tag like `v2.0.0` also attaches the GitHub Actions build to a release, but that build uses the CI debug key and does not update the catalog by itself.

The built APK on this PC is `../kestrelapk/apk/kestrel.apk`. The folder `../kestrelapk/` holds the APK build: Java sources, `build.sh`, its own `config.js` and the keystore. Git ignores `*.apk`, so the APK is not in this repository; it lives on the GitHub Release.

The APK reads the catalog repo from `../kestrelapk/src/assets/app/config.js` (currently `CKestral/Kestral`). To change it, edit that file and run `bash kestrelapk/build.sh`. Editing `app/config.js` in this repository changes the website and the local preview, not the APK.

GitHub Pages serves `index.html` and `app/` from the repository root, and the app reads `games.json` from `raw.githubusercontent.com/CKestral/Kestral/main`.

## Mod packs in this repository

All seven mod packs are release assets in this repository, and `games.json` links only to `CKestral/Kestral`:

| Release tag | Asset | Pack |
| --- | --- | --- |
| `gorilla-tag-v1.0.3`, `gorilla-tag-v1.0.1`, `gorilla-tag-v1.0.0` | `mods-<version>.zip` | Gorilla Tag (`SeralythRootMenu`, `ii-menu-quest-tag-android`) |
| `lethal-ape-v1.0.0` | `mods-1.0.0.zip` | Lethal Ape (`LethalApeRootMenu`) |
| `animal-company-v1.0.4`, `animal-company-v1.0.3`, `animal-company-v1.0.2` | `mods-<version>.zip` | Animal Company (`Bu1qRootMenu`) |

The Animal Company packs use the bu1q names everywhere: the folder is `Bu1qRootMenu`, the injector is `libs/bu1q_injector` and the payload is `libs/libbu1q.so`. The payload text strings (SONAME, banner, source paths, credit text) and `run.sh` use the new names too, and the catalog description, notes and file list match. The sizes and SHA-256 values in `games.json` are from the new zips. The Lethal Ape pack's root menu credit now reads `Kestrel`; the Gorilla Tag zips are unchanged. The folder `../bu1q_pack/` on this PC holds the same bu1q 1.0.4 pack and the full change list.

The upload page never overwrites a published version number, and the `removed` list in `games.json` still blocks the deleted version numbers.

## Price: $5

The website can sell the Kestrel app as a one-time $5 purchase through Polar (polar.sh; a payment service that handles checkout, sales tax and receipts, and sends the buyer a download link). `app/config.js` holds the price and the checkout link:

```js
price: 5,
buyUrl: ""
```

- **While `buyUrl` is empty**, the website shows the free "Download the app" button (this is also what the current screenshots show).
- **After `buyUrl` is set**, the hero button reads "Buy Kestrel - $5" and the app card shows "Buy v2.0.0 - $5" with a "One-time $5" ticket; the free APK link is no longer on the page. Buyers pay on Polar, get the APK from the File Downloads benefit and get a receipt by email; after payment they land on `https://ckestral.github.io/Kestral/?bought=1#app`, which shows a thank-you note.

To turn it on:

1. Make a Polar account, then **Catalog > Products > New**: one-time product "Kestrel" at **$5**.
2. Add a **File Downloads** benefit and upload `kestrelapk/apk/kestrel.apk` (the signed 2.0.0 build).
3. **Catalog > Checkout Links > New**: pick the product, set the Success URL to `https://ckestral.github.io/Kestral/?bought=1#app`, create the link and copy it (`https://buy.polar.sh/polar_cl_...`).
4. Put that link in `app/config.js` as `buyUrl` and push. The live pages update in about a minute. Run `python preview.py --shots` if you want the website screenshot to show the paid button.

Notes:

- The $5 is for the Kestrel app only. The mod packs are free mods made by other authors and stay free.
- A static GitHub Pages site cannot hide a public GitHub Release asset. The release URL stays public, so the buy button is the storefront and not a lock. Real enforcement needs a license key check before the app is delivered.
- Read Polar's acceptable use policy before you publish the product.

## See it

```
python preview.py            # the launcher, in a 1280x720 landscape window
python preview.py --site     # the catalog website
python preview.py --shots    # save a PNG of every screen into screenshots/
```

Only Python 3 and Edge or Chrome are needed.

The screenshots in `screenshots/` were made with `python preview.py --shots`; the catalog tile shows `github.com/CKestral/Kestral`. The preview uses `?shot=1`, which turns off the entrance animations so the pictures are the same every time. The website screenshots show the free download button until `buyUrl` is set; run `python preview.py --shots` again after that.

Flow: **Open** -> shelf -> pick a game -> **Launch** -> root side sheet -> install and run.
In the preview the root sheet is a stand-in for your root manager's own dialog.

## Layout

| Path | What it is |
| --- | --- |
| `app/` | The launcher UI. The APK shows this in a full-screen landscape WebView. Files: `index.html`, `styles.css`, `app.js`, `native.js`, `config.js`, `icon.png`. |
| `app/config.js` | Name, tagline, loader version, catalog repository, price (`price`) and Polar checkout link (`buyUrl`). |
| `games.json` | The catalog: every game and every mod version. |
| `games/<id>/` | Each game's cover picture. The mod zips are release assets, not files in git. |
| `index.html` | The website. Works as-is on GitHub Pages. |
| `worker/` | The private upload page. Only your IP address can open it. |
| `tools/add_game.py` | Adds a game or a new mod version from the command line instead. |
| `screenshots/` | PNG of each screen: `1-home`, `2-games`, `3-game`, `4-editions`, `5-launching`, `6-root`, `7-root-refused`, `8-system`, `9-website` from `preview.py --shots`, plus `10-upload.png` from the upload page. The website uses `1-home.png`. |
| `.github/workflows/android.yml` | GitHub Actions workflow that builds `kestrel.apk`. |

## What a mod pack is

A pack is a `.zip` that contains a `run.sh` (at the top, or inside one folder). To start a game the launcher downloads the zip, checks its sha256, extracts it and runs `su -c "sh <folder>/run.sh"`. The script does the rest: it stages its own files, starts the game and reports when it is loaded. The catalog records where `run.sh` is as `entry`.

## Add a game or a new version

```
python tools/add_game.py my-game --name "My Game" --version 1.0.0 --zip path/to/mods.zip --cover path/to/picture.png --package com.studio.mygame --desc "One line." --note "First release"
python tools/add_game.py my-game --version 1.1.0 --zip path/to/mods.zip --note "What changed"
```

Then commit and push. Old versions stay listed, so Kestrel and the website can roll back to them, and a published version is never overwritten. To remove one, use the upload page's **Delete mods** tab.

## Upload page (only your IP)

GitHub Pages is a plain file host: it cannot check who is visiting, and anything in its pages is readable by everyone. So the upload page is a small Cloudflare Worker in `worker/`. It checks the visitor's address on the server. Everyone else gets a 404, and your address is stored as a Worker secret, never in a page or in this repository.

The page has three tabs:

- **Mod** - the game name, the app package (`com.`), a description, the icon and the mods `.zip`, plus a version number. The zip becomes a GitHub Release asset and `games.json` is updated for you.
- **App update** - a built `.apk` plus a version number and notes. The APK becomes a Release asset (`kestrel-<version>.apk`) too, and its version is recorded in `games.json` under `app`. The website's "Download the app" button then points at it, with full version history, so you can ship a new Kestrel build without touching git.
- **Delete mods** - every published mod with its versions. Delete one version, or a whole mod. It comes out of `games.json` first, then its release, zip and icon are deleted from GitHub. This cannot be undone from the page. Copies already installed on a headset are not touched, and app updates are not listed here.

The website shows a change about a minute later, and the launcher within about five. Versions are never overwritten, and a deleted version number cannot be used again (`removed` in `games.json` keeps them): the launcher only compares numbers, so a headset with the old one would never fetch the new one.

One-time setup (free Cloudflare account needed):

1. `cd worker` then `npx wrangler deploy`. It prints your upload address. `wrangler.toml` already points at `CKestral/Kestral`.
2. Open that address. It shows the IP you are visiting from.
3. `npx wrangler secret put ALLOWED_IPS` and paste that IP.
4. On GitHub: Settings > Developer settings > Fine-grained tokens. Create one for this repository only with **Contents: Read and write**.
5. `npx wrangler secret put GITHUB_TOKEN` and paste the token.

Limits: uploads up to 100 MB. If your internet provider changes your IP, repeat step 4. Anyone on your own network shares your IP and can open the page too.

After changing the Worker (`worker/worker.js`), run `cd worker` then `npx wrangler deploy` again to publish it. Secrets you already set stay in place.

Note on app updates: for one APK to install over another on the device, both must be signed with the same key. The CI build signs with the debug key, which can differ per runner, so a device may ask you to uninstall first. For seamless updates, build with a fixed signing key.

## Where it lives

- Repository: https://github.com/CKestral/Kestral
- Website: https://ckestral.github.io/Kestral/
- App release: https://github.com/CKestral/Kestral/releases/tag/app-v2.0.0
- Mod releases: https://github.com/CKestral/Kestral/releases
- App build folder on this PC: `../kestrelapk/` (not in git)

## The Android app

`android/` is the app, package `com.kestrel.loader` (label **Kestrel**), version 2.0.0. It is a fullscreen landscape WebView that serves the shared UI from `app/` and adds a backend in `android/app/src/main/java/com/kestrel/loader/` that does the real device steps:

- `DeckActivity` - the WebView, its asset server and the fullscreen flags.
- `PackBridge` - the JavaScript bridge, exposed to the page as `KestrelNative`.
- `RootShell` - finds the root manager, runs `su` and cleans up processes.
- `PackTasks` - download, sha256 check, unzip, `su -c "sh run.sh"` and wait for the mods.
- `PackJob` - the state of one pack task.

The page talks to the bridge through `app/native.js` (`window.KestrelBridge`) and gets answers in `window.__ksResolve`. A pack is started when `run.sh` prints `armed`, `starting` or `injection`, and is ready when it prints `injection ok` or `injected`. The app needs a rooted device with a root manager (Magisk / KernelSU / SukiSU).

Build it two ways:

- **On GitHub (no tools needed):** the workflow in `.github/workflows/android.yml` builds `kestrel.apk` on every push (Actions tab > latest run > Artifacts). Push a tag like `v2.0.0` and it also attaches the APK to a Release.
- **Locally:** needs the Android SDK and a Java 17 runtime.
  ```
  cd android
  ./gradlew :app:assembleDebug
  ```
  The APK lands at `android/app/build/outputs/apk/debug/app-debug.apk`. Copy it to the headset and install it (allow installing from unknown sources).

A release made by a tag only holds the APK file. To list a build on the website, publish it with the upload page (**App update** tab) so `games.json` gets the version.

The app reads the catalog from the GitHub repository in `app/config.js`, the same as the website, so a mod pushed through the upload page shows up in the app with no rebuild.
