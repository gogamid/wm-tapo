package io.github.gogamid.lamp;

import android.content.Context;
import android.util.Base64;
import java.io.*;
import java.net.*;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.Arrays;
import android.util.AtomicFile;
import android.os.SystemClock;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import javax.crypto.Cipher;
import javax.crypto.spec.*;
import org.json.JSONObject;

/** Single local L530, authenticated KLAP v2. Never retry a write. */
final class Lamp {
    // All session state and sequence numbers belong to this single worker.
    static final ExecutorService worker = Executors.newSingleThreadExecutor();
    private static Lamp session;
    private String address, cookie, device, mac;
    private byte[] key, iv, sig;
    private int sequence;

    static File file(Context context) {
        return new File(context.getFilesDir(), "lamp.json");
    }

    static boolean pair(Context context, String host, String email, String password) throws Exception {
        MessageDigest sha1 = MessageDigest.getInstance("SHA-1");
        byte[] digest = hash(sha1.digest(email.getBytes(StandardCharsets.UTF_8)),
                sha1.digest(password.getBytes(StandardCharsets.UTF_8)));
        JSONObject config = new JSONObject().put("host",host)
                .put("digest",Base64.encodeToString(digest, Base64.NO_WRAP));
        Lamp candidate = new Lamp(config);
        boolean on = candidate.power();
        config.put("device",candidate.device).put("mac",candidate.mac);
        save(context, config);
        session = candidate;
        return on;
    }

    private static void save(Context context, JSONObject config) throws IOException {
        AtomicFile file = new AtomicFile(file(context));
        FileOutputStream out = file.startWrite();
        try {
            out.write(config.toString().getBytes(StandardCharsets.UTF_8));
            file.finishWrite(out);
        } catch (IOException e) {
            file.failWrite(out);
            throw e;
        }
    }

    static boolean run(Context context, boolean toggle) throws Exception {
        long start = SystemClock.elapsedRealtime();
        boolean warm = session != null;
        try {
            boolean before = currentPower(context);
            if (!toggle) return before;
            // An authenticated success reply acknowledges this explicit state.
            session.request("set_device_info", new JSONObject().put("device_on", !before));
            return !before;
        } catch (Exception e) {
            session = null;
            throw e;
        } finally {
            android.util.Log.d("LampShortcut", (toggle ? "toggle " : "read ") +
                    (warm ? "warm " : "cold ") + (SystemClock.elapsedRealtime()-start) + " ms");
        }
    }

    private static boolean currentPower(Context context) throws Exception {
        boolean unreachable = false;
        if (session != null) {
            try {
                return session.power();
            } catch (IOException | GeneralSecurityException | org.json.JSONException stale) {
                // A bulb restart or expired session may require a new handshake.
                unreachable = stale instanceof SocketTimeoutException || stale instanceof NoRouteToHostException;
                session = null;
            }
        }
        JSONObject saved = load(context);
        if (!unreachable) {
            try {
                Lamp candidate = new Lamp(saved);
                boolean on = candidate.power();
                if (!saved.has("mac") && !candidate.mac.isEmpty())
                    save(context, saved.put("mac", candidate.mac));
                session = candidate;
                return on;
            } catch (IOException | GeneralSecurityException | org.json.JSONException unavailable) {
                // The old IP may now belong to a different device.
            }
        }
        return rediscover(context, saved);
    }

    private static JSONObject load(Context context) throws Exception {
        try (FileInputStream in = new AtomicFile(file(context)).openRead()) {
            JSONObject saved = new JSONObject(new String(read(in), StandardCharsets.UTF_8));
            if (saved.getString("device").isEmpty()) throw new IOException("Missing lamp ID");
            return saved;
        }
    }

    static boolean find(Context context) throws Exception {
        return rediscover(context, load(context));
    }

    private static boolean rediscover(Context context, JSONObject saved) throws Exception {
        String host = Discovery.find(saved);
        boolean moved = !host.equals(saved.getString("host"));
        Lamp candidate = new Lamp(saved.put("host",host));
        boolean on = candidate.power(); // Signed reply, exact paired ID, and expected model.
        if (moved || !saved.has("mac")) save(context, saved.put("mac",candidate.mac));
        session = candidate;
        android.util.Log.d("LampShortcut", "Rediscovery verified; changed=" + moved);
        return on;
    }

