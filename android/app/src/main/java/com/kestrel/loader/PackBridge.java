package com.kestrel.loader;

import android.content.Context;
import android.os.Build;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONObject;

public final class PackBridge {
    private final WebView web;
    private final RootShell root;
    private final License lic;
    private final PackTasks tasks;
    private final ExecutorService pool = Executors.newCachedThreadPool();
    private final Map<String, PackJob> jobs = new ConcurrentHashMap<>();

    PackBridge(Context ctx, WebView web) {
        this.web = web;
        this.root = new RootShell(ctx);
        this.lic = new License(ctx);
        this.tasks = new PackTasks(ctx, this.root, this.lic);
    }

    private void settle(String id, boolean ok, String rawArg) {
        String arg = rawArg == null ? "null" : rawArg;
        web.post(() -> web.evaluateJavascript(
                "window.__ksResolve(" + quote(id) + "," + ok + "," + arg + ")", null));
    }

    private void ok(String id) {
        settle(id, true, null);
    }

    private void okJson(String id, String json) {
        settle(id, true, quote(json));
    }

    private void okBool(String id, boolean value) {
        settle(id, true, value ? "true" : "false");
    }

    private void fail(String id, String message) {
        settle(id, false, quote(message == null ? "failed" : message));
    }

    @JavascriptInterface
    public void info(String id, String arg) {
        pool.execute(() -> {
            try {
                JSONObject o = new JSONObject();
                o.put("device", Build.MODEL == null ? "Android device" : Build.MODEL);
                o.put("android", Build.VERSION.RELEASE);
                o.put("kernel", String.valueOf(System.getProperty("os.version")));
                o.put("manager", root.managerName());
                okJson(id, o.toString());
            } catch (Exception e) {
                fail(id, e.getMessage());
            }
        });
    }

    @JavascriptInterface
    public void requestRoot(String id, String arg) {
        pool.execute(() -> {
            try {
                StringBuilder why = new StringBuilder();
                boolean granted = root.escalate(why);
                JSONObject res = new JSONObject();
                res.put("ok", granted);
                res.put("manager", root.managerName());
                res.put("canOpen", root.managerPackage() != null);
                res.put("detail", granted ? "" : why.length() == 0 ? "No su binary found" : why.toString().trim());
                okJson(id, res.toString());
            } catch (Exception e) {
                fail(id, e.getMessage());
            }
        });
    }

    @JavascriptInterface
    public void openManager(String id, String arg) {
        pool.execute(() -> {
            boolean opened = false;
            try {
                opened = root.openManager();
            } catch (Exception e) {

            }
            okBool(id, opened);
        });
    }

    @JavascriptInterface
    public void checkRoot(String id, String arg) {
        pool.execute(() -> okBool(id, root.hasRoot()));
    }

    @JavascriptInterface
    public void task(String id, String arg) {
        pool.execute(() -> handleTask(id, arg));
    }

    @JavascriptInterface
    public void license(String id, String arg) {
        pool.execute(() -> {
            try {
                JSONObject a = arg == null || arg.trim().isEmpty() ? new JSONObject() : new JSONObject(arg);
                String action = a.optString("action", "status");
                License.Status st = "activate".equals(action)
                        ? lic.activate(a.optString("key", ""))
                        : lic.status();
                okJson(id, st.json().toString());
            } catch (Exception e) {
                fail(id, e.getMessage());
            }
        });
    }

