# Kestrel 2.0

Kestrel is a mod shelf for rooted Android and Quest headsets, plus the catalog it reads from. This repository holds the launcher UI (`app/`), the catalog website (`index.html`), the Android app (`android/`), the catalog (`games.json`) and the upload tools.

Kestrel 2.0 is a full look-and-flow remake. It does not use the old launcher layout or screens.

## What changed on 2026-12-25 (dark Kestrel menu: Animal Company 1.0.18, Scary Baboon 1.0.13, Gilla 1.0.14)

- **Animal Company v1.0.18: palette aligned to the dark Kestrel menu.** (`animal-company-v1.0.18`, asset `mods-1.0.18.zip`, 94,225,405 bytes, SHA-256 `70cc09334f605f4bdf82242abd85f0ab9fc3290d8bdb0555d83157ab9fecba32`). `libs/libbu1q.so` is new (82,210,376 bytes, SHA-256 `ca5bf5c37a88428d19c86a6365f4a24d670596d84e09077bccb286e88c50cafc`); `run.sh` only changes the version line, the injector, `rootbypass.js` and `FRIDA-COPYING.txt` are unchanged. The Animal Company menu is the closed Stripes `animal-company-v1.0.5` payload, so its layout cannot be redrawn as the Baboon rail-and-sheet menu; its theme-0 ImGui colours are patched by `../bu1q_pack/tools/kestrel_menu_remake.py` and now match the dark palette: borders/separators #DFCFAF -> #6C503A, FrameBg #2C1D16 -> #2A1C15, Tab #201520 -> #2A1C20, text #FFEFDF/#FFF1DF -> #F7EFE7/#F7F1E7 (nearest fmov values of the Kestrel hexes). Title bar #122008 and dimmed tab #202020 are fmov #imm constants and stay. Rebuild is deterministic; only 23 instruction words changed in the theme-0 palette region, script check `palette calls verified: 19, mismatches: 0`.
- **New dark menu look, same layout.** **Scary Baboon v1.0.13** (`scary-baboon-v1.0.13`, asset `mods-1.0.13.zip`, 27,681,610 bytes, SHA-256 `170427089fdd28dff5353e7817c124eba2a1162598a70dddf71cee10c6a4e030`) and **Gilla v1.0.14** (`gilla-v1.0.14`, asset `mods-1.0.14.zip`, 26,500,496 bytes, SHA-256 `655eca1fef7eb1649b3b136c2adb17ad26755abaa1735f15785849b918d5f072`). In those packs only `libs/libkestrel.so` (951,400 bytes, SHA-256 `7add2c16374d92b6ec3fa46652c09aae121d92c370082662d3497e542064202c`), `libs/libgilla_rt.so` (63,792 bytes, SHA-256 `fed4d1e5a8f48a8fcb296db75acc04e1f96ee101211e7bc0ee62c668e3d335e7`), `run.sh` and `README.md` changed; the injectors, `rootbypass.js`, `frida_injector` and `FRIDA-COPYING.txt` are the same bytes as the previous builds. The menu was light paper with cream row cards and dark ink text; it is now dark walnut everywhere with bright cream text: dark sheet #1E1510 (edge #3A2820), dark row cards #2A1C15 (hover #3A2619, pressed #472E1E, ON #4A2A1C), text #FBF1E4, muted #C9B29B, border #6B4E3A, hover border #B08A68, groove #3A2820, ember accent #FF7B47 (light #FFA66B, fill #F06E3C). Hovered rows get a lighter card and a brighter border (before, the hover border was darker than the normal one); toggle tracks, value chips and slider grooves have visible outlines; the slider default tick is bright tan (#D6C2AC); the rail hover pill (#33221A) and the dim rail text (#D6C2AC) are brighter; the hidden keyboard uses the same dark palette. Contrast check on PC: text on cards 14.7:1, muted 8.1:1, ink on ember 7.3:1, dim on rail 11.3:1.
- **Gilla guard clears the leftover finding fields.** The GillaIntegrity guard thread (every 80 ms) now also writes NULL to the finding strings `cheatAppByLauncher` 0x60, `Codes` 0x78, `CheatAppFound` 0xE0, `codeApk` 0x108, `LiveSaid` 0x138, `CodeChanged` 0x168, `FridaFound` 0x178 and `LiveRefusal` 0x240, zeroes `foreignSame` 0x20 and `foreignSeenLength` 0xB8, and writes NULL to the lists that only a finding creates (`outdated` 0x30, `foreignStart` 0xA8, `tampered` 0x190, `watched` 0x198, `pageStripe` 0x1A8). Before, only the list size was set to 0 and these fields were not cleared, so a later check could still see an old finding. This is meant to stop Gilla from refusing the session and sending the player out; it is not proven on a headset. The 1 s guard log line now ends with `fg=<n> lr=<0|1> fs=<int> fse=<int>`. If Gilla still sends you out, send the last `guard: state ...` lines from `/data/local/tmp/gilla_rt.menu.log` and the box text or `/data/local/tmp/GillaRootMenu.run.log`.
- **Animal Company layout is not redrawn.** Its menu comes from the closed Stripes `animal-company-v1.0.5` payload (`libbu1q.so`): the layout code is not available, so the Baboon rail-and-sheet layout cannot be put into it. What can change is its palette (see Animal Company v1.0.18 above). The Kestrel app is unchanged (2.1.6).
- **Not tested on a headset.** PC checks only: build, palette contrast check, mock render of both menus, `sh -n`.

## What changed on 2026-12-25 (follow-up: bypass success check and copy skip: Animal Company 1.0.17, Scary Baboon 1.0.12, Gilla 1.0.13, Orion Drift 2.0.8, Gorilla Tag 1.0.9)

- **Fixes from a review of the first root-bypass builds (those builds stay in the catalog).** New builds: **Animal Company v1.0.17** (`animal-company-v1.0.17`, asset `mods-1.0.17.zip`, 94,225,205 bytes, SHA-256 `ce771d3274c1c3b3fb30f4504ae4942c820cadf4b3f1ff4968fd267fa1e06c59`), **Scary Baboon v1.0.12** (`scary-baboon-v1.0.12`, asset `mods-1.0.12.zip`, 27,681,707 bytes, SHA-256 `5f5a9d7492af3d8d6ae3aa79e0f37bef6bfbb91418a501eae6a6c4a0e51b4c3d`), **Gilla v1.0.13** (`gilla-v1.0.13`, asset `mods-1.0.13.zip`, 26,500,223 bytes, SHA-256 `9e78233a0b3f184adbf685ff60af30b850924603b36b7fcaeed48d4732d4a15c`), **Orion Drift v2.0.8** (`orion-v2.0.8`, asset `mods-2.0.8.zip`, 26,125,829 bytes, SHA-256 `017c4803ae81b08d170e576a97faf5d95078d3aee7f57a18dc58fd7c69ca59fd`) and **Gorilla Tag v1.0.9** (`gorilla-tag-v1.0.9`, asset `mods-1.0.9.zip`, 25,389,751 bytes, SHA-256 `0118018cd36302bc7732ab9d88efd3c337c012e78b86aa7350185ec65afc2ba8`). Only `run.sh` and `README.md` changed; the payloads, game injectors, `rootbypass.js` and `FRIDA-COPYING.txt` are the same bytes as the previous builds.
- **The root bypass counts as loaded only when it is.** Injector exit code 0 alone was treated as success, but `rootbypass.js` catches its own errors (for example `Java runtime not available`) and still exits 0. Each `run.sh` now also requires `[bypass] all hooks active` in the injector output; the run log line is `root bypass: rc=N hooks_active=1` or `hooks_active=0`. When the hooks are not confirmed, the normal output says `root bypass did not load (rc=N). <Game> still starts.` (silent mode hides it) and the game still starts.
- **No 58 MB copy on every run.** The staged injector and `rootbypass.js` are only copied to `/data/local/tmp/...` again when the staged copy is missing or different; `restorecon` runs on both staged files (Animal Company, Scary Baboon, Gilla, Orion Drift).
- **No `starting ...` line on `--clean` / `--restore` / `--help`.** The marker is printed only for a real launch (after those early exits). Orion Drift's not-confirmed box now reads `PAYLOAD LOADED - CONSOLE UNCONFIRMED` (36 chars; it was 38 in a 37-char box).
- Tested on a PC: `sh -n`, `dash -n`, `bash --posix -n`, stub harness (240 checks, all pass; plus a no-marker run that shows `root bypass did not load (rc=0)`), Node test of the bypass script (15 checks), real Frida 17.32.1 load of the bundle, APK checks, headless Chromium UI checks. Not yet tested on a headset.

## What changed on 2026-12-25 (app 2.1.6: MonkRot coming soon; root bypass for App Safety and silent launch: Animal Company 1.0.16, Scary Baboon 1.0.11, Gilla 1.0.12, Orion Drift 2.0.7, Gorilla Tag 1.0.8)

