package com.kestrel.loader;

import android.app.Activity;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.view.WindowManager;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

/**
 * Single activity: a full-screen WebView with the Kestrel web UI.
 * Pages come from the APK assets at
 * https://appassets.androidplatform.net/assets/app/index.html.
 * The page talks to Android through the "KestrelNative" bridge (PackBridge).
 */
public class DeckActivity extends Activity {
    private static final String HOST = "appassets.androidplatform.net";
    private static final String PAGE = "https://" + HOST + "/assets/app/index.html";

    private WebView web;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);

        this.web = new WebView(this);
        setContentView(this.web);
        immersive();

        WebSettings s = this.web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);
        s.setTextZoom(100);
        s.setSupportZoom(false);
        s.setBuiltInZoomControls(false);
        s.setDisplayZoomControls(false);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);

        this.web.setBackgroundColor(0xFF040A12);
        this.web.setOverScrollMode(View.OVER_SCROLL_NEVER);
        WebView.setWebContentsDebuggingEnabled(true);
        this.web.addJavascriptInterface(new PackBridge(this, this.web), "KestrelNative");
        this.web.setWebViewClient(new AssetClient(this));
        this.web.loadUrl(PAGE);
    }

    /** Serves /assets/... from the APK and lets every other request go to the network. */
    private static final class AssetClient extends WebViewClient {
        private final DeckActivity host;

        AssetClient(DeckActivity host) {
            this.host = host;
        }

        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
            Uri u = req.getUrl();
            String path = u == null ? null : u.getPath();
            if (u == null || !HOST.equals(u.getHost()) || path == null || !path.startsWith("/assets/")) {
                return null;
            }
            String name = path.substring("/assets/".length());
            if (name.contains("..")) {
                return null;
            }
            try {
                InputStream in = host.getAssets().open(name);
                return new WebResourceResponse(mime(name), encoding(name), 200, "OK", headers(), in);
            } catch (IOException e) {
                return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", headers(),
                        new ByteArrayInputStream(new byte[0]));
            }
        }

        private static Map<String, String> headers() {
            Map<String, String> h = new HashMap<>();
            h.put("Cache-Control", "no-cache");
            return h;
        }

        private static String mime(String name) {
            String n = name.toLowerCase(Locale.US);
            if (n.endsWith(".html") || n.endsWith(".htm")) return "text/html";
            if (n.endsWith(".js") || n.endsWith(".mjs")) return "application/javascript";
            if (n.endsWith(".css")) return "text/css";
            if (n.endsWith(".json")) return "application/json";
            if (n.endsWith(".png")) return "image/png";
            if (n.endsWith(".jpg") || n.endsWith(".jpeg")) return "image/jpeg";
            if (n.endsWith(".webp")) return "image/webp";
            if (n.endsWith(".svg")) return "image/svg+xml";
            if (n.endsWith(".ico")) return "image/x-icon";
            if (n.endsWith(".woff2")) return "font/woff2";
            if (n.endsWith(".woff")) return "font/woff";
            return "application/octet-stream";
        }

        private static String encoding(String name) {
            String m = mime(name);
            boolean text = m.startsWith("text/") || m.equals("application/javascript")
                    || m.equals("application/json") || m.equals("image/svg+xml");
            return text ? "utf-8" : null;
        }
    }

    /** Hide the status bar and the navigation bar (immersive sticky). */
    private void immersive() {
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                        | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                        | View.SYSTEM_UI_FLAG_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION);
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) {
            immersive();
        }
    }

    @Override
    public void onBackPressed() {
        if (this.web == null || !this.web.canGoBack()) {
            super.onBackPressed();
        } else {
            this.web.goBack();
        }
    }
}
