package com.kestrel.loader;

import android.content.Context;
import android.os.Build;
import android.provider.Settings;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import org.json.JSONObject;

/**
 * The license key on this headset.
 *
 * The key lives in one file: Android/data/com.kestrel.loader/files/kestrel.key
 * (the app's own folder on shared storage, so it needs no permission and can be
 * reached with SideQuest or adb). A buyer can paste the key in System > License,
 * or copy kestrel.key into that folder. The first time the app sees a seller key
 * it writes this headset's device code (HWID) and a lock into the file: the key
 * is now locked to this headset only. Delete the file and mods will not start.
 *
 * This is an offline check stored on the device. It stops key sharing and
 * deleting the key, but a person who takes the APK apart can patch it out.
 */
final class License {
    static final String FILE_NAME = "kestrel.key";
    private static final int MAX_BYTES = 65536;
    private final Context ctx;

    License(Context ctx) {
        this.ctx = ctx;
    }

    /** The app's folder on shared storage (Android/data/com.kestrel.loader/files). */
    File folder() {
        File ext = ctx.getExternalFilesDir(null);
        return ext != null ? ext : ctx.getFilesDir();
    }

    File file() {
        return new File(folder(), FILE_NAME);
    }

    String path() {
        return file().getAbsolutePath();
    }

    /** This headset's device code: 16 hex characters from the Android ID and the build. */
    String hwid() {
        String id = "";
        try {
            id = Settings.Secure.getString(ctx.getContentResolver(), Settings.Secure.ANDROID_ID);
        } catch (Exception e) {
            // no Android ID: the build fields still make a code
        }
        return KeyCheck.makeHwid(id, Build.FINGERPRINT, Build.BOARD, Build.MODEL);
    }

    /** What the page shows in System > License. state is "ok", "locked", "bad" or "none". */
    static final class Status {
        String state = "none";
        String keyId = "";
        String note = "";
        String hwid = "";    // this headset, pretty
        String bound = "";   // headset the key is locked to, pretty
        String detail = "";
        String file = "";
        String rawHwid = "";   // this headset, 16 hex; used for checks, not sent to the page

        JSONObject json() {
            JSONObject o = new JSONObject();
            try {
                o.put("state", state);
                o.put("keyId", keyId);
                o.put("note", note);
                o.put("hwid", hwid);
                o.put("bound", bound);
                o.put("detail", detail);
                o.put("file", file);
            } catch (Exception e) {
                // JSONObject.put(String, String) does not throw
            }
            return o;
        }
    }

    /**
     * Read the key file and report its state. A file that holds a bare seller key
     * is locked to this headset here, and the file is written back bound.
     */
    Status status() {
        Status st = start();
        File f = file();
        if (!f.isFile()) {
            st.state = "none";
            st.detail = "No key file on this headset yet.";
            return st;
        }
        String text = read(f);
        if (text == null) {
            st.state = "bad";
            st.detail = "The key file could not be read.";
            return st;
        }
        String t = text.trim();
        if (t.isEmpty()) {
            st.state = "none";
            st.detail = "The key file is empty.";
            return st;
        }
        if (KeyCheck.looksLikeBareKey(t)) {
            KeyCheck.Info info;
            try {
                info = KeyCheck.verify(t);
            } catch (KeyCheck.Bad e) {
                st.state = "bad";
                st.detail = e.getMessage();
                return st;
            }
            fill(st, info);
            if (!info.hwid.isEmpty() && !info.hwid.equals(st.rawHwid)) {
                st.state = "locked";
                st.bound = KeyCheck.pretty(info.hwid);
                st.detail = "This key is locked to another headset.";
                return st;
            }
            try {
                write(f, KeyCheck.bind(t, st.rawHwid));
            } catch (Exception e) {
                st.state = "bad";
                st.detail = "Could not lock the key on this headset: " + e.getMessage();
                return st;
            }
            st.state = "ok";
            st.bound = KeyCheck.pretty(st.rawHwid);
            st.detail = "";
            return st;
        }
        KeyCheck.Result r = KeyCheck.checkFile(t, st.rawHwid);
        st.state = r.state;
        st.detail = r.detail;
        if (r.info != null) {
            fill(st, r.info);
        }
        if (r.hwid != null && !r.hwid.isEmpty()) {
            st.bound = KeyCheck.pretty(r.hwid);
        }
        return st;
    }

