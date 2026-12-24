package com.kestrel.loader;

import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.MessageDigest;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.X509EncodedKeySpec;
import java.util.Base64;
import java.util.Locale;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

/**
 * Offline license key checks. This class has no Android imports, so it can be
 * tested on a PC (see the checks in README.md).
 *
 * A key from the seller is one line of text:
 *   KST1.<payload>.<signature>
 *   payload   = base64url (no padding) of 5 lines:
 *               ks1 / 16-hex key id / issued unix time / hwid or empty / note
 *   signature = base64url of the DER ECDSA P-256 SHA-256 signature of "KST1.<payload>"
 * The seller signs keys with tools/kestrel_key.py. The app holds only the public key.
 *
 * On a headset a key is kept as a bound key file, so it cannot move to another headset:
 *   KESTREL-KEY-1
 *   key=KST1...
 *   hwid=<16-hex device code>
 *   lock=<base64url HMAC-SHA256(LOCK_SECRET, "kestrel-bind-v1|" + key + "|" + hwid)>
 * Changing the key, the device code or the lock makes the file invalid. A key file
 * from another headset is reported as locked. A missing key file means no key.
 */
final class KeyCheck {
    static final String TAG = "KST1";
    static final String FILE_HEADER = "KESTREL-KEY-1";
    static final String LOCK_TAG = "kestrel-bind-v1";

    // Made by tools/kestrel_key.py init. Change them only with a new key and a new APK build.
    static final String PUBLIC_KEY_B64 = "MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEhDm8aNxvh5euyFRGPqzZg1KIxFDB9EOEWLyjoxpSELmaTPz2w3ikc1iNWgwoH3H5iA/HmoCMvIC7WV59uB0T4g==";
    static final String LOCK_SECRET_B64 = "gIJk7nGf1QHkNf/7B6GwJl2EcicjStbnHkHurSnitJE=";

    private KeyCheck() {
    }

    /** A key that is not valid (KEYBAD) or belongs to another headset (KEYLOCK). */
    static final class Bad extends Exception {
        final String code;

        Bad(String code, String message) {
            super(message);
            this.code = code;
        }
    }

    /** The data inside a seller-signed key. */
    static final class Info {
        final String id;
        final long issued;
        final String hwid;   // empty when the key is not pre-bound to a headset
        final String note;

        Info(String id, long issued, String hwid, String note) {
            this.id = id;
            this.issued = issued;
            this.hwid = hwid;
            this.note = note;
        }
    }

    /** What a key file check found. state is "ok", "locked" or "bad". */
    static final class Result {
        final String state;
        final Info info;
        final String hwid;     // device code the file is locked to, when known
        final String detail;

        Result(String state, Info info, String hwid, String detail) {
            this.state = state;
            this.info = info;
            this.hwid = hwid;
            this.detail = detail;
        }
    }

    /** Check the seller signature and read the key. Throws Bad(KEYBAD) when it is not a real key. */
    static Info verify(String keyText) throws Bad {
        String key = keyText == null ? "" : keyText.trim();
        String[] p = key.split("\\.", -1);
        if (p.length != 3 || !TAG.equals(p[0]) || p[1].isEmpty() || p[2].isEmpty()) {
            throw new Bad("KEYBAD", "That is not a Kestrel key.");
        }
        byte[] sig;
        byte[] payload;
        try {
            sig = Base64.getUrlDecoder().decode(p[2]);
            payload = Base64.getUrlDecoder().decode(p[1]);
        } catch (IllegalArgumentException e) {
            throw new Bad("KEYBAD", "That is not a Kestrel key.");
        }
        if (!signatureOk((TAG + "." + p[1]).getBytes(StandardCharsets.US_ASCII), sig)) {
            throw new Bad("KEYBAD", "The key signature is not valid.");
        }
        String text = new String(payload, StandardCharsets.UTF_8);
        String[] f = text.split("\n", -1);
        if (f.length != 5 || !"ks1".equals(f[0]) || !isHex16(f[1]) || !isDigits(f[2])
                || !(f[3].isEmpty() || isHex16(f[3]))) {
            throw new Bad("KEYBAD", "The key is not in the right format.");
        }
        long issued;
        try {
            issued = Long.parseLong(f[2]);
        } catch (NumberFormatException e) {
            throw new Bad("KEYBAD", "The key is not in the right format.");
        }
        return new Info(f[1], issued, f[3], f[4]);
    }

    /** True when the text is one bare seller key line (not a bound key file). */
    static boolean looksLikeBareKey(String text) {
        String t = text == null ? "" : text.trim();
        if (t.isEmpty() || t.indexOf('\n') >= 0 || t.indexOf('\r') >= 0) {
            return false;
        }
        String[] p = t.split("\\.", -1);
        return p.length == 3 && TAG.equals(p[0]);
    }

