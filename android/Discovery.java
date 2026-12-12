package io.github.gogamid.lamp;

import android.os.SystemClock;
import java.io.IOException;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import org.json.*;

/** TP-Link local discovery. An advertisement is only a hint, never proof of identity. */
final class Discovery {
    private static final int PORT = 20002;
    private static final byte[] QUERY = {
        2,0,0,1,0,0,0,0,0,0,0,0,0x46,0x3c,(byte)0xb5,(byte)0xd3
    };

    static String find(JSONObject saved) throws IOException, GeneralSecurityException, JSONException {
        String id = saved.getString("device");
        byte[] digest = MessageDigest.getInstance("MD5").digest(id.getBytes(StandardCharsets.UTF_8));
        StringBuilder advertised = new StringBuilder();
        for (byte b : digest) advertised.append(Integer.toHexString((b & 255) | 256).substring(1));
        String mac = normalize(saved.optString("mac"));
        InetAddress broadcast = InetAddress.getByName("255.255.255.255");
        try (DatagramSocket socket = new DatagramSocket()) {
            socket.setBroadcast(true);
            byte[] buf = new byte[4096];
            for (int attempt=0; attempt<3; attempt++) {
                socket.send(new DatagramPacket(QUERY, QUERY.length, broadcast, PORT));
                long deadline = SystemClock.elapsedRealtime() + 550;
                while (true) {
                    long remaining = deadline - SystemClock.elapsedRealtime();
                    if (remaining <= 0) break;
                    socket.setSoTimeout((int)remaining);
                    DatagramPacket packet = new DatagramPacket(buf, buf.length);
                    try { socket.receive(packet); }
                    catch (SocketTimeoutException timeout) { break; }
                    InetAddress sender = packet.getAddress();
                    if (packet.getPort()!=PORT || packet.getLength()<=16 ||
                            !(sender instanceof Inet4Address) || !sender.isSiteLocalAddress()) continue;
                    try {
                        JSONObject r = new JSONObject(new String(buf,16,packet.getLength()-16,
                                StandardCharsets.UTF_8)).getJSONObject("result");
                        if (!r.optString("device_model").startsWith("L530")) continue;
                        String reported = r.optString("device_id");
                        if (advertised.toString().equalsIgnoreCase(reported) || id.equals(reported)
                                || (mac.length()==12 && mac.equalsIgnoreCase(normalize(r.optString("mac")))))
                            return sender.getHostAddress();
                    } catch (JSONException unrelated) {
                        // Other devices can answer the same broadcast.
                    }
                }
            }
        }
        throw new IOException("Paired lamp not found");
    }

    private static String normalize(String value) {
        return value.replace("-", "").replace(":", "");
    }
}
