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
import java.util.Locale;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;
import org.json.JSONObject;

final class PackTasks {

    static final String READY = ".ks-ready";

    private static final String[] RUN_MARKERS = {"armed", "starting", "injection"};

    private final Context ctx;
    private final RootShell root;
    private final License license;

    PackTasks(Context ctx, RootShell root, License license) {
        this.ctx = ctx;
        this.root = root;
        this.license = license;
        deleteTree(new File(ctx.getFilesDir(), "packs"));
        deleteTree(new File(ctx.getFilesDir(), ".stage"));
    }

    static Exception err(String code, String message) {
        return new Exception(code + ": " + message);
    }

    static void check(PackJob j) throws Exception {
        if (j.cancelled) {
            throw err("CANCELLED", "Cancelled");
        }
    }

    private File vaultDir(String gid) {
        File d = new File(ctx.getFilesDir(), "vault/" + safe(gid));
        d.mkdirs();
        return d;
    }

    private File blobFile(String gid, String ver) {
        return new File(vaultDir(gid), "mods-" + safe(ver) + ".kpack");
    }

    private File wrapFile(String gid, String ver) {
        return new File(vaultDir(gid), "mods-" + safe(ver) + ".wrap");
    }

    private File stageBase(String gid) {
        return new File(ctx.getFilesDir(), ".stage/" + safe(gid));
    }

    private File stageDir(String gid, String ver) {
        return new File(stageBase(gid), safe(ver));
    }

    void download(PackJob j, String gid, JSONObject v) throws Exception {
        license.ensure();
        String key = license.rawKey();
        if (key.isEmpty()) {
            throw err("KEYBAD", "No key on this headset. Paste your key in System > License.");
        }
        String url = v.getString("zip");
        String ver = v.getString("version");
        File blob = blobFile(gid, ver);
        File wrap = wrapFile(gid, ver);
        File part = new File(blob.getParentFile(), blob.getName() + "." + System.nanoTime() + ".part");
        File wpart = new File(wrap.getParentFile(), wrap.getName() + "." + System.nanoTime() + ".wpart");
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setInstanceFollowRedirects(true);
        c.setConnectTimeout(20000);
        c.setReadTimeout(120000);
        c.setRequestProperty("X-Kestrel-Key", key);
        c.setRequestProperty("X-Kestrel-Device", license.hwid());
        c.setRequestProperty("Accept", "application/octet-stream");
        c.connect();
        try {
            int code = c.getResponseCode();
            if (code / 100 != 2) {
                throw httpFailure(code, readError(c));
            }
            String wrapped = c.getHeaderField("X-Kestrel-Wrap");
            if (wrapped == null || wrapped.trim().isEmpty()) {
                throw err("FAILED", "The server did not send a pack key");
            }
            byte[] wrapBytes;
            try {
                wrapBytes = VaultCrypto.b64(wrapped);
            } catch (Exception e) {
                throw err("FAILED", "The server sent a bad pack key");
            }
            if (wrapBytes.length < 28 || wrapBytes.length > 4096) {
                throw err("FAILED", "The server sent a bad pack key");
            }
            try (InputStream in = c.getInputStream(); FileOutputStream out = new FileOutputStream(part)) {
                byte[] buf = new byte[65536];
                int r;
                while ((r = in.read(buf)) > 0) {
                    check(j);
                    out.write(buf, 0, r);
                }
                out.flush();
                out.getFD().sync();
            }
            try (FileOutputStream out = new FileOutputStream(wpart)) {
                out.write(wrapBytes);
                out.flush();
                out.getFD().sync();
            }
            check(j);
            blob.delete();
            wrap.delete();
            if (!part.renameTo(blob) || !wpart.renameTo(wrap)) {
                blob.delete();
                wrap.delete();
                throw new Exception("Could not save the download");
            }
            j.blob = blob;
            j.wrap = wrap;
        } finally {
            part.delete();
            wpart.delete();
            c.disconnect();
        }
    }

    private static String readError(HttpURLConnection c) {
        try (InputStream in = c.getErrorStream()) {
            if (in == null) {
                return "";
            }
            byte[] buf = new byte[4096];
            int n = 0;
            int r;
            while (n < buf.length && (r = in.read(buf, n, buf.length - n)) > 0) {
                n += r;
            }
            return new String(buf, 0, n, "UTF-8");
        } catch (Exception e) {
            return "";
        }
    }

