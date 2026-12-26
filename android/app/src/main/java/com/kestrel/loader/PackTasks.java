package com.kestrel.loader;

import android.content.Context;
import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;
import org.json.JSONObject;

/**
 * The mod-pack pipeline. Each step works on one PackJob:
 *   download -> verify (sha256) -> extract (zip) -> run (su -c "sh run.sh") -> wait
 *
 * A pack is a zip with a run.sh start script. It lives in
 * files/packs/<game>/mods-<version>.zip and is unpacked to files/packs/<game>/<version>/.
 * "run" is done when run.sh prints "armed" or "starting" or "injection".
 * "wait" is done when the log then shows "injection ok" or "injected".
 * "restore" is a separate step for packs that put stock files back: it runs
 * "sh run.sh --restore" as root and is done when the script exits 0.
 * "uninstall" removes the pack: it stops the game, runs "--restore" (when the
 * catalog version has "restore": true) and "--clean", removes the staged
 * files and logs Kestrel wrote in /data/local/tmp, and deletes the pack files
 * from the app. It needs root but no license key.
 */
final class PackTasks {
    /** Marker file for a fully extracted pack folder. */
    static final String READY = ".ks-ready";

    /** The pack's run.sh prints one of these to show that injection started. */
    private static final String[] RUN_MARKERS = {"armed", "starting", "injection"};
    /** ...and one of these to show that the mods are loaded. */
    private static final String[] DONE_MARKERS = {"injection ok", "injected"};

    private final Context ctx;
    private final RootShell root;
    private final License license;

    PackTasks(Context ctx, RootShell root, License license) {
        this.ctx = ctx;
        this.root = root;
        this.license = license;
    }

    /** An error with a code prefix, for example "NOROOT: Root was refused". */
    static Exception err(String code, String message) {
        return new Exception(code + ": " + message);
    }

    static void check(PackJob j) throws Exception {
        if (j.cancelled) {
            throw err("CANCELLED", "Cancelled");
        }
    }

    private File packDir(String gid) {
        File d = new File(ctx.getFilesDir(), "packs/" + safe(gid));
        d.mkdirs();
        return d;
    }

    /** Download the pack zip to files/packs/<game>/mods-<version>.zip through a .part file. */
    void download(PackJob j, String gid, JSONObject v) throws Exception {
        String url = v.getString("zip");
        File zip = new File(packDir(gid), "mods-" + safe(v.getString("version")) + ".zip");
        File part = new File(packDir(gid), zip.getName() + "." + System.nanoTime() + ".part");
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setInstanceFollowRedirects(true);
        c.setConnectTimeout(20000);
        c.setReadTimeout(60000);
        c.connect();
        try {
            if (c.getResponseCode() / 100 != 2) {
                throw new Exception("Download failed (HTTP " + c.getResponseCode() + ")");
            }
            try (InputStream in = c.getInputStream(); OutputStream out = new FileOutputStream(part)) {
                byte[] buf = new byte[65536];
                int r;
                while ((r = in.read(buf)) > 0) {
                    check(j);
                    out.write(buf, 0, r);
                }
                out.flush();
            }
            check(j);
            zip.delete();
            if (!part.renameTo(zip)) {
                throw new Exception("Could not save the download");
            }
            j.zip = zip;
        } finally {
            part.delete();
            c.disconnect();
        }
    }

    /** Compare the sha256 of the downloaded zip with the catalog value, when there is one. */
    void verify(PackJob j, JSONObject v) throws Exception {
        String want = v != null ? v.optString("sha256", "") : "";
        if (want.isEmpty()) {
            return;
        }
        if (j.zip == null || !j.zip.exists()) {
            throw new Exception("Nothing downloaded to verify");
        }
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        try (InputStream in = new FileInputStream(j.zip)) {
            byte[] buf = new byte[65536];
            for (int r; (r = in.read(buf)) > 0; ) {
                md.update(buf, 0, r);
            }
        }
        StringBuilder sb = new StringBuilder();
        for (byte b : md.digest()) {
            sb.append(String.format(Locale.US, "%02x", b));
        }
        if (!sb.toString().equalsIgnoreCase(want)) {
            throw new Exception("Checksum does not match; download may be corrupt");
        }
    }

