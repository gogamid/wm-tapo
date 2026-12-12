package io.github.gogamid.lamp;

import android.app.*;
import android.appwidget.*;
import android.content.*;
import android.os.Bundle;
import android.view.*;
import android.widget.*;
import java.util.UUID;

public class Setup extends Activity {
    static final ComponentName PROVIDER = new ComponentName("com.tplink.iot",
        "com.tplink.libwidgetui.singleshortcutwidget.SingleShortcutAppWidgetProvider");
    static final int HOST = 71;
    private AppWidgetHost host;
    private SharedPreferences prefs;
    private boolean maker;
    private int pending;
    private LinearLayout layout;

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        host = new AppWidgetHost(this, HOST);
        prefs = getSharedPreferences("lamp", MODE_PRIVATE);
        maker = Intent.ACTION_CREATE_SHORTCUT.equals(getIntent().getAction());
        layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setGravity(Gravity.CENTER);
        layout.setBackgroundColor(0xff172221);
        layout.setPadding(48, 96, 48, 96);
        setContentView(layout);
        if (saved != null) pending = saved.getInt("pending");
        if (pending == 0) showSetup();
    }

    @Override protected void onSaveInstanceState(Bundle out) {
        out.putInt("pending", pending);
        super.onSaveInstanceState(out);
    }

    private void text(String label, int size) {
        TextView v = new TextView(this);
        v.setText(label);
        v.setTextSize(size);
        v.setGravity(Gravity.CENTER);
        v.setTextColor(size > 20 ? 0xffffe096 : 0xffe6efec);
        v.setPadding(0, 12, 0, 36);
        layout.addView(v);
    }

    private void button(String label, Runnable action) {
        Button b = new Button(this);
        b.setText(label);
        b.setAllCaps(false);
        b.setOnClickListener(v -> action.run());
        layout.addView(b);
    }

    private void showSetup() {
        layout.removeAllViews();
        text("Lamp Shortcut", 28);
        int id = prefs.getInt("widget", 0);
        AppWidgetProviderInfo info = AppWidgetManager.getInstance(this).getAppWidgetInfo(id);
        if (info != null && PROVIDER.equals(info.provider)) {
            text("If the widget is empty, tap it to choose Toggle Lamp in Tapo. Once named, tapping it runs the shortcut.", 16);
            int side = (int)(140 * getResources().getDisplayMetrics().density);
            layout.addView(host.createView(this, id, info), side, side);
            if (maker) button("Use this shortcut", this::returnShortcut);
            else text("WM Keyboard → Custom buttons → App shortcut → Lamp Shortcut", 16);
            button("Choose again", this::choose);
        } else {
            text("Allow the Tapo widget, then tap the widget to choose Toggle Lamp.", 16);
            button("Choose Tapo shortcut", this::choose);
        }
    }

    private void choose() {
        if (pending != 0) return;
        AppWidgetManager manager = AppWidgetManager.getInstance(this);
        boolean found = false;
        for (AppWidgetProviderInfo info : manager.getInstalledProviders())
            if (PROVIDER.equals(info.provider)) found = true;
        if (!found) {
            text("Install or update Tapo and enable its Single Shortcut widget.", 16);
            return;
        }
        pending = host.allocateAppWidgetId();
        try {
            if (manager.bindAppWidgetIdIfAllowed(pending, PROVIDER)) bound();
            else startActivityForResult(new Intent(AppWidgetManager.ACTION_APPWIDGET_BIND)
                    .putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, pending)
                    .putExtra(AppWidgetManager.EXTRA_APPWIDGET_PROVIDER, PROVIDER), 1);
        } catch (RuntimeException e) { cancelSetup(); }
    }

    private void bound() {
        AppWidgetProviderInfo info = AppWidgetManager.getInstance(this).getAppWidgetInfo(pending);
        if (info == null || !PROVIDER.equals(info.provider)) { cancelSetup(); return; }
        if (info.configure == null) { useWidget(); return; }
        try {
            host.startAppWidgetConfigureActivityForResult(this, pending, 0, 2, null);
        } catch (Exception e) { cancelSetup(); }
    }

    private void cancelSetup() {
        if (pending != 0) host.deleteAppWidgetId(pending);
        pending = 0;
        showSetup();
        text("Widget setup did not finish. Choose again to retry.", 16);
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (pending == 0) return;
        AppWidgetProviderInfo info = AppWidgetManager.getInstance(this).getAppWidgetInfo(pending);
        if (result != RESULT_OK || info == null || !PROVIDER.equals(info.provider)) {
            cancelSetup();
            return;
        }
        if (request == 1) { bound(); return; }
        useWidget();
    }

    private void useWidget() {
        int old = prefs.getInt("widget", 0);
        prefs.edit().putInt("widget", pending).putString("token", UUID.randomUUID().toString()).apply();
        pending = 0;
        if (old != 0 && old != prefs.getInt("widget", 0)) host.deleteAppWidgetId(old);
        showSetup();
    }

    private void returnShortcut() {
        Intent run = new Intent(this, Toggle.class).putExtra("token", prefs.getString("token", ""));
        setResult(RESULT_OK, new Intent().putExtra(Intent.EXTRA_SHORTCUT_INTENT, run)
                .putExtra(Intent.EXTRA_SHORTCUT_NAME, "Toggle Lamp"));
        finish();
    }

    @Override protected void onStart() { super.onStart(); host.startListening(); }
    @Override protected void onStop() { host.stopListening(); super.onStop(); }
}