    private static Exception httpFailure(int code, String body) {
        String error = "", detail = "";
        try {
            JSONObject o = new JSONObject(body);
            error = o.optString("error", "");
            detail = o.optString("detail", "");
        } catch (Exception e) {
            detail = body == null ? "" : body.trim();
        }
        if (detail.length() > 260) {
            detail = detail.substring(0, 260);
        }
        if ("locked".equals(error)) {
            return err("KEYLOCK", detail.isEmpty() ? "This key is locked to another headset." : detail);
        }
        if ("bad_key".equals(error) || "key_disabled".equals(error) || "expired".equals(error)
                || "no_license".equals(error) || "unauthorized".equals(error)) {
            return err("KEYBAD", detail.isEmpty() ? "This key cannot be used." : detail);
        }
        if ("no_pack".equals(error) || code == 404) {
            return err("FAILED", detail.isEmpty() ? "This pack is not in your plan." : detail);
        }
        return err("FAILED", "Download failed (HTTP " + code + ")" + (detail.isEmpty() ? "" : ": " + detail));
    }

    private byte[] contentKey(File wrap) throws Exception {
        String key = license.rawKey();
        if (key.isEmpty()) {
            throw err("KEYBAD", "No key on this headset. Paste your key in System > License.");
        }
        byte[] wrapped = readSmall(wrap);
        try {
            return VaultCrypto.cipherKey(wrapped, key, license.hwid());
        } catch (Exception e) {
            throw err("KEYBAD", "This pack is locked to another key or headset. Press Try again.");
        }
    }

    private static byte[] readSmall(File f) throws IOException {
        long len = f.length();
        if (len <= 0 || len > 4096) {
            throw new IOException("The pack key file is not valid");
        }
        byte[] out = new byte[(int) len];
        try (InputStream in = new FileInputStream(f)) {
            int got = 0;
            while (got < out.length) {
                int r = in.read(out, got, out.length - got);
                if (r < 0) {
                    break;
                }
                got += r;
            }
            if (got != out.length) {
                throw new IOException("The pack key file is not valid");
            }
        }
        return out;
    }

    void verify(PackJob j, JSONObject v) throws Exception {
        if (j.blob == null || !j.blob.isFile() || j.wrap == null || !j.wrap.isFile()) {
            throw new Exception("Nothing downloaded to verify");
        }
        String want = v != null ? v.optString("sha256", "") : "";
        byte[] ck = contentKey(j.wrap);
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        long total = 0;
        try (InputStream in = VaultCrypto.decrypt(j.blob, ck)) {
            byte[] buf = new byte[65536];
            for (int r; (r = in.read(buf)) > 0; ) {
                md.update(buf, 0, r);
                total += r;
            }
        } catch (IOException e) {
            throw new Exception("The pack file is damaged; download may be corrupt");
        }
        if (total == 0) {
            throw err("BADPACK", "The pack is empty");
        }
        if (!want.isEmpty() && !VaultCrypto.hex(md.digest()).equalsIgnoreCase(want)) {
            throw new Exception("Checksum does not match; download may be corrupt");
        }
    }

