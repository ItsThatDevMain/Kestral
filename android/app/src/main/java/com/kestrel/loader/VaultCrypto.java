package com.kestrel.loader;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.Locale;
import javax.crypto.Cipher;
import javax.crypto.CipherInputStream;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

final class VaultCrypto {
    static final int NONCE = 12;
    private static final int TAG_BITS = 128;
    private static final int MAX_WRAP = 4096;

    private VaultCrypto() {
    }

    static byte[] sha256(byte[] data) throws Exception {
        return MessageDigest.getInstance("SHA-256").digest(data);
    }

    static byte[] deviceKey(String keyText, String hwid) throws Exception {
        String msg = "kestrel-vault-v1\n" + (keyText == null ? "" : keyText.trim()) + "\n"
                + (hwid == null ? "" : hwid.trim().toLowerCase(Locale.US));
        return sha256(msg.getBytes(StandardCharsets.UTF_8));
    }

    static byte[] b64(String text) {
        return Base64.getDecoder().decode(text.trim());
    }

    static byte[] cipherKey(byte[] wrap, String keyText, String hwid) throws Exception {
        if (wrap == null || wrap.length < NONCE + 16 || wrap.length > MAX_WRAP) {
            throw new IOException("The pack key is not valid");
        }
        byte[] nonce = new byte[NONCE];
        System.arraycopy(wrap, 0, nonce, 0, NONCE);
        Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
        c.init(Cipher.DECRYPT_MODE, new SecretKeySpec(deviceKey(keyText, hwid), "AES"), new GCMParameterSpec(TAG_BITS, nonce));
        byte[] ck = c.doFinal(wrap, NONCE, wrap.length - NONCE);
        if (ck.length != 32) {
            throw new IOException("The pack key is not valid");
        }
        return ck;
    }

    static InputStream decrypt(File blob, byte[] contentKey) throws Exception {
        InputStream raw = new FileInputStream(blob);
        try {
            byte[] nonce = new byte[NONCE];
            int got = 0;
            while (got < NONCE) {
                int r = raw.read(nonce, got, NONCE - got);
                if (r < 0) {
                    throw new IOException("The pack file is too short");
                }
                got += r;
            }
            Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
            c.init(Cipher.DECRYPT_MODE, new SecretKeySpec(contentKey, "AES"), new GCMParameterSpec(TAG_BITS, nonce));
            return new CipherInputStream(raw, c);
        } catch (Exception e) {
            raw.close();
            throw e;
        }
    }

    static String sha256Hex(File f) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        try (InputStream in = new FileInputStream(f)) {
            byte[] buf = new byte[65536];
            for (int r; (r = in.read(buf)) > 0; ) {
                md.update(buf, 0, r);
            }
        }
        return hex(md.digest());
    }

    static String hex(byte[] data) {
        StringBuilder sb = new StringBuilder();
        for (byte b : data) {
            sb.append(String.format(Locale.US, "%02x", b));
        }
        return sb.toString();
    }
}