    /**
     * Lock a key to this headset and save it as the key file. Takes the key text
     * from the seller (KST1...) or the text of a kestrel.key file. Never throws:
     * a wrong key comes back as state "locked" or "bad" with a reason.
     */
    Status activate(String text) {
        Status st = start();
        String t = text == null ? "" : text.replace("\r\n", "\n").replace('\r', '\n').trim();
        if (t.isEmpty()) {
            st.state = "none";
            st.detail = "Paste your key first.";
            return st;
        }
        if (KeyCheck.looksLikeBareKey(t)) {
            KeyCheck.Info info;
            try {
                info = KeyCheck.verify(t);
            } catch (KeyCheck.Bad e) {
                st.state = "bad";
                st.detail = e.getMessage();
                return st;
            }
            fill(st, info);
            if (!info.hwid.isEmpty() && !info.hwid.equals(st.rawHwid)) {
                st.state = "locked";
                st.bound = KeyCheck.pretty(info.hwid);
                st.detail = "This key is locked to another headset.";
                return st;
            }
            try {
                write(file(), KeyCheck.bind(t, st.rawHwid));
            } catch (Exception e) {
                st.state = "bad";
                st.detail = "Could not save the key file: " + e.getMessage();
                return st;
            }
            return status();
        }
        KeyCheck.Result r = KeyCheck.checkFile(t, st.rawHwid);
        if (r.info != null) {
            fill(st, r.info);
        }
        if (r.hwid != null && !r.hwid.isEmpty()) {
            st.bound = KeyCheck.pretty(r.hwid);
        }
        st.state = r.state;
        st.detail = r.detail;
        if (!"ok".equals(r.state)) {
            return st;
        }
        try {
            write(file(), t + "\n");
        } catch (Exception e) {
            st.state = "bad";
            st.detail = "Could not save the key file: " + e.getMessage();
            return st;
        }
        return status();
    }

    /**
     * Throw NOKEY, KEYLOCK or KEYBAD when mods must not start. Called before run.sh.
     * The message format matches the other task errors: "CODE: text".
     */
    void ensure() throws Exception {
        Status st = status();
        if ("ok".equals(st.state)) {
            return;
        }
        if ("locked".equals(st.state)) {
            throw new Exception("KEYLOCK: This key is locked to another headset. Paste your own key in System > License.");
        }
        if ("bad".equals(st.state)) {
            throw new Exception("KEYBAD: The key file is not valid. Paste your key again in System > License.");
        }
        throw new Exception("NOKEY: No key on this headset. Paste your key in System > License, or put kestrel.key in "
                + path() + ".");
    }

    // ---- helpers ----------------------------------------------------------

    /** A fresh status with the device code and file path filled in. rawHwid is not shown to the page. */
    private Status start() {
        Status st = new Status();
        st.rawHwid = hwid();
        st.hwid = KeyCheck.pretty(st.rawHwid);
        st.file = path();
        return st;
    }

    private static void fill(Status st, KeyCheck.Info info) {
        st.keyId = KeyCheck.pretty(info.id);
        st.note = info.note == null ? "" : info.note;
    }

    private static String read(File f) {
        try (InputStream in = new FileInputStream(f)) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[4096];
            int r;
            while ((r = in.read(buf)) > 0) {
                if (out.size() + r > MAX_BYTES) {
                    return null;
                }
                out.write(buf, 0, r);
            }
            return new String(out.toByteArray(), "UTF-8");
        } catch (Exception e) {
            return null;
        }
    }

    private static void write(File f, String text) throws Exception {
        File dir = f.getParentFile();
        if (dir != null && !dir.isDirectory()) {
            dir.mkdirs();
        }
        try (FileOutputStream out = new FileOutputStream(f)) {
            out.write(text.getBytes("UTF-8"));
            out.flush();
            out.getFD().sync();
        }
    }
}