    /** Unzip the pack into files/packs/<game>/<version>/ and find its run.sh. */
    void extract(PackJob j, String gid, JSONObject v) throws Exception {
        if (j.zip == null || !j.zip.exists()) {
            throw new Exception("Nothing downloaded to extract");
        }
        j.dir = new File(packDir(gid), safe(v.getString("version")));
        deleteTree(j.dir);
        j.dir.mkdirs();
        String rootPath = j.dir.getCanonicalPath() + File.separator;
        try (ZipInputStream zin = new ZipInputStream(new FileInputStream(j.zip))) {
            ZipEntry e;
            while ((e = zin.getNextEntry()) != null) {
                check(j);
                File out = new File(j.dir, e.getName());
                if (!out.getCanonicalPath().startsWith(rootPath)) {
                    throw err("BADPACK", "Unsafe path in zip: " + e.getName());
                }
                if (e.isDirectory()) {
                    out.mkdirs();
                } else {
                    File parent = out.getParentFile();
                    if (parent != null) {
                        parent.mkdirs();
                    }
                    try (OutputStream os = new FileOutputStream(out)) {
                        copy(zin, os);
                    }
                }
                zin.closeEntry();
            }
        }
        j.entry = v.optString("entry", "");
        if (j.entry.isEmpty()) {
            j.entry = findRunSh(j.dir, j.dir.getPath().length() + 1);
        }
        if (j.entry == null || j.entry.isEmpty()) {
            throw err("BADPACK", "This pack has no run.sh");
        }
        new File(j.dir, READY).createNewFile();
    }

    /** Find the unpacked pack folder and its run.sh, unless this job already has them. */
    private File resolvePack(PackJob j, String gid, JSONObject v) throws Exception {
        if (j.dir == null || j.entry == null) {
            File dir = new File(packDir(gid), safe(v.getString("version")));
            if (!new File(dir, READY).exists()) {
                throw err("MISSING", "The pack is not on this device");
            }
            String entry = v.optString("entry", "");
            if (entry.isEmpty()) {
                entry = findRunSh(dir, dir.getPath().length() + 1);
            }
            if (entry == null || entry.isEmpty()) {
                throw err("BADPACK", "This pack has no run.sh");
            }
            j.dir = dir;
            j.entry = entry;
        }
        File script = new File(j.dir, j.entry);
        if (!script.exists()) {
            throw err("MISSING", "run.sh is missing from the pack");
        }
        return script;
    }

    /**
     * Start "su -c 'sh run.sh'" and wait up to 12 s for the first marker in its log.
     * The license key is checked first: with no key, a key locked to another headset
     * or a damaged key file, the mods do not start (NOKEY, KEYLOCK, KEYBAD).
     */
    void run(PackJob j, String gid, JSONObject v) throws Exception {
        license.ensure();
        File script = resolvePack(j, gid, v);
        if (!root.hasRoot()) {
            throw err("NOROOT", "Root was refused");
        }
        check(j);
        kill(j);
        final StringBuilder log = j.log;
        synchronized (log) {
            log.setLength(0);
        }
        j.lastOutput = System.currentTimeMillis();
        String cmd = "sh " + RootShell.shQuote(script.getAbsolutePath());
        try {
            j.proc = root.start(cmd);
        } catch (IOException e) {
            throw err("NOROOT", "su could not be started");
        }
        if (j.cancelled) {
            kill(j);
            check(j);
        }
        final Process p = j.proc;
        Thread reader = logThread(j, p);
        reader.start();
        long deadline = System.currentTimeMillis() + 12000;
        while (System.currentTimeMillis() < deadline) {
            check(j);
            if (marked(log, RUN_MARKERS)) {
                return;
            }
            if (!p.isAlive()) {
                reader.join(1000L);
                if (p.exitValue() != 0) {
                    throw scriptFailure(j);
                }
                return;
            }
            Thread.sleep(150L);
        }
    }

