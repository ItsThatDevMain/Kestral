package com.kestrel.loader;

import android.content.Context;
import android.os.Build;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONObject;

/**
 * JavaScript bridge, exposed to the page as "KestrelNative".
 * Each call takes a request id and runs on a background thread. The answer goes
 * back with window.__ksResolve(id, ok, arg) (see assets/app/native.js).
 *
 * Methods: info, requestRoot, openManager, checkRoot, task, stop, license.
 * task() runs one step of the pack pipeline (download, verify, extract, run, wait),
 * one stock restore (kind "restore": runs the pack's run.sh --restore as root) or
 * a full uninstall (kind "uninstall": stop the game, restore + clean, delete files).
 * license() reads or activates the license key (actions: status, activate).
 */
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

    // ---- replies ---------------------------------------------------------------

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

    // ---- methods called by the page --------------------------------------------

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
                // report false below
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

    /**
     * The license key. arg is JSON: {"action":"status"} or {"action":"activate","key":"..."}.
     * The answer is the status JSON from License.Status.json().
     */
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

    // ---- task steps --------------------------------------------------------------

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
                case "wait":
                    tasks.awaitReady(j);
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

    // ---- helpers -------------------------------------------------------------------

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
