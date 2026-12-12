package io.github.gogamid.lamp;

import android.app.Activity;
import android.appwidget.*;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.view.*;
import android.widget.Toast;

public class Toggle extends Activity {
    private AppWidgetHost host;
    private AppWidgetHostView widget;
    private int attempts;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        SharedPreferences prefs = getSharedPreferences("lamp", MODE_PRIVATE);
        String token = prefs.getString("token", "");
        if (saved != null || token.isEmpty() || !token.equals(getIntent().getStringExtra("token"))) {
            finish();
            return;
        }
        int id = prefs.getInt("widget", 0);
        AppWidgetProviderInfo info = AppWidgetManager.getInstance(this).getAppWidgetInfo(id);
        if (info == null || !Setup.PROVIDER.equals(info.provider)) {
            fail();
            return;
        }
        host = new AppWidgetHost(this, Setup.HOST);
        host.startListening();
        widget = host.createView(this, id, info);
        widget.setAlpha(0f);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE);
        setContentView(widget, new ViewGroup.LayoutParams(320, 320));
        widget.post(this::runWidget);
    }

    private View target(View v) {
        if (v.getVisibility() != View.VISIBLE || !v.isEnabled()) return null;
        if (v != widget && v.hasOnClickListeners()) return v;
        if (v instanceof ViewGroup) {
            ViewGroup group = (ViewGroup)v;
            for (int i=0; i<group.getChildCount(); i++) {
                View child = target(group.getChildAt(i));
                if (child != null) return child;
            }
        }
        return null;
    }

    private void runWidget() {
        if (isFinishing() || isDestroyed()) return;
        View action = target(widget);
        if (action == null && ++attempts < 12) {
            widget.postDelayed(this::runWidget, 100);
            return;
        }
        if (action == null || !action.performClick()) fail();
        else finish();
    }

    private void fail() {
        Toast.makeText(this, "Open Lamp Shortcut to check your Tapo widget.", Toast.LENGTH_SHORT).show();
        finish();
    }

    @Override protected void onDestroy() {
        if (host != null) host.stopListening();
        super.onDestroy();
    }
}
