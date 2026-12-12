package io.github.gogamid.lamp;

import android.app.Activity;
import android.appwidget.AppWidgetHost;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.WindowManager;
import android.widget.*;
import java.util.UUID;

public class Setup extends Activity {
    private SharedPreferences prefs;
    private LinearLayout panel;
    private TextView status;
    private boolean maker;

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        prefs = getSharedPreferences("lamp", MODE_PRIVATE);
        maker = Intent.ACTION_CREATE_SHORTCUT.equals(getIntent().getAction());
        if (prefs.contains("widget")) {
            new AppWidgetHost(this, 71).deleteHost();
            prefs.edit().remove("widget").apply();
        }
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(0xff172221);
        panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setGravity(Gravity.CENTER);
        panel.setPadding(48, 96, 48, 96);
        scroll.addView(panel);
        setContentView(scroll);
        if (Lamp.file(this).exists()) {
            if (maker && "com.wasimaster.wmkeyboard".equals(getCallingPackage())) shortcut();
            else showLamp(null);
        } else setup();
    }

    private TextView text(String value, int size) {
        TextView v = new TextView(this);
        v.setText(value);
        v.setTextSize(size);
        v.setGravity(Gravity.CENTER);
        v.setTextColor(size > 20 ? 0xffffe096 : 0xffe6efec);
        v.setPadding(0, 12, 0, 36);
        panel.addView(v);
        return v;
    }

    private Button button(String label) {
        Button b = new Button(this);
        b.setText(label);
        b.setAllCaps(false);
        panel.addView(b);
        return b;
    }

    private EditText field(String hint, int type) {
        EditText v = new EditText(this);
        v.setHint(hint);
        v.setSingleLine();
        v.setInputType(InputType.TYPE_CLASS_TEXT | type);
        v.setImportantForAutofill(EditText.IMPORTANT_FOR_AUTOFILL_NO);
        panel.addView(v);
        return v;
    }

    private void setup() {
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        panel.removeAllViews();
        text("Pair lamp", 28);
        status = text("Connect to your lamp’s Wi-Fi. Your password is used locally and isn’t saved.", 16);
        EditText ip = field("Lamp IP address", InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        EditText email = field("TP-Link ID email", InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS);
        EditText password = field("Password", InputType.TYPE_TEXT_VARIATION_PASSWORD);
        Button pair = button("Pair lamp");
        pair.setOnClickListener(v -> {
            String host = ip.getText().toString().trim();
            String user = email.getText().toString().trim();
            String secret = password.getText().toString();
            if (host.isEmpty() || user.isEmpty() || secret.isEmpty()) {
                status.setText("Enter the lamp address, email and password.");
                return;
            }
            password.setText("");
            pair.setEnabled(false);
            status.setText("Connecting…");
            Lamp.worker.execute(() -> {
                try {
                    boolean on = Lamp.pair(this, host, user, secret);
                    prefs.edit().putString("token", UUID.randomUUID().toString()).apply();
                    runOnUiThread(() -> showLamp(on));
                } catch (Exception e) {
                    runOnUiThread(() -> {
                        status.setText("Pairing failed. Check the IP, Wi-Fi and TP-Link ID.");
                        pair.setEnabled(true);
                    });
                }
            });
        });
        if (Lamp.file(this).exists()) button("Cancel").setOnClickListener(v -> showLamp(null));
    }

    private void showLamp(Boolean known) {
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_SECURE);
        panel.removeAllViews();
        text("Lamp", 30);
        status = text("", 20);
        if (maker) {
            button("Add Toggle Lamp").setOnClickListener(v -> shortcut());
            return;
        }
        Button power = button("Toggle Lamp");
        Button refresh = button("Refresh");
        Button repair = button("Pair again");
        repair.setOnClickListener(v -> setup());
        class Control {
            void update(Boolean state) {
                status.setText(state == null ? "Check Wi-Fi and lamp power" : state ? "On" : "Off");
                power.setEnabled(true);
                refresh.setEnabled(true);
                repair.setVisibility(state == null ? Button.VISIBLE : Button.GONE);
            }
            void run(boolean toggle, boolean find) {
                power.setEnabled(false);
                refresh.setEnabled(false);
                repair.setVisibility(Button.GONE);
                status.setText(find ? "Finding lamp…" : toggle ? "Switching…" : "Connecting…");
                Lamp.worker.execute(() -> {
                    try {
                        boolean on = find ? Lamp.find(Setup.this) : Lamp.run(Setup.this, toggle);
                        runOnUiThread(() -> update(on));
                    } catch (Exception e) {
                        runOnUiThread(() -> update(null));
                    }
                });
            }
        }
        Control control = new Control();
        power.setOnClickListener(v -> control.run(true, false));
        refresh.setOnClickListener(v -> control.run(false, false));
        refresh.setOnLongClickListener(v -> { control.run(false, true); return true; });
        if (known == null) control.run(false, false);
        else control.update(known);
    }

    private void shortcut() {
        Intent run = new Intent(this, Toggle.class).putExtra("token", prefs.getString("token", ""));
        setResult(RESULT_OK, new Intent().putExtra(Intent.EXTRA_SHORTCUT_INTENT, run)
                .putExtra(Intent.EXTRA_SHORTCUT_NAME, "Toggle Lamp"));
        finish();
    }
}
