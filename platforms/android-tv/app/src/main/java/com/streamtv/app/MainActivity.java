package com.streamtv.app;

import android.app.Activity;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import java.util.Locale;

/** Android TV, Google TV and Fire TV: runs the shared StreamTV web app full screen. */
public class MainActivity extends Activity {
    private WebView web;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setUseWideViewPort(true);          // honour the app's 1920-wide viewport
        s.setLoadWithOverviewMode(true);
        s.setAllowFileAccess(true);
        // The app only loads its own bundled files; this lets it read channel lists from your server
        s.setAllowUniversalAccessFromFileURLs(true);
        s.setUserAgentString(s.getUserAgentString() + " StreamTV-Android");
        web.setWebViewClient(new WebViewClient());
        web.setBackgroundColor(0xFF0B0E14);
        web.addJavascriptInterface(new Bridge(), "StreamTVAndroid");
        web.loadUrl("file:///android_asset/www/index.html");
        setContentView(web);
    }

    /** Remote keys the web view doesn't pass on by itself are forwarded to the app. */
    @Override
    public boolean dispatchKeyEvent(KeyEvent e) {
        int code = -1;
        switch (e.getKeyCode()) {
            case KeyEvent.KEYCODE_BACK:              code = 10009; break;
            case KeyEvent.KEYCODE_CHANNEL_UP:        code = 427; break;
            case KeyEvent.KEYCODE_CHANNEL_DOWN:      code = 428; break;
            case KeyEvent.KEYCODE_PROG_RED:          code = 403; break;
            case KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE:  code = 10252; break;
            case KeyEvent.KEYCODE_INFO:              code = 457; break;
        }
        if (code < 0) return super.dispatchKeyEvent(e);
        if (e.getAction() == KeyEvent.ACTION_DOWN) {
            web.evaluateJavascript("window.StreamTV && StreamTV.handleKey(" + code + ")", null);
        }
        return true;
    }

    @Override protected void onPause() { super.onPause(); web.onPause(); }
    @Override protected void onResume() { super.onResume(); web.onResume(); }

    class Bridge {
        @JavascriptInterface public void exit() { runOnUiThread(MainActivity.this::finish); }
        /** Country the device is set to, e.g. "NL" (used for the legal country check). */
        @JavascriptInterface public String country() { return Locale.getDefault().getCountry(); }
    }
}