- **MonkRot is in the catalog and says Coming soon.** MonkRot (`com.shiftworksvr.monkrot`, cover `games/monkrot/cover.webp` from the picture you sent, description "MonkRot mods are coming soon. Check back here later.") has `"comingSoon": true` and `versions: []`. A game with `comingSoon` shows **Coming soon** instead of **No packs yet** on the shelf card (stamp and sub line), the home spotlight button and caption, and the game page (button, version line, cover caption and the empty file list, which says "MonkRot mods are coming soon. Check back here later."). It has no play button and no Launch button. The catalog website (`index.html`) shows the same "Coming soon" chip. UG, which has no `comingSoon` flag, still shows "No packs yet". Checked in headless Chromium (15 app checks + 3 website checks) and on screenshots.
- **Kestrel app 2.1.6 (versionCode 9).** Same package, signing key, R8 hardening and license key lock as 2.1.5; only the web UI changed (`app.js` comingSoon texts, `app/config.js` version). SHA-256 `8a7d02208ae0ecb597f5e5d4817ade45ed4bc4731c9ead021fd9c576643de84d`, 243,437 bytes. Replaces 2.1.5 before delivery; send only this build. See "What changed in 2.1.6".
- **Root bypass for Meta App Safety in all five packs.** Before the game starts, each `run.sh` copies `libs/rootbypass.js` and the official `frida-inject` 17.18.0 injector (`libs/frida_injector`; the Gorilla Tag pack uses its own `libs/seralyth_injector`) to `/data/local/tmp`, finds `com.oculus.appsafety` (or starts it with the same commands as `tools/root_bypass/run.bat`), waits up to 8 s for the process and runs `frida-inject -p <pid> -s rootbypass.js -R qjs -e`. `rootbypass.js` is the fixed, bundled build of the attached `sillybypass.js` (491,119 bytes, SHA-256 `3d732df52af4b1d37c8c5caef3afccbb9a7ddcf09e231cede6b0ca3a7239eae5`, bundles `frida-java-bridge` 7.1.0 because Frida 17 no longer ships the Java bridge). It hides `su` / Magisk / busybox files, root packages, root commands (`Runtime.exec` 6 overloads, `ProcessBuilder`), boot properties, `SuperUserSafetySignal` results and `/proc/mounts` / `/proc/net/unix` from App Safety. If the step fails, the game still starts; the run log shows `root bypass: rc=...`. The PC tool, source and notes are in `../tools/root_bypass/` and `../tools/ROOT_HIDING.md` on this PC (outside this repository).
- **Silent launch.** All five `run.sh` files run quiet by default when the output is not a terminal (the Kestrel app starts them that way): no banner, step lines, log tail or ARMED box, only the `starting <game> pack v<version>` line and the final box. On a terminal the full output stays; `--verbose` forces it and `--silent` forces quiet. Errors and their device log still print.
- **New builds:** Animal Company v1.0.16 (`animal-company-v1.0.16`, asset `mods-1.0.16.zip`, 94,224,742 bytes, SHA-256 `0ba8213a48434aa85db87620106c35edecee845d8ae84977c1a462a92ba005e9`), Scary Baboon v1.0.11 (`scary-baboon-v1.0.11`, asset `mods-1.0.11.zip`, 27,681,260 bytes, SHA-256 `334c6677471cbe33c4ed18720b0361959e15bf76f1e9f5c8c57ea8a38fc45132`), Gilla v1.0.12 (`gilla-v1.0.12`, asset `mods-1.0.12.zip`, 26,499,771 bytes, SHA-256 `80e2dbafc46c2597f7e6e3dc0d81788939a12267dfdecfa2c5de22ff80e8e527`), Orion Drift v2.0.7 (`orion-v2.0.7`, asset `mods-2.0.7.zip`, 26,125,403 bytes, SHA-256 `5de31f057108d6d28c4ca0827b0770174e9cbc48fc84531977a92dbc0bb1194b`), Gorilla Tag v1.0.8 (`gorilla-tag-v1.0.8`, asset `mods-1.0.8.zip`, 25,389,309 bytes, SHA-256 `5a0829fc92e3a2d695906a1552c466d8856efbf17ca7b3ffb1ca69e4ad2ba106`). Payloads and game injectors are the same bytes as before; each zip adds `libs/rootbypass.js` and `libs/frida_injector` plus `libs/FRIDA-COPYING.txt` (the Gorilla Tag pack already had `FRIDA-COPYING.txt` and uses its own `libs/seralyth_injector`; its 1.0.8 zip adds only `libs/rootbypass.js`). Previous versions stay in the catalog.
- Not yet tested on a headset: PC checks only (`sh -n`, `dash -n`, stub harness of every `run.sh`, Node test of the bypass script with 15 checks, real Frida 17.32.1 load of the bundle). If the game still shows the App Safety error, send the last screen or `/data/local/tmp/<Pack>.run.log`: it now has the `root bypass: ...` lines.

## What changed on 2026-12-25 (launch/log follow-up: Animal Company 1.0.15, Scary Baboon 1.0.10, Gilla 1.0.11, Orion Drift 2.0.6, Gorilla Tag 1.0.7)

- **Follow-up fixes from a review of the Library-launch builds (those builds stay in the catalog).** New builds: **Animal Company v1.0.15** (`animal-company-v1.0.15`, asset `mods-1.0.15.zip`, 67,975,294 bytes, SHA-256 `7333daa9d499090e03de903beb5e03ce62377a1b7844404ee32442f2e9dd9a94`), **Scary Baboon v1.0.10** (`scary-baboon-v1.0.10`, asset `mods-1.0.10.zip`, 1,431,722 bytes, SHA-256 `1f5194e4fc71655497dadf43f6cf927fd16b81f1e7192b50e6ccca1e162085ef`), **Gilla v1.0.11** (`gilla-v1.0.11`, asset `mods-1.0.11.zip`, 250,377 bytes, SHA-256 `80747cf54cbb4ee9b0ff4d070dfbb0ddf22eec024f0b801f639847158a218ec5`), **Orion Drift v2.0.6** (`orion-v2.0.6`, asset `mods-2.0.6.zip`, 1,198,312 bytes, SHA-256 `6544eb0b21bc74edb681363b9c5e3e749576ef6155517335000fa59e909338a5`) and **Gorilla Tag v1.0.7** (`gorilla-tag-v1.0.7`, asset `mods-1.0.7.zip`, 25,294,767 bytes, SHA-256 `18277eac5b681f0139f4feecfb19110eb66b9bf266d453e0f49b90973ba09f8e`). Payloads and injectors are the same bytes as before; only `run.sh` and `README.md` changed.
- **Every `run.sh`:** the library launch broadcast now sends `-f 0x02000000` (FLAG_EXCLUDE_STOPPED_PACKAGES, the same flag as the Library launch intent); echoed `am` / `monkey` output is sanitized (`Events injected` -> `Events sent`) so no printed line can match the Kestrel app's `injected` stop marker before the final box; the device log header now shows the installed game version (`dumpsys package`, `versionName=`), and the log filter also catches `Integrity` lines.
- **Orion Drift default OBB flow:** it now has the run log (`/data/local/tmp/OrionRootMenu.run.log`), launches with the same vrshell chain, prints the device log when the launch fails, and its final line reads `mods applied: N mod(s), M container file(s)` instead of `injected: ...` so the app stops at the final box.
- The cause of the Animal Company error and the Scary Baboon crash is still a likely cause, not proven (see the section below); if the error still shows, the device log on the screen now names the installed game version and any Tomahawk / Integrity lines. Not tested on a headset; tested on a PC (`sh -n`, `dash -n`, stub harness with 18 cases). The stripes check is in the section below.

## What changed on 2026-12-25 (Library-style launch and a failure log on the screen: Animal Company 1.0.14, Scary Baboon 1.0.9, Gilla 1.0.10, Orion Drift 2.0.5, Gorilla Tag 1.0.6)

- **All five packs start the game through the Quest system shell (vrshell), the same way the Library does.** New builds: **Animal Company v1.0.14** (`animal-company-v1.0.14`, asset `mods-1.0.14.zip`, 67,975,167 bytes, SHA-256 `583b1c5f859a30ec3ac07d72d2be0a69e26140c3d13f7542cd6960a0a56f4848`), **Scary Baboon v1.0.9** (`scary-baboon-v1.0.9`, asset `mods-1.0.9.zip`, 1,431,595 bytes, SHA-256 `054bb05d5c9feb2ac424c07f0392226eb8c74959495ce889c896ba76bf76be79`), **Gilla v1.0.10** (`gilla-v1.0.10`, asset `mods-1.0.10.zip`, 250,260 bytes, SHA-256 `3b1ada63a7aa8a7b9d86821c612b90a23339878c94ff93b1f44c895bec19518d`), **Orion Drift v2.0.5** (`orion-v2.0.5`, asset `mods-2.0.5.zip`, 1,198,145 bytes, SHA-256 `e722375672818083124c630d84c501d321ebf8eb23fd1f921fcc97e984355679`) and **Gorilla Tag v1.0.6** (`gorilla-tag-v1.0.6`, asset `mods-1.0.6.zip`, 25,294,645 bytes, SHA-256 `cbed5582e9e40a7919468f479eae633b00b839bbad1b1a0801796ef48976c14d`). Each `run.sh` first sends the library launch broadcast (`com.oculus.vrshell.intent.action.LAUNCH` to `com.oculus.vrshell/com.oculus.vrshell.ShellControlBroadcastReceiver` with `intent_pkg com.oculus.panelapp.library`, a fresh `launchId`, `intent_data <package>`, `uri null` and `timestamp`), then the older vrshell `MainActivity` with `apk://<package>`, then the game's activity with the VR category, and only then the old plain starts. A plain `am start -n` started the game as a 2D app: that is the likely cause of Animal Company's "Device/app validation failed ... Session started with invalid parameters" and of the Scary Baboon crash on launch. A try counts as done when the game process is up (`pidof <package>`).
- **Failure log on the screen.** When a launch try fails, the game closes or crashes while it starts, the injector fails, or the menu does not confirm, `run.sh` prints the crash buffer and the matching error / session lines from logcat on the screen (also the last injector output) and saves everything in `/data/local/tmp/<Pack>.run.log`, together with every launch try. This shows the real crash lines on the headset screen, for example the Unity `FATAL EXCEPTION` or `Session started with invalid parameters`.
- **Kestrel app reads the same.** `run.sh` no longer prints "Injected. Waiting..." right after the payload loads (now "Payload loaded. Waiting..."). The app stops reading pack output at "injected" or "injection ok", so before it could stop at the first message; now it waits for the final `INJECTION OK` box. No app change is needed.
- **Payloads unchanged.** Animal Company `libbu1q.so` and `bu1q_injector`, Scary Baboon `libkestrel.so` and `kestrel_injector`, Gilla `libgilla_rt.so` and `gilla_injector`, Orion `liborion_rt.so`, `orion_injector` and the paks, and Gorilla Tag `libseralyth.js` and `seralyth_injector` are the same bytes as the previous builds; only `run.sh` and `README.md` changed (plus the Orion version strings in its `run.sh`).
- **Stripes check (2026-12-25):** the stripes source has no newer Scary Baboon or Animal Company pack: `scary-baboon-v1.0.2` and `animal-company-v1.0.5` are still the newest (they are the base of our payloads). The only new item is `animal-rivals-v1.0.0` for a new game (Animal Rivals); it is not built into a pack.
- Not yet tested on a headset: the scripts passed `sh -n` and `dash -n`, and ran in a stubbed harness (fake `am` / `pidof` / `logcat` / injector: library launch, fallbacks, crash detect, failure log, menu confirmed / not confirmed). Old versions (Animal Company 1.0.13, Scary Baboon 1.0.8, Gilla 1.0.9, Orion Drift 2.0.4, Gorilla Tag 1.0.5 and earlier) stay in the catalog.