    /**
     * Put the stock game files back: run "sh run.sh --restore" as root and wait
     * for it to finish. Only catalog versions with "restore": true show this
     * in the app. No license check: restoring must always work.
     * Done when the script exits 0; gives up with STUCK after 60 s without
     * output or 120 s in total, and with NOROOT when root is gone.
     */
    void restore(PackJob j, String gid, JSONObject v) throws Exception {
        if (v == null || !v.optBoolean("restore", false)) {
            throw err("BADPACK", "This pack cannot restore stock files");
        }
        File script = resolvePack(j, gid, v);
        if (!root.hasRoot()) {
            throw err("NOROOT", "Root was refused");
        }
        check(j);
        kill(j);
        final StringBuilder log = j.log;
        synchronized (log) {
            log.setLength(0);
        }
        j.lastOutput = System.currentTimeMillis();
        String cmd = "sh " + RootShell.shQuote(script.getAbsolutePath()) + " --restore";
        final Process p;
        try {
            p = root.start(cmd);
        } catch (IOException e) {
            throw err("NOROOT", "su could not be started");
        }
        j.proc = p;
        if (j.cancelled) {
            kill(j);
            check(j);
        }
        Thread reader = logThread(j, p);
        reader.start();
        long start = System.currentTimeMillis();
        long rootCheck = start;
        while (true) {
            check(j);
            if (!p.isAlive()) {
                reader.join(2000L);
                break;
            }
            long now = System.currentTimeMillis();
            if (now - rootCheck > 20000L) {
                rootCheck = now;
                if (!root.hasRoot()) {
                    kill(j);
                    throw err("NOROOT", "Root went away while run.sh was running");
                }
            }
            long idle = now - Math.max(j.lastOutput, start);
            if (idle > 60000L || now - start > 120000L) {
                kill(j);
                throw err("STUCK", tail(j.log));
            }
            Thread.sleep(150L);
        }
        if (p.exitValue() != 0) {
            throw scriptFailure(j);
        }
    }

    /**
     * Remove the mod pack from the headset and from the app: stop the game,
     * put stock files back when the catalog version says "restore": true
     * (run.sh --restore, must pass), run the pack's own cleanup (run.sh --clean,
     * best effort), remove Kestrel's staged files and logs in /data/local/tmp,
     * then delete files/packs/<game>. No license check: uninstalling must always
     * work. Fails with NOROOT when root is gone, FAILED/STUCK when --restore
     * fails (the pack files stay so the user can try again).
     */
    void uninstall(PackJob j, String gid, JSONObject v, String pkg) throws Exception {
        if (!root.hasRoot()) {
            throw err("NOROOT", "Root was refused");
        }
        check(j);
        kill(j);
        File script = findPackScript(j, gid, v);
        boolean restore = v != null && v.optBoolean("restore", false);
        if (pkg != null && pkg.matches("[A-Za-z0-9_.]+")) {
            // Stop the game and any injector started for it ([i]njector cannot match this shell).
            runRoot("am force-stop " + pkg + "; pkill -f '[i]njector.*" + pkg + "' 2>/dev/null; true", 15000L);
            check(j);
        }
        if (script != null && restore) {
            runScript(j, script, "--restore", true);
        }
        check(j);
        if (script != null) {
            runScript(j, script, "--clean", false);
        }
        check(j);
        runRoot(cleanupCommand(), 30000L);
        check(j);
        deleteTree(new File(ctx.getFilesDir(), "packs/" + safe(gid)));
    }

    /** The unpacked pack's run.sh on this device, or null when the pack files are gone. */
    private File findPackScript(PackJob j, String gid, JSONObject v) {
        File base = new File(ctx.getFilesDir(), "packs/" + safe(gid));
        List<File> dirs = new ArrayList<>();
        if (v != null) {
            dirs.add(new File(base, safe(v.optString("version", ""))));
        }
        File[] kids = base.listFiles();
        if (kids != null) {
            for (File k : kids) {
                if (k.isDirectory()) {
                    dirs.add(k);
                }
            }
        }
        for (File d : dirs) {
            if (!new File(d, READY).exists()) {
                continue;
            }
            String entry = v != null ? v.optString("entry", "") : "";
            if (entry.isEmpty()) {
                entry = findRunSh(d, d.getPath().length() + 1);
            }
            if (entry == null || entry.isEmpty()) {
                continue;
            }
            File s = new File(d, entry);
            if (s.exists()) {
                j.dir = d;
                j.entry = entry;
                return s;
            }
        }
        return null;
    }