    @JavascriptInterface
    public void catalog(String id, String arg) {
        pool.execute(() -> {
            try {
                String base = arg == null ? "" : arg.trim();
                while (base.endsWith("/")) {
                    base = base.substring(0, base.length() - 1);
                }
                if (!base.startsWith("https://") && !base.startsWith("http://")) {
                    throw new Exception("The server address is not valid");
                }
                License.Status st = lic.status();
                if (!"ok".equals(st.state)) {
                    throw new Exception("NOKEY: Activate your key in System > License first.");
                }
                String key = lic.rawKey();
                if (key.isEmpty()) {
                    throw new Exception("KEYBAD: The key file could not be read. Paste your key again.");
                }
                HttpURLConnection c = (HttpURLConnection) new URL(base + "/api/catalog").openConnection();
                c.setRequestMethod("POST");
                c.setConnectTimeout(15000);
                c.setReadTimeout(30000);
                c.setDoOutput(true);
                c.setRequestProperty("Content-Type", "application/json; charset=utf-8");
                c.setRequestProperty("Accept", "application/json");
                c.setRequestProperty("X-Kestrel-Key", key);
                c.setRequestProperty("X-Kestrel-Device", lic.hwid());
                byte[] body = new JSONObject().put("key", key).put("hwid", lic.hwid()).toString().getBytes("UTF-8");
                try (OutputStream out = c.getOutputStream()) {
                    out.write(body);
                }
                int code = c.getResponseCode();
                InputStream in = code / 100 == 2 ? c.getInputStream() : c.getErrorStream();
                ByteArrayOutputStream buf = new ByteArrayOutputStream();
                if (in != null) {
                    try (InputStream stream = in) {
                        byte[] b = new byte[16384];
                        int r;
                        while ((r = stream.read(b)) > 0) {
                            buf.write(b, 0, r);
                            if (buf.size() > 4 * 1024 * 1024) {
                                throw new Exception("The catalog from the server is too large");
                            }
                        }
                    }
                }
                c.disconnect();
                String text = new String(buf.toByteArray(), "UTF-8");
                JSONObject o;
                try {
                    o = new JSONObject(text);
                } catch (Exception e) {
                    throw new Exception("The server did not send a catalog");
                }
                if (code / 100 != 2 || !o.optBoolean("ok", false)) {
                    String detail = o.optString("detail", "The server refused the catalog request.");
                    String error = o.optString("error", "");
                    if ("locked".equals(error)) {
                        throw new Exception("KEYLOCK: " + detail);
                    }
                    if (!error.isEmpty()) {
                        throw new Exception("KEYBAD: " + detail);
                    }
                    throw new Exception(detail);
                }
                okJson(id, text);
            } catch (Exception e) {
                fail(id, e.getMessage());
            }
        });
    }

    @JavascriptInterface
    public void stop(String id, String arg) {
        pool.execute(() -> {
            try {
                JSONObject a = new JSONObject(arg);
                PackJob j = jobs.remove(a.getJSONObject("game").getString("id"));
                if (j != null) {
                    j.cancelled = true;
                    tasks.kill(j);
                }
                ok(id);
            } catch (Exception e) {
                fail(id, e.getMessage());
            }
        });
    }

    private PackJob job(String gid) {
        return jobs.computeIfAbsent(gid, k -> new PackJob());
    }

    private void handleTask(String id, String arg) {
        try {
            JSONObject a = new JSONObject(arg);
            String kind = a.getString("kind");
            JSONObject game = a.getJSONObject("game");
            String gid = game.getString("id");
            String pkg = game.optString("package", "");
            JSONObject v = a.optJSONObject("version");
            if ("download".equals(kind) || "uninstall".equals(kind)) {
                PackJob old = jobs.remove(gid);
                if (old != null) {
                    old.cancelled = true;
                    tasks.kill(old);
                }
            }
            PackJob j = job(gid);
            switch (kind) {
                case "download":
                    tasks.download(j, gid, v);
                    break;
                case "verify":
                    tasks.verify(j, v);
                    break;
                case "extract":
                    tasks.extract(j, gid, v);
                    break;
                case "run":
                    tasks.run(j, gid, v);
                    break;
                case "restore":
                    tasks.restore(j, gid, v);
                    break;
                case "uninstall":
                    tasks.uninstall(j, gid, v, pkg);
                    break;
                default:
                    Thread.sleep(150L);
                    break;
            }
            PackTasks.check(j);
            if ("uninstall".equals(kind)) {
                jobs.remove(gid, j);
            }
            ok(id);
        } catch (Exception e) {
            fail(id, e.getMessage());
        }
    }

    private static String quote(String s) {
        if (s == null) {
            return "\"\"";
        }
        StringBuilder sb = new StringBuilder("\"");
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '\t':
                    sb.append("\\t");
                    break;
                case '\n':
                    sb.append("\\n");
                    break;
                case '\r':
                    sb.append("\\r");
                    break;
                case '"':
                    sb.append("\\\"");
                    break;
                case '\\':
                    sb.append("\\\\");
                    break;
                default:
                    if (c < ' ') {
                        sb.append(String.format(Locale.US, "\\u%04x", (int) c));
                    } else {
                        sb.append(c);
                    }
                    break;
            }
        }
        return sb.append('"').toString();
    }
}