    private static byte[] read(InputStream in) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[2048];
        int n;
        while ((n=in.read(buf)) != -1) {
            if (out.size()+n > 65536) throw new IOException("Response too long");
            out.write(buf,0,n);
        }
        return out.toByteArray();
    }

    private static byte[] hash(byte[]... parts) throws GeneralSecurityException {
        MessageDigest sha = MessageDigest.getInstance("SHA-256");
        for (byte[] part:parts) sha.update(part);
        return sha.digest();
    }

    private byte[] post(String path, byte[] body) throws IOException {
        HttpURLConnection conn = (HttpURLConnection)new URL(address+path).openConnection(Proxy.NO_PROXY);
        try {
            conn.setInstanceFollowRedirects(false);
            conn.setConnectTimeout(2000);
            conn.setReadTimeout(2500);
            conn.setRequestMethod("POST");
            conn.setRequestProperty("Content-Type","application/octet-stream");
            if (cookie!=null) conn.setRequestProperty("Cookie",cookie);
            conn.setDoOutput(true);
            conn.setFixedLengthStreamingMode(body.length);
            try (OutputStream out=conn.getOutputStream()) { out.write(body); }
            if (conn.getResponseCode()!=200) throw new IOException("Lamp HTTP error");
            if (cookie==null) {
                for (String name : conn.getHeaderFields().keySet()) {
                    if (!"Set-Cookie".equalsIgnoreCase(name)) continue;
                    for (String field : conn.getHeaderFields().get(name)) {
                        String value=field.split(";")[0].trim();
                        if (value.startsWith("TP_SESSIONID=")) cookie=value;
                    }
                }
                if (cookie==null) throw new IOException("Missing lamp session");
            }
            try (InputStream in=conn.getInputStream()) { return read(in); }
        } finally { conn.disconnect(); }
    }

    private Lamp(JSONObject saved) throws Exception {
        String ip=saved.getString("host");
        if (!ip.matches("[0-9]{1,3}(\\.[0-9]{1,3}){3}") || !InetAddress.getByName(ip).isSiteLocalAddress())
            throw new IOException("Not a local IP");
        address="http://"+ip+"/app/";
        device=saved.optString("device","");
        byte[] digest=Base64.decode(saved.getString("digest"),Base64.DEFAULT);
        byte[] local=new byte[16];
        new SecureRandom().nextBytes(local);
        byte[] response=post("handshake1",local);
        byte[] remote=Arrays.copyOf(response,16);
        if (response.length!=48 || !MessageDigest.isEqual(hash(local,remote,digest),
                Arrays.copyOfRange(response,16,48))) throw new IOException("Pairing mismatch");
        post("handshake2",hash(remote,local,digest));
        key=Arrays.copyOf(hash(new byte[]{'l','s','k'},local,remote,digest),16);
        sig=Arrays.copyOf(hash(new byte[]{'l','d','k'},local,remote,digest),28);
        iv=hash(new byte[]{'i','v'},local,remote,digest);
        sequence=ByteBuffer.wrap(iv).getInt(28);
    }

    private boolean power() throws Exception {
        JSONObject info=request("get_device_info",null).getJSONObject("result");
        String id = info.getString("device_id");
        if (id.isEmpty() || (!device.isEmpty() && !device.equals(id)) || !info.getString("model").startsWith("L530"))
            throw new IOException("Wrong lamp");
        device=id;
        mac=info.optString("mac");
        return info.getBoolean("device_on");
    }

    private JSONObject request(String method, JSONObject params) throws Exception {
        JSONObject message=new JSONObject().put("method",method).put("requestTimeMils",System.currentTimeMillis());
        if (params!=null) message.put("params",params);
        byte[] seq=ByteBuffer.allocate(4).putInt(++sequence).array();
        IvParameterSpec vector=new IvParameterSpec(ByteBuffer.allocate(16).put(iv,0,12).put(seq).array());
        SecretKeySpec secret=new SecretKeySpec(key,"AES");
        Cipher aes=Cipher.getInstance("AES/CBC/PKCS5Padding");
        aes.init(Cipher.ENCRYPT_MODE,secret,vector);
        byte[] data=aes.doFinal(message.toString().getBytes(StandardCharsets.UTF_8));
        byte[] response=post("request?seq="+sequence,ByteBuffer.allocate(32+data.length)
                .put(hash(sig,seq,data)).put(data).array());
        if (response.length<48) throw new IOException("Short response");
        byte[] reply=Arrays.copyOfRange(response,32,response.length);
        if (!MessageDigest.isEqual(hash(sig,seq,reply),Arrays.copyOf(response,32)))
            throw new IOException("Invalid response");
        aes.init(Cipher.DECRYPT_MODE,secret,vector);
        JSONObject obj=new JSONObject(new String(aes.doFinal(reply),StandardCharsets.UTF_8));
        if (obj.getInt("error_code")!=0) throw new IOException("Command rejected");
        return obj;
    }
}