    /** Run one root shell command and wait for it; the output is not kept. */
    private void runRoot(String cmd, long waitMs) throws Exception {
        Process p;
        try {
            p = root.start(cmd);
        } catch (IOException e) {
            throw err("NOROOT", "su could not be started");
        }
        try {
            if (!p.waitFor(waitMs, java.util.concurrent.TimeUnit.MILLISECONDS)) {
                p.destroy();
            }
        } catch (InterruptedException e) {
            p.destroy();
            Thread.currentThread().interrupt();
        }
    }

    /**
     * Run "sh run.sh <arg>" as root and wait for it to exit. With mustPass a
     * non-zero exit throws FAILED; otherwise the exit code is ignored (the
     * --clean step is best effort: not every pack version knows the option and
     * the game lib folder may already be clean).
     */
    private void runScript(PackJob j, File script, String arg, boolean mustPass) throws Exception {
        final StringBuilder log = j.log;
        synchronized (log) {
            log.setLength(0);
        }
        j.lastOutput = System.currentTimeMillis();
        String cmd = "sh " + RootShell.shQuote(script.getAbsolutePath()) + " " + arg;
        final Process p;
        try {
            p = root.start(cmd);
        } catch (IOException e) {
            throw err("NOROOT", "su could not be started");
        }
        j.proc = p;
        if (j.cancelled) {
            kill(j);
            check(j);
        }
        Thread reader = logThread(j, p);
        reader.start();
        long start = System.currentTimeMillis();
        long rootCheck = start;
        while (true) {
            check(j);
            if (!p.isAlive()) {
                reader.join(2000L);
                break;
            }
            long now = System.currentTimeMillis();
            if (now - rootCheck > 20000L) {
                rootCheck = now;
                if (!root.hasRoot()) {
                    kill(j);
                    throw err("NOROOT", "Root went away while run.sh was running");
                }
            }
            long idle = now - Math.max(j.lastOutput, start);
            if (idle > 60000L || now - start > 120000L) {
                kill(j);
                throw err("STUCK", tail(j.log));
            }
            Thread.sleep(150L);
        }
        if (p.exitValue() != 0 && mustPass) {
            throw scriptFailure(j);
        }
    }

    /** Shell command (as root) that removes Kestrel's staged files and logs in /data/local/tmp. */
    private static String cleanupCommand() {
        String t = "/data/local/tmp";
        return "rm -rf " + t + "/kestrel_rootbypass " + t + "/orion_paks_stage; "
                + "rm -f " + t + "/kestrel_injector " + t + "/bu1q_injector " + t + "/gilla_injector "
                + t + "/orion_injector " + t + "/monkrotinjector " + t + "/libmonkrotoverlay.so "
                + t + "/KestrelMenu.log " + t + "/kestrel_overlay.log "
                + t + "/gilla_rt.log " + t + "/gilla_rt.menu.log "
                + t + "/orion_rt.log " + t + "/orion_rt.menu.log " + t + "/orion_obb.log "
                + t + "/orion_obb.apply.log " + t + "/orion_obbpatch.jar " + t + "/orion_paks_assets.txt "
                + t + "/monkrot_overlay.log " + t + "/monkrot_wire.log " + t + "/monkrot_guard.log "
                + t + "/.KestrelRootBypass.out; "
                + "rm -f " + t + "/*.run.log " + t + "/.*.inj " + t + "/.kestrel_diag.* " + t + "/.kestrel_menu.*; true";
    }

    /** Copy stdout+stderr of p into j.log until the stream closes. */
    private Thread logThread(final PackJob j, final Process p) {
        Thread t = new Thread(() -> {
            try (BufferedReader br = new BufferedReader(new InputStreamReader(p.getInputStream()))) {
                String line;
                while ((line = br.readLine()) != null && j.proc == p) {
                    synchronized (j.log) {
                        j.log.append(line).append('\n');
                    }
                    j.lastOutput = System.currentTimeMillis();
                }
            } catch (Exception e) {
                // the script closed its output
            }
        });
        t.setDaemon(true);
        return t;
    }

