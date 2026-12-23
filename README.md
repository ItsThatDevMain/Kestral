# Kestrel

Kestrel is a mod deck for rooted Android and Quest headsets, plus the catalog it reads from. This repository holds the launcher UI (`app/`), the catalog website (`index.html`), the Android app (`android/`), the catalog (`games.json`) and the upload tools. It is a renamed and restyled build of Kernel Launcher 0.3.0: new name, new package `com.kestrel.loader`, new icon, new UI and new Android code.

## First-time setup

1. Make a GitHub repository called `kestrel-launcher` and push this folder to branch `main`.
2. Open `app/config.js` and replace `YOUR_GITHUB_USER` with your GitHub user name. The app reads the catalog from `https://raw.githubusercontent.com/<user>/kestrel-launcher/main/games.json`.
3. Turn on GitHub Pages: Settings > Pages > Deploy from a branch > `main` / root. The website is then `https://<user>.github.io/kestrel-launcher/`.
4. If you want the upload page, set the same repository name in `worker/wrangler.toml` (see below).
5. Build the APK (see "The Android app"). To put it on the website, publish it on the upload page's **App update** tab: the page uploads it as a release asset and writes the version into `games.json`. A tag build (like `v1.0.0`) attaches `kestrel.apk` to a release, but it does not update the catalog by itself.

The games already in `games.json` came from the original Kernel Launcher catalog. Their mod zip links point at the original repository's Releases, so they keep working. New mods you upload go to your own repository.

## Moving the existing mods

To host an existing mod's zip in your own repository, pick one way:

- Publish the zip again with the upload page or `tools/add_game.py` under a new version number (for example `1.0.4`). That uploads it to your Releases and updates `games.json`.
- Or make a release on your repository with the same tag and asset name (for example tag `gorilla-tag-v1.0.3`, asset `mods-1.0.3.zip`), upload the same zip, then replace `stripesvr/kernel-launcher` with your `owner/repo` in the `zip` links in `games.json`.

The upload page never overwrites a published version number, and the `removed` list in `games.json` still blocks the deleted version numbers.

## See it

```
python preview.py            # the launcher, in a 1280x720 landscape window
python preview.py --site     # the catalog website
python preview.py --shots    # save a PNG of every screen into screenshots/
```

Only Python 3 and Edge or Chrome are needed.

The screenshots in `screenshots/` were made in local preview, so the catalog tile shows "Local preview". Run `python preview.py --shots` after step 2 to refresh them with your repository name.

Flow: **Launch** -> superuser request -> boot sequence -> library -> **Start**.
In the preview the superuser prompt is a stand-in for your root manager's own dialog.

## Layout

| Path | What it is |
| --- | --- |
| `app/` | The launcher UI. The APK shows this in a full-screen landscape WebView. Files: `index.html`, `styles.css`, `app.js`, `native.js`, `config.js`, `icon.png`. |
| `app/config.js` | Name, loader version and the GitHub repository to read the catalog from. |
| `games.json` | The catalog: every game and every mod version. |
| `games/<id>/` | Each game's cover picture and `mods-<version>.zip` files. |
| `index.html` | The website. Works as-is on GitHub Pages. |
| `worker/` | The private upload page. Only your IP address can open it. |
| `tools/add_game.py` | Adds a game or a new mod version from the command line instead. |
| `screenshots/` | PNG of each screen: 1–8 from `preview.py --shots`, plus `9-upload.png` from the upload page. The website uses `4-library.png`. |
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

- **Mod** — the game name, the app package (`com.…`), a description, the icon and the mods `.zip`, plus a version number. The zip becomes a GitHub Release asset and `games.json` is updated for you.
- **App update** — a built `.apk` plus a version number and notes. The APK becomes a Release asset (`kestrel-<version>.apk`) too, and its version is recorded in `games.json` under `app`. The website's "Download the app" button then points at it, with full version history, so you can ship a new Kestrel build without touching git.
- **Delete mods** — every published mod with its versions. Delete one version, or a whole mod. It comes out of `games.json` first, then its release, zip and icon are deleted from GitHub. This cannot be undone from the page. Copies already installed on a headset are not touched, and app updates are not listed here.

The website shows a change about a minute later, and the launcher within about five. Versions are never overwritten, and a deleted version number cannot be used again (`removed` in `games.json` keeps them): the launcher only compares numbers, so a headset with the old one would never fetch the new one.

One-time setup (free Cloudflare account needed):

1. In `worker/wrangler.toml`, replace `YOUR_GITHUB_USER` in `REPO` with your repository.
2. `cd worker` then `npx wrangler deploy`. It prints your upload address.
3. Open that address. It shows the IP you are visiting from.
4. `npx wrangler secret put ALLOWED_IPS` and paste that IP.
5. On GitHub: Settings > Developer settings > Fine-grained tokens. Create one for this repository only with **Contents: Read and write**.
6. `npx wrangler secret put GITHUB_TOKEN` and paste the token.

Limits: uploads up to 100 MB. If your internet provider changes your IP, repeat step 4. Anyone on your own network shares your IP and can open the page too.

After changing the Worker (`worker/worker.js`), run `cd worker` then `npx wrangler deploy` again to publish it. Secrets you already set stay in place.

Note on app updates: for one APK to install over another on the device, both must be signed with the same key. The CI build signs with the debug key, which can differ per runner, so a device may ask you to uninstall first. For seamless updates, build with a fixed signing key.

## Where it lives

- Repository: https://github.com/YOUR_GITHUB_USER/kestrel-launcher
- Website: https://YOUR_GITHUB_USER.github.io/kestrel-launcher/

Replace `YOUR_GITHUB_USER` with your GitHub user name.

## The Android app

`android/` is the app, package `com.kestrel.loader` (label **Kestrel**). It is a fullscreen landscape WebView that serves the shared UI from `app/` and adds a backend in `android/app/src/main/java/com/kestrel/loader/` that does the real device steps:

- `DeckActivity` — the WebView, its asset server and the fullscreen flags.
- `PackBridge` — the JavaScript bridge, exposed to the page as `KestrelNative`.
- `RootShell` — finds the root manager, runs `su` and cleans up processes.
- `PackTasks` — download, sha256 check, unzip, `su -c "sh run.sh"` and wait for the mods.
- `PackJob` — the state of one pack task.

The page talks to the bridge through `app/native.js` (`window.KestrelBridge`) and gets answers in `window.__ksResolve`. A pack is started when `run.sh` prints `armed`, `starting` or `injection`, and is ready when it prints `injection ok` or `injected`. The app needs a rooted device with a root manager (Magisk / KernelSU / SukiSU).

Build it two ways:

- **On GitHub (no tools needed):** the workflow in `.github/workflows/android.yml` builds `kestrel.apk` on every push (Actions tab > latest run > Artifacts). Push a tag like `v1.0.0` and it also attaches the APK to a Release.
- **Locally:** needs the Android SDK and a Java 17 runtime.
  ```
  cd android
  ./gradlew :app:assembleDebug
  ```
  The APK lands at `android/app/build/outputs/apk/debug/app-debug.apk`. Copy it to the headset and install it (allow installing from unknown sources).

A release made by a tag only holds the APK file. To list a build on the website, publish it with the upload page (**App update** tab) so `games.json` gets the version.

The app reads the catalog from the GitHub repository in `app/config.js`, the same as the website, so a mod pushed through the upload page shows up in the app with no rebuild.
