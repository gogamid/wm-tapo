package io.github.gogamid.lamp;

import android.app.Activity;
import android.os.Bundle;
import android.view.WindowManager;
import android.widget.Toast;

public class Toggle extends Activity {
    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        String token = getSharedPreferences("lamp", MODE_PRIVATE).getString("token", "");
        if (saved != null || token.isEmpty() || !token.equals(getIntent().getStringExtra("token"))) {
            finish();
            return;
        }
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE |
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);
        Lamp.worker.execute(() -> {
            try {
                boolean on = Lamp.run(this, true);
                runOnUiThread(() -> done(on ? "Lamp on" : "Lamp off"));
            } catch (Exception e) {
                runOnUiThread(() -> done("Check lamp power and Wi-Fi."));
            }
        });
    }

    private void done(String message) {
        Toast.makeText(this, message, Toast.LENGTH_SHORT).show();
        finish();
        overridePendingTransition(0, 0);
    }
}