    /** The lock value for a key on a headset. */
    static String lockFor(String keyText, String hwid) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(Base64.getDecoder().decode(LOCK_SECRET_B64), "HmacSHA256"));
            String msg = LOCK_TAG + "|" + keyText.trim() + "|" + hwid;
            return b64u(mac.doFinal(msg.getBytes(StandardCharsets.UTF_8)));
        } catch (Exception e) {
            return "";
        }
    }

    /**
     * Lock a seller key to a headset and return the text of the bound key file.
     * Throws Bad(KEYLOCK) when the key was pre-bound to another headset.
     */
    static String bind(String keyText, String deviceHwid) throws Bad {
        String key = keyText == null ? "" : keyText.trim();
        Info info = verify(key);
        if (!info.hwid.isEmpty() && !info.hwid.equals(deviceHwid)) {
            throw new Bad("KEYLOCK", "This key is locked to another headset.");
        }
        return FILE_HEADER + "\nkey=" + key + "\nhwid=" + deviceHwid + "\nlock=" + lockFor(key, deviceHwid) + "\n";
    }

    /** Check the text of a kestrel.key file on this headset. Never throws. */
    static Result checkFile(String fileText, String deviceHwid) {
        String text = fileText == null ? "" : fileText.replace("\r\n", "\n").replace('\r', '\n').trim();
        String[] lines = text.split("\n", -1);
        if (lines.length < 2 || !FILE_HEADER.equals(lines[0].trim())) {
            return new Result("bad", null, null, "That is not a Kestrel key file.");
        }
        String key = "";
        String bound = "";
        String lock = "";
        for (int i = 1; i < lines.length; i++) {
            String line = lines[i].trim();
            if (line.startsWith("key=")) {
                key = line.substring(4).trim();
            } else if (line.startsWith("hwid=")) {
                bound = normalizeHwid(line.substring(5));
            } else if (line.startsWith("lock=")) {
                lock = line.substring(5).trim();
            }
        }
        Info info;
        try {
            info = verify(key);
        } catch (Bad e) {
            return new Result("bad", null, null, e.getMessage());
        }
        if (!isHex16(bound) || lock.isEmpty()) {
            return new Result("bad", info, null, "The key file is missing its lock.");
        }
        String want = lockFor(key, bound);
        if (!MessageDigest.isEqual(want.getBytes(StandardCharsets.UTF_8), lock.getBytes(StandardCharsets.UTF_8))) {
            return new Result("bad", info, bound, "The key file was changed or damaged.");
        }
        if (!info.hwid.isEmpty() && !info.hwid.equals(deviceHwid)) {
            return new Result("locked", info, info.hwid, "This key is locked to another headset.");
        }
        if (!bound.equals(deviceHwid)) {
            return new Result("locked", info, bound, "This key is locked to another headset.");
        }
        return new Result("ok", info, bound, "");
    }

    /**
     * Device code: 16 hex characters from the Android ID with the board and model.
     * The OS build fingerprint is left out on purpose: system updates change it and
     * would lock a buyer out of their own headset.
     */
    static String makeHwid(String androidId, String board, String model) {
        String raw = "kestrel-hwid-v2\n" + nz(androidId) + "\n" + nz(board) + "\n" + nz(model);
        try {
            byte[] d = MessageDigest.getInstance("SHA-256").digest(raw.getBytes(StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder();
            for (int i = 0; i < 8; i++) {
                sb.append(String.format(Locale.US, "%02x", d[i]));
            }
            return sb.toString();
        } catch (Exception e) {
            return "0000000000000000";
        }
    }

    /** A1B2-C3D4-E5F6-0718 for a 16-hex code; anything else is returned as it is. */
    static String pretty(String hex) {
        String h = normalizeHwid(hex);
        if (!isHex16(h)) {
            return hex == null ? "" : hex;
        }
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < 16; i += 4) {
            if (i > 0) {
                sb.append('-');
            }
            sb.append(h.substring(i, i + 4).toUpperCase(Locale.US));
        }
        return sb.toString();
    }

    static String normalizeHwid(String s) {
        String h = s == null ? "" : s.trim().toLowerCase(Locale.US);
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < h.length(); i++) {
            char c = h.charAt(i);
            if (c != '-' && c != ' ') {
                sb.append(c);
            }
        }
        return sb.toString();
    }

    static boolean isHex16(String s) {
        if (s == null || s.length() != 16) {
            return false;
        }
        for (int i = 0; i < 16; i++) {
            char c = s.charAt(i);
            if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F'))) {
                return false;
            }
        }
        return true;
    }

    private static boolean isDigits(String s) {
        if (s == null || s.isEmpty()) {
            return false;
        }
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c < '0' || c > '9') {
                return false;
            }
        }
        return true;
    }

    private static String nz(String s) {
        return s == null ? "" : s;
    }

    private static boolean signatureOk(byte[] msg, byte[] sig) {
        try {
            PublicKey pk = KeyFactory.getInstance("EC").generatePublic(
                    new X509EncodedKeySpec(Base64.getDecoder().decode(PUBLIC_KEY_B64)));
            Signature s = Signature.getInstance("SHA256withECDSA");
            s.initVerify(pk);
            s.update(msg);
            return s.verify(sig);
        } catch (Exception e) {
            return false;
        }
    }

    private static String b64u(byte[] data) {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(data);
    }
}