## What changed on 2026-12-25 (menus load from memory, old planted files are cleaned, start is checked: Animal Company 1.0.13, Scary Baboon 1.0.8, Gilla 1.0.9, Orion Drift 2.0.4, Gorilla Tag 1.0.5)

- **New payload load path: nothing is written into the game lib folder.** The injectors of **Animal Company v1.0.13** (`animal-company-v1.0.13`, asset `mods-1.0.13.zip`, 67,972,846 bytes, SHA-256 `cf5ce73e6622ae53bda751a62a1cd2088ce021d359a8553d1f3ae02a17b644d6`), **Scary Baboon v1.0.8** (`scary-baboon-v1.0.8`, asset `mods-1.0.8.zip`, 1,429,297 bytes, SHA-256 `e16696d9e76b472d85951108c1dfb5eb9ba6f1f5183edc386d74351e522678a4`), **Gilla v1.0.9** (`gilla-v1.0.9`, asset `mods-1.0.9.zip`, 247,976 bytes, SHA-256 `c8bd13c3ee9404124326e17e84432cc9e4e4e2862c1bb9ca0223d533b90d57a8`) and Orion Drift's console (`--console`) `orion_injector` (`orion-v2.0.4`, asset `mods-2.0.4.zip`, 1,195,881 bytes, SHA-256 `b57741e7af968c1ca037350447a56ca7d80a729ce35d1beae321763040ebf1cc`) now read the payload file into memory, create a memfd named `jit-cache` inside the game, write the payload into it, and call `__loader_android_dlopen_ext` with `ANDROID_DLEXT_USE_LIBRARY_FD` on that memfd. In `/proc/<pid>/maps` the payload shows as `/memfd:jit-cache (deleted)`, the name ART uses for its JIT code cache. No file is copied into the game lib folder and no file is left on disk. The payload bytes are unchanged (Animal Company 1.0.9 / 1.0.11, Scary Baboon 1.0.4 / 1.0.6, Gilla 1.0.5 / 1.0.7, Orion 2.0.2). The injector copies the game's memfd into itself with `pidfd_getfd` where the kernel has it (Quest 3 / 3S / Pro, Linux 5.6+) and falls back to `/proc/<pid>/fd/<fd>` on older kernels (Quest 2, 4.19). The payload base is the offset-0 `/memfd:jit-cache` mapping whose inode matches `fstat` of the memfd, so ART's own jit-cache memfds (same name, other inodes) are not taken as the payload.
- **Old planted files are removed; new `--clean` option.** Each `run.sh` first deletes what old versions planted in the game's lib folder (`zz/`, `libbu1q.so` / `libbunimod.so`, `libkestrel.so` / `libscarybaboon.so`, `libgilla_rt.so`, `liborion_rt.so`) and prints whether it removed any or the folder was already clean. Orion Drift does this at the start of every run, also in the default OBB-patch flow, and `--clean` says when Orion Drift is not installed. `run.sh --clean` does the same and exits. Gorilla Tag's launcher only stages in `/data/local/tmp`, so its cleanup removes the staged folder, the old ii-menu staging folder, old logs and any old planted `zz/` / `libseralyth*.so` in the game lib folder.
- **Stronger start check.** After the injector ends, `run.sh` waits for the payload to report ready instead of stopping at "payload loaded": Animal Company watches `logcat -d -s ByNameModding` for the menu lines (`INJECTION OK - MENU IS LIVE`), Scary Baboon keeps its `logcat -s KestrelMenu` wait, Gilla watches `/data/local/tmp/gilla_rt.menu.log`, Orion Drift (console) watches `/data/local/tmp/orion_rt.menu.log` for the GEngine line (`INJECTION OK - CONSOLE READY`). If no ready line appears in time, the script prints the recent log lines and a yellow `PAYLOAD LOADED - ... NOT CONFIRMED` box (exit 1) with the log command, so a menu that does not open is easy to see.
- **Scary Baboon injector fix:** its remote memory reads/writes for the loader now use the attached thread id (before: the process id).
- **Gorilla Tag v1.0.5** (`gorilla-tag-v1.0.5`, asset `mods-1.0.5.zip`, 25,292,728 bytes, SHA-256 `7449c13e3a6323923dbf30dcda73aedcab90a61a4fdbfaed75786d6c72be534d`): only `run.sh` and `README.md` changed (cleanup + `--clean`); the Seralyth Menu 5.0.1 port is the same as v1.0.3. The saved process id moved to `/data/local/tmp/SeralythRootMenu.pid` so the already-injected check works again after the staged folder is cleaned. Frida's injector exits before the menu logs appear, so Gorilla Tag still reports `INJECTION OK - MENU IS LIVE` from the injector exit code only.
- **Root hiding guide:** `../tools/ROOT_HIDING.md` (Magisk Zygisk + DenyList + Shamiko steps for all five games) with a link from `../tools/README.md`.
- Not yet tested on a headset: the injectors and `run.sh` were built, syntax-checked and string-checked on PC, and the `run.sh` scripts were run in a stubbed harness (`--clean`, ready line present, ready line missing). The memfd + `android_dlopen_ext` + `pidfd_getfd` + inode-match load was tested on an Android 16 (API 36) x86_64 emulator: `android_dlopen_ext` loaded a test library from the memfd, its symbol returned 42, and `/proc/self/maps` showed `/memfd:jit-cache (deleted)` with the memfd inode at offset 0. The ARM64 injectors were not run and no game was tested on a headset. Old versions, including the earlier 2026-12-25 builds (1.0.12, 1.0.7, 1.0.8, 2.0.3, 1.0.4), stay in the catalog.

## What changed on 2026-12-25 (anti-detection: the planted zz/ folder is removed after load: Animal Company 1.0.11, Scary Baboon 1.0.6, Gilla 1.0.7)

- **Animal Company v1.0.11** (`animal-company-v1.0.11`, asset `mods-1.0.11.zip`, 68,708,324 bytes, SHA-256 `20593130f0ba0dbd70a1705c74e354246adcc9aee644268a93cf73532f362d06`), **Scary Baboon v1.0.6** (`scary-baboon-v1.0.6`, asset `mods-1.0.6.zip`, 1,427,118 bytes, SHA-256 `7eb9ca5af0a9a26abef6f1875b20b3ae69c56b85e8abf2edab1f97f9c6c35a48`) and **Gilla v1.0.7** (`gilla-v1.0.7`, asset `mods-1.0.7.zip`, 246,072 bytes, SHA-256 `413acc62ac67ca78e4dfa3c78985939c0040f2ee1ac1bd85f129a06040fd26fa`): only `run.sh` changed. The old menus had no root or anti-cheat bypass to restore: the old Animal Company, Scary Baboon and Gilla payloads have no root, spoof, EAC or Frida code (the old Scary Baboon source has the same empty `bypass_tick()` stub and the same 115-row table and enum, including `Open Staff` and `Antikick`; the old Animal Company payload has the same Hooks and `RPC Block` row, and the strings removed from it are brand, theme and layout/style names only; the Gilla guard thread is unchanged). The one thing the packs left on disk was the planted payload in the game's own lib folder (`lib/arm64/zz/lib*.so`, also `libbunimod.so` / `libscarybaboon.so` from older packs), which a modified game check can find at the next launch. `run.sh` now deletes the whole `zz` folder it plants as soon as the injector ends, loaded or not, and also when the script is stopped with Ctrl+C, so the game lib folder is stock again.
- Menu files do not change in these versions: the menu artwork, palette, layout, mod list and payload bytes are the same as Animal Company v1.0.9, Scary Baboon v1.0.4 and Gilla v1.0.5. This removes the on-disk trace only: the loaded module still shows as `zz/lib*.so (deleted)` in `/proc/self/maps` while the game runs, and root (Magisk) is untouched. Root is still needed to run the packs. Old versions (including the same-day Animal Company 1.0.10, Scary Baboon 1.0.5 and Gilla 1.0.6) stay in the catalog.

## What changed on 2026-12-25 (one ImGui look for every game: Animal Company 1.0.9, Gilla 1.0.5)

- **Gilla v1.0.5 - the same layout as the Scary Baboon menu.** Release `gilla-v1.0.5`, asset `mods-1.0.5.zip`, 245,744 bytes, SHA-256 `6dff725d906d2a8c820590af32b3926cb53b6abf36bceb87254705169abb2201`. Full remake of the Gilla menu to the Kestrel 2.0 "Paper & Ember" layout of Scary Baboon v1.0.4: left rail (ember K badge, KESTREL wordmark, MOD MENU tag, page pills GILLA, MOVEMENT, WORLD, SELF, TOOLS), header with ember tick, title and mod count, paper sheet with cream row cards, ember switches, value chips and chevrons, home credit card and footer hint. Rounded corners come from runtime 9-slice sprites (plain rectangles if sprite creation fails). Same mods and controls; no star field, no BACK rows.
- **Animal Company v1.0.9 - the same Paper & Ember colours.** Release `animal-company-v1.0.9`, asset `mods-1.0.9.zip`, 68,707,966 bytes, SHA-256 `6a8df46109d5c192d6882cbfc03152d916e07cb5b7194544766fbeeba82bf009`. The Animal Company menu is a closed binary from the Stripes `animal-company-v1.0.5` payload, so its layout cannot be redrawn; v1.0.9 gives it the Paper & Ember palette of the other two menus: walnut window #17100D (the hard-coded #141414 window fill is patched), dark title #122008, frames #2C1D16, ember buttons, headers and selected tabs #FF7B47 (hover #FF9F6C), ember check marks #FF8048, cream text #FFEFDF, tan borders #DFCFAF, warm ink tabs, ember dots. Colours the payload never sets keep the ImGui base defaults.
- **Scary Baboon stays v1.0.4** (`scary-baboon-v1.0.4`, 1,426,749 bytes, SHA-256 `b10a603b8c19ba72192b14ccf548ec336ecf1e79bfc396c349542ba0bebdf017`); it is the layout reference for Gilla v1.0.5. Old versions stay in the catalog: Gilla 1.0.4, Animal Company 1.0.8. Gorilla Tag and Orion Drift are unchanged.

