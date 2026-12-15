package org.panda.qa;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.Proxy;
import java.net.URL;
import javax.net.ssl.HttpsURLConnection;

/** One direct HTTPS request through the device's default network, no explicit proxy. */
public final class VpnEgressProbe {
    public static void main(String[] args) throws Exception {
        HttpsURLConnection connection = (HttpsURLConnection)
                new URL("https://api.ipify.org").openConnection(Proxy.NO_PROXY);
        connection.setConnectTimeout(15000);
        connection.setReadTimeout(15000);
        connection.setInstanceFollowRedirects(false);
        try {
            if (connection.getResponseCode() != 200) throw new IllegalStateException("HTTPS not 200");
            ByteArrayOutputStream body = new ByteArrayOutputStream();
            try (InputStream stream = connection.getInputStream()) {
                int value;
                while ((value = stream.read()) != -1) {
                    if (body.size() >= 80) throw new IllegalStateException("Oversized response");
                    body.write(value);
                }
            }
            String ip = body.toString("UTF-8").trim();
            if (!ip.matches("[0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+"))
                throw new IllegalStateException("Invalid IP response");
            System.out.println("VPN_EGRESS_IP=" + ip);
        } finally {
            connection.disconnect();
        }
    }
}