    void extract(PackJob j, String gid, JSONObject v) throws Exception {
        if (j.blob == null || !j.blob.isFile() || j.wrap == null || !j.wrap.isFile()) {
            throw err("MISSING", "The pack is not on this device");
        }
        String ver = v.getString("version");
        File dir = stageDir(gid, ver);
        deleteTree(dir);
        if (!dir.mkdirs()) {
            throw new Exception("Could not make room for the pack");
        }
        lockDown(dir);
        String rootPath = dir.getCanonicalPath() + File.separator;
        byte[] ck = contentKey(j.wrap);
        try (ZipInputStream zin = new ZipInputStream(VaultCrypto.decrypt(j.blob, ck))) {
            ZipEntry e;
            while ((e = zin.getNextEntry()) != null) {
                check(j);
                File out = new File(dir, e.getName());
                if (!out.getCanonicalPath().startsWith(rootPath)) {
                    deleteTree(dir);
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
        } catch (IOException e) {
            deleteTree(dir);
            throw err("BADPACK", "The pack file is damaged or was changed");
        }
        j.entry = v.optString("entry", "");
        if (j.entry.isEmpty()) {
            j.entry = findRunSh(dir, dir.getPath().length() + 1);
        }
        if (j.entry == null || j.entry.isEmpty()) {
            deleteTree(dir);
            throw err("BADPACK", "This pack has no run.sh");
        }
        new File(dir, READY).createNewFile();
        j.dir = dir;
        j.stageRoot = stageBase(gid);
    }

    private static void lockDown(File d) {
        try {
            d.setReadable(false, false);
            d.setWritable(false, false);
            d.setExecutable(false, false);
            d.setReadable(true, true);
            d.setWritable(true, true);
            d.setExecutable(true, true);
        } catch (Exception e) {

        }
    }

    private File resolvePack(PackJob j, String gid, JSONObject v) throws Exception {
        String ver = v.getString("version");
        File dir = stageDir(gid, ver);
        j.stageRoot = stageBase(gid);
        if (!new File(dir, READY).exists()) {
            File blob = blobFile(gid, ver);
            File wrap = wrapFile(gid, ver);
            if (!blob.isFile() || !wrap.isFile()) {
                throw err("MISSING", "The pack is not on this device");
            }
            j.blob = blob;
            j.wrap = wrap;
            extract(j, gid, v);
            dir = j.dir;
        }
        String entry = v.optString("entry", "");
        if (entry.isEmpty()) {
            entry = findRunSh(dir, dir.getPath().length() + 1);
        }
        if (entry == null || entry.isEmpty()) {
            throw err("BADPACK", "This pack has no run.sh");
        }
        File script = new File(dir, entry);
        if (!script.exists()) {
            throw err("MISSING", "run.sh is missing from the pack");
        }
        j.dir = dir;
        j.entry = entry;
        return script;
    }

    void run(PackJob j, String gid, JSONObject v) throws Exception {
        license.ensure();
        if (!root.hasRoot()) {
            throw err("NOROOT", "Root was refused");
        }
        check(j);
        if (j.proc != null && j.proc.isAlive()) {
            kill(j);
        }
        File script = resolvePack(j, gid, v);
        check(j);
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
        final File stageRoot = stageBase(gid);
        Thread reader = logThread(j, p);
        reader.start();
        Thread cleaner = new Thread(() -> {
            try {
                p.waitFor();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
            synchronized (PackTasks.this) {
                if (j.proc == p) {
                    deleteTree(stageRoot);
                    j.dir = null;
                    j.entry = null;
                    j.stageRoot = null;
                }
            }
        });
        cleaner.setDaemon(true);
        cleaner.start();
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

    void restore(PackJob j, String gid, JSONObject v) throws Exception {
        if (v == null || !v.optBoolean("restore", false)) {
            throw err("BADPACK", "This pack cannot restore stock files");
        }
        if (!root.hasRoot()) {
            throw err("NOROOT", "Root was refused");
        }
        check(j);
        kill(j);
        File script = resolvePack(j, gid, v);
        check(j);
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
        synchronized (this) {
            deleteTree(j.stageRoot);
            j.dir = null;
            j.entry = null;
            j.stageRoot = null;
            if (j.proc == p) {
                j.proc = null;
            }
        }
    }

    void uninstall(PackJob j, String gid, JSONObject v, String pkg) throws Exception {
        if (!root.hasRoot()) {
            throw err("NOROOT", "Root was refused");
        }
        check(j);
        kill(j);
        String ver = v != null ? v.optString("version", "") : "";
        File script = null;
        if (!ver.isEmpty()) {
            try {
                j.blob = blobFile(gid, ver);
                j.wrap = wrapFile(gid, ver);
                if (j.blob.isFile() && j.wrap.isFile()) {
                    extract(j, gid, v);
                    script = new File(j.dir, j.entry);
                }
            } catch (Exception e) {
                script = null;
            }
        }
        boolean restore = v != null && v.optBoolean("restore", false);
        if (pkg != null && pkg.matches("[A-Za-z0-9_.]+")) {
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
        deleteTree(stageBase(gid));
        deleteTree(vaultDir(gid));
        deleteTree(new File(ctx.getFilesDir(), "packs/" + safe(gid)));
        j.dir = null;
        j.entry = null;
        j.stageRoot = null;
        j.blob = null;
        j.wrap = null;
    }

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

            }
        });
        t.setDaemon(true);
        return t;
    }

    void kill(PackJob j) {
        root.killTree(j.proc, j.dir, j.entry);
        j.proc = null;
        synchronized (this) {
            if (j.stageRoot != null) {
                deleteTree(j.stageRoot);
            }
            j.dir = null;
            j.entry = null;
            j.stageRoot = null;
        }
    }

    private Exception scriptFailure(PackJob j) {
        return root.hasRoot()
                ? err("FAILED", tail(j.log))
                : err("NOROOT", "Root went away while run.sh was running");
    }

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