    /**
     * Wait until the log shows "injection ok" or "injected".
     * Gives up with STUCK after 60 s without output or 180 s in total,
     * and with NOROOT when root is gone.
     */
    void awaitReady(PackJob j) throws Exception {
        Process p = j.proc;
        if (p == null) {
            return;
        }
        long start = System.currentTimeMillis();
        long rootCheck = start;
        while (true) {
            check(j);
            if (marked(j.log, DONE_MARKERS)) {
                return;
            }
            if (!p.isAlive()) {
                Thread.sleep(300L);
                if (marked(j.log, DONE_MARKERS)) {
                    return;
                }
                if (p.exitValue() == 0) {
                    return;
                }
                throw scriptFailure(j);
            }
            long now = System.currentTimeMillis();
            if (now - rootCheck > 20000L) {
                rootCheck = now;
                if (!root.hasRoot()) {
                    throw err("NOROOT", "Root went away while run.sh was running");
                }
            }
            long idle = now - Math.max(j.lastOutput, start);
            if (idle > 60000L || now - start > 180000L) {
                boolean quiet;
                synchronized (j.log) {
                    quiet = j.log.toString().trim().isEmpty();
                }
                throw err("STUCK", quiet ? "No output from run.sh" : tail(j.log));
            }
            Thread.sleep(300L);
        }
    }

    /** Stop the script of this job, if it is still running. */
    void kill(PackJob j) {
        root.killTree(j.proc, j.dir, j.entry);
    }

    private Exception scriptFailure(PackJob j) {
        return root.hasRoot()
                ? err("FAILED", tail(j.log))
                : err("NOROOT", "Root went away while run.sh was running");
    }

    // ---- small helpers ------------------------------------------------------

    private static boolean marked(StringBuilder log, String[] needles) {
        synchronized (log) {
            String text = log.toString().toLowerCase(Locale.US);
            for (String n : needles) {
                if (text.contains(n)) {
                    return true;
                }
            }
            return false;
        }
    }

    /** Last 3 log lines joined with " / ", at most 300 characters. */
    private static String tail(StringBuilder log) {
        String s;
        synchronized (log) {
            s = log.toString().trim();
        }
        if (s.isEmpty()) {
            return "The start script reported an error";
        }
        String[] lines = s.split("\n");
        StringBuilder out = new StringBuilder();
        for (int i = Math.max(0, lines.length - 3); i < lines.length; i++) {
            if (out.length() > 0) {
                out.append(" / ");
            }
            out.append(lines[i].trim());
        }
        String t = out.toString();
        return t.length() > 300 ? t.substring(t.length() - 300) : t;
    }

    /** Find run.sh in the pack folder (top level or any sub folder). */
    private static String findRunSh(File dir, int cut) {
        File[] kids = dir.listFiles();
        if (kids == null) {
            return null;
        }
        for (File f : kids) {
            if (f.isFile() && f.getName().equals("run.sh")) {
                return f.getPath().substring(cut);
            }
        }
        for (File f : kids) {
            if (f.isDirectory()) {
                String hit = findRunSh(f, cut);
                if (hit != null) {
                    return hit;
                }
            }
        }
        return null;
    }

    private static void copy(InputStream in, OutputStream out) throws Exception {
        byte[] buf = new byte[65536];
        int r;
        while ((r = in.read(buf)) > 0) {
            out.write(buf, 0, r);
        }
        out.flush();
    }

    private static void deleteTree(File f) {
        if (f == null || !f.exists()) {
            return;
        }
        if (f.isDirectory()) {
            File[] kids = f.listFiles();
            if (kids != null) {
                for (File k : kids) {
                    deleteTree(k);
                }
            }
        }
        f.delete();
    }

    private static String safe(String s) {
        return s.replaceAll("[^A-Za-z0-9._-]", "_");
    }
}
