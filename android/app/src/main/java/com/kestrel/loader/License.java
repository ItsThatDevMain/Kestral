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

final class License {
    static final String FILE_NAME = "kestrel.key";
    private static final int MAX_BYTES = 65536;
    private final Context ctx;

    License(Context ctx) {
        this.ctx = ctx;
    }

    File folder() {
        return ctx.getFilesDir();
    }

    private File legacyFile() {
        File ext = ctx.getExternalFilesDir(null);
        return ext != null ? new File(ext, FILE_NAME) : null;
    }

    File file() {
        return new File(folder(), FILE_NAME);
    }

    String path() {
        return file().getAbsolutePath();
    }

    String hwid() {
        String id = "";
        try {
            id = Settings.Secure.getString(ctx.getContentResolver(), Settings.Secure.ANDROID_ID);
        } catch (Exception e) {

        }
        return KeyCheck.makeHwid(id, Build.BOARD, Build.MODEL);
    }

    static final class Status {
        String state = "none";
        String keyId = "";
        String note = "";
        String hwid = "";
        String bound = "";
        String detail = "";
        String file = "";
        String rawHwid = "";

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

            }
            return o;
        }
    }

    Status status() {
        Status st = start();
        migrateLegacy();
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
            return lockBare(t, st);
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

    Status activate(String text) {
        Status st = start();
        String t = text == null ? "" : text.replace("\r\n", "\n").replace('\r', '\n').trim();
        if (t.isEmpty()) {
            st.state = "none";
            st.detail = "Paste your key first.";
            return st;
        }
        if (KeyCheck.looksLikeBareKey(t)) {
            Status r = lockBare(t, st);
            return "ok".equals(r.state) ? status() : r;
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

    private void migrateLegacy() {
        File f = file();
        File old = legacyFile();
        if (f.isFile() || old == null || !old.isFile()) {
            return;
        }
        String text = read(old);
        if (text == null || text.trim().isEmpty()) {
            return;
        }
        try {
            write(f, text);
            old.delete();
        } catch (Exception e) {

        }
    }

    String rawKey() {
        migrateLegacy();
        File f = file();
        if (!f.isFile()) {
            return "";
        }
        String text = read(f);
        if (text == null) {
            return "";
        }
        String t = text.replace("\r\n", "\n").replace('\r', '\n').trim();
        if (KeyCheck.looksLikeBareKey(t)) {
            return t;
        }
        for (String line : t.split("\n", -1)) {
            String s = line.trim();
            if (s.startsWith("key=")) {
                return s.substring(4).trim();
            }
        }
        return "";
    }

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

    private Status start() {
        Status st = new Status();
        st.rawHwid = hwid();
        st.hwid = KeyCheck.pretty(st.rawHwid);
        st.file = path();
        return st;
    }

    private Status lockBare(String key, Status st) {
        KeyCheck.Info info;
        try {
            info = KeyCheck.verify(key);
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
            write(file(), KeyCheck.bind(key, st.rawHwid));
        } catch (Exception e) {
            st.state = "bad";
            st.detail = "Could not save the key file: " + e.getMessage();
            return st;
        }
        st.state = "ok";
        st.bound = KeyCheck.pretty(st.rawHwid);
        st.detail = "";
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
