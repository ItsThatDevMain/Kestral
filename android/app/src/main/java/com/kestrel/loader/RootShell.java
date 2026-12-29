package com.kestrel.loader;

import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.util.concurrent.TimeUnit;

final class RootShell {

    private static final String[][] MANAGERS = {
        {"com.jamman.lucky", "Lucky"},
        {"com.buffter.quest3sroot", "BUFFTER temp root"},
        {"com.singularity.magisk", "Singularity Magisk"},
        {"com.sukisu.ultra", "SukiSU Ultra"},
        {"io.github.sukisu.ultra", "SukiSU Ultra"},
        {"com.sukisu.manager", "SukiSU"},
        {"me.weishu.kernelsu", "KernelSU"},
        {"com.rifsxd.ksunext", "KernelSU Next"},
        {"com.topjohnwu.magisk", "Magisk"},
        {"io.github.vvb2060.magisk", "Magisk"},
    };

    private static final String[] SU_PATHS = {
        "su", "/system/bin/su", "/system/xbin/su", "/sbin/su",
        "/debug_ramdisk/su", "/data/adb/magisk/su", "/data/adb/su/bin/su",
        "/data/adb/ksu/bin/su",
    };

    private final Context ctx;
    private volatile String su = "su";

    RootShell(Context ctx) {
        this.ctx = ctx;
    }

    String managerPackage() {
        PackageManager pm = ctx.getPackageManager();
        for (String[] m : MANAGERS) {
            try {
                pm.getPackageInfo(m[0], 0);
                return m[0];
            } catch (PackageManager.NameNotFoundException e) {

            }
        }
        return null;
    }

    String managerName() {
        String pkg = managerPackage();
        if (pkg == null) {
            return "none found";
        }
        for (String[] m : MANAGERS) {
            if (m[0].equals(pkg)) {
                return m[1];
            }
        }
        return pkg;
    }

    boolean openManager() {
        String pkg = managerPackage();
        if (pkg == null) {
            return false;
        }
        Intent i = ctx.getPackageManager().getLaunchIntentForPackage(pkg);
        if (i == null) {
            return false;
        }
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        ctx.startActivity(i);
        return true;
    }

    boolean escalate(StringBuilder why) {
        for (String candidate : SU_PATHS) {
            try {
                Process p = new ProcessBuilder(candidate, "-c", "id").redirectErrorStream(true).start();
                if (!p.waitFor(60L, TimeUnit.SECONDS)) {
                    p.destroy();
                    why.append(candidate).append(": no answer in 60s; ");
                    continue;
                }
                String out = readAll(p.getInputStream()).trim();
                if (out.contains("uid=0")) {
                    su = candidate;
                    return true;
                }
                why.append(candidate).append(": ")
                        .append(out.isEmpty() ? "exit " + p.exitValue() : firstLine(out)).append("; ");
            } catch (Exception e) {

            }
        }
        return false;
    }

    boolean hasRoot() {
        Process p = null;
        try {
            p = new ProcessBuilder(su, "-c", "id").redirectErrorStream(true).start();
            if (!p.waitFor(20L, TimeUnit.SECONDS)) {
                return false;
            }
            return readAll(p.getInputStream()).contains("uid=0");
        } catch (Exception e) {
            return false;
        } finally {
            if (p != null) {
                p.destroy();
            }
        }
    }

    Process start(String command) throws IOException {
        return new ProcessBuilder(su, "-c", command).redirectErrorStream(true).start();
    }

    void killTree(Process p, File dir, String entry) {
        if (p == null || !p.isAlive()) {
            return;
        }
        if (dir != null && entry != null) {
            try {
                String path = new File(dir, entry).getAbsolutePath();
                String cmd = "t(){ for c in $(pgrep -P $1); do t $c; done; kill $1 2>/dev/null; }; "
                        + "for p in $(pgrep -f " + shQuote(path) + "); do [ $p != $$ ] && t $p; done";
                Process k = start(cmd);
                k.waitFor(5L, TimeUnit.SECONDS);
                k.destroy();
            } catch (Exception e) {

            }
        }
        p.destroy();
    }

    static String readAll(InputStream in) throws Exception {
        StringBuilder sb = new StringBuilder();
        try (BufferedReader br = new BufferedReader(new InputStreamReader(in))) {
            String line;
            while ((line = br.readLine()) != null) {
                sb.append(line).append('\n');
            }
        }
        return sb.toString();
    }

    static String shQuote(String s) {
        return "'" + s.replace("'", "'\\''") + "'";
    }

    static String firstLine(String s) {
        int n = s.indexOf('\n');
        String t = n < 0 ? s : s.substring(0, n);
        return t.length() > 120 ? t.substring(0, 120) : t;
    }
}