## What changed on 2026-12-24 (menu remake: Animal Company 1.0.8, Scary Baboon 1.0.4, Gilla 1.0.4)

- **New look: Kestrel 2.0 "Paper & Ember".** Night Sky and its star field are retired. Scary Baboon and Gilla no longer use the Stripes layout; all three menus now follow the Kestrel 2.0 app look: deep walnut frame (#17100D), dark bar/rail (#120B08), warm paper sheet (#F2E7D5), cream cards (#FFF8EE), ember accent (#FF7B47, hover fill #F06E3C), dark ink text (#22150F).
- **Scary Baboon v1.0.4 - full layout remake.** Release `scary-baboon-v1.0.4`, asset `mods-1.0.4.zip`, 1,426,749 bytes, SHA-256 `b10a603b8c19ba72192b14ccf548ec336ecf1e79bfc396c349542ba0bebdf017`. New left category rail (ember K badge, KESTREL wordmark, MOD MENU tag, 15-item page list with ember active pill), page header (ember tick, page title, mod count) and a paper sheet with cream row cards, ember switches and a footer hint. Same mod engine, tabs, rows, prefab list and cosmetics as 1.0.3; no star field.
- **Gilla v1.0.4 - full layout remake.** Release `gilla-v1.0.4`, asset `mods-1.0.4.zip`, 240,622 bytes, SHA-256 `b6e36c3e3d99d64959188ee87e32cfd06c907819f56deba5a6a0fdaca33e85a6`. Walnut panel, dark header band with ember tick, KESTREL wordmark, MOD MENU tag and page title (GILLA, MOVEMENT, WORLD, SELF, TOOLS), paper sheet with cream row cards, ember hover row with ink text, six-slot row grid, ember cursor and a hint strip on the dark base. Same mods and controls as 1.0.3; no star field.
- **Animal Company v1.0.8 - new palette, layout unchanged.** Release `animal-company-v1.0.8`, asset `mods-1.0.8.zip`, 68,707,902 bytes, SHA-256 `8e7a093223adcf7e55d0d84e120e1c565580dfea42b2ce3a76ea543218fe2e64`. The Animal Company menu is a closed binary from the Stripes `animal-company-v1.0.5` payload, so its layout code cannot be redrawn. v1.0.8 gives it a "Walnut & Ember" look: warm charcoal window (#242020), dark brown frames (#2C2420), near-black title bar, ember buttons, headers and selected tabs (#FF8048, hover #FFA068), honey check marks and cursor lines (#FFCF80), cream text (#FFEFDF), warm brown borders and tabs, ember dots and warm links, rounding base 8, window padding 12x9, item spacing 7, tab rounding 6. The window stays dark because several hard-coded panels in that payload assume a dark base.
- Old versions stay in the catalog: Animal Company 1.0.7, Scary Baboon 1.0.3, Gilla 1.0.3. The Night Sky packs are replaced by this remake.

## What changed on 2026-12-24 (app 2.1.5, Orion Drift 2.0.2, catalog)

- **Kestrel app 2.1.5 (versionCode 8): Restore stock files in the app, no shell.** On the game page of an installed Orion Drift 2.0.x pack there is a new **Restore stock files** button. Press it, confirm, allow root if the app asks, and the app runs the pack's `run.sh --restore` as root: Orion Drift stops, the stock OBB comes back, and the mods stay off until the next Launch. The buyer never opens a terminal. The bridge has a new task kind `restore` (no new `@JavascriptInterface` method); a catalog version with `"restore": true` shows the button, and restore needs root but not the license key. `tools/add_game.py --restore` sets the flag for a new version. Orion Drift 2.0.2, 2.0.1 and 2.0.0 have `"restore": true`; 1.0.0 does not. After it works the game page shows **Stock files** (saved across reloads) until the next Launch. SHA-256 `f5c508e5dd0778e1c0e26eac7df159e276c842e2682939dc766da3ed43208fac`, 243,437 bytes. 2.1.4 (`62bfeeab...`) was replaced by 2.1.5 before delivery. See "What changed in 2.1.5".
- **Kestrel app 2.1.3 (versionCode 6, now followed by 2.1.4 and 2.1.5): R8 hardened, plus a locked delivery HTML.** The APK is shrunk and obfuscated by R8 (same package and signing key as 2.1.2), and `../kestrelapk/tools/lock_apk.py` can wrap it in a password-locked HTML for sending. SHA-256 `63bb441985347ec7e463a14bf60cc9bdc9678bea65638309f78a37d5b39f56c2`, 243,437 bytes. See "What changed in 2.1.3" and "Locked delivery (2.1.3)".
- **Orion Drift v2.0.2: the Kestrel app runs the whole pack; the user runs no commands.** Release `orion-v2.0.2`, asset `mods-2.0.2.zip` (1,210,882 B, SHA-256 `174a99330551db899e22c3db5583978ed0dd1fd6359adac30e3bf2fa9b75114d`), folder `OrionRootMenu` (32 files), entry `OrionRootMenu/run.sh`. Press Install & launch (or Launch), allow root once, and the app downloads, verifies, unpacks, patches the OBB and starts Orion Drift. `run.sh` now copies `orion_obbpatch.jar` to `/data/local/tmp` first, because Kestrel keeps packs in its app-private folder. Only `run.sh` and `README.md` changed; 2.0.1 (`orion-v2.0.1`, `mods-2.0.1.zip`, 1,210,414 B, SHA-256 `dd61d586f907a8219d73907ce626b7b61b2fe3478eb4ee2a82d75a1636bc2b23`), 2.0.0 and 1.0.0 stay listed.
- **Orion Drift v2.0.1 (now followed by 2.0.2): Driftrinth mods applied with root.** Release `orion-v2.0.1`, asset `mods-2.0.1.zip` (1,210,414 B, SHA-256 `dd61d586f907a8219d73907ce626b7b61b2fe3478eb4ee2a82d75a1636bc2b23`), folder `OrionRootMenu` (32 files), entry `OrionRootMenu/run.sh`. 2.0.1 fixes: restore repairs a damaged OBB tail (local header name length past EOF), a bad mod list no longer restores the stock OBB before it fails, a version warning when the installed versionCode is not 101077954, and the optional console wait is 150 s. 2.0.0 (`orion-v2.0.0`, `mods-2.0.0.zip`, 1,210,318 B, SHA-256 `e6302ddd2a6a44827cc1883aff8093776ee69a17533d8dc793ee0e316864378d`) stays listed. Root-only OBB patch: `libs/orion_obbpatch.jar` adds the Driftrinth patch containers (`A2/Content/Paks/*_P.utoc/.ucas/.pak`) to the game OBB in place. Default mods: `driftrinth-client` (Driftrinth Client 4.3) and `cosmeticz` (CosmeticZ 1.0.0); optional `every-ending`, `no-speedcap`, `reward-shower`. No Driftrinth app, ADB pairing or extra permissions; all stock paks/`.ucas`/`.sig` stay byte for byte the same; a 35 KB sidecar lets `--restore` put the stock OBB back; the v1 console injector is now opt-in (`--console`). v1.0.0 stays listed. Source, build script, testing notes and the ban notes are in `../orion_pack/`.
- **Night Sky menus: Animal Company v1.0.7, Scary Baboon v1.0.3, Gilla v1.0.3.** Every ImGui menu now has the same look: a pure black "Night Sky" window with near-black panels, mint accent (`#38E7B7` / `#50EFC7`), ice text (`#EFF7F7`) and star dots joined by faint mint links (`#80E7C7`). Animal Company uses its built-in dot field (ice dots `#EFF7F7`, mint cursor lines `#38E7B7`, link alpha 0.5); Scary Baboon and Gilla draw a fixed constellation behind the rows, and their row tiles are a bit see-through (alpha 0.82 / 0.80) so the stars show. Releases `animal-company-v1.0.7` (asset `mods-1.0.7.zip`, 68,707,817 B, SHA-256 `85963e3e2de601b120a3bffedf81b3ab63e734b5ab22d792db4796246cbb8f95`), `scary-baboon-v1.0.3` (asset `mods-1.0.3.zip`, 1,428,392 B, SHA-256 `5759789da64aafc300f5f482612abb9955e6ee0fb6ecc5ae6f08b1a152c641e4`) and `gilla-v1.0.3` (asset `mods-1.0.3.zip`, 241,199 B, SHA-256 `7f53a2704cf27e2e6bd9a23ba0d8b65750ae0462bc8c2226c440da159c82b5fd`) are uploaded and listed in `games.json`. Gorilla Tag (a Unity board, not ImGui) and Orion Drift (no menu) are unchanged.
- **Orion Drift v1.0.0 (first pack, now followed by 2.0.0, 2.0.1 and 2.0.2):** Release `orion-v1.0.0`, asset `mods-1.0.0.zip` (223,468 B, SHA-256 `c79dc40c8a5e71de4d06753c105a395c9e95505b764ba272587b60ecb19290bd`), folder `OrionRootMenu` (`run.sh`, `mods.txt`, `libs/orion_injector`, `libs/liborion_rt.so`), entry `OrionRootMenu/run.sh`, package `com.AnotherAxiom.A2`. Root console bridge (no ImGui menu in the Android build): the payload runs the game's own console commands from `mods.txt` when `GEngine` is ready (default `a2.HUD.Scale 1.15`); no game code or APK is patched. Source, build script and notes are in `../orion_pack/`.
- **Stripes update pulled in: Animal Company v1.0.6 and new game Scary Baboon v1.0.2.** Both are Kestrel Menu remakes with all themes removed (one "Aurora" palette). Both releases are uploaded (`animal-company-v1.0.6`, `scary-baboon-v1.0.2`) and listed in `games.json`.
  - **Animal Company v1.0.6** (release `animal-company-v1.0.6`, asset `mods-1.0.6.zip`, 68,707,789 B, SHA-256 `f15f28bc79ab89035daca9867042cecbc1458f7508fd132194cb4e287ee3ec8d`): rebuilt from the new stripes `animal-company-v1.0.5` payload (`libbunimod.so`, adds PlayerVisuals and new spells) with `../bu1q_pack/tools/kestrel_menu_remake.py`. The new payload has 7 themes (adds Helium); all are removed: theme forced to 0, preset row cut to one entry, 9 label pointers (7 presets + 2 holdable) point at "Kestrel", old names (Moony, Quantum, Modern, Nexus, Helium, Ghosty_boi, Diamond, Skidded) are gone, layout names renamed (Hand Menu / Panel GUI / Side Menu / VR Menu) and the 444 header reads Kestrel. The holdable colour pickers are removed too: the `HoldableThemes::index` and `panelTheme` GOT relocations point at a zero cell, so only style 0 (Kestrel) can show; labels read `Menu Style [Kestrel]` / `Panel Style [Kestrel]`, config key `holdable_panel_style`, sound style `Modern` renamed `Studio`. New look: Aurora palette plus rounder shapes. Changed files: `libbu1q.so` (82,210,376 B, SHA-256 `d44d5c07c764095d8e39448c9700f415d84a915411117b15ea99cf75b26213cd`), `bu1q_injector` (log `/data/local/tmp/KestrelMenu.log`, start line `KestrelMenu injector start`; 2,251,352 B, SHA-256 `11a8504b6c71ae12702d6f9e031a27199af0a39698137aa7657ac87634b72ec0`) and `run.sh` (same log names; 10,253 B, SHA-256 `8d80dd625f75a7bd4b0884dcf3e675d635346a084bd200fda992bacd0d72d992`).
  - **Scary Baboon v1.0.2** (release `scary-baboon-v1.0.2`, asset `mods-1.0.2.zip`, 1,427,432 B, SHA-256 `33193892492c4eca14fdb27a04e11a36147c82c0d306296f92bf5fd5984b47df`): new game in the catalog (`com.BabTeam.Baboon`, cover `games/scary-baboon/cover.webp`), built from the stripes Scary Baboon source with `../baboon_pack/tools/remake_ui.py`. Pack folder `KestrelBaboonRootMenu`, injector `kestrel_injector`, payload `libkestrel.so`. Panel title `JKL Mod Menu` to `Kestrel Menu`, log tag `KestrelMenu`, the 6 themes to one Aurora palette, Settings shows credits only (Kestrel), `J0kerModZ Name`/`J0ker Pink` to `Kestrel Name`/`Kestrel Pink`.
- **Animal Company v1.0.5 is out: Kestrel Menu.** Release `animal-company-v1.0.5`, asset `mods-1.0.5.zip`. The in-game menu is renamed from "Moony2HP's Menu" to "Kestrel Menu" and the default theme is a new warm dark "Ember" look. The catalog description is now "Kestrel Menu for Animal Company". Same folder, injector and `run.sh` as v1.0.4; only `libbu1q.so` changed (86,975,248 B, SHA-256 `0f6ac8ec2131a0b5bd5cec967848a83150188888dbc2fa43b4b6dd6f7300cb29`).
- **Gilla has its first pack: v1.0.2.** Release `gilla-v1.0.2`, asset `mods-1.0.2.zip`, folder `GillaRootMenu` (Gilla 0.1.0, build 513271). Menu title `KESTREL MENU - <PAGE>` with the Aurora theme. The catalog number is 1.0.2 because Gilla's old numbers (1.0.0, 1.0.1, 1.1.0, 1.1.1, 2.0.0) are in `removed`; the pack itself says v1.0.
- **License server is live:** `backend/` (Flask for PythonAnywhere) runs at `https://bu1q.pythonanywhere.com` (`/api/health` answers since 2026-12-24). `backendUrl` is set to that URL in `app/config.js` and in the APK config, so "Activate key" also records the key on the server and System > License shows a Server row. The 2.1.2 APK was rebuilt with this link (SHA-256 `32b144a2c17cadd084d9c285fd5ee8a4c4fb77a380b15c293947106b744d050e`; the first server-link build was `3150bbf5738d86bf9f30f79683d28cd0c226d165005fdcac1b3c449ce993cc46`); 2.1.3 keeps the link. The server client runs only in the APK; the website and preview simulate the bridge and never call the server. Setup steps are in `backend/README.md`.

## What changed in 2.1.6

- **MonkRot in the catalog.** New game entry `monkrot` (MonkRot, `com.shiftworksvr.monkrot`, cover `games/monkrot/cover.webp`, description "MonkRot mods are coming soon. Check back here later.", `"comingSoon": true`, `versions: []`).
- **Coming soon texts (`app/app.js`).** `comingSoon` games with no packs show **Coming soon** instead of **No packs yet** in: the shelf card stamp and sub line, the home spotlight button and polaroid caption, the game page button, version line and cover caption, and the empty file list ("<game> mods are coming soon. Check back here later."). Games without the flag (UG) keep "No packs yet".
- **Version 2.1.6 (versionCode 9).** Same package and signing key as 2.1.5. Replaces 2.1.5 before delivery. Send only this build (SHA-256 `8a7d02208ae0ecb597f5e5d4817ade45ed4bc4731c9ead021fd9c576643de84d`, 243,437 bytes).

## What changed in 2.1.5

- **Hardened restore (fixes from review of 2.1.4).** `PackTasks.restore()` now has the same process care as `run()`: a cancel that arrives right after `su` starts kills the root script, and a STUCK or lost-root timeout kills the script tree (not just `su`) before it reports the error, so **Try again** cannot overlap a restore that is still running. The bridge refuses a restore (`BADPACK`) unless the version object has `"restore": true`. Pack folder lookup is one shared helper (`resolvePack`) for `run()` and `restore()`.
- **Visible stock state.** After a restore works, the game page shows a **Stock files** ticket and `Stock files in place: v<version>` instead of `Installed v<version>`. It is saved in `localStorage` as `kestrel.restored` and cleared by the next successful Launch (or when the pack is removed).
- **Clearer restore errors.** A `MISSING` reply during restore shows "Pack files are missing / Press Launch to put the pack back, then try Restore again." with only **Close** (restore does not download). A **Restore** double click opens one confirm sheet. **Keep mods** sends no task. Restore uses the installed version's catalog entry, not the newest edition shown on the page.
- **Upload page sets the flag.** `worker/worker.js` has a **Restore stock files** checkbox on the publish form; the version entry gets `"restore": true` when it is ticked (`tools/add_game.py --restore` does the same from the command line).
- **Version 2.1.5 (versionCode 8).** Same package and signing key as 2.1.4. Replaces 2.1.4 before delivery. Send only this build (SHA-256 `f5c508e5dd0778e1c0e26eac7df159e276c842e2682939dc766da3ed43208fac`, 243,437 bytes).

## What changed in 2.1.4

- **Restore stock files button.** The game page shows **Restore stock files** under Launch for an installed pack whose catalog version has `"restore": true` (Orion Drift 2.0.2, 2.0.1, 2.0.0). It opens a confirm sheet ("Put the stock files back?"), asks for root if the app does not have it yet, runs the pack's `run.sh --restore` as root through the bridge, and reports the result. A failed or slow restore shows a problem sheet with the pack's own error line; **Try again** runs it again. On success the app shows "Stock files restored. Press Launch to put the mods back."
- **How the app runs it.** New task kind `restore` in `PackBridge.task` (`task()` JSON `kind: "restore"` with the installed version object); `PackTasks.restore()` runs `su -c "sh '<pack>/<entry>' --restore"`, waits for exit 0 (STUCK after 60 s without output or 120 s in total), and allows Cancel. No license check on restore. The 7 `@JavascriptInterface` methods are unchanged.
- **Catalog flag.** A version entry with `"restore": true` tells the app the pack can put the stock files back; `tools/add_game.py --restore` sets it on a new version. The pack's `run.sh` must accept `--restore` and exit 0 when it worked.
- **Version 2.1.4 (versionCode 7).** Same package and signing key as 2.1.3. First build with the Restore button; replaced by 2.1.5 before delivery (SHA-256 `62bfeeab7a3459ee1ed46f5d9b29445f8bebcc781518073387c9f69e779e2ca6`, 243,437 bytes). 2.1.3 (`63bb4419...`) has no Restore button.

## What changed in 2.1.3

- **Hardened APK (R8).** `../kestrelapk/build.sh` step 2 runs R8 (from build-tools `lib/d8.jar`, `--release --min-api 29`) with `../kestrelapk/tools/r8.pro`: shrink, obfuscate, strip debug info. Kept: `DeckActivity` and its lifecycle methods, the 7 `@JavascriptInterface` methods on the bridge (`info`, `requestRoot`, `openManager`, `checkRoot`, `task`, `stop`, `license`) and the `RuntimeVisibleAnnotations` attribute (without it the bridge would break). The dex went from 38 KB to 30,084 bytes, internal classes are renamed `a`-`o` and the bridge class is `l`; the page still finds `window.KestrelNative`. Same behavior, package and signing key as 2.1.2.
- **Locked delivery HTML (seller tool).** `lock_apk.py lock` makes one self-decrypting HTML file with the APK inside (AES-256-GCM, key = PBKDF2-HMAC-SHA256, 600,000 rounds; the `KSTLOCK1` header is authenticated, so any edit fails to open). The buyer opens the HTML in Chrome, Edge or Firefox (it works offline), types the password and gets `kestrel.apk` back to install. Send the password in a different message than the file. See "Locked delivery (2.1.3)".
- **Version 2.1.3 (versionCode 6).** Same package and signing key as 2.1.2. Superseded by 2.1.4 and 2.1.5: send only the 2.1.5 build (SHA-256 `f5c508e5dd0778e1c0e26eac7df159e276c842e2682939dc766da3ed43208fac`, 243,437 bytes). This 2.1.3 build stays for the record (SHA-256 `63bb441985347ec7e463a14bf60cc9bdc9678bea65638309f78a37d5b39f56c2`, 243,437 bytes).

## What changed in 2.1.2

- **Lethal Ape is removed.** It is out of the catalog, its cover is gone and its release `lethal-ape-v1.0.0` is deleted. Version 1.0.0 is in `removed`, so that number cannot be used again.
- **Gilla and Orion Drift are in the catalog.** Gilla (`com.playgilla.gilla`) and Orion Drift (`com.AnotherAxiom.A2`) have covers (`games/gilla/cover.webp`, `games/orion-drift/cover.webp`) and a description. They have no mod packs yet.
- **UG is in the catalog too.** UG (`com.ContinuumXR.UG`) has cover `games/ug/cover.webp` (from the UG cover image) and a description. It has no mod packs yet. Its old version 1.0.0 stays in `removed`, so its first pack is 1.0.1 or higher.
- **Games with no packs yet:** the website and the app list a game with no versions and show "No packs yet". There is no Download button on the site. In the app the card has no play button, the game page has no Launch button, and nothing can be started for that game. The first pack makes it a normal game (see "Add a game or a new version").
- **Animal Company notes:** the 1.0.4, 1.0.3 and 1.0.2 notes no longer say "same layout as LethalApeRootMenu".
- **Installed state:** when a catalog no longer offers an installed version (or the game is removed), the app drops that record on load. A game with no packs never shows "Installed", and a removed game is not counted in System > Kestrel.
- **Version 2.1.2 (versionCode 5).** Same package and signing key as 2.1.1. Send only the new build (see "Price: $5 (Cash App)").

## What changed in 2.1

- **License key:** the app now needs a key. The key is tied to the headset: it reads the device code (HWID), locks itself to that code, and mods will not start if the key file is missing or belongs to another headset. Buyers get the key by email with the APK. See "License keys" below.
- **System > License panel:** shows the key status, key ID, this headset's device code and the key file path. It has a paste box (**Activate key**) and **Check again**.
- **Launch check:** pressing Launch with no valid key shows a "No key on this headset" (or "Key is locked to another headset" / "Key is not valid") sheet with **Open License** and **Try again**. The app checks the key again right before `run.sh`.
- **Version 2.1.1 (versionCode 4).** Same package and signing key as 2.0.0, so it installs over it. 2.1.1 fixes two things found in review: the device code now uses the Android ID, board and model only (not the OS build), so a system update does not lock a buyer out; and **Try again** in the key sheet now checks again and starts the launch.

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
- **Same package:** `com.kestrel.loader`, version 2.0.0 (versionCode 2). Version 2.1.0 adds the license key and keeps the same package and signing key.

## Repository and setup

This repository is live at https://github.com/ItsThatDevMain/Kestral (branch `main`). It holds the complete Kestrel 2.0 files: the launcher UI (`app/`), the website (`index.html`), the catalog (`games.json`, `games/`), the Android project (`android/`), the upload worker (`worker/`), the GitHub Actions build and the screenshots.

- `app/config.js` points at `ItsThatDevMain/Kestral`, so the app and the local preview read the catalog from `https://raw.githubusercontent.com/ItsThatDevMain/Kestral/main/games.json`.
- Do not rename `games.json` or move cover files in `games/`. The launcher reads them, and `tools/add_game.py` and the upload page write to them. Pack zips are release assets and are not kept in `games/`; if an older copy of `games/<id>/mods-<version>.zip` is still there, delete it.
- `worker/wrangler.toml` also points at `ItsThatDevMain/Kestral`.

Done on GitHub:

- **GitHub Pages is on.** The website is live at https://itsthatdevmain.github.io/Kestral/ and reads the catalog from `games.json` in this repository.
- **New home.** The repository moved to `ItsThatDevMain/Kestral` after GitHub disabled the old account. `ItsThatDevMain/Kestral` is the only catalog and download source now.
- **The app is a paid download.** The website sells Kestrel for a one-time $5 with Cash App (`https://cash.app/$xlyons2005/5`); see "Price: $5 (Cash App)" below. `games.json` holds no APK link, and this repository has no app release or build artifact with the APK. The APK (version 2.1.6, rebuilt 2026-12-25, R8 hardened, SHA-256 `8a7d02208ae0ecb597f5e5d4817ade45ed4bc4731c9ead021fd9c576643de84d`, 243,437 bytes, with the license key lock, the license server link, the in-app Restore stock files button and the MonkRot Coming soon texts) is sent to the buyer by email after payment, together with a license key. You can also send it inside a password-locked HTML (see "Locked delivery (2.1.3)"). The only copy is `../kestrelapk/apk/kestrel.apk` on this PC, so keep it safe.
- **All mod zips live here.** Every game version in `games.json` points at a release in this repository: `gorilla-tag-v1.0.3`, `gorilla-tag-v1.0.1`, `gorilla-tag-v1.0.0`, `animal-company-v1.0.7`, `animal-company-v1.0.6`, `animal-company-v1.0.5`, `animal-company-v1.0.4`, `animal-company-v1.0.3`, `animal-company-v1.0.2`, `gilla-v1.0.3`, `gilla-v1.0.2`, `scary-baboon-v1.0.3`, `scary-baboon-v1.0.2`, `orion-v2.0.2`, `orion-v2.0.1`, `orion-v2.0.0`, `orion-v1.0.0`. The catalog no longer links to any other repository. All seventeen releases are uploaded (2026-12-24), including `animal-company-v1.0.7`, `scary-baboon-v1.0.3`, `gilla-v1.0.3`, `orion-v2.0.2`, `orion-v2.0.1`, `orion-v2.0.0` and `orion-v1.0.0`.

Still to do once (optional):

- **Upload page:** the worker in `worker/` needs a free Cloudflare account; see "Upload page" below. Without it, add mods with `tools/add_game.py`.

To ship a new app build: bump the version in `android/app/build.gradle`, `app/config.js`, `../kestrelapk/src/assets/app/config.js` and `../kestrelapk/src/AndroidManifest.xml` (`versionName` and `versionCode`), rebuild with `bash kestrelapk/build.sh`, then add the new version to `games.json` under `app` (version, date, size, sha256, notes, and no `apk` link) and push. GitHub Actions still compiles the app on each push to check the build, but it uploads nothing (no artifact, no release asset), so the APK stays paid.

The built APK on this PC is `../kestrelapk/apk/kestrel.apk`. The folder `../kestrelapk/` holds the APK build: Java sources, `build.sh`, its own `config.js` and the keystore. Git ignores `*.apk`, so the APK is not in this repository. It is not on GitHub either: there is no app release, and buyers get the APK by email after they pay. Keep a backup of this file.

The APK reads the catalog repo from `../kestrelapk/src/assets/app/config.js` (currently `ItsThatDevMain/Kestral`). To change it, edit that file and run `bash kestrelapk/build.sh`. Editing `app/config.js` in this repository changes the website and the local preview, not the APK.

The signing key for license keys is in `../kestrelapk/keys/` (`kestrel-key.pem` is the private key). It is not in git. Keep it secret and back it up: if it is lost, no new keys can be made for this app.

GitHub Pages serves `index.html` and `app/` from the repository root, and the app reads `games.json` from `raw.githubusercontent.com/ItsThatDevMain/Kestral/main`.

## Mod packs in this repository

All seventeen mod packs are release assets in this repository, and `games.json` links only to `ItsThatDevMain/Kestral`:

| Release tag | Asset | Pack |
| --- | --- | --- |
| `gorilla-tag-v1.0.3`, `gorilla-tag-v1.0.1`, `gorilla-tag-v1.0.0` | `mods-<version>.zip` | Gorilla Tag (`SeralythRootMenu`, `ii-menu-quest-tag-android`) |
| `animal-company-v1.0.7`, `animal-company-v1.0.6`, `animal-company-v1.0.5`, `animal-company-v1.0.4`, `animal-company-v1.0.3`, `animal-company-v1.0.2` | `mods-<version>.zip` | Animal Company (`Bu1qRootMenu`) |
| `gilla-v1.0.3`, `gilla-v1.0.2` | `mods-<version>.zip` | Gilla (`GillaRootMenu`, 0.1.0 / 513271) |
| `scary-baboon-v1.0.3`, `scary-baboon-v1.0.2` | `mods-<version>.zip` | Scary Baboon (`KestrelBaboonRootMenu`) |
| `orion-v2.0.2`, `orion-v2.0.1`, `orion-v2.0.0` | `mods-2.0.2.zip`, `mods-2.0.1.zip`, `mods-2.0.0.zip` | Orion Drift (`OrionRootMenu`: Driftrinth mod containers + root OBB patcher, optional console) |
| `orion-v1.0.0` | `mods-1.0.0.zip` | Orion Drift (`OrionRootMenu`, console bridge) |

The Animal Company packs use the bu1q names everywhere: the folder is `Bu1qRootMenu`, the injector is `libs/bu1q_injector` and the payload is `libs/libbu1q.so`. The payload text strings (SONAME, banner, source paths, credit text), the injector log and `run.sh` use the new names too, v1.0.6 remade the menu: one palette, no themes, holdable Menu/Panel Style locked to Kestrel, renamed layout names and new shapes (`../bu1q_pack/tools/kestrel_menu_remake.py`); v1.0.7 gives it the black Night Sky look and star field. The catalog description, notes and file list match. The sizes and SHA-256 values in `games.json` are from the new zips. The Gorilla Tag zips are unchanged. The folder `../bu1q_pack/` on this PC holds the current 1.0.7 pack and the full change list; `../baboon_pack/` holds the Scary Baboon pack source, `KestrelBaboonRootMenu` folder, build script and `tools/remake_ui.py`. `../gilla_pack/` holds the Gilla pack source and `gilla_theme.h` (Night Sky palette); `../orion_pack/` holds the Orion Drift pack source, `build.sh` and README.

Games with no mod packs yet: `monkrot` (MonkRot, `com.shiftworksvr.monkrot`, cover `games/monkrot/cover.webp`, `"comingSoon": true`) shows "Coming soon" in Kestrel 2.1.6 and newer (older app builds show "No packs yet") and cannot start anything. `ug` (UG, `com.ContinuumXR.UG`, cover `games/ug/cover.webp`) has a description but `versions` is empty, so the site and the app show "No packs yet" and cannot start anything. To add its first pack, pick the game on the upload page or run `python tools/add_game.py ug --version 1.0.1 --zip path/to/mods.zip --note "First pack"` (the first number is 1.0.1 because 1.0.0 is in `removed`). The Orion Drift package `com.AnotherAxiom.A2` comes from the community A2 launcher (Unreal app id) and was not checked on a headset: if the Orion pack does not start, check it with `adb shell pm list packages | grep -i axiom`. To change a package later, pass `--package` or set it on the upload page. Orion Drift 1.0.85682 bans all mods (server-side); the 2.0.x OBB patcher was tested on a PC copy of the stock OBB only, not on a headset, and cannot promise to be fully undetected (see `../orion_pack/README.md`).

Lethal Ape was removed in 2.1.2: its release `lethal-ape-v1.0.0` (with `mods-1.0.0.zip`) and its cover are deleted, and `1.0.0` is in `removed`. The removed pack's root menu credit read `Kestrel`.

The upload page never overwrites a published version number, and the `removed` list in `games.json` still blocks the deleted version numbers.

## Price: $5 (Cash App)

The Kestrel app costs $5 one-time, paid with Cash App. `app/config.js` holds the price and the Cash App settings:

```js
price: 5,
cashApp: "xlyons2005",
cashUrl: ""
```

- `cashApp` is the Cash App $cashtag that gets the money (with or without the `$`). The site builds the pay link `https://cash.app/$xlyons2005/5`, which opens Cash App with $5 filled in. If `cashApp` and `cashUrl` are both empty, the site shows "Cash App checkout is not set up yet." and no pay button.
- `cashUrl` is optional. If you make a Cash App payment link (Cash App > **$** > type 5 > **Request** > **Share link**), paste the full `https://cash.app/...` link here and the site uses it as-is. That link also fills in the note, and people without a Cash App account can pay it with Apple Pay or Google Pay.
- With a pay link set, the hero button reads "Buy Kestrel - $5", the app card shows "Buy v2.1.5 - $5" and a "One-time $5" ticket, and the version history shows "Buy". The page has no APK download link. `https://itsthatdevmain.github.io/Kestral/?bought=1#app` shows a thank-you note.

How a buyer gets the APK and key:

1. The buyer taps a Buy button, pays $5 in Cash App and types their email in the payment note.
2. You see the $5 payment in your Cash App activity.
3. You make a key for that buyer: `python ../kestrelapk/tools/kestrel_key.py new --note "buyer@email"`. It prints one line that starts with `KST1.` (see "License keys").
4. You email `../kestrelapk/apk/kestrel.apk` and the key line to that address (or the locked HTML and the password in a separate message; see "Locked delivery (2.1.3)").

Cash App has no shop or file delivery, and a static site cannot check payments, so delivery is by hand. That is why `games.json` holds no `apk` field and this repository has no app release or build artifact with the APK: the workflow only checks the build.

Notes:

- The $5 is for the Kestrel app only. The mod packs are free mods made by other authors and stay free.
- Use a Cash App for Business account (free to create in Cash App). Cash App's terms say personal accounts are for non-commercial payments. Business payments have a processing fee (about 2.6% + $0.15 per payment). Cash App is US only.
- The upload page's **App update** tab is off in `worker/worker.js` for this reason: it would put the APK back in a public release and add an `apk` link to `games.json`.
- A Cash App payment is final once sent. Check the payment in your Cash App activity before you send the APK.
- The older builds are out of date. The 2.0.0 builds have no key lock (`8f0c09f9d50f378d30eca4fcfc665043ceda9c8404bfa4a4ac0cd0ef89ed91e9` reads the banned `CKestral/Kestral` repo and cannot load the catalog; `edf7c438a09a8b46ccbeee58f672ac20555a8f9a58c4be8b7dac99e62f2efddc` reads this repo but needs no key), 2.1.0 (`687b51a8e5118f5adc5c72ab3ccdb3551bedafe39deaffdbe93a581fad9b986f`) puts the OS build in the device code, so a system update locks a buyer out, 2.1.1 (`b11ae323949350d6532bfbe0de9b226daa00d5b23e252f13ec5e0c12700898f7`) hides games that have no mod packs yet, and 2.1.2 (`32b144a2c17cadd084d9c285fd5ee8a4c4fb77a380b15c293947106b744d050e`, plus the earlier 2.1.2 builds `3150bbf5738d86bf9f30f79683d28cd0c226d165005fdcac1b3c449ce993cc46` and `b8fae5b07dfc03098f3e988c1a12ef6a6d6e8f892d6c168c3cc418e1dab8aa25`) is not R8 hardened, 2.1.3 (`63bb441985347ec7e463a14bf60cc9bdc9678bea65638309f78a37d5b39f56c2`) has no Restore stock files button, and 2.1.4 (`62bfeeab7a3459ee1ed46f5d9b29445f8bebcc781518073387c9f69e779e2ca6`) was replaced by 2.1.5 before delivery. Send only `../kestrelapk/apk/kestrel.apk` (version 2.1.5, rebuilt 2026-12-24, R8 hardened, SHA-256 `f5c508e5dd0778e1c0e26eac7df159e276c842e2682939dc766da3ed43208fac`).
- The $5 includes one key for one headset. Make a new key for each buyer (and for a new headset or a factory reset).

## Locked delivery (2.1.3)

`../kestrelapk/tools/lock_apk.py` makes a password-locked copy of the APK as one self-decrypting HTML file:

```
python ../kestrelapk/tools/lock_apk.py lock ../kestrelapk/apk/kestrel.apk kestrel-locked.html
python ../kestrelapk/tools/lock_apk.py unlock kestrel-locked.html kestrel.apk
```

- The HTML carries the APK encrypted with AES-256-GCM. The key is PBKDF2-HMAC-SHA256 (600,000 rounds, random 16-byte salt) of your password; the header `KSTLOCK1` + rounds + salt + nonce is GCM additional data, so a changed file fails to open. A wrong password or an edited file shows "Wrong password, or the file was changed."
- The buyer opens the HTML in Chrome, Edge or Firefox (it works offline), types the password, and the page downloads `kestrel.apk` and shows its size and SHA-256.
- Send the password in a different message than the locked file (or in another app). The tool asks for the password twice (at least 8 characters); `--password-file FILE` reads the first line instead and skips the prompt (delete that file afterwards).
- The installable `../kestrelapk/apk/kestrel.apk` is not changed. The seller side needs Python `cryptography` (`python -m pip install cryptography`); the buyer side needs only a browser.
- Tested on 2026-12-24: round trip equals the APK; a wrong password is refused in the page; the right password downloads `kestrel.apk` (243,437 bytes, SHA-256 `63bb4419...`). Not tested in Firefox or Safari (Chromium only).

## License keys

Kestrel 2.1 and later need a license key. A key is one line of text made by you (the seller) and signed with a private key that only you have: `../kestrelapk/keys/kestrel-key.pem`. The app holds only the public key, so it can check a key but cannot make one.

Key text: `KST1.<payload>.<signature>`

- `payload` is the key ID, the date, the device code (empty unless you bind it) and a note (the buyer's email, for your records).
- `signature` is an ECDSA P-256 signature over the payload. Change one character and the key is rejected as "not valid".

What the buyer does (two ways; both lock the key to the headset):

1. **Paste:** open Kestrel > System > License, paste the `KST1...` line from the email and press **Activate key**.
2. **File:** save the key line as a text file named `kestrel.key` and copy it into the app folder on the headset with SideQuest or adb: `/sdcard/Android/data/com.kestrel.loader/files/kestrel.key`. Then open System > License and press **Check again** (or just press Launch).

On the first check the app reads the headset's device code (HWID: 16 hex characters made from the Android ID, board and model, shown as `XXXX-XXXX-XXXX-XXXX` in System > License; the OS build is not used, so system updates do not change it) and writes the key back as a bound key file in `Android/data/com.kestrel.loader/files/kestrel.key`:

```
KESTREL-KEY-1
key=KST1...
hwid=<this headset's device code>
lock=<HMAC-SHA256 of the key and the device code>
```

- **One headset:** the bound key file only works on the headset whose device code is in it. Copied to another headset it shows "Key is locked to another headset". Edited by hand it shows "Key is not valid".
- **Delete the key:** remove `kestrel.key` (SideQuest, or clear the app's storage) and pressing Launch shows "No key on this headset". Mods do not start until the key is back. The app checks the key again right before it starts `run.sh`.
- **One key, one headset:** a key made with `--hwid` only works on that headset. A key made without `--hwid` locks to the first headset where it is activated: the bound `kestrel.key` then only works on that headset. But the `KST1...` line itself is not single-use: anyone who gets that line can activate it on their own headset. Keep the line private, and for a strict one-key-per-headset sale ask the buyer for their Device code (System > License) with the payment and make the key with `--hwid A1B2-C3D4-E5F6-0718`.
- **New headset or factory reset:** the device code changes (the Android ID changes), so make a new key for that buyer. A system update does not change the device code.
- **Limits:** the key check is offline. It stops a bound key file from being moved to another headset and stops a deleted key from running mods, but a person who takes the APK apart can patch the check out, and you cannot cancel a key you already sent. The license server (APK only; the website and preview never call it) adds records, not a block: **revoke** stops new activations, and a revoked or locked key shows a red Server row in System > License, but mods still start, because the offline key file is the check that runs. The app shows the key ID in System > License so you can see which key a buyer is using.

Seller commands (from the project folder that holds `kestrel/` and `kestrelapk/`):

```
python kestrelapk/tools/kestrel_key.py new --note "buyer@email"
python kestrelapk/tools/kestrel_key.py new --note "bob" --hwid A1B2-C3D4-E5F6-0718
python kestrelapk/tools/kestrel_key.py verify KST1...
python kestrelapk/tools/kestrel_key.py status
```

`new` prints the key line and records the key ID, date, bound device and note in `../kestrelapk/keys/issued.tsv` (your private list; not in git). The Key ID is printed in the same form the app shows in System > License (for example `75DC-9269-B5B0-5288`), so you can match a buyer's screenshot to your list. `verify` prints the same form. `status` reads `issued.tsv`, asks the license server about each key and prints one table: `active`, `not active` or `revoked`, with the headset and the note. It only reads; it never changes the server. `--server URL` checks another server (default: `backendUrl` from `kestrel/app/config.js`, or set `KESTREL_SERVER`); `--file PATH` reads another list. `init` makes the signing key once and prints the two values for `KeyCheck.java` (`PUBLIC_KEY_B64` and `LOCK_SECRET_B64`); it is already done on this PC (public key SHA-256 `6e20a8d57098db4354498cd911e643d7c06976d8476f491ed6b81605a1ca546b`). If you ever run `init --force`, put the new values into `KeyCheck.java` and rebuild the APK: old keys stop working with the new build.


## See it

```
python preview.py            # the launcher, in a 1280x720 landscape window
python preview.py --site     # the catalog website
python preview.py --shots    # save a PNG of every screen into screenshots/
```

In the preview, add `?lic=none`, `?lic=locked` or `?lic=bad` to `app/index.html` to see the license states. Add `?screen=game&sel=3` to open the game with no mod packs yet (UG). Any text that starts with `KST1.` and has three parts (for example `KST1.cHJldmlldy1rZXk.cHJldmlldy1zaWM`) activates as a valid key there; there is no real signature check in the preview.

Only Python 3 and Edge or Chrome are needed.

The screenshots in `screenshots/` were made with `python preview.py --shots`; the catalog tile shows `github.com/ItsThatDevMain/Kestral`. The preview uses `?shot=1`, which turns off the entrance animations so the pictures are the same every time. The website screenshot (`9-website.png`) shows the Cash App buy button from `app/config.js`; run `python preview.py --shots` again after you change the price or the Cash App link.

Flow: **Open** -> shelf -> pick a game -> **Launch** -> root side sheet -> install and run.
In the preview the root sheet is a stand-in for your root manager's own dialog.

## Layout

| Path | What it is |
| --- | --- |
| `app/` | The launcher UI. The APK shows this in a full-screen landscape WebView. Files: `index.html`, `styles.css`, `app.js`, `native.js`, `config.js`, `icon.png`. |
| `app/config.js` | Name, tagline, loader version, catalog repository, price (`price`), Cash App settings (`cashApp`, `cashUrl`) and the optional license server URL (`backendUrl`, empty = offline). |
| `games.json` | The catalog: every game and every mod version. |
| `games/<id>/` | Each game's cover picture. The mod zips are release assets, not files in git. |
| `index.html` | The website. Works as-is on GitHub Pages. |
| `worker/` | The private upload page. Only your IP address can open it. |
| `backend/` | License server (Flask on PythonAnywhere): key verify, activation record, status, revocation. Runs at `https://bu1q.pythonanywhere.com`; `backendUrl` in `app/config.js` points to it. See `backend/README.md`. |
| `tools/add_game.py` | Adds a game or a new mod version from the command line instead. |
| `screenshots/` | PNG of each screen: `1-home`, `2-games`, `3-game`, `4-editions`, `5-launching`, `6-root`, `7-root-refused`, `8-system`, `9-website` from `preview.py --shots`, plus `10-upload.png` from the upload page. The website uses `1-home.png`. |
| `.github/workflows/android.yml` | GitHub Actions workflow that checks the app build (`assembleDebug`). It does not upload the APK. |

## What a mod pack is

A pack is a `.zip` that contains a `run.sh` (at the top, or inside one folder). To start a game the launcher downloads the zip, checks its sha256, extracts it and runs `su -c "sh <folder>/run.sh"`. The script does the rest: it stages its own files, starts the game and reports when it is loaded. The catalog records where `run.sh` is as `entry`.

## Add a game or a new version

```
python tools/add_game.py my-game --name "My Game" --cover path/to/picture.png --package com.studio.mygame --desc "One line."
python tools/add_game.py my-game --name "My Game" --version 1.0.0 --zip path/to/mods.zip --cover path/to/picture.png --package com.studio.mygame --desc "One line." --note "First release"
python tools/add_game.py my-game --version 1.1.0 --zip path/to/mods.zip --note "What changed"
```

`--version` and `--zip` go together: give both to add a mod pack, or neither to list a new game with no packs yet (or to change the name, package, description or cover of a game already listed). A game with no packs shows as "No packs yet" and has no Launch button. Add `"comingSoon": true` to the game entry in `games.json` to show **Coming soon** instead (MonkRot has it; UG does not).

`--zip` does not copy the zip into this repository. First upload that same zip to GitHub as a release asset: release tag `<id>-v<version>`, asset `mods-<version>.zip` (for example tag `animal-company-v1.0.5`, asset `mods-1.0.5.zip`). Orion Drift is the one exception: its tags are `orion-v<version>` (for example `orion-v1.0.0`); `tools/add_game.py` and `worker/worker.js` use that prefix for Orion Drift, so new Orion versions, the upload page and Delete mods find the right release. `add_game.py` reads the local zip for its size, SHA-256 and file list and writes the release download URL in `zip`: `https://github.com/<repo>/releases/download/<id>-v<version>/mods-<version>.zip`. `<repo>` is the `repo` value in `app/config.js` (`ItsThatDevMain/Kestral`); pass `--repo owner/name` to use another one. Zips copied into `games/<id>/` by the older tool must be deleted by hand; the new tool copies nothing, and the upload page removes old copies when it deletes a mod.

Add `--restore` when the pack's `run.sh` accepts `--restore` (it puts the stock game files back and exits 0): the version entry then has `"restore": true`, and Kestrel 2.1.4 and newer shows a **Restore stock files** button on the game page for that installed version. The upload page has a **Restore stock files** checkbox that sets the same flag (`worker/worker.js`), or run `python tools/add_game.py <id> --version <v> --zip <zip> --restore --note "..."`, or edit `games.json` by hand. Orion Drift 2.0.2, 2.0.1 and 2.0.0 have the flag; 1.0.0 does not.

Then commit and push. Old versions stay listed, so Kestrel and the website can roll back to them, and a published version is never overwritten. To remove one, use the upload page's **Delete mods** tab (in `games.json`: delete the game or version and add the version number to `removed`, then delete its release, tag and cover on GitHub).

## Upload page (only your IP)

GitHub Pages is a plain file host: it cannot check who is visiting, and anything in its pages is readable by everyone. So the upload page is a small Cloudflare Worker in `worker/`. It checks the visitor's address on the server. Everyone else gets a 404, and your address is stored as a Worker secret, never in a page or in this repository.

The page has three tabs:

- **Mod** - the game name, the app package (`com.`), a description, the icon and the mods `.zip`, plus a version number. The zip becomes a GitHub Release asset and `games.json` is updated for you.
- **App update** - off in `worker/worker.js`: the page still shows the tab, but the worker returns an error, because publishing an APK would make it a public Release asset and add an `apk` link to `games.json`, which undoes the $5 gate. Ship builds by hand instead (see "Price: $5 (Cash App)").
- **Delete mods** - every published mod with its versions. Delete one version, or a whole mod. It comes out of `games.json` first, then its release, zip and icon are deleted from GitHub. This cannot be undone from the page. Copies already installed on a headset are not touched, and app updates are not listed here.

The website shows a change about a minute later, and the launcher within about five. Versions are never overwritten, and a deleted version number cannot be used again (`removed` in `games.json` keeps them): the launcher only compares numbers, so a headset with the old one would never fetch the new one.

One-time setup (free Cloudflare account needed):

1. `cd worker` then `npx wrangler deploy`. It prints your upload address. `wrangler.toml` already points at `ItsThatDevMain/Kestral`.
2. Open that address. It shows the IP you are visiting from.
3. `npx wrangler secret put ALLOWED_IPS` and paste that IP.
4. On GitHub: Settings > Developer settings > Fine-grained tokens. Create one for this repository only with **Contents: Read and write**.
5. `npx wrangler secret put GITHUB_TOKEN` and paste the token.

Limits: uploads up to 100 MB. If your internet provider changes your IP, repeat step 4. Anyone on your own network shares your IP and can open the page too.

After changing the Worker (`worker/worker.js`), run `cd worker` then `npx wrangler deploy` again to publish it. Secrets you already set stay in place.

Note on app updates: for one APK to install over another on the device, both must be signed with the same key. The CI build signs with the debug key, which can differ per runner, so a device may ask you to uninstall first. For seamless updates, build with a fixed signing key.

## Where it lives

- Repository: https://github.com/ItsThatDevMain/Kestral
- Website: https://itsthatdevmain.github.io/Kestral/
- Mod releases: https://github.com/ItsThatDevMain/Kestral/releases
- App build folder on this PC: `../kestrelapk/` (not in git)

## The Android app

`android/` is the app, package `com.kestrel.loader` (label **Kestrel**), version 2.1.6. It is a fullscreen landscape WebView that serves the shared UI from `app/` and adds a backend in `android/app/src/main/java/com/kestrel/loader/` that does the real device steps:

- `DeckActivity` - the WebView, its asset server and the fullscreen flags.
- `PackBridge` - the JavaScript bridge, exposed to the page as `KestrelNative`.
- `RootShell` - finds the root manager, runs `su` and cleans up processes.
- `PackTasks` - download, sha256 check, unzip, `su -c "sh run.sh"` and wait for the mods. It checks the license key first.
- `PackJob` - the state of one pack task.
- `KeyCheck` - offline key checks: seller signature, device code, bound key file lock. It has no Android imports, so it runs on a PC too.
- `License` - where the key file lives, how a pasted key is locked to the headset, and the NOKEY / KEYLOCK / KEYBAD check before `run.sh`.

The page talks to the bridge through `app/native.js` (`window.KestrelBridge`) and gets answers in `window.__ksResolve`. A pack is started when `run.sh` prints `armed`, `starting` or `injection`, and is ready when it prints `injection ok` or `injected`. The app needs a rooted device with a root manager (Magisk / KernelSU / SukiSU).

The bridge methods are `info`, `requestRoot`, `openManager`, `checkRoot`, `task`, `stop` and `license` (`{"action":"status"}` or `{"action":"activate","key":"KST1..."}`). Error codes used by the UI: `CANCELLED`, `BADPACK`, `MISSING`, `NOROOT`, `FAILED`, `STUCK`, `NOKEY`, `KEYLOCK`, `KEYBAD`.

Build it two ways:

- **On GitHub (check only):** the workflow in `.github/workflows/android.yml` runs `assembleDebug` on every push to check that the app compiles. It does not upload the APK (no artifact, no release asset), so a build from GitHub cannot be downloaded by buyers or anyone else.
- **Locally:** needs the Android SDK and a Java 17 runtime.
  ```
  cd android
  ./gradlew :app:assembleDebug
  ```
  The APK lands at `android/app/build/outputs/apk/debug/app-debug.apk`. Copy it to the headset and install it (allow installing from unknown sources).

For a paid build, do not push `v*` tags and do not use the upload page's **App update** tab: both put the APK in a public release. Add the version to `games.json` under `app` by hand instead, without an `apk` link.

The app reads the catalog from the GitHub repository in `app/config.js`, the same as the website, so a mod pushed through the upload page shows up in the app with no rebuild.
