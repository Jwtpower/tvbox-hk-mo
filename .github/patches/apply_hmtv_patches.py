import pathlib, re
cfg_url = "https://tvbox-hkmo-live.jefferywutao.workers.dev/tvbox-config.json"
# NOTE (2026-12-04): baked-in config is now the Cloudflare Worker
# (custom domain tv.jpower.cc.cd works on the user's phone; the
# Worker serves config + playlists with no cache lag). No automatic
# fallbacks remain (see CONFIG_MIRRORS below; v1.0.25r removed
# jsDelivr/fastly/gcore — their configs are stale and point at
# the old playlist). Previously (v1.0.12-1.0.15) the baked-in
# URL was jsDelivr, which works on Telecom/WiFi but has a 12h
# @main cache lag (needs a purge after every playlist change) and
# is dead on China Mobile data.
p = pathlib.Path("app/src/main/res/values/strings.xml")
t = p.read_text()
t = t.replace('<string name="app_name">TVBox OS</string>', '<string name="app_name">HK-BOX</string>')
t = t.replace('<string name="app_source"></string>', f'<string name="app_source">{cfg_url}</string>')
p.write_text(t)
# values-zh/strings.xml overrides app_name for Chinese locales (zh,
# zh-CN) — without this the launcher shows "TVBox OS" on a Chinese
# phone/box even though the default locale says HK-BOX.
p = pathlib.Path("app/src/main/res/values-zh/strings.xml")
t = p.read_text()
t = t.replace('<string name="app_name">TVBox OS</string>', '<string name="app_name">HK-BOX</string>')
p.write_text(t)
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/ConfigManageActivity.java")
t = p.read_text()
t = re.sub(r'private static final String\[\]\[\] BUILTIN_CONFIGS = \{.*?\};',
           'private static final String[][] BUILTIN_CONFIGS = {\n            {"\u6e2f\u6fb3\u53f0\u76f4\u64ad", "' + cfg_url + '"}\n    };',
           t, flags=re.S)
p.write_text(t)
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/util/Github.java")
t = p.read_text()
t = t.replace('public static final String OWNER = "kkln77620";', 'public static final String OWNER = "Jwtpower";')
t = t.replace('public static final String REPO = "TVBoxOS";', 'public static final String REPO = "tvbox-hk-mo";')
p.write_text(t)
# Self-update ABI pick (Updater.java): stock code downloads the
# FIRST .apk asset, which is always arm64 (upload order) - on a
# 32-bit-only box the install would fail. Pick the asset matching
# the device ABI, fall back to the first APK if none matches.
# (Regex match: whitespace-tolerant, the upstream block's exact
# indentation must not be assumed.)
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/Updater.java")
t = p.read_text()
new_loop = '''                info.apkUrl = "";
      // 按设备 ABI 选包: 64 位设备取 arm64, 32 位设备取 armv7; 找不到对应包时回退到第一个 APK
      try {
          org.json.JSONArray assets = json.optJSONArray("assets");
          if (assets != null) {
              boolean is64 = android.os.Build.SUPPORTED_64_BIT_ABIS != null && android.os.Build.SUPPORTED_64_BIT_ABIS.length > 0;
              String want = is64 ? "arm64" : "armv7";
              String firstApk = "";
              for (int i = 0; i < assets.length(); i++) {
                  JSONObject asset = assets.getJSONObject(i);
                  String aName = asset.optString("name", "").toLowerCase();
                  if (aName.endsWith(".apk")) {
                      if (firstApk.isEmpty()) firstApk = asset.optString("browser_download_url", "");
                      if (aName.contains(want)) { info.apkUrl = asset.optString("browser_download_url", ""); break; }
                  }
              }
              if (info.apkUrl.isEmpty()) info.apkUrl = firstApk;
          }
      } catch (Throwable th) {
          th.printStackTrace();
      }'''
pat = re.compile(r'info\.apkUrl = "";\s*// 取第一个 APK 附件作为下载地址\s*try \{.*?th\.printStackTrace\(\);\s*\}', re.S)
m = pat.search(t)
assert m, "Updater assets loop not found"
t = t[:m.start()] + new_loop + t[m.end():]
p.write_text(t)
# Own package id + fixed release signing (app/build.gradle).
# Package: the stock TVBoxOS id collides with the original TVBox app
# on the same device (install conflict / would overwrite it).
# Signing: debug builds get a fresh throwaway debug key on every
# runner (v1.0.8 and v1.0.9 certs were proven different), so no
# release can ever install over another. The keystore is restored
# from the encrypted keystore/hkbox-release.p12.enc (passphrase =
# KEYSTORE_PASSWORD secret) into app/keystore.jks.
p = pathlib.Path("app/build.gradle")
t = p.read_text()
t = t.replace("applicationId 'com.github.tvbox.osc.tk'", "applicationId 'com.jwtpower.hkbox'")
# versionName must track the release tag (v1.0.<run_number>):
# Updater.compareVersion splits on digits, and the old date-based
# name 1.0.20261203_1826 always beats any v1.0.<run_number> tag
# (20261203 > 11), so the updater would NEVER see an update.
t = t.replace('versionName "1.0.".concat(buildTime())', 'versionName "1.0." + (System.getenv("GITHUB_RUN_NUMBER") ?: "0")')
t = t.replace('    buildTypes {\n        release {\n            minifyEnabled true\n',
    '    signingConfigs {\n        release {\n            storeFile file("keystore.jks")\n            storeType "PKCS12"\n            storePassword System.getenv("KEYSTORE_PASSWORD")\n            keyAlias System.getenv("KEY_ALIAS")\n            keyPassword System.getenv("KEY_PASSWORD")\n        }\n    }\n\n    buildTypes {\n        release {\n            minifyEnabled true\n            signingConfig signingConfigs.release\n')
p.write_text(t)
# Phone + TV: manifest already declares touchscreen/leanback not required
# and HomeActivity has both LAUNCHER and LEANBACK_LAUNCHER.
# sensorLandscape locks phones to landscape; sensor follows rotation on
# phones (portrait browsing, landscape viewing) and stays landscape on
# TVs, which never rotate.
p = pathlib.Path("app/src/main/AndroidManifest.xml")
t = p.read_text()
t = t.replace('android:screenOrientation="sensorLandscape"', 'android:screenOrientation="sensor"')
p.write_text(t)
# Drop the author's machine-local aapt2 path (upstream gradle.properties
# line 21: /root/Android/build-tools/35.0.0/aapt2, does not exist here)
p = pathlib.Path("gradle.properties")
t = p.read_text()
t = "\n".join(l for l in t.splitlines() if "aapt2FromMavenOverride" not in l) + "\n"
# kapt on JDK 17 needs these --add-opens (Kotlin 1.9 kapt does deep
# reflection into JDK internals; without them it dies with a bare
# InvocationTargetException). JDK 11 is NOT an option: the
# nextlib-media3ext dependency ships Java 17 class files (61.0).
add_opens = " ".join([
    "--add-opens=java.base/java.util=ALL-UNNAMED",
    "--add-opens=java.base/java.lang=ALL-UNNAMED",
    "--add-opens=java.base/java.lang.invoke=ALL-UNNAMED",
    "--add-opens=java.base/java.io=ALL-UNNAMED",
    "--add-opens=java.base/java.net=ALL-UNNAMED",
    "--add-opens=java.base/java.nio=ALL-UNNAMED",
    "--add-opens=java.base/java.util.concurrent=ALL-UNNAMED",
    "--add-opens=java.base/sun.nio.ch=ALL-UNNAMED",
    "--add-opens=java.base/sun.nio.cs=ALL-UNNAMED",
    "--add-opens=java.base/sun.security.action=ALL-UNNAMED",
    "--add-opens=java.base/sun.util.calendar=ALL-UNNAMED",
    "--add-opens=java.security.jgss/sun.security.krb5=ALL-UNNAMED",
])
t = re.sub(r"^org\.gradle\.jvmargs=.*$",
           f"org.gradle.jvmargs=-Xmx2048m {add_opens}",
           t, flags=re.M)
p.write_text(t)
# ---- v1.0.15: stored-config migration + mirror fallback + 30s timeout ----

# ---------- 1. ConfigManager: auto-update seeded entry on upgrade ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/util/ConfigManager.java")
t = p.read_text()
old = """    public static void migrateFromLegacy() {
        List<ConfigBean> list = getConfigs();
        if (!list.isEmpty()) return;"""
new = """    public static void migrateFromLegacy() {
        List<ConfigBean> list = getConfigs();
        if (!list.isEmpty()) {
            // The baked-in config URL changed across versions (raw -> Worker ->
            // jsDelivr). The stored list is never refreshed, so the app keeps
            // using the old, unreachable URL forever. Only update the auto-seeded
            // entry; configs the user added themselves are untouched.
            String baked = App.getInstance().getString(R.string.app_source);
            boolean changed = false;
            for (ConfigBean cb : list) {
                if ("\\u9ed8\\u8ba4\\u914d\\u7f6e".equals(cb.name) && cb.apiUrl != null && !cb.apiUrl.trim().isEmpty() && !cb.apiUrl.trim().equals(baked)) {
                    cb.apiUrl = baked;
                    changed = true;
                }
            }
            if (changed) saveConfigs(list);
            return;
        }"""
assert old in t, "ConfigManager migrate anchor not found"
t = t.replace(old, new, 1)
p.write_text(t)
print("ConfigManager patched")

# ---------- 2. OkGoHelper: 10s -> 30s timeout ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/util/OkGoHelper.java")
t = p.read_text()
assert t.count("DEFAULT_MILLISECONDS = 10000;") == 1, "OkGoHelper timeout anchor count != 1"
t = t.replace("DEFAULT_MILLISECONDS = 10000;", "DEFAULT_MILLISECONDS = 30000;", 1)
p.write_text(t)
print("OkGoHelper patched")

# ---------- 3. ApiConfig: config-mirror fallback ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()

# 3a. Mirror table + helpers, inserted before loadConfig
anchor = "    public void loadConfig(boolean useCache, LoadConfigCallback callback, Activity activity) {"
assert anchor in t, "ApiConfig loadConfig anchor not found"
mirrors = '''    // Config mirrors: the same tvbox-config.json on several hosts, tried in order.
    // If one host is unreachable from China, the next one is tried automatically,
    // so a host change no longer needs a new release.
    // Each entry: {config URL, prefix for the playlist URLs served from that host}
    // Order (v1.0.16): Worker first (baked-in primary, no cache lag),
    // then jsDelivr / fastly / gcore / raw as fallbacks.
    private static final String[][] CONFIG_MIRRORS = {
            {"https://tvbox-hkmo-live.jefferywutao.workers.dev/tvbox-config.json", "https://tvbox-hkmo-live.jefferywutao.workers.dev/"},
            {"https://cdn.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/tvbox-config.json", "https://cdn.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/"},
            {"https://fastly.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/tvbox-config.json", "https://fastly.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/"},
            {"https://gcore.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/tvbox-config.json", "https://gcore.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/"},
            {"https://raw.githubusercontent.com/Jwtpower/tvbox-hk-mo/main/tvbox-config.json", "https://raw.githubusercontent.com/Jwtpower/tvbox-hk-mo/main/"}
    };
    // Prefix the playlist URLs use in the config file (the repo's
    // tvbox-config.json points lives at jsDelivr addresses).
    private static final String LIVES_PREFIX = "https://cdn.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/";
    // Which mirror is being tried (reset on every loadConfig call).
    private int configMirrorIndex = 0;

    private boolean isOurConfigUrl(String url) {
        if (url == null) return false;
        for (String[] m : CONFIG_MIRRORS) {
            if (url.trim().equals(m[0])) return true;
        }
        return false;
    }

    private String resolveMirrorUrl(String apiUrl) {
        if (isOurConfigUrl(apiUrl) && configMirrorIndex < CONFIG_MIRRORS.length) {
            return CONFIG_MIRRORS[configMirrorIndex][0];
        }
        return apiUrl;
    }

    private String resolveMirrorLivesPrefix() {
        if (configMirrorIndex < CONFIG_MIRRORS.length) {
            return CONFIG_MIRRORS[configMirrorIndex][1];
        }
        return LIVES_PREFIX;
    }

'''
t = t.replace(anchor, mirrors + anchor, 1)

# 3b. Replace the single-config branch with delegation + fetchConfig method.
start = t.find("        // Embedded Source : Update in Strings.xml if required")
end_marker = "    /**\n     * 多配置模式"
end = t.find(end_marker)
assert start != -1 and end != -1 and end > start, "ApiConfig span anchors not found"
span = t[start:end]
# head = resolve + empty check; fetch_body = cache check .. OkGo close "});"
cache_anchor = "        File cache = new File("
ci = span.find(cache_anchor)
assert ci != -1, "fetch body anchor not found"
head = span[:ci]
fetch_body = span[ci:]
assert fetch_body.rstrip().endswith("});\n    }"), "span tail unexpected: %r" % fetch_body[-60:]
fetch_body = fetch_body.rstrip()
assert fetch_body.endswith("});\n    }")
fetch_body = fetch_body[: -len("\n    }")]  # drop loadConfig's closing brace; fetchConfig adds its own
# --- transform fetch_body ---
# (i) cache read only on the first mirror attempt
old_cache = "if (useCache && cache.exists()) {"
assert fetch_body.count(old_cache) == 1
fetch_body = fetch_body.replace(old_cache, "if (useCache && configMirrorIndex == 0 && cache.exists()) {", 1)
# (ii) fetch from the current mirror URL, not the resolved URL directly
norm_old = """        String TempKey = null, configUrl = "", pk = ";pk;";
        if (apiUrl.contains(pk)) {
            String[] a = apiUrl.split(pk);
            TempKey = a[1];
            if (apiUrl.startsWith("clan")) {
                configUrl = clanToAddress(a[0]);
            } else if (apiUrl.startsWith("http")) {
                configUrl = a[0];
            } else {
                configUrl = "http://" + a[0];
            }
        } else if (apiUrl.startsWith("clan")) {
            configUrl = clanToAddress(apiUrl);
        } else if (!apiUrl.startsWith("http")) {
            configUrl = "http://" + configUrl;
        } else {
            configUrl = apiUrl;
        }"""
norm_new = """        final String fetchUrl = resolveMirrorUrl(apiUrl);
        String TempKey = null, configUrl = "", pk = ";pk;";
        if (fetchUrl.contains(pk)) {
            String[] a = fetchUrl.split(pk);
            TempKey = a[1];
            if (fetchUrl.startsWith("clan")) {
                configUrl = clanToAddress(a[0]);
            } else if (fetchUrl.startsWith("http")) {
                configUrl = a[0];
            } else {
                configUrl = "http://" + a[0];
            }
        } else if (fetchUrl.startsWith("clan")) {
            configUrl = clanToAddress(fetchUrl);
        } else if (!fetchUrl.startsWith("http")) {
            configUrl = "http://" + configUrl;
        } else {
            configUrl = fetchUrl;
        }"""
assert norm_old in fetch_body, "normalization block not found"
fetch_body = fetch_body.replace(norm_old, norm_new, 1)
# (iii) on error: try the next mirror before falling back to cache / error
err_old = """                    public void onError(Response<String> response) {
                        super.onError(response);
                        if (cache.exists()) {"""
err_new = """                    public void onError(Response<String> response) {
                        super.onError(response);
                        if (isOurConfigUrl(apiUrl) && configMirrorIndex + 1 < CONFIG_MIRRORS.length) {
                            configMirrorIndex++;
                            fetchConfig(apiUrl, useCache, callback);
                            return;
                        }
                        if (cache.exists()) {"""
assert fetch_body.count(err_old) == 1, "onError anchor count != 1"
fetch_body = fetch_body.replace(err_old, err_new, 1)
# (iv) rewrite playlist-host prefix to the mirror that actually served the config
fix_old = "                        result = fixContentPath(apiUrl, result);"
assert fetch_body.count(fix_old) == 1, "fixContentPath anchor count != 1"
fix_new = fix_old + """
                        if (isOurConfigUrl(apiUrl)) {
                            result = result.replace(LIVES_PREFIX, resolveMirrorLivesPrefix());
                        }"""
fetch_body = fetch_body.replace(fix_old, fix_new, 1)

delegation = """        configMirrorIndex = 0;
        if (isOurConfigUrl(apiUrl)) {
            for (int i = 0; i < CONFIG_MIRRORS.length; i++) {
                if (apiUrl.trim().equals(CONFIG_MIRRORS[i][0])) { configMirrorIndex = i; break; }
            }
        }
        fetchConfig(apiUrl, useCache, callback);
    }

    private void fetchConfig(final String apiUrl, final boolean useCache, final LoadConfigCallback callback) {
"""
new_span = head + delegation + fetch_body + "\n    }\n\n"
t = t[:start] + new_span + t[end:]
p.write_text(t)
print("ApiConfig patched")
# ---- v1.0.16: restart always refreshes live sources ----
# Root causes of "app shows no update" (2026-12-04):
# (1) ApiConfig.parseJson only reads lives[0] AND a stored
#     HawkConfig.LIVE_URL overrides the config's URL whenever it is
#     set, so a stale stored URL keeps serving an old playlist
#     forever, no matter what the config says. Fix: always use the
#     config's URL and update the stored value to it.
# (2) HomeActivity.reHome()/reloadHome() restart Home with
#     useCache=true, so the config is read from the on-disk cache
#     instead of the network. Fix: useCache=false on those paths,
#     so every (re)start re-fetches the config (and then the m3u)
#     from the network. (Network failure still falls back to the
#     disk cache inside loadConfig, so offline use is unaffected.)
# (3) The config now has a SINGLE live (the combined hk-mo-tw.m3u):
#     parseJson only ever reads lives[0], so a second live group
#     (Taiwan) was never loaded. The combined file carries all
#     channels with their group-title (\u9999\u6e2f/\u53f0\u6e7e), which the player
#     splits into groups.
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
# (1a) proxy:// branch: stale stored URL override
old_proxy = """                        // takagen99: Capture Live URL into Config
                        System.out.println("Live URL :" + extUrlFix);
                        putLiveHistory(extUrlFix);
                        // Overwrite with Live URL from Settings
                        if (StringUtils.isBlank(liveURL)) {
                            Hawk.put(HawkConfig.LIVE_URL, extUrlFix);
                        } else {
                            extUrlFix = liveURL;
                        }"""
new_proxy = """                        // HK-BOX v1.0.16: always use the config's live URL and
                        // update the stored value; a stale stored URL must
                        // never override the config (restart = refresh).
                        System.out.println("Live URL :" + extUrlFix);
                        putLiveHistory(extUrlFix);
                        Hawk.put(HawkConfig.LIVE_URL, extUrlFix);"""
assert t.count(old_proxy) == 1, "ApiConfig proxy LIVE_URL anchor count != 1"
t = t.replace(old_proxy, new_proxy, 1)
# (1b) type-0 branch: same stale stored URL override
old_type0 = """                                // takagen99: Capture Live URL into Settings
                                System.out.println("Live URL :" + url);
                                putLiveHistory(url);
                                // Overwrite with Live URL from Settings
                                if (StringUtils.isBlank(liveURL)) {
                                    Hawk.put(HawkConfig.LIVE_URL, url);
                                } else {
                                    url = liveURL;
                                }"""
new_type0 = """                                // HK-BOX v1.0.16: always use the config's live URL and
                                // update the stored value; a stale stored URL must
                                // never override the config (restart = refresh).
                                System.out.println("Live URL :" + url);
                                putLiveHistory(url);
                                Hawk.put(HawkConfig.LIVE_URL, url);"""
assert t.count(old_type0) == 1, "ApiConfig type-0 LIVE_URL anchor count != 1"
t = t.replace(old_type0, new_type0, 1)
p.write_text(t)
print("ApiConfig LIVE_URL patched")
# (2) HomeActivity: reHome / reloadHome must not use the disk cache
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
assert t.count('bundle.putBoolean("useCache", true);') == 2, "HomeActivity useCache anchor count != 2"
t = t.replace('bundle.putBoolean("useCache", true);', 'bundle.putBoolean("useCache", false);')
p.write_text(t)
print("HomeActivity useCache patched")
print("patched OK")

# ================= HMTV v1.0.17 (cache-first, auto-live, silent bg refresh, cfg primary) =================
# HMTV v1.0.17 patch — applied on top of the v1.0.16-patched source.
# Run from the TVBoxOS root. Exits non-zero on any anchor miss.
import pathlib, re

def read(p):
    return pathlib.Path(p).read_text()

def write(p, t):
    pathlib.Path(p).write_text(t)

# ---------- 1. Rename HMTV + cfg primary URL (strings.xml) ----------
p = pathlib.Path("app/src/main/res/values/strings.xml")
t = read(p)
assert t.count('<string name="app_name">HK-BOX</string>') == 1
t = t.replace('<string name="app_name">HK-BOX</string>', '<string name="app_name">HMTV</string>', 1)
assert "tvbox-hkmo-live.jefferywutao.workers.dev/tvbox-config.json" in t
t = t.replace("https://tvbox-hkmo-live.jefferywutao.workers.dev/tvbox-config.json",
              "https://cfg.jpower.cc.cd/tvbox-config.json", 1)
write(p, t)

# BUILTIN_CONFIGS (ConfigManageActivity): the one visible config address.
# v1.0.19 bug: it was still workers.dev (slow/timeout from China, and NOT in
# CONFIG_MIRRORS so no fallback) — fresh install showed "拉取配置失败" +
# "本地缓存(未同步)" with only that one address. Point it at cfg too.
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/ConfigManageActivity.java")
t = read(p)
assert "tvbox-hkmo-live.jefferywutao.workers.dev/tvbox-config.json" in t
t = t.replace("https://tvbox-hkmo-live.jefferywutao.workers.dev/tvbox-config.json",
              "https://cfg.jpower.cc.cd/tvbox-config.json", 1)
write(p, t)

p = pathlib.Path("app/src/main/res/values-zh/strings.xml")
t = read(p)
assert t.count('<string name="app_name">HK-BOX</string>') == 1
t = t.replace('<string name="app_name">HK-BOX</string>', '<string name="app_name">HMTV</string>', 1)
write(p, t)
print("strings renamed to HMTV + cfg primary")

# ---------- 2. OkGoHelper: 30s -> 10s (fast failover, but not too fast) ----------
# 2026-12-04 15:5x: 5s was too aggressive — a first connect through the firewall
# can take >5s, so a healthy cfg mirror looked dead. 10s is the TVBox default.
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/util/OkGoHelper.java")
t = read(p)
assert t.count("DEFAULT_MILLISECONDS = 30000;") == 1, "OkGoHelper 30000 anchor"
t = t.replace("DEFAULT_MILLISECONDS = 30000;", "DEFAULT_MILLISECONDS = 10000;", 1)
write(p, t)
print("OkGoHelper timeout 30000 -> 10000")

# ---------- 3. HawkConfig: sync-state keys ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/util/HawkConfig.java")
t = read(p)
anchor = '    public static final String LIVE_URL = "live_url";'
assert t.count(anchor) == 1
t = t.replace(anchor, anchor + '\n    public static final String CONFIG_SYNC_SOURCE = "config_sync_source"; // 最近成功同步的线路名\n    public static final String CONFIG_SYNC_TIME = "config_sync_time"; // 最近成功同步的时间戳(ms)\n    public static final String BG_SYNC_TS = "bg_sync_ts"; // 上次后台同步尝试的时间戳(ms)', 1)
write(p, t)
print("HawkConfig sync keys added")

# ---------- 4. ApiConfig ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = read(p)

# 4a. CONFIG_MIRRORS: cfg primary + labels, drop workers.dev + raw (4 lines)
m = re.search(r"    private static final String\[\]\[\] CONFIG_MIRRORS = \{.*?\n    \};", t, re.S)
assert m, "CONFIG_MIRRORS block not found"
new_mirrors = '''    // Order (v1.0.17): cfg.jpower.cc.cd first (custom domain, fast from China),
    // then jsDelivr / fastly / gcore. GitHub raw + the workers subdomain removed:
    // raw is unreachable from China, the workers subdomain is slow/timeouts.
    // Each entry: {config URL, playlist prefix, short label}.
    private static final String[][] CONFIG_MIRRORS = {
            {"https://cfg.jpower.cc.cd/tvbox-config.json", "https://cfg.jpower.cc.cd/", "Cloudflare"},
            {"https://cdn.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/tvbox-config.json", "https://cdn.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/", "jsDelivr"},
            {"https://fastly.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/tvbox-config.json", "https://fastly.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/", "fastly"},
            {"https://gcore.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/tvbox-config.json", "https://gcore.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/", "gcore"}
    };'''
t = t[:m.start()] + new_mirrors + t[m.end():]
assert "raw.githubusercontent" not in t, "raw mirror still present"
assert "workers.dev" not in t, "workers.dev still present"

# 4b. mirrorLabel() helper + file helpers + silent refresh, inserted after resolveMirrorLivesPrefix
anchor = """    private String resolveMirrorLivesPrefix() {
        if (configMirrorIndex < CONFIG_MIRRORS.length) {
            return CONFIG_MIRRORS[configMirrorIndex][1];
        }
        return LIVES_PREFIX;
    }
"""
assert t.count(anchor) == 1, "resolveMirrorLivesPrefix anchor"
helper = anchor + """
    private String mirrorLabel() {
        if (configMirrorIndex >= 0 && configMirrorIndex < CONFIG_MIRRORS.length) return CONFIG_MIRRORS[configMirrorIndex][2];
        return "";
    }

    // HMTV v1.0.17: playlist cache file for a live URL (read on live entry, written on fetch / bg sync)
    public static File livePlaylistCacheFile(String liveUrl) {
        return new File(App.getInstance().getFilesDir().getAbsolutePath() + "/live_" + MD5.encode(liveUrl) + ".m3u");
    }

    public static String readFileToString(File f) {
        try {
            java.io.FileInputStream fis = new java.io.FileInputStream(f);
            java.io.ByteArrayOutputStream bos = new java.io.ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = fis.read(buf)) != -1) bos.write(buf, 0, n);
            fis.close();
            return new String(bos.toByteArray(), "UTF-8");
        } catch (Throwable th) {
            return null;
        }
    }

    // Atomic file swap: write tmp, then rename (a concurrent reader sees old or new, never partial)
    public static boolean writeFileAtomic(File target, String content) {
        try {
            File tmp = new File(target.getAbsolutePath() + ".tmp");
            File parent = target.getParentFile();
            if (parent != null && !parent.exists()) parent.mkdirs();
            java.io.FileOutputStream fos = new java.io.FileOutputStream(tmp);
            fos.write(content.getBytes("UTF-8"));
            fos.flush();
            fos.close();
            if (target.exists()) target.delete();
            return tmp.renameTo(target);
        } catch (Throwable th) {
            th.printStackTrace();
            return false;
        }
    }

    // HMTV v1.0.17: silent background refresh (Stale-While-Revalidate).
    // Throttled to once per hour. Fetches config + playlist, validates,
    // atomically swaps the disk cache. NEVER touches in-memory state
    // (no parseJson / loadLives here) -- the next cold start / live
    // entry reads the new cache on the main thread.
    public void refreshConfigSilent() {
        try {
            long now = System.currentTimeMillis();
            long last = Hawk.get(HawkConfig.BG_SYNC_TS, 0L);
            if (now - last < 3600000L) return;
            Hawk.put(HawkConfig.BG_SYNC_TS, now);
            final String apiUrl = resolveApiUrl();
            if (apiUrl.isEmpty() || !isOurConfigUrl(apiUrl)) return;
            fetchRawConfig(0, apiUrl);
        } catch (Throwable th) {
            th.printStackTrace();
        }
    }

    private void fetchRawConfig(final int mirrorIdx, final String apiUrl) {
        if (mirrorIdx >= CONFIG_MIRRORS.length) return;
        final String configUrl = CONFIG_MIRRORS[mirrorIdx][0];
        OkGo.<String>get(configUrl)
                .headers("User-Agent", userAgent)
                .headers("Accept", requestAccept)
                .execute(new AbsCallback<String>() {
                    @Override
                    public String convertResponse(okhttp3.Response response) throws Throwable {
                        return response.body().string();
                    }

                    @Override
                    public void onSuccess(Response<String> response) {
                        try {
                            String json = response.body();
                            com.google.gson.JsonObject obj = new com.google.gson.Gson().fromJson(json, com.google.gson.JsonObject.class);
                            com.google.gson.JsonArray lives = (obj != null && obj.has("lives")) ? obj.getAsJsonArray("lives") : null;
                            if (lives == null || lives.size() == 0) throw new RuntimeException("no lives");
                            String liveUrl = lives.get(0).getAsJsonObject().get("url").getAsString();
                            if (liveUrl == null || liveUrl.isEmpty()) throw new RuntimeException("no live url");
                            // rewrite playlist prefix to the mirror that served this config (same as foreground path)
                            json = json.replace(LIVES_PREFIX, CONFIG_MIRRORS[mirrorIdx][1]);
                            File cache = new File(App.getInstance().getFilesDir().getAbsolutePath() + "/" + MD5.encode(apiUrl));
                            if (!writeFileAtomic(cache, json)) throw new RuntimeException("write config cache failed");
                            fetchRawPlaylist(liveUrl, CONFIG_MIRRORS[mirrorIdx][2]);
                        } catch (Throwable th) {
                            th.printStackTrace();
                            fetchRawConfig(mirrorIdx + 1, apiUrl);
                        }
                    }

                    @Override
                    public void onError(Response<String> response) {
                        super.onError(response);
                        fetchRawConfig(mirrorIdx + 1, apiUrl);
                    }
                });
    }

    private void fetchRawPlaylist(final String liveUrl, final String sourceLabel) {
        OkGo.<String>get(liveUrl)
                .headers("User-Agent", userAgent)
                .execute(new AbsCallback<String>() {
                    @Override
                    public String convertResponse(okhttp3.Response response) throws Throwable {
                        return response.body().string();
                    }

                    @Override
                    public void onSuccess(Response<String> response) {
                        try {
                            String m3u = response.body();
                            if (m3u == null || !m3u.startsWith("#EXTM3U")) throw new RuntimeException("bad m3u");
                            int count = 0, idx = 0;
                            while ((idx = m3u.indexOf("#EXTINF", idx)) != -1) { count++; idx += 7; }
                            if (count < 10) throw new RuntimeException("too few channels");
                            File cacheFile = livePlaylistCacheFile(liveUrl);
                            if (!writeFileAtomic(cacheFile, m3u)) throw new RuntimeException("write playlist cache failed");
                            Hawk.put(HawkConfig.CONFIG_SYNC_SOURCE, sourceLabel);
                            Hawk.put(HawkConfig.CONFIG_SYNC_TIME, System.currentTimeMillis());
                        } catch (Throwable th) {
                            th.printStackTrace();
                        }
                    }

                    @Override
                    public void onError(Response<String> response) {
                        super.onError(response);
                    }
                });
    }
"""
t = t.replace(anchor, helper, 1)

# 4c. Record last successful sync (source + time) in fetchConfig onSuccess
old = """                            parseJson(apiUrl, json);
                            try {
                                File cacheDir = cache.getParentFile();
                                if (!cacheDir.exists())
                                    cacheDir.mkdirs();
                                if (cache.exists())
                                    cache.delete();
                                FileOutputStream fos = new FileOutputStream(cache);
                                fos.write(json.getBytes("UTF-8"));
                                fos.flush();
                                fos.close();
                            } catch (Throwable th) {
                                th.printStackTrace();
                            }
                            callback.success();"""
assert t.count(old) == 1, "fetchConfig onSuccess anchor count != 1"
new = old.replace("                            callback.success();",
"""                            // HMTV v1.0.17: record last successful sync (for Settings display)
                            Hawk.put(HawkConfig.CONFIG_SYNC_SOURCE, mirrorLabel());
                            Hawk.put(HawkConfig.CONFIG_SYNC_TIME, System.currentTimeMillis());
                            callback.success();""", 1)
t = t.replace(old, new, 1)
write(p, t)
print("ApiConfig patched (mirrors/labels/silent-refresh/sync-store)")

# ---------- 5. HomeActivity: cache-first startup + auto-enter live + bg refresh ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = read(p)
# 5a. useCache default true (field init + init())
assert t.count("    boolean useCacheConfig = false;") == 1
t = t.replace("    boolean useCacheConfig = false;", "    boolean useCacheConfig = true;", 1)
assert t.count("        useCacheConfig = false;") == 1
t = t.replace("        useCacheConfig = false;", "        useCacheConfig = true;", 1)
# 5b. reHome / reloadHome use cache (revert v1.0.16 false -> true)
assert t.count('bundle.putBoolean("useCache", false);') == 2, "reHome/reloadHome anchor count != 2"
t = t.replace('bundle.putBoolean("useCache", false);', 'bundle.putBoolean("useCache", true);')
# 5c. auto-enter live by default (HOME_DEFAULT_SHOW default false -> true)
assert t.count("if (Hawk.get(HawkConfig.HOME_DEFAULT_SHOW, false)) {") == 1
t = t.replace("if (Hawk.get(HawkConfig.HOME_DEFAULT_SHOW, false)) {", "if (Hawk.get(HawkConfig.HOME_DEFAULT_SHOW, true)) {", 1)
# 5d. trigger silent background refresh after a cache-first config load
old = """            @Override
            public void success() {
                dataInitOk = true;
                if (ApiConfig.get().getSpider().isEmpty()) {
                    jarInitOk = true;
                }"""
assert t.count(old) == 1, "HomeActivity loadConfig success anchor count != 1"
new = """            @Override
            public void success() {
                dataInitOk = true;
                // HMTV v1.0.17: startup read cache; refresh silently in background (throttled, atomic, never touches live memory)
                if (useCacheConfig) ApiConfig.get().refreshConfigSilent();
                if (ApiConfig.get().getSpider().isEmpty()) {
                    jarInitOk = true;
                }"""
t = t.replace(old, new, 1)
write(p, t)
print("HomeActivity patched (cache-first + auto-live + bg refresh)")

# ---------- 6. activity_home.xml: hide useless VOD nav items ----------
p = pathlib.Path("app/src/main/res/layout/activity_home.xml")
t = read(p)
for nav in ["navSearch", "navCollect", "navHistory", "navCache"]:
    # each nav item is a LinearLayout with android:id="@+id/<nav>" followed by layout attrs; add visibility=gone to its opening tag
    m = re.search(r'(<LinearLayout\n                android:id="@\+id/' + nav + r'"\n)', t)
    assert m, f"nav {nav} anchor not found"
    t = t[:m.end()] + '                android:visibility="gone"\n' + t[m.end():]
write(p, t)
print("activity_home nav hidden (search/collect/history/cache)")

# ---------- 7. fragment_home.xml: NO new row (see note) ----------
# 2026-12-04 15:2x: build #17/#18 failed deterministically -- R.id.tvSyncLine
# not generated even though this patch added the ID and resource processing
# succeeded. Root cause not reproducible locally (patch verified correct on
# the exact upstream commit). Decision: do NOT add a new layout row/ID.
# The sync status is shown in the existing tvApi TextView instead (section 8).
# Same user-visible effect (source + time in Settings), no new R.id dependency.

# ---------- 8. HomeSettingFragment: sync status in the existing tvApi row ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/HomeSettingFragment.java")
t = read(p)
# 8a. refreshApiDisplay: show sync status (source + time) instead of the raw URL.
# The URL is still visible in config management; the main Settings page shows
# what the user actually needs: is the cache fresh, and where did it come from.
old = """    /**
     * 配置地址显示: 优先显示主页配置(第一条启用配置)的地址
     */
    private void refreshApiDisplay() {
        try {
            List<ConfigBean> enabled = ConfigManager.getEnabledConfigs();
            if (enabled != null && !enabled.isEmpty() && enabled.get(0).apiUrl != null && !enabled.get(0).apiUrl.trim().isEmpty()) {
                tvApi.setText(enabled.get(0).apiUrl.trim());
            } else {
                tvApi.setText(Hawk.get(HawkConfig.API_URL, ""));
            }
        } catch (Exception ignored) {
            tvApi.setText(Hawk.get(HawkConfig.API_URL, ""));
        }
    }"""
assert t.count(old) == 1, "refreshApiDisplay anchor count != 1"
new = """    /**
     * HMTV v1.0.17: 配置行显示同步状态 -- 当前数据来源固定为本地缓存(启动只读缓存),
     * 显示最近一次成功同步的线路与时间; 从未同步过显示"本地缓存(未同步)".
     * 复用既有 tvApi, 不新增布局 ID(构建 #17/#18 证实新增 R.id 在 CI 上不可靠).
     */
    private void refreshApiDisplay() {
        try {
            long ts = Hawk.get(HawkConfig.CONFIG_SYNC_TIME, 0L);
            String src = Hawk.get(HawkConfig.CONFIG_SYNC_SOURCE, "");
            if (ts > 0L && src != null && !src.isEmpty()) {
                java.text.SimpleDateFormat fmt = new java.text.SimpleDateFormat("MM-dd HH:mm", java.util.Locale.getDefault());
                tvApi.setText("本地缓存 · " + src + " " + fmt.format(new java.util.Date(ts)));
            } else {
                tvApi.setText("本地缓存(未同步)");
            }
        } catch (Throwable th) {
            tvApi.setText("本地缓存");
        }
    }"""
t = t.replace(old, new, 1)
# 8b. HOME_DEFAULT_SHOW display default true
assert t.count('tvHomeDefaultShow.setText(Hawk.get(HawkConfig.HOME_DEFAULT_SHOW, false) ? "开启" : "关闭");') == 1
t = t.replace('tvHomeDefaultShow.setText(Hawk.get(HawkConfig.HOME_DEFAULT_SHOW, false) ? "开启" : "关闭");',
              'tvHomeDefaultShow.setText(Hawk.get(HawkConfig.HOME_DEFAULT_SHOW, true) ? "开启" : "关闭");', 1)
write(p, t)
print("HomeSettingFragment patched (sync status in tvApi + auto-live default)")

# ---------- 9. LivePlayActivity: playlist cache on live entry ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
old = """    public void loadProxyLives(String url) {
        try {
            Uri parsedUrl = Uri.parse(url);
            url = new String(Base64.decode(parsedUrl.getQueryParameter("ext"), Base64.DEFAULT | Base64.URL_SAFE | Base64.NO_WRAP), "UTF-8");
            if (url.equals("")) {
                Toast.makeText(App.getInstance(), getString(R.string.act_live_play_empty_live_url), Toast.LENGTH_LONG).show();
                finish();
                return;
            }
        } catch (Throwable th) {
            Toast.makeText(App.getInstance(), getString(R.string.act_live_play_empty_channel), Toast.LENGTH_SHORT).show();
            finish();
            return;
        }
        showLoading();
        OkGo.<String>get(url).execute(new AbsCallback<String>() {

            @Override
            public String convertResponse(okhttp3.Response response) throws Throwable {
                return response.body().string();
            }

            @Override
            public void onSuccess(Response<String> response) {
                JsonArray livesArray;
                LinkedHashMap<String, LinkedHashMap<String, ArrayList<String>>> linkedHashMap = new LinkedHashMap<>();
                TxtSubscribe.parse(linkedHashMap, response.body());
                livesArray = TxtSubscribe.live2JsonArray(linkedHashMap);

                ApiConfig.get().loadLives(livesArray);
                List<LiveChannelGroup> list = ApiConfig.get().getChannelGroupList();
                if (list.isEmpty()) {
                    Toast.makeText(App.getInstance(), getString(R.string.act_live_play_empty_channel), Toast.LENGTH_SHORT).show();
                    finish();
                    return;
                }
                liveChannelGroupList.clear();
                liveChannelGroupList.addAll(list);

                mHandler.post(new Runnable() {
                    @Override
                    public void run() {
                        LivePlayActivity.this.showSuccess();
                        initLiveState();
                    }
                });
            }

            @Override
            public void onError(Response<String> response) {
                super.onError(response);
                Toast.makeText(App.getInstance(), getString(R.string.act_live_play_network_error), Toast.LENGTH_LONG).show();
                finish();
            }
        });
    }"""
assert t.count(old) == 1, "loadProxyLives anchor count != 1"
new = """    public void loadProxyLives(String url) {
        try {
            Uri parsedUrl = Uri.parse(url);
            url = new String(Base64.decode(parsedUrl.getQueryParameter("ext"), Base64.DEFAULT | Base64.URL_SAFE | Base64.NO_WRAP), "UTF-8");
            if (url.equals("")) {
                Toast.makeText(App.getInstance(), getString(R.string.act_live_play_empty_live_url), Toast.LENGTH_LONG).show();
                finish();
                return;
            }
        } catch (Throwable th) {
            Toast.makeText(App.getInstance(), getString(R.string.act_live_play_empty_channel), Toast.LENGTH_SHORT).show();
            finish();
            return;
        }
        // HMTV v1.0.17: read cached playlist first (instant entry); fetch only on cache miss
        final String liveUrl = url;
        final java.io.File cacheFile = ApiConfig.livePlaylistCacheFile(liveUrl);
        if (cacheFile.exists()) {
            String cached = ApiConfig.readFileToString(cacheFile);
            if (cached != null && showLivesFromM3u(cached)) return;
        }
        showLoading();
        OkGo.<String>get(liveUrl).execute(new AbsCallback<String>() {

            @Override
            public String convertResponse(okhttp3.Response response) throws Throwable {
                return response.body().string();
            }

            @Override
            public void onSuccess(Response<String> response) {
                String body = response.body();
                try {
                    ApiConfig.writeFileAtomic(cacheFile, body);
                } catch (Throwable th) {
                    th.printStackTrace();
                }
                if (!showLivesFromM3u(body)) {
                    Toast.makeText(App.getInstance(), getString(R.string.act_live_play_empty_channel), Toast.LENGTH_SHORT).show();
                    finish();
                }
            }

            @Override
            public void onError(Response<String> response) {
                super.onError(response);
                Toast.makeText(App.getInstance(), getString(R.string.act_live_play_network_error), Toast.LENGTH_LONG).show();
                finish();
            }
        });
    }

    // Parse an m3u string into the live channel list and show it. Returns false if empty/invalid.
    private boolean showLivesFromM3u(String m3u) {
        try {
            JsonArray livesArray;
            LinkedHashMap<String, LinkedHashMap<String, ArrayList<String>>> linkedHashMap = new LinkedHashMap<>();
            TxtSubscribe.parse(linkedHashMap, m3u);
            livesArray = TxtSubscribe.live2JsonArray(linkedHashMap);
            ApiConfig.get().loadLives(livesArray);
            List<LiveChannelGroup> list = ApiConfig.get().getChannelGroupList();
            if (list.isEmpty()) return false;
            liveChannelGroupList.clear();
            liveChannelGroupList.addAll(list);
            mHandler.post(new Runnable() {
                @Override
                public void run() {
                    LivePlayActivity.this.showSuccess();
                    initLiveState();
                }
            });
            return true;
        } catch (Throwable th) {
            th.printStackTrace();
            return false;
        }
    }"""
t = t.replace(old, new, 1)
write(p, t)
print("LivePlayActivity patched (playlist cache)")
print("v1.0.17 patch OK")

# ================= HMTV v1.0.17b (revised: narrow landscape, settings, dark bg + migration) =================
# HMTV v1.0.17b patch (REVISED 2026-12-04 14:04 per Gemini + ChatGPT simulated review).
# 1) landscape: ONLY HomeActivity + LivePlayActivity + PlayActivity -> sensorLandscape
#    (all 15 was rejected by both reviewers: TV gains nothing, phone settings/input suffer,
#     rotation rebuild risk on activities without configChanges).
#    The 3 locked activities all declare configChanges incl. orientation|screenSize, so no rebuild.
# 2) settings by usage logic (hide VOD rows) — unchanged, both reviewers call it safe.
#    Initial focus is llHomeApi (visible, kept) — verified, no dead-focus risk.
# 3) background: DARK solid ColorDrawable(0xFF111111) instead of light gray
#    (both reviewers: light #F5F5F5 makes white channel text invisible, focus lost, night glare;
#     dark solid matches the existing dark UI with the same one-line change).
#    PLUS a one-time migration so the new default actually reaches existing installs:
#    if the stored wallpaper mode is "builtin" (the old default), rewrite it to "none" once.
# Run from the TVBoxOS root. Exits non-zero on any anchor miss.
import pathlib, re

def read(p):
    return pathlib.Path(p).read_text()

def write(p, t):
    pathlib.Path(p).write_text(t)

# ---------- 1. Landscape: only the 3 player/shell activities ----------
p = pathlib.Path("app/src/main/AndroidManifest.xml")
t = read(p)
# The base patch set all 15 to "sensor". Lock only these three.
for name in ["HomeActivity", "LivePlayActivity", "PlayActivity"]:
    # find the <activity ... android:name="...<name>" ...> block and set its orientation
    pat = re.compile(r'(<activity[^>]*android:name="[^"]*' + name + r'"[^>]*?android:screenOrientation=")sensor(")', re.S)
    assert pat.search(t), f"orientation anchor for {name} not found"
    t, n = pat.subn(r'\1sensorLandscape\2', t, count=1)
    assert n == 1
write(p, t)
print("orientation: HomeActivity + LivePlayActivity + PlayActivity -> sensorLandscape (others stay sensor)")

# ---------- 2. Settings by usage logic: hide the two VOD parent rows ----------
# Parent row 1 holds llHomeShow + llHomeIcon; parent row 2 holds llHomeRec + llHomeNum.
# Hide the parent (removes the whole row + its empty space). Keep llApi/llHomeApi/llHomeLive/llDebug.
p = pathlib.Path("app/src/main/res/layout/fragment_home.xml")
t = read(p)
parent = '''<LinearLayout
        android:layout_width="match_parent"
        android:layout_height="@dimen/vs_50"
        android:layout_marginBottom="@dimen/vs_10"
        android:focusable="false"
        android:orientation="horizontal">'''
for child in ["llHomeShow", "llHomeRec"]:
    # anchor: parent opening tag immediately followed by the child opening tag
    child_open = f'''                                <LinearLayout
                                    android:id="@+id/{child}"'''
    anchor = parent + "\n" + child_open
    assert t.count(anchor) == 1, f"VOD parent row anchor for {child} count != 1"
    gone_parent = parent.replace("<LinearLayout", '<LinearLayout\n        android:visibility="gone"', 1)
    t = t.replace(anchor, gone_parent + "\n" + child_open, 1)
write(p, t)
print("settings: VOD rows (HomeShow/Icon/Rec/Num) hidden")

# ---------- 3. Dark solid background + one-time migration ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/base/BaseActivity.java")
t = read(p)
# 3a. default wallpaper mode builtin -> none (so the app does not load image wallpapers)
old = 'String mode = Hawk.get(HawkConfig.WALLPAPER_MODE, "builtin");'
assert t.count(old) == 1, "WALLPAPER_MODE default anchor"
t = t.replace(old, 'String mode = Hawk.get(HawkConfig.WALLPAPER_MODE, "none");', 1)
# 3b. one-time migration: an existing install may already store "builtin" (the old default);
#     changing the code default alone would not reach it. Migrate builtin -> none once.
old = '''    public void changeWallpaper(boolean force) {
        String mode = Hawk.get(HawkConfig.WALLPAPER_MODE, "none");'''
assert t.count(old) == 1, "changeWallpaper head anchor"
t = t.replace(old, '''    public void changeWallpaper(boolean force) {
        // HMTV v1.0.17b: one-time migration — an upgrade may already store "builtin"
        // (the old default); the new default "none" alone would not reach it.
        if (!Hawk.get("wallpaper_migrated_17b", false)) {
            if ("builtin".equals(Hawk.get(HawkConfig.WALLPAPER_MODE, "none"))) {
                Hawk.put(HawkConfig.WALLPAPER_MODE, "none");
            }
            Hawk.put("wallpaper_migrated_17b", true);
        }
        String mode = Hawk.get(HawkConfig.WALLPAPER_MODE, "none");''', 1)
# 3c. fallback (when no wallpaper) -> dark solid color instead of the app_bg image
old = '            getWindow().setBackgroundDrawableResource(R.drawable.app_bg);'
assert t.count(old) == 1, "app_bg fallback anchor"
t = t.replace(old, '            getWindow().setBackgroundDrawable(new android.graphics.drawable.ColorDrawable(0xFF111111));', 1)
write(p, t)
print("background: default mode none + migration + fallback dark solid #111111")
print("v1.0.17b patch OK")

# ================= HMTV v1.0.21 (pure live TV: top button -> 手动刷新源, remove Douban, cut non-live UI) =================
# User 2026-12-04: the app is now pure live TV. Everything unrelated to live TV is cut.
# - Top button (source row) -> "手动刷新源": force re-fetch config (no cache), re-enter home.
# - Home Douban hot posters removed.
# - Home shortcuts: keep 直播 + 设置 only (hide 历史/搜索/收藏/推送/文件).
# - Sidebar: hide 分类 (VOD categories). Settings VOD rows already hidden in v1.0.17b.
# Reuses existing views/IDs only (mGridViewSource, tvHotListForLine, navCategory, ...);
# no new R.id (build #17/#18 proved new layout IDs are unreliable in CI).

# ---------- 1. HomeActivity: source row -> 手动刷新源 button ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = read(p)
start_anchor = '        List<String> enabledCfgNames = new ArrayList<>();'
end_anchor = '        }\n        initNavBar();'
i = t.find(start_anchor)
assert i != -1, "HomeActivity source block start not found"
j = t.find(end_anchor, i)
assert j != -1, "HomeActivity source block end not found"
new_block = '''        // HMTV v1.0.21: 纯直播 — 顶部源切换行改为“手动刷新源”按钮。
        // 原来的多源切换已无意义（只剩一个直播源）；点此按钮强制重新拉取
        // 配置（不用缓存），重进首页。复用既有 mGridViewSource，不新增 R.id。
        mGridViewSource.setVisibility(View.VISIBLE);
        mGridViewSource.setLayoutManager(new V7LinearLayoutManager(this.mContext, 0, false));
        mGridViewSource.setSpacingWithMargins(0, AutoSizeUtils.dp2px(this.mContext, 10.0f));
        java.util.List<SourceBean> refreshOnly = new java.util.ArrayList<>();
        SourceBean refreshBean = new SourceBean();
        refreshBean.setName("手动刷新源");
        refreshOnly.add(refreshBean);
        mGridViewSource.setAdapter(sourceAdapter = new BaseQuickAdapter<SourceBean, BaseViewHolder>(R.layout.item_source_tag, refreshOnly) {
            @Override
            protected void convert(BaseViewHolder helper, SourceBean item) {
                TextView tv = helper.getView(R.id.item_source_tag);
                tv.setText("手动刷新源");
                tv.setTextColor(getResources().getColor(R.color.color_FFFFFF));
            }
        });
        mGridViewSource.setOnItemListener(new TvRecyclerView.OnItemListener() {
            @Override
            public void onItemPreSelected(TvRecyclerView parent, View itemView, int position) {
            }
            @Override
            public void onItemSelected(TvRecyclerView parent, View itemView, int position) {
                itemView.setScaleX(1.03f);
                itemView.setScaleY(1.03f);
            }
            @Override
            public void onItemClick(TvRecyclerView parent, View itemView, int position) {
                // 手动刷新源：强制重新拉取配置（不用缓存），重进首页
                android.content.Intent intent = new android.content.Intent(HomeActivity.this, HomeActivity.class);
                intent.setFlags(android.content.Intent.FLAG_ACTIVITY_CLEAR_TASK | android.content.Intent.FLAG_ACTIVITY_NEW_TASK);
                android.os.Bundle bundle = new android.os.Bundle();
                bundle.putBoolean("useCache", false);
                intent.putExtras(bundle);
                HomeActivity.this.startActivity(intent);
            }
        });'''
t = t[:i] + new_block + t[j + len('        }'):]
write(p, t)
print("HomeActivity: source row -> 手动刷新源 button")

# ---------- 2. fragment_user.xml: remove Douban posters + non-live shortcuts ----------
p = pathlib.Path("app/src/main/res/layout/fragment_user.xml")
t = read(p)
# 2a. Douban hot posters row (single-line list) -> gone
m = re.search(r'(<com\.owen\.tvrecyclerview\.widget\.TvRecyclerView\n        android:id="@\+id/tvHotListForLine"\n)', t)
assert m, "tvHotListForLine anchor not found"
t = t[:m.end()] + '        android:visibility="gone"\n' + t[m.end():]
# 2b. non-live shortcuts -> gone (keep tvLive + tvSetting)
for wid in ["tvHistory", "tvSearch", "tvFavorite", "tvPush", "tvDrive"]:
    m = re.search(r'(<LinearLayout\n            android:id="@\+id/' + wid + r'"\n)', t)
    assert m, f"fragment_user {wid} anchor not found"
    t = t[:m.end()] + '            android:visibility="gone"\n' + t[m.end():]
write(p, t)
print("fragment_user: Douban posters + non-live shortcuts hidden")

# ---------- 3. activity_home.xml: hide 分类 (VOD categories) ----------
p = pathlib.Path("app/src/main/res/layout/activity_home.xml")
t = read(p)
m = re.search(r'(<LinearLayout\n                android:id="@\+id/navCategory"\n)', t)
assert m, "navCategory anchor not found"
t = t[:m.end()] + '                android:visibility="gone"\n' + t[m.end():]
write(p, t)
print("activity_home: navCategory hidden")
print("v1.0.21 patch OK")

# ================= v1.0.22: live favorites + adaptive orientation =================
# 1. activity_home.xml: show navCollect again (hidden in v1.0.17).
#    Sidebar becomes: 直播 (navHome) / 收藏 (navCollect) / 设置 (navSetting). navCategory stays hidden.
p = pathlib.Path("app/src/main/res/layout/activity_home.xml")
t = read(p)
old = '                android:id="@+id/navCollect"\n                android:visibility="gone"\n'
assert t.count(old) == 1, "navCollect gone line not found"
t = t.replace(old, '                android:id="@+id/navCollect"\n')
write(p, t)
print("activity_home: navCollect shown again")

# 2. HomeActivity.java: sidebar 收藏 (switchNav index 3) opens live TV instead of VOD CollectActivity.
#    Favorited live channels live in the live player's channel list as a "收藏" group.
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = read(p)
m = re.search(r'(if \(index == 3\) \{\n            jumpActivity\()CollectActivity\.class(\);)', t)
assert m, "switchNav(3) CollectActivity anchor not found"
t = t[:m.start()] + m.group(1) + "LivePlayActivity.class" + m.group(2) + t[m.end():]
write(p, t)
print("HomeActivity: switchNav(3) -> LivePlayActivity")

# 3. LivePlayActivity.java: live-channel favorites.
#    - Long-press a channel in the channel list to favorite / unfavorite (Hawk set "live_fav_channels", keyed by channel name).
#    - Favorited channels form a "收藏" group prepended to the group list (cloned items, reindexed so groupIndex/channelIndex still match list positions).
#    - The group is (re)built when the live list is loaded (entry / reload), so a fresh entry always shows the latest favorites.
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
helpers = "\n".join([
    "    // HMTV v1.0.22: 直播收藏",
    "    private java.util.Set<String> getFavChannelNames() {",
    "        java.util.Set<String> fav = Hawk.get(\"live_fav_channels\", new java.util.HashSet<String>());",
    "        return fav == null ? new java.util.HashSet<String>() : fav;",
    "    }",
    "    private void reindexGroups() {",
    "        for (int i = 0; i < liveChannelGroupList.size(); i++) {",
    "            liveChannelGroupList.get(i).setGroupIndex(i);",
    "        }",
    "    }",
    "    private void injectFavGroup() {",
    "        for (int i = liveChannelGroupList.size() - 1; i >= 0; i--) {",
    "            if (\"收藏\".equals(liveChannelGroupList.get(i).getGroupName())) {",
    "                liveChannelGroupList.remove(i);",
    "            }",
    "        }",
    "        java.util.Set<String> fav = getFavChannelNames();",
    "        if (fav.isEmpty()) { reindexGroups(); return; }",
    "        java.util.ArrayList<LiveChannelItem> favItems = new java.util.ArrayList<>();",
    "        for (LiveChannelGroup g : liveChannelGroupList) {",
    "            if (g == null || g.getLiveChannels() == null) continue;",
    "            for (LiveChannelItem item : g.getLiveChannels()) {",
    "                if (item == null || item.getChannelName() == null || item.getChannelUrls() == null) continue;",
    "                if (!fav.contains(item.getChannelName())) continue;",
    "                LiveChannelItem copy = new LiveChannelItem();",
    "                copy.setChannelName(item.getChannelName());",
    "                copy.setChannelNum(item.getChannelNum());",
    "                if (item.getChannelSourceNames() != null) copy.setChannelSourceNames(new java.util.ArrayList<>(item.getChannelSourceNames()));",
    "                copy.setChannelUrls(new java.util.ArrayList<>(item.getChannelUrls()));",
    "                copy.setSourceIndex(item.getSourceIndex());",
    "                copy.setChannelIndex(favItems.size());",
    "                favItems.add(copy);",
    "            }",
    "        }",
    "        if (!favItems.isEmpty()) {",
    "            LiveChannelGroup favGroup = new LiveChannelGroup();",
    "            favGroup.setGroupName(\"收藏\");",
    "            favGroup.setLiveChannels(favItems);",
    "            liveChannelGroupList.add(0, favGroup);",
    "        }",
    "        reindexGroups();",
    "    }",
    "    private boolean toggleFavChannel(String channelName) {",
    "        java.util.Set<String> fav = getFavChannelNames();",
    "        boolean added;",
    "        if (fav.contains(channelName)) { fav.remove(channelName); added = false; }",
    "        else { fav.add(channelName); added = true; }",
    "        Hawk.put(\"live_fav_channels\", fav);",
    "        return added;",
    "    }",
]) + "\n"
anchor = "    private void initLiveChannelList() {"
assert t.count(anchor) == 1, "initLiveChannelList anchor not found"
t = t.replace(anchor, helpers + anchor)
old_add = "            liveChannelGroupList.addAll(list);"
assert t.count(old_add) == 2, "addAll(list) count != 2"
t = t.replace(old_add, old_add + "\n            injectFavGroup();")
longclick = "\n".join([
    "        // HMTV v1.0.22: 长按台名收藏 / 取消收藏",
    "        liveChannelItemAdapter.setOnItemLongClickListener(new BaseQuickAdapter.OnItemLongClickListener() {",
    "            @Override",
    "            public boolean onItemLongClick(BaseQuickAdapter adapter, View view, int position) {",
    "                LiveChannelItem item = (LiveChannelItem) adapter.getItem(position);",
    "                if (item == null || item.getChannelName() == null) return true;",
    "                boolean added = toggleFavChannel(item.getChannelName());",
    "                Toast.makeText(App.getInstance(), added ? \"已收藏 \" + item.getChannelName() : \"已取消收藏 \" + item.getChannelName(), Toast.LENGTH_SHORT).show();",
    "                return true;",
    "            }",
    "        });",
]) + "\n"
click_anchor = "\n".join([
    "        liveChannelItemAdapter.setOnItemClickListener(new BaseQuickAdapter.OnItemClickListener() {",
    "            @Override",
    "            public void onItemClick(BaseQuickAdapter adapter, View view, int position) {",
    "                FastClickCheckUtil.check(view);",
    "                clickLiveChannel(position);",
    "            }",
    "        });",
]) + "\n"
assert t.count(click_anchor) == 1, "channel click listener anchor not found"
t = t.replace(click_anchor, click_anchor + longclick)
write(p, t)
print("LivePlayActivity: fav helpers + injectFavGroup + long-press toggle wired")

# 4. AndroidManifest.xml: adaptive orientation — Home/LivePlay/Play follow the device (sensor).
#    Opens in landscape, rotates to portrait (centered) when the phone is portrait. No longer locked to landscape.
p = pathlib.Path("app/src/main/AndroidManifest.xml")
t = read(p)
for name in ["HomeActivity", "LivePlayActivity", "PlayActivity"]:
    pat = re.compile(r'(<activity[^>]*android:name="[^\"]*' + name + r'"[^>]*?android:screenOrientation=")sensorLandscape(")', re.S)
    assert pat.search(t), f"orientation anchor for {name} not found"
    t, n = pat.subn(r'\1sensor\2', t, count=1)
    assert n == 1
write(p, t)
print("orientation: HomeActivity + LivePlayActivity + PlayActivity -> sensor (adaptive)")
print("v1.0.22 patch OK")

# ================= v1.0.23: home channel-group grid (match confirmed mockup) =================
# User 2026-12-04: home page must match the confirmed mockup — channel groups with a grid, tap to play.
# v1.0.22 left the home main area empty (only 直播/设置 shortcuts).
# REVISED 2026-12-04 18:24 per Gemini + ChatGPT round-1 review (both: design OK, first patch NOT shippable)
# and user approval to fix ALL P0 + P1. Round-1 fixes (kept, frozen): event-driven refresh,
# adaptive columns (width/110, clamp 2..5), no silent fallback on name mismatch (toast + finish),
# status prompts, tab-row hardening, fixed display order from a copy, programmatic item styling,
# FastClickCheckUtil debounce.
# REVISED AGAIN 2026-12-04 18:40 (round 2): the placeholder-group discovery — for HMTV config
# format (lives[0] is an m3u URL, FongMi type 0), ApiConfig.parseJson does NOT call loadLives();
# it only stores the URL and adds ONE placeholder group whose name is the local proxy URL.
# The real m3u is downloaded + parsed ONLY inside LivePlayActivity.loadProxyLives(), so
# dataInitOk does NOT mean the live list is ready. Round-2 fix: HomeActivity posts a
# RefreshEvent when initData() reaches its ready branch; UserFragment subscribes and, when
# the list is only the placeholder, fetches + parses the m3u itself (same decode +
# TxtSubscribe + loadLives as loadProxyLives) and then refreshes the grid.
# REVISED AGAIN 2026-12-04 (round 3) per Gemini + ChatGPT round-2 review (both: direction
# correct, do NOT ship yet — fix 3 areas, everything else FROZEN). What changed in round 3:
# - Fix 1 (P0) one shared live-list loader in ApiConfig (LiveLoadCallback + requestLiveList):
#   home and LivePlayActivity.loadProxyLives() now use the SAME entry. Single-flight (a
#   second caller for the same URL joins instead of firing a second request), generation
#   (a config/source switch bumps liveRequestGeneration; stale callbacks are discarded before
#   touching the shared list), validate-before-commit (m3u is parsed into temp objects and
#   only committed via loadLives() after validation: HTTP ok, non-empty body, parse without
#   exception, at least one valid channel, every group has a non-empty name; a failed or
#   invalid load never clears the last good list), commit on the main thread under one lock.
#   The loader respects the EFFECTIVE live source (callers still decode the proxy URL from
#   the placeholder group, so a Hawk LIVE_URL override is honored; nothing is hardcoded).
# - Fix 2 (P1) queryable state: config/live state lives in ApiConfig (CONFIG_STATE_*
#   LIVE_STATE_*), set by HomeActivity.initData() ready branch. The event
#   TYPE_HOME_CONFIG_FINISHED (19, renamed from TYPE_HOME_LIVE_READY — it fires when config
#   init finishes, not when channels are ready) only NOTIFIES; UserFragment init() and
#   onFragmentResume() actively read the state and act on it, so a lost event (fragment not
#   registered yet) can no longer leave the grid stuck. A second event TYPE_HOME_LIVE_CHANGED
#   (20) notifies live-list changes (loader completion, refuse-to-play nudge from the live page).
#   No LiveData/RxJava/Kotlin Flow; EventBus + shared state is enough.
# - Fix 3 (P1) whitelist -> priority sort: HOME_GROUP_ORDER matches go first, then ANY other
#   real group is appended in original order (no data loss on a playlist rename/new group).
#   A group counts as real only if its name is not the proxy placeholder and it has >=1
#   valid channel (channel with >=1 non-empty play URL). Display list is still built from
#   a COPY; taps pass the real group object identity, never the display position.
# - Fix 4 (P1) status prompts distinguish failure kinds: has old data + update failed ->
#   "频道更新失败，当前显示上次加载的频道。点击重试。"; config load failed (or user gave up)
#   -> "配置加载失败，点击重试" (tap restarts HomeActivity without cache, same as 手动刷新源);
#   first-load failure stays "频道加载失败，请重试" (tap force-retries the live load, even
#   when old data is shown). Loading stays "正在加载频道…", loaded-but-empty "暂无可用频道".
# - Fix 5 (P1) duplicate-name safety: the tap bundle now carries liveDataVersion (round 4:
#   bumped only when loadLives actually commits, NOT at request start); the live
#   page only trusts channelIndex disambiguation when the tapped data version still matches
#   the current one, otherwise it refuses to play. After refuse-to-play it posts
#   TYPE_HOME_LIVE_CHANGED so home refreshes instead of re-offering a stale channel.
#   JavaUtil.findLiveLastChannel() result is bounds-checked in the legacy no-name path.
#   Note: no duplicate channel names exist within a group in the current playlist —
#   TxtSubscribe.parse merges same-name lines into one LiveChannelItem with several URLs —
#   so the duplicate branch is defensive only (verified against hk-mo-tw.m3u).
# - Fix 6 (small) callback leak hardening: loader callbacks guard isAdded() &&
#   getActivity() != null && !getActivity().isFinishing() before touching UI; the loader
#   owns the data, so a destroyed fragment never touches the Adapter and a new fragment
#   reads the shared list and renders. Grid taps also get a fragment-level 500ms guard
#   (FastClickCheckUtil only guards the SAME item view; two different items tapped within
#   500ms could still launch two LivePlayActivity instances).
# REVISED AGAIN 2026-12-04 (round 4) per Gemini + ChatGPT round-3 review (both: conditional
# pass, do NOT ship yet — fix the shared loader's request lifecycle only, nothing else).
# What changed in round 4 (strictly the loader + its state machine; no new features,
# no frozen-UI changes, no v1.0.22-review fixes):
# - P0-1 failed-load auto-retry loop: ensureHomeLiveList() now obeys the state machine —
#   LIVE_FAILED shows the failure and never re-requests (a FAILED post used to re-enter
#   it and fire a new request, looping forever while the m3u stayed unreachable).
#   Only an explicit user retry (force=true) may go FAILED -> LOADING. Waiter
#   registration is deduped (contains-check) so the LOADING post cannot re-register
#   the same callback.
# - P0-2 superseded waiters: a new request with a different URL (or force) no longer
#   silently drops the old waiters — they are notified SUPERSEDED (new LiveLoadResult
#   enum: SUCCESS / FAILED / SUPERSEDED) outside the lock. SUPERSEDED is not an error:
#   home re-reads shared state; the live page returns silently (the superseding
#   request's callback owns the UI).
# - P0-3 config-change invalidation: HomeActivity.initData() starts with
#   invalidateLiveLoadForConfigChange() — bumps the request generation, terminates old
#   waiters with SUPERSEDED, resets configState to LOADING and live tracking to IDLE.
#   ensureHomeLiveList()'s fast path now also requires liveLoadedUrl == the current
#   target URL (decoded from the placeholder): "has old data" is not "current source
#   loaded". Old data stays visible; it is never presented as the new config's data.
# - P0-4 request vs data version split: liveRequestGeneration (bumped on a new request
#   and on config invalidation; rejects stale network responses) vs liveDataVersion
#   (bumped ONLY when loadLives successfully commits). The tap bundle carries
#   liveDataVersion; the live page's duplicate-name disambiguation compares against it.
# - P0-5 name-match uses list indices gi/ci (not g.getGroupIndex()/it.getChannelIndex());
#   and the injectFavGroup() call round 3 dropped from loadProxyLives() is restored —
#   without it the 收藏 group never appeared on the cold-start auto-enter path or on
#   history-source switch (a real round-3 regression neither reviewer caught).
# - P0-6 config outcome from the callback: the ready branch no longer infers cfgOk from
#   getSourceBeanList() — parseJson never clears it, so a failed reload reads stale
#   sites and misjudges FAILED as READY, and a pure-live config (no VOD sites) would be
#   misjudged FAILED. loadConfig success() records true, error() records false
#   (setConfigLoadOk); the ready branch reads the recorded outcome.
# - P1-1 loadLives destructive commit: finishLiveLoad snapshots the old list before
#   loadLives() (which clears first, then parses) and restores it on any throw.
# - P1-2 callback lifecycle: cancelLiveLoad(cb) removes a waiter; UserFragment.onDestroy()
#   and LivePlayActivity.onDestroy() call it; the mHandler.post Runnable in loadProxyLives
#   re-checks isFinishing() || isDestroyed().
# - P1-3 last-channel restore unified: homeSafeLastChannel() (bounds-checked, falls back
#   to (0,0) only when the list is non-empty AND the first group has a channel) is used
#   by BOTH the inner else and the outer else of initLiveState(). The Pair itself is
#   never null (Kotlin non-null return) — no null-Pair check was added.
# - P1-4 reentrancy: finishLiveLoad commits list + liveState + data version + waiter list
#   in ONE synchronized block, then posts the state event and notifies waiters outside
#   the lock, after the state is fully committed.
# Verified in source, NOT changed: rotation configChanges is declared for HomeActivity
# (screenSize|smallestScreenSize|screenLayout|orientation) so rotation does not recreate
# it; the sequential fast path (LivePlayActivity reuses the list once the placeholder is
# replaced) is preserved; 72 channels vs 100 playlist lines (TxtSubscribe merges same-name
# lines); the v1.0.22 收藏 group is injected only into LivePlayActivity own list, so home
# never shows a fifth 收藏 tab.
# Reuses existing views/IDs only (tvHotListForGrid, tvHotListForLine, item_source_tag); no new R.id.
# REVISED AGAIN 2026-12-04 (round 5) per Gemini + ChatGPT round-4 review (both: conditional
# pass, do NOT ship yet — close the remaining loader/state-machine gaps, then CI + real-device
# test; NO further full review — user 2026-12-04 decided round 5 is not sent out for review,
# build the final app directly after self-check). What changed in round 5:
# - P0-1 loadConfig error() now writes setConfigLoadOk(false) as its FIRST line, covering
#   all failure paths (the "-1" branch already did; the dialog branch did not — a cancelled
#   retry after an earlier success read stale true and misjudged FAILED as READY).
# - P0-2 invalidateLiveLoadForConfigChange() moved from initData() entry to immediately
#   before the loadConfig() call (the post-success recursive re-entry of initData() used
#   to invalidate a load that had just finished); loadConfig success()/error() return
#   early when the activity is finishing/destroyed, so a late callback from a restarted
#   instance cannot write the static configLoadOk or re-enter initData(). Single call
#   site + dataInitOk gate proves serial within one instance; no config generation added.
# - P0-3 LivePlayActivity keeps a local load generation (homeLiveUiGeneration, bumped per
#   loadProxyLives call): the callback and the delayed Runnable capture it and ignore
#   stale results; SUPERSEDED from my own newer request returns silently, SUPERSEDED
#   from an external request finishes back to home (nobody else will complete the load);
#   the old liveLoadCallback is cancelled before a new one is assigned.
# - P0-4 initLiveState() does a final index check before livePlayerManager.init(): an
#   invalid group/channel index toasts "暂无可播放频道" and finishes instead of reaching
#   selectChannelGroup(-1), which would crash in isNeedInputPassword (get(-1)).
# - P1-1 joinFlight now requires !force, so force=true supersedes a same-URL in-flight
#   request instead of joining it. P1-2 finishLiveLoad notifies the detached waiters
#   FIRST, then posts TYPE_HOME_LIVE_CHANGED (EventBus dispatches synchronously, so
#   posting first let a subscriber start a new request before old waiters were told).
#   P1-3 parseJson's no-"type" path calls loadLives() directly; it now bumps
#   liveDataVersion under the loader lock (dormant for our type:0 config, but a real
#   writer). P1-4 shallow-copy groupIndex verified harmless in source — no deep copy.
# - 字符标准 (user 2026-12-04): home-grid channel names, one uniform size, never truncated,
#   full name always visible. Portrait is now 2 columns (14sp single line kept); landscape
#   still scales by width (/110, clamp 2..5). Longest name is 8.4 em, about 118dp at 14sp;
#   a 2-column portrait cell is about 168dp of content (360dp screen), about 148dp on a
#   320dp screen. Rotation re-evaluates via onConfigurationChanged -> applyHomeGridSpanCount.

# 0. RefreshEvent.java: rename the config-finished event (it fires when config init
#    finishes, not when channels are ready) and add a live-list-changed event.
#    19 is unused (18 is used twice upstream, 99 is TYPE_PUSH_VOD); 20 is free.
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/event/RefreshEvent.java")
t = read(p)
anchor = "    public static final int TYPE_REFRESH_NOTIFY = 17;"
assert t.count(anchor) == 1, "RefreshEvent TYPE_REFRESH_NOTIFY anchor not found"
t = t.replace(anchor, anchor + "\n    public static final int TYPE_HOME_CONFIG_FINISHED = 19;\n    public static final int TYPE_HOME_LIVE_CHANGED = 20;")
write(p, t)
print("RefreshEvent: TYPE_HOME_CONFIG_FINISHED + TYPE_HOME_LIVE_CHANGED added")

# 1. ApiConfig.java: shared live-list loader + queryable config/live state.
#    One entry for every m3u fetch (home grid + LivePlayActivity.loadProxyLives +
#    history source switch). Inserted after getChannelGroupList().
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = read(p)
anchor = "\n".join([
    "    public List<LiveChannelGroup> getChannelGroupList() {",
    "        return liveChannelGroupList;",
    "    }",
])
assert t.count(anchor) == 1, "ApiConfig getChannelGroupList anchor not found"
loader = "\n".join([
    '    // HMTV v1.0.23 round 3: shared live-list loader + queryable config/live state.',
    '    // Single entry for every m3u fetch (home grid + LivePlayActivity.loadProxyLives +',
    '    // history source switch): single-flight, generation, validate-before-commit.',
    '    // Callers pass the DECODED m3u URL; decode errors stay in the caller.',
    '    // HMTV v1.0.23 round 4: every registered waiter gets a definite terminal',
    '    // result. SUPERSEDED means a newer request (or a config change) took over;',
    '    // it is NOT an error — the caller re-reads shared state instead of failing.',
    '    public enum LiveLoadResult { SUCCESS, FAILED, SUPERSEDED }',
    '    public interface LiveLoadCallback {',
    '        void onLiveListLoaded(LiveLoadResult result);',
    '    }',
    '    public static final int LIVE_STATE_IDLE = 0;',
    '    public static final int LIVE_STATE_LOADING = 1;',
    '    public static final int LIVE_STATE_READY = 2;',
    '    public static final int LIVE_STATE_FAILED = 3;',
    '    public static final int CONFIG_STATE_LOADING = 0;',
    '    public static final int CONFIG_STATE_READY = 1;',
    '    public static final int CONFIG_STATE_FAILED = 2;',
    '    private static final Object LIVE_LOAD_LOCK = new Object();',
    '    private static int liveState = LIVE_STATE_IDLE;',
    '    private static int configState = CONFIG_STATE_LOADING;',
    '    private static int liveRequestGeneration = 0;',
    '    private static int liveDataVersion = 0;',
    '    private static boolean configLoadOk = false;',
    '    private static boolean liveLoading = false;',
    '    private static String liveLoadingUrl = null;',
    '    private static String liveLoadedUrl = null;',
    '    private static String liveRequestedUrl = null;',
    '    private static final java.util.List<LiveLoadCallback> liveWaiters = new java.util.ArrayList<>();',
    '    public static int getLiveState() {',
    '        synchronized (LIVE_LOAD_LOCK) {',
    '            return liveState;',
    '        }',
    '    }',
    '    public static int getConfigState() {',
    '        synchronized (LIVE_LOAD_LOCK) {',
    '            return configState;',
    '        }',
    '    }',
    '    public static void setConfigState(int s) {',
    '        synchronized (LIVE_LOAD_LOCK) {',
    '            configState = s;',
    '        }',
    '    }',
    '    public static int getLiveRequestGeneration() {',
    '        synchronized (LIVE_LOAD_LOCK) {',
    '            return liveRequestGeneration;',
    '        }',
    '    }',
    '    public static int getLiveDataVersion() {',
    '        synchronized (LIVE_LOAD_LOCK) {',
    '            return liveDataVersion;',
    '        }',
    '    }',
    '    public static boolean getConfigLoadOk() {',
    '        synchronized (LIVE_LOAD_LOCK) {',
    '            return configLoadOk;',
    '        }',
    '    }',
    '    public static void setConfigLoadOk(boolean ok) {',
    '        synchronized (LIVE_LOAD_LOCK) {',
    '            configLoadOk = ok;',
    '        }',
    '    }',
    '    public static String getLiveLoadedUrl() {',
    '        synchronized (LIVE_LOAD_LOCK) {',
    '            return liveLoadedUrl;',
    '        }',
    '    }',
    '    public static String getLiveRequestedUrl() {',
    '        synchronized (LIVE_LOAD_LOCK) {',
    '            return liveRequestedUrl;',
    '        }',
    '    }',
    '    public static void noteLiveLoadFailed() {',
    '        setLiveState(LIVE_STATE_FAILED);',
    '    }',
    '    private static void setLiveState(int s) {',
    '        boolean changed;',
    '        synchronized (LIVE_LOAD_LOCK) {',
    '            changed = (liveState != s);',
    '            liveState = s;',
    '        }',
    '        if (changed) postLiveChanged();',
    '    }',
    '    // HMTV v1.0.23 round 4: posts TYPE_HOME_LIVE_CHANGED. Split out so',
    '    // finishLiveLoad can commit state + waiters atomically under one lock and',
    '    // post only after the lock is released (P1-4).',
    '    private static void postLiveChanged() {',
    '        org.greenrobot.eventbus.EventBus.getDefault().post(new com.github.tvbox.osc.event.RefreshEvent(com.github.tvbox.osc.event.RefreshEvent.TYPE_HOME_LIVE_CHANGED));',
    '    }',
    '    // HMTV v1.0.23 round 4: a config (re)load starts — an in-flight live request,',
    '    // if any, belongs to the OLD config and must never commit. Bump the request',
    '    // generation so its completion is discarded, terminate its waiters with',
    '    // SUPERSEDED, and reset config/live tracking. The shared channel list is NOT',
    '    // cleared here: old channels stay visible until the new config parses.',
    '    public static void invalidateLiveLoadForConfigChange() {',
    '        java.util.List<LiveLoadCallback> old = null;',
    '        synchronized (LIVE_LOAD_LOCK) {',
    '            liveRequestGeneration++;',
    '            liveLoading = false;',
    '            liveLoadingUrl = null;',
    '            liveRequestedUrl = null;',
    '            liveState = LIVE_STATE_IDLE;',
    '            configState = CONFIG_STATE_LOADING;',
    '            old = new java.util.ArrayList<>(liveWaiters);',
    '            liveWaiters.clear();',
    '        }',
    '        if (old != null) {',
    '            for (LiveLoadCallback c : old) {',
    '                try { c.onLiveListLoaded(LiveLoadResult.SUPERSEDED); } catch (Throwable th) { th.printStackTrace(); }',
    '            }',
    '        }',
    '    }',
    '    // HMTV v1.0.23 round 4: drop one waiter (Fragment/Activity going away).',
    '    public static void cancelLiveLoad(LiveLoadCallback cb) {',
    '        if (cb == null) return;',
    '        synchronized (LIVE_LOAD_LOCK) {',
    '            liveWaiters.remove(cb);',
    '        }',
    '    }',
    '    // HMTV v1.0.23 round 4: loadLives() clears the shared list FIRST and parses',
    '    // after, so a malformed channel can destroy the last good list. Snapshot',
    '    // first; on any throw, restore the snapshot and report failure.',
    '    private static boolean commitLiveList(com.google.gson.JsonArray arr) {',
    '        java.util.List<com.github.tvbox.osc.bean.LiveChannelGroup> old = new java.util.ArrayList<>(com.github.tvbox.osc.api.ApiConfig.get().getChannelGroupList());',
    '        try {',
    '            com.github.tvbox.osc.api.ApiConfig.get().loadLives(arr);',
    '            return true;',
    '        } catch (Throwable th) {',
    '            th.printStackTrace();',
    '            try {',
    '                java.util.List<com.github.tvbox.osc.bean.LiveChannelGroup> cur = com.github.tvbox.osc.api.ApiConfig.get().getChannelGroupList();',
    '                cur.clear();',
    '                cur.addAll(old);',
    '            } catch (Throwable th2) {',
    '                th2.printStackTrace();',
    '            }',
    '            return false;',
    '        }',
    '    }',
    '    public static boolean isValidLiveChannel(com.github.tvbox.osc.bean.LiveChannelItem it) {',
    '        if (it == null || it.getChannelName() == null || it.getChannelName().trim().isEmpty()) return false;',
    '        java.util.List<String> urls = it.getChannelUrls();',
    '        if (urls == null) return false;',
    '        for (String u : urls) {',
    '            if (u != null && !u.trim().isEmpty()) return true;',
    '        }',
    '        return false;',
    '    }',
    '    public static boolean isRealLiveGroup(com.github.tvbox.osc.bean.LiveChannelGroup g) {',
    '        if (g == null || g.getGroupName() == null) return false;',
    '        String name = g.getGroupName().trim();',
    '        if (name.isEmpty() || name.startsWith("http://127.0.0.1")) return false;',
    '        java.util.List<com.github.tvbox.osc.bean.LiveChannelItem> channels = g.getLiveChannels();',
    '        if (channels == null) return false;',
    '        for (com.github.tvbox.osc.bean.LiveChannelItem it : channels) {',
    '            if (isValidLiveChannel(it)) return true;',
    '        }',
    '        return false;',
    '    }',
    '    public static boolean hasRealLiveList() {',
    '        java.util.List<com.github.tvbox.osc.bean.LiveChannelGroup> groups = com.github.tvbox.osc.api.ApiConfig.get().getChannelGroupList();',
    '        if (groups == null) return false;',
    '        for (com.github.tvbox.osc.bean.LiveChannelGroup g : groups) {',
    '            if (isRealLiveGroup(g)) return true;',
    '        }',
    '        return false;',
    '    }',
])
t = t.replace(anchor, anchor + "\n" + loader)
write(p, t)
print("ApiConfig: shared live-list loader state + helpers added")

# 1b. ApiConfig.java: loader validation + request + commit (appended to the loader block).
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = read(p)
anchor = "\n".join([
    "    public static boolean hasRealLiveList() {",
    "        java.util.List<com.github.tvbox.osc.bean.LiveChannelGroup> groups = com.github.tvbox.osc.api.ApiConfig.get().getChannelGroupList();",
    "        if (groups == null) return false;",
    "        for (com.github.tvbox.osc.bean.LiveChannelGroup g : groups) {",
    "            if (isRealLiveGroup(g)) return true;",
    "        }",
    "        return false;",
    "    }",
])
assert t.count(anchor) == 1, "ApiConfig hasRealLiveList anchor not found"
loader2 = "\n".join([
    '    private static boolean isValidLiveJson(com.google.gson.JsonArray arr) {',
    '        if (arr == null || arr.size() == 0) return false;',
    '        try {',
    '            int validChannels = 0;',
    '            for (com.google.gson.JsonElement ge : arr) {',
    '                if (ge == null || !ge.isJsonObject()) return false;',
    '                com.google.gson.JsonObject go = ge.getAsJsonObject();',
    '                if (!go.has("group") || !go.get("group").isJsonPrimitive() || !go.get("group").getAsJsonPrimitive().isString()) return false;',
    '                String gname = go.get("group").getAsString();',
    '                if (gname == null || gname.trim().isEmpty()) return false;',
    '                if (!go.has("channels") || !go.get("channels").isJsonArray()) return false;',
    '                com.google.gson.JsonArray channels = go.getAsJsonArray("channels");',
    '                for (com.google.gson.JsonElement ce : channels) {',
    '                    if (ce == null || !ce.isJsonObject()) continue;',
    '                    com.google.gson.JsonObject co = ce.getAsJsonObject();',
    '                    if (!co.has("name") || !co.has("urls")) continue;',
    '                    com.google.gson.JsonElement nameEl = co.get("name");',
    '                    com.google.gson.JsonElement urlsEl = co.get("urls");',
    '                    if (nameEl == null || !nameEl.isJsonPrimitive() || !nameEl.getAsJsonPrimitive().isString()) continue;',
    '                    if (urlsEl == null || !urlsEl.isJsonArray()) continue;',
    '                    String name = nameEl.getAsString();',
    '                    if (name == null || name.trim().isEmpty()) continue;',
    '                    boolean hasUrl = false;',
    '                    for (com.google.gson.JsonElement ue : urlsEl.getAsJsonArray()) {',
    '                        if (ue != null && ue.isJsonPrimitive() && ue.getAsJsonPrimitive().isString()) {',
    '                            String u = ue.getAsString();',
    '                            if (u != null && !u.trim().isEmpty()) { hasUrl = true; break; }',
    '                        }',
    '                    }',
    '                    if (hasUrl) validChannels++;',
    '                }',
    '            }',
    '            return validChannels > 0;',
    '        } catch (Throwable th) {',
    '            return false;',
    '        }',
    '    }',
    '    public static void requestLiveList(final String liveUrl, final boolean force, final LiveLoadCallback cb) {',
    '        if (liveUrl == null || liveUrl.trim().isEmpty()) {',
    '            if (cb != null) cb.onLiveListLoaded(LiveLoadResult.FAILED);',
    '            return;',
    '        }',
    '        final String url = liveUrl.trim();',
    '        boolean alreadyReady = false;',
    '        boolean joinFlight = false;',
    '        java.util.List<LiveLoadCallback> superseded = null;',
    '        int genTmp = -1;',
    '        synchronized (LIVE_LOAD_LOCK) {',
    '            if (!force && liveState == LIVE_STATE_READY && url.equals(liveLoadedUrl) && hasRealLiveList()) {',
    '                alreadyReady = true;',
    '            } else if (!force && liveLoading && url.equals(liveLoadingUrl)) {',
    '                // HMTV v1.0.23 round 5 (P1-1): force=true must supersede a same-URL',
    '                // in-flight request instead of joining it; only a non-force caller',
    '                // joins the flight.',
    '                if (cb != null && !liveWaiters.contains(cb)) liveWaiters.add(cb);',
    '                joinFlight = true;',
    '            } else {',
    '                // HMTV v1.0.23 round 4 (P0-2): a different URL (or force) supersedes',
    '                // the in-flight request. Its waiters get a definite terminal result',
    '                // instead of being silently dropped.',
    '                superseded = new java.util.ArrayList<>(liveWaiters);',
    '                liveWaiters.clear();',
    '                liveRequestGeneration++;',
    '                genTmp = liveRequestGeneration;',
    '                liveLoading = true;',
    '                liveLoadingUrl = url;',
    '                liveRequestedUrl = url;',
    '                if (cb != null && !liveWaiters.contains(cb)) liveWaiters.add(cb);',
    '            }',
    '        }',
    '        if (alreadyReady) {',
    '            if (cb != null) cb.onLiveListLoaded(LiveLoadResult.SUCCESS);',
    '            return;',
    '        }',
    '        if (joinFlight) return;',
    '        final int gen = genTmp;',
    '        setLiveState(LIVE_STATE_LOADING);',
    '        if (superseded != null) {',
    '            for (LiveLoadCallback c : superseded) {',
    '                try { c.onLiveListLoaded(LiveLoadResult.SUPERSEDED); } catch (Throwable th) { th.printStackTrace(); }',
    '            }',
    '        }',
    '        com.lzy.okgo.OkGo.<String>get(url).execute(new com.lzy.okgo.callback.AbsCallback<String>() {',
    '            @Override',
    '            public String convertResponse(okhttp3.Response response) throws Throwable {',
    '                return response.body().string();',
    '            }',
    '            @Override',
    '            public void onSuccess(com.lzy.okgo.model.Response<String> response) {',
    '                finishLiveLoad(gen, url, response.body(), true);',
    '            }',
    '            @Override',
    '            public void onError(com.lzy.okgo.model.Response<String> response) {',
    '                super.onError(response);',
    '                finishLiveLoad(gen, url, null, false);',
    '            }',
    '        });',
    '    }',
    '    private static void finishLiveLoad(int gen, String url, String body, boolean httpOk) {',
    '        com.google.gson.JsonArray arr = null;',
    '        boolean valid = false;',
    '        if (httpOk && body != null && !body.trim().isEmpty()) {',
    '            try {',
    '                java.util.LinkedHashMap<String, java.util.LinkedHashMap<String, java.util.ArrayList<String>>> map = new java.util.LinkedHashMap<>();',
    '                com.github.tvbox.osc.util.live.TxtSubscribe.parse(map, body);',
    '                arr = com.github.tvbox.osc.util.live.TxtSubscribe.live2JsonArray(map);',
    '                valid = isValidLiveJson(arr);',
    '            } catch (Throwable th) {',
    '                th.printStackTrace();',
    '            }',
    '        }',
    '        boolean ok = false;',
    '        boolean changed = false;',
    '        java.util.List<LiveLoadCallback> toNotify = null;',
    '        synchronized (LIVE_LOAD_LOCK) {',
    '            if (gen != liveRequestGeneration) {',
    '                // Stale: superseded by a newer request or a config change. Its',
    '                // waiters were already notified SUPERSEDED; notify nobody here.',
    '                return;',
    '            }',
    '            liveLoading = false;',
    '            liveLoadingUrl = null;',
    '            if (valid) {',
    '                if (commitLiveList(arr)) {',
    '                    liveLoadedUrl = url;',
    '                    liveDataVersion++;',
    '                    ok = true;',
    '                }',
    '            }',
    '            int newState = ok ? LIVE_STATE_READY : LIVE_STATE_FAILED;',
    '            changed = (liveState != newState);',
    '            liveState = newState;',
    '            toNotify = new java.util.ArrayList<>(liveWaiters);',
    '            liveWaiters.clear();',
    '        }',
    '        // HMTV v1.0.23 round 5 (P1-2): notify the detached waiters FIRST, then',
    '        // post the event. EventBus dispatches synchronously on the main thread,',
    '        // so posting first would let a subscriber start a new request before the',
    '        // old waiters hear their terminal result. The state is already committed.',
    '        LiveLoadResult result = ok ? LiveLoadResult.SUCCESS : LiveLoadResult.FAILED;',
    '        for (LiveLoadCallback c : toNotify) {',
    '            try {',
    '                c.onLiveListLoaded(result);',
    '            } catch (Throwable th) {',
    '                th.printStackTrace();',
    '            }',
    '        }',
    '        if (changed) postLiveChanged();',
    '    }',
])
t = t.replace(anchor, anchor + "\n" + loader2)
write(p, t)
print("ApiConfig: loader validation + request + commit added")

# 1c. ApiConfig.java: the no-"type" config path in parseJson calls loadLives()
#     directly (round 5, P1-3), bypassing the loader — the shared list changes
#     without liveDataVersion moving. Bump the version under the loader lock
#     right after that call (skipped automatically if loadLives throws).
#     Our config carries type:0 so this path is dormant today, but it is a
#     real writer and must be covered. No content compare, no hashing, and
#     the version definition is unchanged (identity of a successful commit).
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = read(p)
anchor = '                        loadLives(infoJson.get("lives").getAsJsonArray());'
assert t.count(anchor) == 1, "ApiConfig parseJson loadLives anchor not found"
t = t.replace(anchor, anchor + "\n                        synchronized (LIVE_LOAD_LOCK) { liveDataVersion++; }")
write(p, t)
print("ApiConfig: parseJson loadLives bumps liveDataVersion")

# 2. HomeActivity.java: ready branch records the config outcome in ApiConfig
#    (queryable state) and posts TYPE_HOME_CONFIG_FINISHED. The ready branch is
#    the single choke point reached on success AND on user-cancelled error
#    (dataInitOk forced true), so the state is set in both cases. The event alone
#    can be lost if UserFragment is not registered yet; the state is the fix.
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = read(p)
anchor = "        if (dataInitOk && jarInitOk) {"
assert t.count(anchor) == 1, "HomeActivity ready anchor not found"
t = t.replace(anchor, anchor + "\n" + "\n".join([
    '            // HMTV v1.0.23 round 4: the outcome comes from the loadConfig callback',
    '            // (setConfigLoadOk), not from the source list — parseJson never clears',
    '            // sourceBeanList, so a failed reload would otherwise read stale sites',
    '            // and misjudge FAILED as READY; and a pure-live config (no VOD sites)',
    '            // is READY when its load succeeded, regardless of the source list.',
    '            boolean cfgOk = com.github.tvbox.osc.api.ApiConfig.getConfigLoadOk();',
    '            com.github.tvbox.osc.api.ApiConfig.setConfigState(cfgOk ? com.github.tvbox.osc.api.ApiConfig.CONFIG_STATE_READY : com.github.tvbox.osc.api.ApiConfig.CONFIG_STATE_FAILED);',
    '            org.greenrobot.eventbus.EventBus.getDefault().post(new com.github.tvbox.osc.event.RefreshEvent(com.github.tvbox.osc.event.RefreshEvent.TYPE_HOME_CONFIG_FINISHED));',
]))
write(p, t)
print("HomeActivity: config state recorded + TYPE_HOME_CONFIG_FINISHED posted")

# 2b. HomeActivity.java: invalidate the old-config live load right before a
#    NEW config load starts (round 5, P0-1; round 4 did this at initData()
#    entry, but the post-success recursive re-entry of initData() then
#    invalidated a load that had just finished). The loadConfig() call below
#    is the single place a new config load starts (first launch, 手动刷新源,
#    status-tap retry, dialog retry all restart HomeActivity and re-enter
#    initData() with dataInitOk false); the ready branch and the loadJar
#    branch never start a config load, so they correctly skip it. A config
#    in flight must not be able to commit after the new one starts.
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = read(p)
anchor = "        ApiConfig.get().loadConfig(useCacheConfig, new ApiConfig.LoadConfigCallback() {"
assert t.count(anchor) == 1, "HomeActivity loadConfig call anchor not found"
t = t.replace(anchor, "\n".join([
    "        // HMTV v1.0.23 round 5: a new config load starts here — invalidate any",
    "        // in-flight old-config live request (its waiters get SUPERSEDED) and",
    "        // reset config/live tracking so a retry shows loading, not stale text.",
    "        com.github.tvbox.osc.api.ApiConfig.invalidateLiveLoadForConfigChange();",
]) + "\n" + anchor)
write(p, t)
print("HomeActivity: invalidate old live load before loadConfig()")

# 2c. HomeActivity.java: record the config outcome from the loadConfig callback
#    (round 4, P0-6). The ready branch reads this instead of inferring from the
#    source list. success() runs on cache hit, network fetch, and multi-config
#    paths alike; error() runs on every failure, including the "-1" fast path —
#    a later retry that succeeds overwrites it. The background silent refresh
#    (refreshConfigSilent) only writes cache files and never touches this flag.
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = read(p)
anchor = "\n".join([
    "            @Override",
    "            public void success() {",
    "                dataInitOk = true;",
    "                // HMTV v1.0.17: startup read cache; refresh silently in background (throttled, atomic, never touches live memory)",
])
assert t.count(anchor) == 1, "HomeActivity loadConfig success anchor not found"
t = t.replace(anchor, anchor + "\n                com.github.tvbox.osc.api.ApiConfig.setConfigLoadOk(true);")
anchor = "\n".join([
    "            public void error(String msg) {",
    "                if (msg.equalsIgnoreCase(\"-1\")) {",
])
assert t.count(anchor) == 1, "HomeActivity loadConfig error anchor not found"
t = t.replace(anchor, anchor + "\n                com.github.tvbox.osc.api.ApiConfig.setConfigLoadOk(false);")
write(p, t)
print("HomeActivity: config outcome recorded from loadConfig callback")

# 2d. HomeActivity.java: loadConfig error() must mark the outcome failed on
#    EVERY failure path (round 5, Gemini #1 — real bug), and a late callback
#    from a destroyed instance must not write the static flag or re-enter
#    initData() (round 5, ChatGPT P0-1). The "-1" branch already wrote
#    setConfigLoadOk(false) below; the dialog branch did not, so a cancelled
#    retry after an earlier success read the stale true and misjudged FAILED
#    as READY. The flag write is now the first line of error(), and the
#    dead-activity guard is the line before it. The "-1"-branch line stays
#    (redundant but harmless — not worth re-anchoring to remove).
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = read(p)
anchor = "\n".join([
    "            public void error(String msg) {",
    "                if (msg.equalsIgnoreCase(\"-1\")) {",
])
assert t.count(anchor) == 1, "HomeActivity loadConfig error anchor not found"
t = t.replace(anchor, "\n".join([
    "            public void error(String msg) {",
    "                if (isFinishing() || isDestroyed()) return;",
    "                com.github.tvbox.osc.api.ApiConfig.setConfigLoadOk(false);",
    "                if (msg.equalsIgnoreCase(\"-1\")) {",
]))
write(p, t)
print("HomeActivity: loadConfig error() fails flag on all paths + dead-activity guard")

# 2e. HomeActivity.java: same dead-activity guard on loadConfig success()
#    (round 5, ChatGPT P0-1). Manual refresh restarts HomeActivity; the old
#    instance's OkGo request is not cancelled on destroy, so its late success
#    must not write the static configLoadOk or re-enter initData() on a dead
#    activity. Within one live instance the calls are serial by construction
#    (single call site + dataInitOk gate), so no config generation is added.
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = read(p)
anchor = "\n".join([
    "            @Override",
    "            public void success() {",
    "                dataInitOk = true;",
    "                // HMTV v1.0.17: startup read cache; refresh silently in background (throttled, atomic, never touches live memory)",
])
assert t.count(anchor) == 1, "HomeActivity loadConfig success anchor not found"
t = t.replace(anchor, "\n".join([
    "            @Override",
    "            public void success() {",
    "                if (isFinishing() || isDestroyed()) return;",
    "                dataInitOk = true;",
    "                // HMTV v1.0.17: startup read cache; refresh silently in background (throttled, atomic, never touches live memory)",
]))
write(p, t)
print("HomeActivity: loadConfig success() dead-activity guard")

# 3. UserFragment.java: home channel grid fields (round 3: no fragment-local
#    loading/failed/config flags — all state is read from ApiConfig).
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = read(p)
anchor = "    public static TvRecyclerView tvHotListForLine;"
assert t.count(anchor) == 1, "tvHotListForLine field anchor not found"
fields = "\n".join([
    '    // HMTV v1.0.23: 首页频道分组网格（第三轮：共享加载器 + 可查询状态 + 优先排序）',
    '    private static final java.util.List<String> HOME_GROUP_ORDER = java.util.Arrays.asList("香港", "澳门", "台湾", "国内");',
    '    private com.chad.library.adapter.base.BaseQuickAdapter<com.github.tvbox.osc.bean.LiveChannelItem, com.chad.library.adapter.base.BaseViewHolder> homeChannelAdapter;',
    '    private android.widget.HorizontalScrollView homeTabScroll;',
    '    private android.widget.LinearLayout homeTabRow;',
    '    private android.widget.TextView homeStatusView;',
    '    private String homeCurrentGroupName = "香港";',
    '    private java.util.List<com.github.tvbox.osc.bean.LiveChannelGroup> homeDisplayGroups = new java.util.ArrayList<>();',
    '    private long homeLastTapMs = 0;',
    '    private com.github.tvbox.osc.api.ApiConfig.LiveLoadCallback homeLoadCallback = new com.github.tvbox.osc.api.ApiConfig.LiveLoadCallback() {',
    '        @Override',
    '        public void onLiveListLoaded(com.github.tvbox.osc.api.ApiConfig.LiveLoadResult result) {',
    '            if (getView() == null || !isAdded() || getActivity() == null || getActivity().isFinishing()) return;',
    '            // HMTV v1.0.23 round 4: SUPERSEDED just means a newer request took over;',
    '            // re-read shared state — the new request notifies on completion.',
    '            updateHomeChannelGridUI();',
    '        }',
    '    };',
]) + "\n"
t = t.replace(anchor, anchor + "\n" + fields)
write(p, t)
print("UserFragment: home channel grid fields added")

# 4. UserFragment.java: home channel grid + group tabs implementation (round 3).
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = read(p)
methods = "\n".join([
    '    // HMTV v1.0.23: 首页频道分组网格 —— 分组标签行 + 频道网格，点台进直播（第三轮）',
    '    private int homeDp(int dp) {',
    '        return (int) (dp * getResources().getDisplayMetrics().density + 0.5f);',
    '    }',
    '    private int homeLiveState() {',
    '        try {',
    '            return com.github.tvbox.osc.api.ApiConfig.getLiveState();',
    '        } catch (Throwable th) {',
    '            return com.github.tvbox.osc.api.ApiConfig.LIVE_STATE_IDLE;',
    '        }',
    '    }',
    '    private boolean homeConfigReady() {',
    '        try {',
    '            return com.github.tvbox.osc.api.ApiConfig.getConfigState() == com.github.tvbox.osc.api.ApiConfig.CONFIG_STATE_READY;',
    '        } catch (Throwable th) {',
    '            return false;',
    '        }',
    '    }',
    '    private boolean homeConfigFailed() {',
    '        try {',
    '            return com.github.tvbox.osc.api.ApiConfig.getConfigState() == com.github.tvbox.osc.api.ApiConfig.CONFIG_STATE_FAILED;',
    '        } catch (Throwable th) {',
    '            return false;',
    '        }',
    '    }',
    '    private String homeProxyLiveUrl() {',
    '        java.util.List<com.github.tvbox.osc.bean.LiveChannelGroup> groups = com.github.tvbox.osc.api.ApiConfig.get().getChannelGroupList();',
    '        if (groups == null) return null;',
    '        for (com.github.tvbox.osc.bean.LiveChannelGroup g : groups) {',
    '            if (g != null && g.getGroupName() != null && g.getGroupName().trim().startsWith("http://127.0.0.1")) return g.getGroupName().trim();',
    '        }',
    '        return null;',
    '    }',
    '    private String homeDecodeProxyUrl(String proxyUrl) {',
    '        try {',
    '            android.net.Uri parsed = android.net.Uri.parse(proxyUrl);',
    '            String ext = parsed.getQueryParameter("ext");',
    '            if (ext == null || ext.isEmpty()) return null;',
    '            String liveUrl = new String(android.util.Base64.decode(ext, android.util.Base64.DEFAULT | android.util.Base64.URL_SAFE | android.util.Base64.NO_WRAP), "UTF-8");',
    '            if (liveUrl == null || liveUrl.trim().isEmpty()) return null;',
    '            return liveUrl.trim();',
    '        } catch (Throwable th) {',
    '            return null;',
    '        }',
    '    }',
    '    private void buildHomeDisplayGroups() {',
    '        homeDisplayGroups = new java.util.ArrayList<>();',
    '        java.util.List<com.github.tvbox.osc.bean.LiveChannelGroup> groups = com.github.tvbox.osc.api.ApiConfig.get().getChannelGroupList();',
    '        if (groups == null) return;',
    '        for (String name : HOME_GROUP_ORDER) {',
    '            for (com.github.tvbox.osc.bean.LiveChannelGroup g : groups) {',
    '                if (g != null && g.getGroupName() != null && name.equals(g.getGroupName().trim()) && com.github.tvbox.osc.api.ApiConfig.isRealLiveGroup(g)) { homeDisplayGroups.add(g); break; }',
    '            }',
    '        }',
    '        for (com.github.tvbox.osc.bean.LiveChannelGroup g : groups) {',
    '            if (g != null && com.github.tvbox.osc.api.ApiConfig.isRealLiveGroup(g) && !homeDisplayGroups.contains(g)) { homeDisplayGroups.add(g); }',
    '        }',
    '    }',
    '    private int homeGridSpanCount() {',
    '        // HMTV v1.0.23 round 5 (字符标准, user 2026-12-04): portrait is always',
    '        // 2 columns so every channel name (longest 8.4 em, about 118dp at 14sp)',
    '        // shows in full at one uniform size; landscape/TV still scale by width.',
    '        // Rotation re-evaluates via onConfigurationChanged -> applyHomeGridSpanCount().',
    '        try {',
    '            if (getResources().getConfiguration().orientation == android.content.res.Configuration.ORIENTATION_PORTRAIT) return 2;',
    '        } catch (Throwable th) {',
    '        }',
    '        int widthDp = 360;',
    '        try {',
    '            int sw = getResources().getConfiguration().screenWidthDp;',
    '            if (sw > 0) widthDp = sw;',
    '        } catch (Throwable th) {',
    '        }',
    '        int span = widthDp / 110;',
    '        if (span < 2) span = 2;',
    '        if (span > 5) span = 5;',
    '        return span;',
    '    }',
    '    private void applyHomeGridSpanCount() {',
    '        if (tvHotListForGrid == null) return;',
    '        int firstVisible = 0;',
    '        if (tvHotListForGrid.getChildCount() > 0) {',
    '            android.view.View firstChild = tvHotListForGrid.getChildAt(0);',
    '            if (firstChild != null) {',
    '                int pos = tvHotListForGrid.getChildAdapterPosition(firstChild);',
    '                if (pos >= 0) firstVisible = pos;',
    '            }',
    '        }',
    '        tvHotListForGrid.setLayoutManager(new com.owen.tvrecyclerview.widget.V7GridLayoutManager(mContext, homeGridSpanCount()));',
    '        if (firstVisible > 0) tvHotListForGrid.scrollToPosition(firstVisible);',
    '    }',
    '    @Override',
    '    public void onConfigurationChanged(android.content.res.Configuration newConfig) {',
    '        super.onConfigurationChanged(newConfig);',
    '        applyHomeGridSpanCount();',
    '    }',
    '    @Subscribe(threadMode = ThreadMode.MAIN)',
    '    public void refresh(com.github.tvbox.osc.event.RefreshEvent event) {',
    '        if (event.type == com.github.tvbox.osc.event.RefreshEvent.TYPE_HOME_CONFIG_FINISHED',
    '                || event.type == com.github.tvbox.osc.event.RefreshEvent.TYPE_HOME_LIVE_CHANGED) {',
    '            refreshHomeChannelGrid();',
    '        }',
    '    }',
    '    private void setupHomeChannelGrid() {',
    '        if (tvHotListForGrid == null) return;',
    '        if (homeChannelAdapter == null) {',
    '            homeChannelAdapter = new com.chad.library.adapter.base.BaseQuickAdapter<com.github.tvbox.osc.bean.LiveChannelItem, com.chad.library.adapter.base.BaseViewHolder>(R.layout.item_source_tag, new java.util.ArrayList<com.github.tvbox.osc.bean.LiveChannelItem>()) {',
    '                @Override',
    '                protected void convert(com.chad.library.adapter.base.BaseViewHolder helper, com.github.tvbox.osc.bean.LiveChannelItem item) {',
    '                    android.widget.TextView tv = helper.getView(R.id.item_source_tag);',
    '                    tv.setText(item.getChannelName());',
    '                    tv.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 14);',
    '                    tv.setSingleLine(true);',
    '                    tv.setEllipsize(android.text.TextUtils.TruncateAt.END);',
    '                    tv.setGravity(android.view.Gravity.CENTER);',
    '                    tv.setPadding(homeDp(6), homeDp(6), homeDp(6), homeDp(6));',
    '                    android.view.ViewGroup.LayoutParams lp = helper.itemView.getLayoutParams();',
    '                    if (lp != null && lp.height != homeDp(48)) {',
    '                        lp.height = homeDp(48);',
    '                        helper.itemView.setLayoutParams(lp);',
    '                    }',
    '                }',
    '            };',
    '            homeChannelAdapter.setOnItemClickListener(new com.chad.library.adapter.base.BaseQuickAdapter.OnItemClickListener() {',
    '                @Override',
    '                public void onItemClick(com.chad.library.adapter.base.BaseQuickAdapter adapter, android.view.View view, int position) {',
    '                    long homeTapNow = android.os.SystemClock.uptimeMillis();',
    '                    if (homeTapNow - homeLastTapMs < 500) return;',
    '                    homeLastTapMs = homeTapNow;',
    '                    com.github.tvbox.osc.util.FastClickCheckUtil.check(view);',
    '                    com.github.tvbox.osc.bean.LiveChannelItem item = (com.github.tvbox.osc.bean.LiveChannelItem) adapter.getItem(position);',
    '                    if (item == null || item.getChannelName() == null) return;',
    '                    com.github.tvbox.osc.bean.LiveChannelGroup g = null;',
    '                    for (com.github.tvbox.osc.bean.LiveChannelGroup cand : homeDisplayGroups) {',
    '                        if (cand != null && cand.getGroupName() != null && homeCurrentGroupName != null && homeCurrentGroupName.equals(cand.getGroupName().trim())) { g = cand; break; }',
    '                    }',
    '                    if (g == null || g.getGroupName() == null) return;',
    '                    android.os.Bundle bundle = new android.os.Bundle();',
    '                    bundle.putInt("groupIndex", g.getGroupIndex());',
    '                    bundle.putInt("channelIndex", item.getChannelIndex());',
    '                    bundle.putString("groupName", g.getGroupName());',
    '                    bundle.putString("channelName", item.getChannelName());',
    '                    bundle.putInt("liveDataVersion", com.github.tvbox.osc.api.ApiConfig.getLiveDataVersion());',
    '                    jumpActivity(LivePlayActivity.class, bundle);',
    '                }',
    '            });',
    '        }',
    '        tvHotListForGrid.setAdapter(homeChannelAdapter);',
    '        android.view.ViewGroup root = (android.view.ViewGroup) tvHotListForGrid.getParent();',
    '        if (root != null) {',
    '            android.view.View existingBar = root.findViewWithTag("home_group_bar");',
    '            if (existingBar instanceof android.widget.HorizontalScrollView) {',
    '                homeTabScroll = (android.widget.HorizontalScrollView) existingBar;',
    '                if (homeTabScroll.getChildCount() > 0 && homeTabScroll.getChildAt(0) instanceof android.widget.LinearLayout) {',
    '                    homeTabRow = (android.widget.LinearLayout) homeTabScroll.getChildAt(0);',
    '                }',
    '            } else {',
    '                homeTabScroll = new android.widget.HorizontalScrollView(mContext);',
    '                homeTabScroll.setTag("home_group_bar");',
    '                homeTabScroll.setHorizontalScrollBarEnabled(false);',
    '                homeTabRow = new android.widget.LinearLayout(mContext);',
    '                homeTabRow.setOrientation(android.widget.LinearLayout.HORIZONTAL);',
    '                homeTabScroll.addView(homeTabRow, new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.WRAP_CONTENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT));',
    '                android.widget.LinearLayout.LayoutParams rp = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.MATCH_PARENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);',
    '                rp.topMargin = homeDp(10);',
    '                rp.bottomMargin = homeDp(4);',
    '                root.addView(homeTabScroll, root.indexOfChild(tvHotListForGrid), rp);',
    '            }',
    '            android.view.View existingStatus = root.findViewWithTag("home_status_view");',
    '            if (existingStatus instanceof android.widget.TextView) {',
    '                homeStatusView = (android.widget.TextView) existingStatus;',
    '            } else {',
    '                homeStatusView = new android.widget.TextView(mContext);',
    '                homeStatusView.setTag("home_status_view");',
    '                homeStatusView.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 16);',
    '                homeStatusView.setGravity(android.view.Gravity.CENTER);',
    '                homeStatusView.setPadding(homeDp(16), homeDp(16), homeDp(16), homeDp(16));',
    '                homeStatusView.setTextColor(getResources().getColor(R.color.color_FFFFFF_70));',
    '                homeStatusView.setVisibility(android.view.View.GONE);',
    '                homeStatusView.setOnClickListener(new android.view.View.OnClickListener() {',
    '                    @Override',
    '                    public void onClick(android.view.View v) {',
    '                        if (mContext == null) return;',
    '                        if (homeConfigFailed()) {',
    '                            try {',
    '                                android.content.Intent intent = new android.content.Intent(mContext, com.github.tvbox.osc.ui.activity.HomeActivity.class);',
    '                                intent.setFlags(android.content.Intent.FLAG_ACTIVITY_CLEAR_TASK | android.content.Intent.FLAG_ACTIVITY_NEW_TASK);',
    '                                android.os.Bundle bundle = new android.os.Bundle();',
    '                                bundle.putBoolean("useCache", false);',
    '                                intent.putExtras(bundle);',
    '                                mContext.startActivity(intent);',
    '                            } catch (Throwable th) {',
    '                                th.printStackTrace();',
    '                            }',
    '                            return;',
    '                        }',
    '                        retryHomeLiveLoad();',
    '                    }',
    '                });',
    '                android.widget.LinearLayout.LayoutParams sp = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.MATCH_PARENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);',
    '                sp.topMargin = homeDp(16);',
    '                root.addView(homeStatusView, root.indexOfChild(tvHotListForGrid), sp);',
    '            }',
    '        }',
    '        applyHomeGridSpanCount();',
    '        tvHotListForLine.setVisibility(android.view.View.GONE);',
    '        refreshHomeChannelGrid();',
    '    }',
    '    private void refreshHomeChannelGrid() {',
    '        if (tvHotListForGrid == null || getView() == null) return;',
    '        if (homeChannelAdapter == null) {',
    '            setupHomeChannelGrid();',
    '            return;',
    '        }',
    '        ensureHomeLiveList();',
    '    }',
    '    private void ensureHomeLiveList() {',
    '        if (getView() == null || !isAdded()) return;',
    '        // HMTV v1.0.23 round 4 (P0-1/P0-3): obey the state machine. FAILED is terminal',
    '        // until the user retries — a FAILED post used to re-enter here and fire a new',
    '        // request, looping forever while the m3u stayed unreachable. LOADING waits for',
    '        // the shared result; a config still loading waits too (its placeholder URL',
    '        // would be the OLD config\'s). Only CONFIG READY + live IDLE/READY may start.',
    '        if (homeConfigFailed()) { updateHomeChannelGridUI(); return; }',
    '        int homeState = homeLiveState();',
    '        if (homeState == com.github.tvbox.osc.api.ApiConfig.LIVE_STATE_FAILED) { updateHomeChannelGridUI(); return; }',
    '        if (homeState == com.github.tvbox.osc.api.ApiConfig.LIVE_STATE_LOADING) { updateHomeChannelGridUI(); return; }',
    '        if (!homeConfigReady()) { updateHomeChannelGridUI(); return; }',
    '        String proxyUrl = homeProxyLiveUrl();',
    '        if (proxyUrl != null) {',
    '            String liveUrl = homeDecodeProxyUrl(proxyUrl);',
    '            if (liveUrl == null) {',
    '                com.github.tvbox.osc.api.ApiConfig.noteLiveLoadFailed();',
    '                updateHomeChannelGridUI();',
    '                return;',
    '            }',
    '            // Round 4 (P0-3): only reuse the loaded list if it was loaded from THIS',
    '            // target URL. "Has old data" is not "the current source has loaded".',
    '            if (homeState == com.github.tvbox.osc.api.ApiConfig.LIVE_STATE_READY',
    '                    && liveUrl.equals(com.github.tvbox.osc.api.ApiConfig.getLiveLoadedUrl())',
    '                    && com.github.tvbox.osc.api.ApiConfig.hasRealLiveList()) {',
    '                updateHomeChannelGridUI();',
    '                return;',
    '            }',
    '            com.github.tvbox.osc.api.ApiConfig.requestLiveList(liveUrl, false, homeLoadCallback);',
    '            updateHomeChannelGridUI();',
    '            return;',
    '        }',
    '        updateHomeChannelGridUI();',
    '    }',
    '    private void retryHomeLiveLoad() {',
    '        if (getView() == null || !isAdded()) return;',
    '        String liveUrl = null;',
    '        String proxyUrl = homeProxyLiveUrl();',
    '        if (proxyUrl != null) liveUrl = homeDecodeProxyUrl(proxyUrl);',
    '        if (liveUrl == null || liveUrl.trim().isEmpty()) liveUrl = com.github.tvbox.osc.api.ApiConfig.getLiveRequestedUrl();',
    '        if (liveUrl == null || liveUrl.trim().isEmpty()) liveUrl = com.github.tvbox.osc.api.ApiConfig.getLiveLoadedUrl();',
    '        if (liveUrl == null || liveUrl.trim().isEmpty()) {',
    '            updateHomeChannelGridUI();',
    '            return;',
    '        }',
    '        com.github.tvbox.osc.api.ApiConfig.requestLiveList(liveUrl.trim(), true, homeLoadCallback);',
    '        updateHomeChannelGridUI();',
    '    }',
    '    private void updateHomeChannelGridUI() {',
    '        if (homeChannelAdapter == null || tvHotListForGrid == null) return;',
    '        buildHomeDisplayGroups();',
    '        tvHotListForLine.setVisibility(android.view.View.GONE);',
    '        int liveState = homeLiveState();',
    '        boolean configFailed = homeConfigFailed();',
    '        if (homeDisplayGroups == null || homeDisplayGroups.isEmpty()) {',
    '            if (homeTabScroll != null) homeTabScroll.setVisibility(android.view.View.GONE);',
    '            tvHotListForGrid.setVisibility(android.view.View.GONE);',
    '            homeChannelAdapter.setNewData(new java.util.ArrayList<com.github.tvbox.osc.bean.LiveChannelItem>());',
    '            if (homeStatusView != null) {',
    '                homeStatusView.setVisibility(android.view.View.VISIBLE);',
    '                if (configFailed) {',
    '                    homeStatusView.setText("配置加载失败，点击重试");',
    '                    homeStatusView.setClickable(true);',
    '                } else if (liveState == com.github.tvbox.osc.api.ApiConfig.LIVE_STATE_FAILED) {',
    '                    homeStatusView.setText("频道加载失败，请重试");',
    '                    homeStatusView.setClickable(true);',
    '                } else if (liveState == com.github.tvbox.osc.api.ApiConfig.LIVE_STATE_LOADING || !homeConfigReady()) {',
    '                    homeStatusView.setText("正在加载频道…");',
    '                    homeStatusView.setClickable(false);',
    '                } else {',
    '                    homeStatusView.setText("暂无可用频道");',
    '                    homeStatusView.setClickable(false);',
    '                }',
    '            }',
    '            return;',
    '        }',
    '        com.github.tvbox.osc.bean.LiveChannelGroup selected = null;',
    '        for (com.github.tvbox.osc.bean.LiveChannelGroup g : homeDisplayGroups) {',
    '            if (g != null && g.getGroupName() != null && homeCurrentGroupName != null && homeCurrentGroupName.equals(g.getGroupName().trim())) { selected = g; break; }',
    '        }',
    '        if (selected == null) {',
    '            selected = homeDisplayGroups.get(0);',
    '            homeCurrentGroupName = selected.getGroupName();',
    '        }',
    '        if (homeTabScroll != null) homeTabScroll.setVisibility(android.view.View.VISIBLE);',
    '        buildHomeGroupTabs();',
    '        java.util.List<com.github.tvbox.osc.bean.LiveChannelItem> items = new java.util.ArrayList<>();',
    '        if (selected.getLiveChannels() != null) items.addAll(selected.getLiveChannels());',
    '        if (items.isEmpty()) {',
    '            tvHotListForGrid.setVisibility(android.view.View.GONE);',
    '            if (homeStatusView != null) {',
    '                homeStatusView.setVisibility(android.view.View.VISIBLE);',
    '                homeStatusView.setText("暂无可用频道");',
    '                homeStatusView.setClickable(false);',
    '            }',
    '        } else {',
    '            if (homeStatusView != null) {',
    '                if (liveState == com.github.tvbox.osc.api.ApiConfig.LIVE_STATE_FAILED || configFailed) {',
    '                    homeStatusView.setVisibility(android.view.View.VISIBLE);',
    '                    homeStatusView.setText("频道更新失败，当前显示上次加载的频道。点击重试。");',
    '                    homeStatusView.setClickable(true);',
    '                } else {',
    '                    homeStatusView.setVisibility(android.view.View.GONE);',
    '                }',
    '            }',
    '            tvHotListForGrid.setVisibility(android.view.View.VISIBLE);',
    '        }',
    '        homeChannelAdapter.setNewData(items);',
    '        updateHomeTabHighlight();',
    '    }',
    '    private void buildHomeGroupTabs() {',
    '        if (homeTabRow == null) return;',
    '        homeTabRow.removeAllViews();',
    '        for (com.github.tvbox.osc.bean.LiveChannelGroup g : homeDisplayGroups) {',
    '            if (g == null || g.getGroupName() == null) continue;',
    '            final String name = g.getGroupName().trim();',
    '            android.widget.TextView tab = new android.widget.TextView(mContext);',
    '            tab.setText(name);',
    '            tab.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 18);',
    '            tab.setGravity(android.view.Gravity.CENTER);',
    '            tab.setPadding(homeDp(12), homeDp(8), homeDp(12), homeDp(8));',
    '            tab.setBackgroundResource(R.drawable.shape_user_home);',
    '            tab.setClickable(true);',
    '            tab.setFocusable(true);',
    '            tab.setFocusableInTouchMode(false);',
    '            tab.setTag(name);',
    '            tab.setOnClickListener(new android.view.View.OnClickListener() {',
    '                @Override',
    '                public void onClick(android.view.View v) {',
    '                    selectHomeGroup(name);',
    '                }',
    '            });',
    '            android.widget.LinearLayout.LayoutParams lp = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.WRAP_CONTENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);',
    '            lp.setMargins(homeDp(6), 0, homeDp(6), 0);',
    '            homeTabRow.addView(tab, lp);',
    '        }',
    '    }',
    '    private void updateHomeTabHighlight() {',
    '        if (homeTabRow == null) return;',
    '        for (int i = 0; i < homeTabRow.getChildCount(); i++) {',
    '            android.view.View c = homeTabRow.getChildAt(i);',
    '            if (!(c instanceof android.widget.TextView)) continue;',
    '            android.widget.TextView tab = (android.widget.TextView) c;',
    '            Object tag = tab.getTag();',
    '            String name = (tag instanceof String) ? (String) tag : null;',
    '            if (name != null && name.equals(homeCurrentGroupName)) {',
    '                tab.setTextColor(android.graphics.Color.WHITE);',
    '                tab.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);',
    '            } else {',
    '                tab.setTextColor(getResources().getColor(R.color.color_FFFFFF_70));',
    '                tab.setTypeface(android.graphics.Typeface.DEFAULT);',
    '            }',
    '        }',
    '    }',
    '    private void selectHomeGroup(String name) {',
    '        if (name == null) return;',
    '        homeCurrentGroupName = name;',
    '        updateHomeChannelGridUI();',
    '    }',
]) + "\n"
anchor = "    private void initHomeHotVod(HomeHotVodAdapter adapter) {"
assert t.count(anchor) == 1, "initHomeHotVod anchor not found"
t = t.replace(anchor, methods + anchor)
write(p, t)
print("UserFragment: home channel grid methods added")

# 5. UserFragment.java: wire the home channel grid at the end of init() (after the Douban style block).
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = read(p)
anchor = "\n".join([
    "        } else {",
    "            tvHotListForGrid.setVisibility(View.GONE);",
    "            tvHotListForLine.setVisibility(View.VISIBLE);",
    "        }",
    "    }",
])
assert t.count(anchor) == 1, "init() HOME_REC_STYLE anchor not found"
new = "\n".join([
    "        } else {",
    "            tvHotListForGrid.setVisibility(View.GONE);",
    "            tvHotListForLine.setVisibility(View.VISIBLE);",
    "        }",
    "        // HMTV v1.0.23: 首页频道分组网格（覆盖上面的豆瓣样式逻辑）",
    "        setupHomeChannelGrid();",
    "    }",
])
t = t.replace(anchor, new)
write(p, t)
print("UserFragment: setupHomeChannelGrid() wired in init()")

# 6. UserFragment.java: refresh the home channel grid when returning to home.
#    init() and onFragmentResume() actively read the shared ApiConfig state, so an
#    event lost before the fragment registered cannot leave the grid stuck.
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = read(p)
anchor = "\n".join([
    "            homeHotVodAdapter.setNewData(vodList);",
    "        }",
    "    }",
])
assert t.count(anchor) == 1, "onFragmentResume() anchor not found"
new = "\n".join([
    "            homeHotVodAdapter.setNewData(vodList);",
    "        }",
    "        // HMTV v1.0.23: 回到首页时刷新频道网格（主动读共享状态；事件只是通知）",
    "        refreshHomeChannelGrid();",
    "    }",
])
t = t.replace(anchor, new)
write(p, t)
print("UserFragment: refreshHomeChannelGrid() wired in onFragmentResume()")

# 6b. UserFragment.java: drop the loader waiter when the fragment goes away
#     (round 4, P1-2). The callback holds the fragment; without this the static
#     liveWaiters list keeps it alive until the request ends. onDestroy is the
#     right hook: the callback only touches UI through guarded updateHomeChannelGridUI,
#     and a recreated fragment re-reads shared state in init().
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = read(p)
anchor = "\n".join([
    "    @Override",
    "    public void onDestroy() {",
    "        super.onDestroy();",
    "        EventBus.getDefault().unregister(this);",
])
assert t.count(anchor) == 1, "UserFragment onDestroy anchor not found"
t = t.replace(anchor, anchor + "\n        com.github.tvbox.osc.api.ApiConfig.cancelLiveLoad(homeLoadCallback);")
write(p, t)
print("UserFragment: onDestroy() drops the loader waiter")

# 7. LivePlayActivity.java: route loadProxyLives() through the shared loader.
#    This is the upstream method every live-page path already calls (initLiveChannelList
#    placeholder path + history source switch), so routing it covers all live-page loads.
#    The decode stays here (its two toasts are kept); the fetch+parse+commit moves to
#    ApiConfig.requestLiveList. Replace the whole method body by slice.
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
start_anchor = "\n".join([
    "    //加载列表",
    "    public void loadProxyLives(String url) {",
])
end_anchor = "\n".join([
    "    @Subscribe(threadMode = ThreadMode.MAIN)",
    "    public void refresh(RefreshEvent event) {",
])
assert t.count(start_anchor) == 1, "loadProxyLives start anchor not found"
assert t.count(end_anchor) == 1, "loadProxyLives end anchor not found"
start = t.index(start_anchor)
end = t.index(end_anchor, start)
new_method = "\n".join([
    "    // HMTV v1.0.23 round 4: keep the loader callback so onDestroy can drop it.",
    "    private com.github.tvbox.osc.api.ApiConfig.LiveLoadCallback liveLoadCallback;",
    "    //加载列表",
    "    public void loadProxyLives(String url) {",
    "        try {",
    "            Uri parsedUrl = Uri.parse(url);",
    "            url = new String(Base64.decode(parsedUrl.getQueryParameter(\"ext\"), Base64.DEFAULT | Base64.URL_SAFE | Base64.NO_WRAP), \"UTF-8\");",
    "            if (url.equals(\"\")) {",
    "                Toast.makeText(App.getInstance(), getString(R.string.act_live_play_empty_live_url), Toast.LENGTH_LONG).show();",
    "                finish();",
    "                return;",
    "            }",
    "        } catch (Throwable th) {",
    "            Toast.makeText(App.getInstance(), getString(R.string.act_live_play_empty_channel), Toast.LENGTH_SHORT).show();",
    "            finish();",
    "            return;",
    "        }",
    "        // HMTV v1.0.23 round 4: route through the shared loader in ApiConfig",
    "        // (single-flight + generation + validate-before-commit); this page only",
    "        // consumes the shared result and never fetches the m3u itself any more.",
    "        final String liveUrl = url;",
    "        showLoading();",
    "        liveLoadCallback = new com.github.tvbox.osc.api.ApiConfig.LiveLoadCallback() {",
    "            @Override",
    "            public void onLiveListLoaded(com.github.tvbox.osc.api.ApiConfig.LiveLoadResult result) {",
    "                if (isFinishing()) return;",
    "                // HMTV v1.0.23 round 4: SUPERSEDED means a newer request (history",
    "                // source switch, or a config change) took over — not an error. The",
    "                // superseding request's callback owns the UI now; stay silent here.",
    "                if (result == com.github.tvbox.osc.api.ApiConfig.LiveLoadResult.SUPERSEDED) return;",
    "                if (result != com.github.tvbox.osc.api.ApiConfig.LiveLoadResult.SUCCESS) {",
    "                    android.widget.Toast.makeText(App.getInstance(), getString(com.github.tvbox.osc.R.string.act_live_play_network_error), android.widget.Toast.LENGTH_LONG).show();",
    "                    finish();",
    "                    return;",
    "                }",
    "                java.util.List<com.github.tvbox.osc.bean.LiveChannelGroup> list = com.github.tvbox.osc.api.ApiConfig.get().getChannelGroupList();",
    "                if (list == null || list.isEmpty()) {",
    "                    android.widget.Toast.makeText(App.getInstance(), getString(com.github.tvbox.osc.R.string.act_live_play_empty_channel), android.widget.Toast.LENGTH_SHORT).show();",
    "                    finish();",
    "                    return;",
    "                }",
    "                liveChannelGroupList.clear();",
    "                liveChannelGroupList.addAll(list);",
    "                // HMTV v1.0.23 round 4: restore the injectFavGroup() call round 3",
    "                // dropped when this method was rewritten — without it the 收藏 group",
    "                // never appears on the cold-start auto-enter path or on history-source",
    "                // switch (both go through here, not initLiveChannelList).",
    "                injectFavGroup();",
    "                mHandler.post(new Runnable() {",
    "                    @Override",
    "                    public void run() {",
    "                        if (isFinishing() || isDestroyed()) return;",
    "                        LivePlayActivity.this.showSuccess();",
    "                        initLiveState();",
    "                    }",
    "                });",
    "            }",
    "        };",
    "        com.github.tvbox.osc.api.ApiConfig.requestLiveList(liveUrl, false, liveLoadCallback);",
    "    }",
]) + "\n\n"
t = t[:start] + new_method + t[end:]
write(p, t)
print("LivePlayActivity: loadProxyLives() routed through shared loader")

# 7b. LivePlayActivity.java: drop the loader waiter in onDestroy (round 4, P1-2).
#     The callback is kept in the liveLoadCallback field (added in step 7) so it can
#     be removed here; otherwise the static liveWaiters list holds the activity
#     until the request ends.
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
anchor = "\n".join([
    "    @Override",
    "    protected void onDestroy() {",
    "        super.onDestroy();",
])
assert t.count(anchor) == 1, "LivePlayActivity onDestroy anchor not found"
t = t.replace(anchor, anchor + "\n        com.github.tvbox.osc.api.ApiConfig.cancelLiveLoad(liveLoadCallback);")
write(p, t)
print("LivePlayActivity: onDestroy() drops the loader waiter")

# 7c. LivePlayActivity.java: local load generation (round 5, ChatGPT P0-2/P0-3
#     + Gemini #2). The shared loader's SUPERSEDED means "someone else took
#     over" — but this page cannot assume the new request belongs to it. Keep
#     a per-activity generation, bumped on every loadProxyLives() call; the
#     callback and the delayed Runnable capture the value at request time.
#     SUPERSEDED from my own newer request (history-source switch) returns
#     silently; SUPERSEDED from an external request (config change) finishes
#     back to home instead of staying on Loading forever. Also cancel the old
#     callback before assigning a new one, so one activity never leaves two
#     different waiters on the same flight.
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
anchor = "    private com.github.tvbox.osc.api.ApiConfig.LiveLoadCallback liveLoadCallback;"
assert t.count(anchor) == 1, "LivePlayActivity liveLoadCallback field anchor not found"
t = t.replace(anchor, anchor + "\n    private int homeLiveUiGeneration = 0;")
anchor = "\n".join([
    "        final String liveUrl = url;",
    "        showLoading();",
    "        liveLoadCallback = new com.github.tvbox.osc.api.ApiConfig.LiveLoadCallback() {",
])
assert t.count(anchor) == 1, "LivePlayActivity loadProxyLives request anchor not found"
t = t.replace(anchor, "\n".join([
    "        // HMTV v1.0.23 round 5: local load generation — the callback and the",
    "        // delayed Runnable capture the value at request time and ignore any",
    "        // result whose generation has moved on.",
    "        homeLiveUiGeneration++;",
    "        final int homeUiGen = homeLiveUiGeneration;",
    "        final String liveUrl = url;",
    "        showLoading();",
    "        if (liveLoadCallback != null) com.github.tvbox.osc.api.ApiConfig.cancelLiveLoad(liveLoadCallback);",
    "        liveLoadCallback = new com.github.tvbox.osc.api.ApiConfig.LiveLoadCallback() {",
]))
anchor = "\n".join([
    "                // HMTV v1.0.23 round 4: SUPERSEDED means a newer request (history",
    "                // source switch, or a config change) took over — not an error. The",
    "                // superseding request's callback owns the UI now; stay silent here.",
    "                if (result == com.github.tvbox.osc.api.ApiConfig.LiveLoadResult.SUPERSEDED) return;",
])
assert t.count(anchor) == 1, "LivePlayActivity SUPERSEDED anchor not found"
t = t.replace(anchor, "\n".join([
    "                // HMTV v1.0.23 round 5: SUPERSEDED from my own newer request (a",
    "                // history-source switch) is silent — the new callback owns the UI.",
    "                // SUPERSEDED from an external request (config change) means nobody",
    "                // will complete this page's load — finish back to home instead of",
    "                // staying on Loading forever.",
    "                if (result == com.github.tvbox.osc.api.ApiConfig.LiveLoadResult.SUPERSEDED) {",
    "                    if (homeUiGen != homeLiveUiGeneration) return;",
    "                    finish();",
    "                    return;",
    "                }",
]))
anchor = "\n".join([
    "                        if (isFinishing() || isDestroyed()) return;",
    "                        LivePlayActivity.this.showSuccess();",
])
assert t.count(anchor) == 1, "LivePlayActivity Runnable guard anchor not found"
t = t.replace(anchor, "\n".join([
    "                        if (isFinishing() || isDestroyed() || homeUiGen != homeLiveUiGeneration) return;",
    "                        LivePlayActivity.this.showSuccess();",
]))
write(p, t)
print("LivePlayActivity: local load generation guards callback + Runnable")

# 8. LivePlayActivity.java: resolve a home-grid tap by group/channel NAME (round 3).
#    - Names are trim()ed before compare.
#    - If the names match nothing, do NOT fall back to the raw numeric indices (with the
#      v1.0.22 收藏 group at index 0 that could silently play a different channel).
#      Toast "频道已更新或不可用", post TYPE_HOME_LIVE_CHANGED so home refreshes, and
#      finish without playing.
#    - Duplicate names in one group are disambiguated by channelIndex ONLY when the
#      tapped list version (liveDataVersion in the bundle) still matches the current one;
#      if the version cannot be confirmed, refuse to play instead of picking a match.
#      (No duplicate names exist within a group in the current playlist — TxtSubscribe
#      merges same-name lines — so this branch is defensive only.)
#    - Legacy entries without names keep numeric indices, with bounds checks; out of
#      range falls back to the last played channel, itself bounds-checked (empty groups
#      or an empty list fall back to (0,0) only when the list is non-empty).
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
anchor = "\n".join([
    '            lastChannelGroupIndex = bundle.getInt("groupIndex", 0);',
    '            lastLiveChannelIndex = bundle.getInt("channelIndex", 0);',
])
assert t.count(anchor) == 1, "initLiveState() extras anchor not found"
resolve = "\n".join([
    '            // HMTV v1.0.23 round 4: 首页点台按名字解析（trim 后比较）；找不到不回退旧下标，直接提示并退出，避免静默误播',
    '            String homeGroupName = bundle.getString("groupName");',
    '            String homeChannelName = bundle.getString("channelName");',
    '            if (homeGroupName != null && homeChannelName != null) {',
    '                homeGroupName = homeGroupName.trim();',
    '                homeChannelName = homeChannelName.trim();',
    '                int homeTapDataVersion = bundle.getInt("liveDataVersion", -1);',
    '                boolean homeDataVersionOk = homeTapDataVersion >= 0 && homeTapDataVersion == com.github.tvbox.osc.api.ApiConfig.getLiveDataVersion();',
    '                int homeFoundGroup = -1;',
    '                int homeFoundChannel = -1;',
    '                int homeFirstGroup = -1;',
    '                int homeFirstChannel = -1;',
    '                int homeMatchCount = 0;',
    '                for (int gi = 0; gi < liveChannelGroupList.size(); gi++) {',
    '                    com.github.tvbox.osc.bean.LiveChannelGroup g = liveChannelGroupList.get(gi);',
    '                    if (g == null || g.getGroupName() == null || !homeGroupName.equals(g.getGroupName().trim()) || g.getLiveChannels() == null) continue;',
    '                    for (int ci = 0; ci < g.getLiveChannels().size(); ci++) {',
    '                        com.github.tvbox.osc.bean.LiveChannelItem it = g.getLiveChannels().get(ci);',
    '                        if (it != null && it.getChannelName() != null && homeChannelName.equals(it.getChannelName().trim())) {',
    '                            if (homeMatchCount == 0) { homeFirstGroup = gi; homeFirstChannel = ci; }',
    '                            homeMatchCount++;',
    '                            if (homeDataVersionOk && ci == lastLiveChannelIndex) { homeFoundGroup = gi; homeFoundChannel = ci; }',
    '                        }',
    '                    }',
    '                }',
    '                if (homeMatchCount == 0) {',
    '                    android.widget.Toast.makeText(App.getInstance(), "频道已更新或不可用", android.widget.Toast.LENGTH_SHORT).show();',
    '                    org.greenrobot.eventbus.EventBus.getDefault().post(new com.github.tvbox.osc.event.RefreshEvent(com.github.tvbox.osc.event.RefreshEvent.TYPE_HOME_LIVE_CHANGED));',
    '                    finish();',
    '                    return;',
    '                }',
    '                if (homeFoundGroup >= 0) {',
    '                    lastChannelGroupIndex = homeFoundGroup;',
    '                    lastLiveChannelIndex = homeFoundChannel;',
    '                } else if (homeMatchCount == 1) {',
    '                    lastChannelGroupIndex = homeFirstGroup;',
    '                    lastLiveChannelIndex = homeFirstChannel;',
    '                } else {',
    '                    android.widget.Toast.makeText(App.getInstance(), "频道已更新或不可用", android.widget.Toast.LENGTH_SHORT).show();',
    '                    org.greenrobot.eventbus.EventBus.getDefault().post(new com.github.tvbox.osc.event.RefreshEvent(com.github.tvbox.osc.event.RefreshEvent.TYPE_HOME_LIVE_CHANGED));',
    '                    finish();',
    '                    return;',
    '                }',
    '            } else {',
    '                // 旧入口（无名字）：只校验下标范围；越界则按上次播放恢复（结果再做一次越界校验）',
    '                boolean homeIndexOk = lastChannelGroupIndex >= 0 && lastChannelGroupIndex < liveChannelGroupList.size();',
    '                if (homeIndexOk) {',
    '                    com.github.tvbox.osc.bean.LiveChannelGroup g0 = liveChannelGroupList.get(lastChannelGroupIndex);',
    '                    homeIndexOk = g0 != null && g0.getLiveChannels() != null && lastLiveChannelIndex >= 0 && lastLiveChannelIndex < g0.getLiveChannels().size();',
    '                }',
    '                if (!homeIndexOk) {',
    '                    kotlin.Pair<Integer, Integer> homeLast = homeSafeLastChannel();',
    '                    if (homeLast.getFirst() >= 0) {',
    '                        lastChannelGroupIndex = homeLast.getFirst();',
    '                        lastLiveChannelIndex = homeLast.getSecond();',
    '                    }',
    '                }',
    '            }',
])
t = t.replace(anchor, anchor + "\n" + resolve)
write(p, t)
print("LivePlayActivity: home tap resolved by group/channel name (round 3)")

# 8b. LivePlayActivity.java: one bounds-checked last-channel restore for both
#     no-name entries (round 4, P1-3). The inner else (Bundle present, no names)
#     and the outer else (no extras — the cold-start auto-enter path) used to have
#     different coverage; the outer one was a bare findLiveLastChannel() call.
#     The Pair itself is never null (Kotlin non-null return) — only its two
#     values need checks. Falls back to (0,0) only when the list is non-empty AND
#     the first group actually has a channel; otherwise (-1,-1) (caller keeps
#     its current indices).
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
anchor = "    private void initLiveState() {"
assert t.count(anchor) == 1, "initLiveState anchor not found"
helper = "\n".join([
    "    // HMTV v1.0.23 round 4: bounds-checked last-channel restore, shared by both",
    "    // no-name entries of initLiveState().",
    "    private kotlin.Pair<Integer, Integer> homeSafeLastChannel() {",
    "        kotlin.Pair<Integer, Integer> lastChannel = com.github.tvbox.osc.util.JavaUtil.findLiveLastChannel(liveChannelGroupList);",
    "        Integer homeLastGObj = lastChannel.getFirst();",
    "        Integer homeLastCObj = lastChannel.getSecond();",
    "        int homeLastG = homeLastGObj == null ? -1 : homeLastGObj;",
    "        int homeLastC = homeLastCObj == null ? -1 : homeLastCObj;",
    "        if (homeLastG >= 0 && homeLastG < liveChannelGroupList.size()) {",
    "            com.github.tvbox.osc.bean.LiveChannelGroup g1 = liveChannelGroupList.get(homeLastG);",
    "            if (g1 != null && g1.getLiveChannels() != null && homeLastC >= 0 && homeLastC < g1.getLiveChannels().size()) {",
    "                return new kotlin.Pair<>(homeLastG, homeLastC);",
    "            }",
    "        }",
    "        if (!liveChannelGroupList.isEmpty()",
    "                && liveChannelGroupList.get(0) != null",
    "                && liveChannelGroupList.get(0).getLiveChannels() != null",
    "                && !liveChannelGroupList.get(0).getLiveChannels().isEmpty()) {",
    "            return new kotlin.Pair<>(0, 0);",
    "        }",
    "        return new kotlin.Pair<>(-1, -1);",
    "    }",
    "",
])
t = t.replace(anchor, helper + anchor)
anchor = "\n".join([
    "        } else {",
    "            Pair<Integer, Integer> lastChannel = JavaUtil.findLiveLastChannel(liveChannelGroupList);",
    "            lastChannelGroupIndex = lastChannel.getFirst();",
    "            lastLiveChannelIndex = lastChannel.getSecond();",
    "        }",
])
assert t.count(anchor) == 1, "initLiveState() outer else anchor not found"
t = t.replace(anchor, "\n".join([
    "        } else {",
    "            kotlin.Pair<Integer, Integer> homeLast = homeSafeLastChannel();",
    "            if (homeLast.getFirst() >= 0) {",
    "                lastChannelGroupIndex = homeLast.getFirst();",
    "                lastLiveChannelIndex = homeLast.getSecond();",
    "            }",
    "        }",
]))
write(p, t)
print("LivePlayActivity: last-channel restore unified (round 4)")

# 9b. LivePlayActivity.java: final index check in initLiveState() (round 5,
#     ChatGPT P0-4 / Gemini #3 — real crash vector). homeSafeLastChannel() can
#     return (-1,-1) and a stale index can survive the branches above; the
#     check must sit at the single convergence point, right before
#     livePlayerManager.init(), not in one branch. selectChannelGroup(-1)
#     would crash inside isNeedInputPassword (liveChannelGroupList.get(-1)).
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
anchor = "        livePlayerManager.init(mVideoView);"
assert t.count(anchor) == 1, "LivePlayActivity livePlayerManager.init anchor not found"
t = t.replace(anchor, "\n".join([
    "        // HMTV v1.0.23 round 5: final index check — never hand an invalid index",
    "        // to selectChannelGroup() (it would crash in isNeedInputPassword).",
    "        if (lastChannelGroupIndex < 0 || lastChannelGroupIndex >= liveChannelGroupList.size()) {",
    "            android.widget.Toast.makeText(App.getInstance(), \"暂无可播放频道\", android.widget.Toast.LENGTH_SHORT).show();",
    "            finish();",
    "            return;",
    "        }",
    "        com.github.tvbox.osc.bean.LiveChannelGroup homeLastGroup = liveChannelGroupList.get(lastChannelGroupIndex);",
    "        if (homeLastGroup == null || homeLastGroup.getLiveChannels() == null || lastLiveChannelIndex < 0 || lastLiveChannelIndex >= homeLastGroup.getLiveChannels().size()) {",
    "            android.widget.Toast.makeText(App.getInstance(), \"暂无可播放频道\", android.widget.Toast.LENGTH_SHORT).show();",
    "            finish();",
    "            return;",
    "        }",
    "        livePlayerManager.init(mVideoView);",
]))
write(p, t)
print("LivePlayActivity: final index check before livePlayerManager.init()")
print("v1.0.23 patch OK")

# ================= HMTV v1.0.25 (round 6, 2026-12-05) =================
# 五项修正（验收清单 HMTV-v1.0.25-验收清单-2026-12-05.md）：
#  A. 样稿对齐（A1-A8）：侧栏“直播”、红色大 pill、分组计数、选中高亮、正在播放条、
#     分组标题行、播放中标记、主区“首页”pill 与快捷按钮隐藏。
#  B. 台单版本戳与校验（B1-B5）：m3u 首行 #EXTM3U version="20261205"；拉到无戳/
#     更低版本拒绝覆盖；jsDelivr 移出 CONFIG_MIRRORS；首页状态行显示来源与同步时间。
#  C. 高亮（C1-C2）：分组 tab 只在分组列表变化时重建，平时只更新高亮；背景直接指定。
#  D. 主页配置地址迁移（E1/E2）：老用户 stored 主页配置若是旧地址（jsDelivr /
#     workers.dev），启动加载配置时自动迁移到 cfg 主地址。
#  E. 手动刷新源改成真正的触摸按钮（E3）：TvRecyclerView + OnItemListener 是电视
#     遥控导向，触屏点按不触发；改成 Button + setOnClickListener。
# 修订 v1.0.25r（2026-12-05，Gemini + ChatGPT 评审后，主代理逐项核对源码）：
#  R1 版本校验加基线/HMTV 限定/日期格式；R2 选中分组持久化；R3 fastly/gcore
#  移出镜像 + 迁移匹配放宽；R4 高亮改 state_selected；R5 播放中角标；R6 正在
#  播放条过期隐藏。评审说错的不修：签名已含台数；正在播放条监听已在；刷新重拉
#  已证实；计数逻辑已在。
# 约定与前五轮一致：10 格 YAML 缩进；Java 代码块用 "\n".join([...]) 的单引号
# Python 字符串拼（不用三引号，会丢缩进）；不新增 R.id；每步 assert 锚点计数。

# ---------- 0. strings.xml: 侧栏第一项 主页 -> 直播 (A1) ----------
# tvNavHome 只用 @string/nav_home（activity_home.xml），无 Java 引用；改两处 strings 即可。
p = pathlib.Path("app/src/main/res/values-zh/strings.xml")
t = p.read_text()
assert t.count('<string name="nav_home">主页</string>') == 1, "nav_home zh anchor not found"
t = t.replace('<string name="nav_home">主页</string>', '<string name="nav_home">直播</string>', 1)
p.write_text(t)
p = pathlib.Path("app/src/main/res/values/strings.xml")
t = p.read_text()
assert t.count('<string name="nav_home">Home</string>') == 1, "nav_home en anchor not found"
t = t.replace('<string name="nav_home">Home</string>', '<string name="nav_home">Live</string>', 1)
p.write_text(t)
print("strings: nav_home -> 直播 / Live")

# ---------- 1. ConfigManager: 老用户 stored 主页配置迁移 (D/E1) ----------
# 根因（用户 2026-12-05 10:44 截图证实）：老用户 stored 主页配置（★，home_config_id）
# 是 v1.0.12-1.0.15 时期的 jsDelivr 地址；v1.0.15 只迁移名叫“默认配置”的条目，
# v1.0.19/1.0.20 改 BUILTIN_CONFIGS 只补缺不改已有项，所以 ★ 一直停在旧地址，
# App 启动加载的就是它，台单永远是旧的——与网络无关。修法：loadConfig 入口处
# （步骤 2），若 ★ 主页配置（无 ★ 时为第一条启用配置）是已知旧地址，改写成
# cfg 主地址并保存；saveConfigs 会同步 Hawk API_URL；★ 标记（同一条目 id）
# 不动；其它与新地址重复的条目一并去掉（E2：管理页只留有效地址）。
# 不碰名叫“默认配置”的条目：那是自动播种的，v1.0.15 把它钉在 baked 地址
# （workers.dev）；动它会和 v1.0.15 每次 loadConfig 的回写打架（来回翻转）。
# 新装机只有“默认配置”一条，不受影响。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/util/ConfigManager.java")
t = read(p)
anchor = "\n".join([
    '        ConfigBean bean = new ConfigBean("默认配置", legacyApi.trim());',
    '        bean.liveUrl = legacyLive;',
    '        bean.epgUrl = legacyEpg;',
    '        list.add(bean);',
    '        saveConfigs(list);',
    '    }',
])
assert t.count(anchor) == 1, "ConfigManager migrateFromLegacy tail anchor not found"
methods = "\n".join([
    '',
    '    // HMTV v1.0.25 (D): 老用户 stored 主页配置迁移。见上方步骤注释。',
    '    public static void migrateLegacyHomeConfig() {',
    '        List<ConfigBean> list = getConfigs();',
    '        if (list.isEmpty()) return;',
    '        String homeId = getHomeConfigId();',
    '        ConfigBean home = null;',
    '        for (ConfigBean cb : list) {',
    '            if (cb != null && homeId != null && !homeId.isEmpty() && homeId.equals(cb.id)) { home = cb; break; }',
    '        }',
    '        if (home == null) {',
    '            // 未设主页标记时，生效的“主页”就是第一条启用配置（home 优先排最前）。',
    '            List<ConfigBean> enabled = getEnabledConfigs();',
    '            if (enabled.isEmpty()) return;',
    '            home = enabled.get(0);',
    '        }',
    '        if (home == null || home.apiUrl == null) return;',
    '        // “默认配置”是自动播种的条目，归 v1.0.15 管（钉在 baked 地址），这里不动。',
    '        if ("默认配置".equals(home.name)) return;',
    '        if (!isLegacyHomeConfigUrl(home.apiUrl.trim())) return;',
    '        String cfgUrl = "https://cfg.jpower.cc.cd/tvbox-config.json";',
    '        home.apiUrl = cfgUrl;',
    '        // 去掉其它与新地址重复的条目（保留主页这一条）。',
    '        final ConfigBean homeCfg = home;',
    '        list.removeIf(cb -> cb != null && cb != homeCfg && cb.apiUrl != null && cb.apiUrl.trim().equalsIgnoreCase(cfgUrl));',
    '        saveConfigs(list);',
    '    }',
    '',
    '    private static boolean isLegacyHomeConfigUrl(String url) {',
    '        if (url == null) return false;',
    '        String u = url.trim();',
    '        if (u.equals("https://cdn.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/tvbox-config.json")) return true;',
    '        if (u.equals("https://tvbox-hkmo-live.jefferywutao.workers.dev/tvbox-config.json")) return true;',
    '        if (u.startsWith("https://cdn.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo") && u.endsWith("/tvbox-config.json")) return true;',
    '        if (u.startsWith("https://fastly.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo") && u.endsWith("/tvbox-config.json")) return true;',
    '        if (u.startsWith("https://gcore.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo") && u.endsWith("/tvbox-config.json")) return true;',
    '        return false;',
    '    }',
])
t = t.replace(anchor, anchor + "\n" + methods)
write(p, t)
print("ConfigManager: migrateLegacyHomeConfig added")

# ---------- 2. ApiConfig.loadConfig: 启动加载配置时先迁移旧主页配置 (D/E1) ----------
# 放在 migrateFromLegacy() 之后、单/多配置分支之前，两条路都覆盖。迁移改的是
# stored 列表本身，之后 resolveApiUrl() 读到的就是 cfg，磁盘配置缓存按新地址
# 查（旧地址的缓存文件自然失效，不会把旧配置读回来）。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = read(p)
anchor = '        ConfigManager.migrateFromLegacy();'
assert t.count(anchor) == 1, "ApiConfig migrateFromLegacy anchor not found"
t = t.replace(anchor, anchor + "\n        ConfigManager.migrateLegacyHomeConfig();")
write(p, t)
print("ApiConfig: migrateLegacyHomeConfig called in loadConfig")

# ---------- 3. ApiConfig: 台单版本戳与校验 (B1/B2) ----------
# 台单首行已加戳（output/hk-mo-tw.m3u：#EXTM3U version="20261205"，仍以 #EXTM3U
# 开头，TxtSubscribe.parse 照常解析）。两处设防，任一处拦住都不静默降级：
#  (a) finishLiveLoad 提交前：无戳/版本更低 => valid=false => FAILED，旧台单保留，
#      首页显示“频道更新失败，当前显示上次加载的频道。点击重试。”（v1.0.23 已有文案）；
#  (b) fetchRawPlaylist 写缓存前：无戳/版本更低直接抛错，不写缓存文件。
# v1.0.25r (R1)：不再“没存过版本就全接受”——HMTV 地址哪怕新装机也须带合法戳
# （>= 最低支持版本 20261205），否则拒收；非 HMTV 地址（用户自加第三方源）
# 不校验。数字按 long 比。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = read(p)
# 3a. 版本解析/比较 helpers，插在 requestLiveList 之前。
anchor = '    public static void requestLiveList(final String liveUrl, final boolean force, final LiveLoadCallback cb) {'
assert t.count(anchor) == 1, "ApiConfig requestLiveList anchor not found"
helpers = "\n".join([
    '    // HMTV v1.0.25r (R1): 台单版本戳 —— 只对 HMTV 地址强制校验；非 HMTV 地址',
    '    // （用户自加的第三方源）不校验。HMTV 台单须带合法版本戳：8 位数字、合法日历',
    '    // 日期，且 >= 最低支持版本 20261205，且 >= 已存版本（存过时）。无戳/过期/',
    '    // 非法版本一律拒绝，不静默降级。数字按 long 比，非数字退回字符串比。',
    '    private static final String LIVE_PLAYLIST_VERSION_KEY = "live_playlist_version";',
    '    private static final String MIN_SUPPORTED_PLAYLIST_VERSION = "20261205";',
    '    private static String parsePlaylistVersion(String m3u) {',
    '        if (m3u == null) return "";',
    '        int nl = m3u.indexOf("\\n");',
    '        String first = nl == -1 ? m3u : m3u.substring(0, nl);',
    '        String key = "version=";',
    '        int i = first.indexOf(key);',
    '        if (i == -1) return "";',
    '        int s = i + key.length();',
    '        if (s >= first.length() || first.charAt(s) != 34) return "";',
    '        int j = first.indexOf(34, s + 1);',
    '        if (j == -1) return "";',
    '        return first.substring(s + 1, j);',
    '    }',
    '    private static boolean isHmtvPlaylistUrl(String url) {',
    '        if (url == null) return false;',
    '        String u = url.trim();',
    '        if (u.contains("cfg.jpower.cc.cd/")) return true;',
    '        if (u.contains("tvbox-hkmo-live.jefferywutao.workers.dev/")) return true;',
    '        if (u.contains("cdn.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo")) return true;',
    '        if (u.contains("fastly.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo")) return true;',
    '        if (u.contains("gcore.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo")) return true;',
    '        return false;',
    '    }',
    '    private static boolean isValidPlaylistVersionDate(String v) {',
    '        if (v == null || v.length() != 8) return false;',
    '        for (int i = 0; i < 8; i++) { if (!Character.isDigit(v.charAt(i))) return false; }',
    '        int y = Integer.parseInt(v.substring(0, 4));',
    '        int m = Integer.parseInt(v.substring(4, 6));',
    '        int d = Integer.parseInt(v.substring(6, 8));',
    '        if (m < 1 || m > 12) return false;',
    '        int[] dim = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};',
    '        int max = dim[m - 1];',
    '        if (m == 2 && ((y % 4 == 0 && y % 100 != 0) || y % 400 == 0)) max = 29;',
    '        return d >= 1 && d <= max;',
    '    }',
    '    private static int comparePlaylistVersion(String a, String b) {',
    '        try { return Long.valueOf(a).compareTo(Long.valueOf(b)); }',
    '        catch (Throwable th) { return a.compareTo(b); }',
    '    }',
    '    private static boolean isPlaylistVersionAcceptable(String m3u, String liveUrl) {',
    '        if (!isHmtvPlaylistUrl(liveUrl)) return true;',
    '        String v = parsePlaylistVersion(m3u);',
    '        if (!isValidPlaylistVersionDate(v)) return false;',
    '        if (comparePlaylistVersion(v, MIN_SUPPORTED_PLAYLIST_VERSION) < 0) return false;',
    '        String stored = Hawk.get(LIVE_PLAYLIST_VERSION_KEY, "");',
    '        if (stored != null && !stored.isEmpty() && isValidPlaylistVersionDate(stored) && comparePlaylistVersion(v, stored) < 0) return false;',
    '        return true;',
    '    }',
    '',
])
t = t.replace(anchor, helpers + anchor)
# 3b. finishLiveLoad：解析通过后、提交前，加版本门。
anchor = '                valid = isValidLiveJson(arr);'
assert t.count(anchor) == 1, "ApiConfig finishLiveLoad valid anchor not found"
t = t.replace(anchor, anchor + "\n" + "\n".join([
    '                // HMTV v1.0.25r (R1): HMTV 地址无戳/过期/非法版本 => 不提交，旧台单保留，报 FAILED。',
    '                if (valid && !isPlaylistVersionAcceptable(body, url)) valid = false;',
]))
# 3c. finishLiveLoad：提交成功时记住这版台单的版本戳（只记非空值）。
anchor = "\n".join([
    '            if (valid) {',
    '                if (commitLiveList(arr)) {',
    '                    liveLoadedUrl = url;',
    '                    liveDataVersion++;',
    '                    ok = true;',
    '                }',
    '            }',
])
assert t.count(anchor) == 1, "ApiConfig finishLiveLoad commit anchor not found"
new = "\n".join([
    '            if (valid) {',
    '                if (commitLiveList(arr)) {',
    '                    liveLoadedUrl = url;',
    '                    liveDataVersion++;',
    '                    // HMTV v1.0.25r (R1): 只记 HMTV 地址的合法版本戳；第三方源的版本不记，',
    '                    // 免得它反过来卡住以后切回 HMTV 的台单。',
    '                    String newVersion = parsePlaylistVersion(body);',
    '                    if (newVersion != null && !newVersion.isEmpty() && isHmtvPlaylistUrl(url) && isValidPlaylistVersionDate(newVersion)) Hawk.put(LIVE_PLAYLIST_VERSION_KEY, newVersion);',
    '                    ok = true;',
    '                }',
    '            }',
])
t = t.replace(anchor, new, 1)
# 3d. fetchRawPlaylist：写缓存前加版本门（后台同步路径的第二道防线）。
anchor = "\n".join([
    '                            String m3u = response.body();',
    '                            if (m3u == null || !m3u.startsWith("#EXTM3U")) throw new RuntimeException("bad m3u");',
    '                            int count = 0, idx = 0;',
    '                            while ((idx = m3u.indexOf("#EXTINF", idx)) != -1) { count++; idx += 7; }',
    '                            if (count < 10) throw new RuntimeException("too few channels");',
])
assert t.count(anchor) == 1, "ApiConfig fetchRawPlaylist anchor not found"
new = "\n".join([
    '                            String m3u = response.body();',
    '                            if (m3u == null || !m3u.startsWith("#EXTM3U")) throw new RuntimeException("bad m3u");',
    '                            // HMTV v1.0.25r (R1): HMTV 地址无戳/过期/非法版本的台单不写缓存。',
    '                            if (!isPlaylistVersionAcceptable(m3u, liveUrl)) throw new RuntimeException("stale playlist version");',
    '                            int count = 0, idx = 0;',
    '                            while ((idx = m3u.indexOf("#EXTINF", idx)) != -1) { count++; idx += 7; }',
    '                            if (count < 10) throw new RuntimeException("too few channels");',
])
t = t.replace(anchor, new, 1)
write(p, t)
print("ApiConfig: playlist version check added")

# ---------- 4. ApiConfig: CONFIG_MIRRORS 去掉 jsDelivr/fastly/gcore (B4) ----------
# 三家 jsDelivr 系镜像的 tvbox-config.json 都是旧版、指向旧台单（curl 证实均为
# 90 行旧台单）；App 曾静默 fallback 到它们。版本戳（步骤 3）已能挡旧台单，但
# 镜像本身不再留：只剩 cfg。
# 注意：LIVES_PREFIX（jsDelivr 前缀）不动——它是 fetchRawConfig 替换旧前缀的
# 匹配 pattern，不是镜像入口。base 段的旧 mirrors 块已被 v1.0.17 步骤 4a
# 整体替换，这里只动 v1.0.17 写下的这一份。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = read(p)
anchor = '            {"https://cdn.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/tvbox-config.json", "https://cdn.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/", "jsDelivr"},'
assert t.count(anchor) == 1, "CONFIG_MIRRORS jsDelivr anchor not found"
t = t.replace(anchor + "\n", "", 1)
anchor = '            {"https://fastly.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/tvbox-config.json", "https://fastly.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/", "fastly"},'
assert t.count(anchor) == 1, "CONFIG_MIRRORS fastly anchor not found"
t = t.replace(anchor + "\n", "", 1)
anchor = '            {"https://gcore.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/tvbox-config.json", "https://gcore.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/", "gcore"}'
assert t.count(anchor) == 1, "CONFIG_MIRRORS gcore anchor not found"
t = t.replace(anchor + "\n", "", 1)
anchor = '    // then jsDelivr / fastly / gcore. GitHub raw + the workers subdomain removed:'
assert t.count(anchor) == 1, "CONFIG_MIRRORS comment anchor not found"
t = t.replace(anchor, '    // then nothing else (v1.0.25r: jsDelivr/fastly/gcore removed - their configs are stale; cfg only). GitHub raw + the workers subdomain removed:', 1)
write(p, t)
print("ApiConfig: jsDelivr/fastly/gcore removed from CONFIG_MIRRORS")

# ---------- 5. HomeActivity: switchNav 的分类横排（“首页”pill）改为 GONE (A7) ----------
# “首页”pill 就是 mGridViewCategory 这一行；switchNav(0)/(1) 两处把它设为 VISIBLE，
# 光改 XML 会被运行时覆盖。纯直播没有点播分类，这行没有内容可展示。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = read(p)
assert t.count("            mGridView.setVisibility(View.VISIBLE);") == 2, "switchNav mGridView VISIBLE count != 2"
t = t.replace("            mGridView.setVisibility(View.VISIBLE);", "            mGridView.setVisibility(View.GONE); // HMTV v1.0.25: pure live, no VOD category row")
write(p, t)
print("HomeActivity: switchNav category row -> GONE")

# ---------- 6. HomeActivity: 手动刷新源改成真正的触摸按钮 (E/E3；也是 A2 的红色大 pill) ----------
# TvRecyclerView + OnItemListener 是电视遥控导向：触屏点按不触发 onItemClick
# （用户 2026-12-05 10:40 报告点不了）。改成 Button + setOnClickListener，点后走
# 同一逻辑（重启首页、useCache=false 重拉当前主页配置 + 台单）。按钮复用
# mGridViewSource 的 LayoutParams（ConstraintLayout 约束一并复制），落在原来
# pill 的同一位置；原 TvRecyclerView 设为 GONE，adapter 保留（无害）。
# 注意：这里重拉的是当前主页配置——主页配置还是旧地址时拉回的仍是旧台单；
# 旧主页配置的迁移在 loadConfig 里做（步骤 1/2），E 不能替代 D。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = read(p)
anchor = "\n".join([
    '        mGridViewSource.setOnItemListener(new TvRecyclerView.OnItemListener() {',
    '            @Override',
    '            public void onItemPreSelected(TvRecyclerView parent, View itemView, int position) {',
    '            }',
    '            @Override',
    '            public void onItemSelected(TvRecyclerView parent, View itemView, int position) {',
    '                itemView.setScaleX(1.03f);',
    '                itemView.setScaleY(1.03f);',
    '            }',
    '            @Override',
    '            public void onItemClick(TvRecyclerView parent, View itemView, int position) {',
    '                // 手动刷新源：强制重新拉取配置（不用缓存），重进首页',
    '                android.content.Intent intent = new android.content.Intent(HomeActivity.this, HomeActivity.class);',
    '                intent.setFlags(android.content.Intent.FLAG_ACTIVITY_CLEAR_TASK | android.content.Intent.FLAG_ACTIVITY_NEW_TASK);',
    '                android.os.Bundle bundle = new android.os.Bundle();',
    '                bundle.putBoolean("useCache", false);',
    '                intent.putExtras(bundle);',
    '                HomeActivity.this.startActivity(intent);',
    '            }',
    '        });',
])
assert t.count(anchor) == 1, "HomeActivity manual-refresh listener anchor not found"
new = "\n".join([
    '        // HMTV v1.0.25 (E/E3): TvRecyclerView + OnItemListener 是电视遥控导向，触屏点按',
    '        // 不触发 onItemClick —— 改成真正的触摸按钮（红色大 pill，也是 A2 的样式）。',
    '        // 点后走同一逻辑：重启首页，useCache=false 重拉当前主页配置 + 台单。',
    '        mGridViewSource.setVisibility(android.view.View.GONE);',
    '        android.widget.Button homeRefreshBtn = new android.widget.Button(this.mContext);',
    '        homeRefreshBtn.setText("手动刷新源");',
    '        homeRefreshBtn.setTextColor(getResources().getColor(R.color.color_FFFFFF));',
    '        homeRefreshBtn.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 18);',
    '        homeRefreshBtn.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);',
    '        android.graphics.drawable.GradientDrawable homeRefreshBg = new android.graphics.drawable.GradientDrawable();',
    '        homeRefreshBg.setColor(getResources().getColor(R.color.color_theme));',
    '        homeRefreshBg.setCornerRadius(AutoSizeUtils.dp2px(this.mContext, 24.0f));',
    '        homeRefreshBtn.setBackground(homeRefreshBg);',
    '        homeRefreshBtn.setPadding(AutoSizeUtils.dp2px(this.mContext, 24.0f), AutoSizeUtils.dp2px(this.mContext, 10.0f), AutoSizeUtils.dp2px(this.mContext, 24.0f), AutoSizeUtils.dp2px(this.mContext, 10.0f));',
    '        homeRefreshBtn.setClickable(true);',
    '        homeRefreshBtn.setFocusable(true);',
    '        android.view.ViewGroup homeRefreshParent = (android.view.ViewGroup) mGridViewSource.getParent();',
    '        if (homeRefreshParent != null) {',
    '            android.view.ViewGroup.LayoutParams homeRefreshLp = mGridViewSource.getLayoutParams();',
    '            if (homeRefreshLp instanceof androidx.constraintlayout.widget.ConstraintLayout.LayoutParams) {',
    '                homeRefreshLp = new androidx.constraintlayout.widget.ConstraintLayout.LayoutParams((androidx.constraintlayout.widget.ConstraintLayout.LayoutParams) homeRefreshLp);',
    '            }',
    '            homeRefreshParent.addView(homeRefreshBtn, homeRefreshParent.indexOfChild(mGridViewSource), homeRefreshLp);',
    '        }',
    '        homeRefreshBtn.setOnClickListener(new android.view.View.OnClickListener() {',
    '            @Override',
    '            public void onClick(android.view.View v) {',
    '                // 手动刷新源：强制重新拉取配置（不用缓存），重进首页',
    '                android.content.Intent intent = new android.content.Intent(HomeActivity.this, HomeActivity.class);',
    '                intent.setFlags(android.content.Intent.FLAG_ACTIVITY_CLEAR_TASK | android.content.Intent.FLAG_ACTIVITY_NEW_TASK);',
    '                android.os.Bundle bundle = new android.os.Bundle();',
    '                bundle.putBoolean("useCache", false);',
    '                intent.putExtras(bundle);',
    '                HomeActivity.this.startActivity(intent);',
    '            }',
    '        });',
])
t = t.replace(anchor, new, 1)
write(p, t)
print("HomeActivity: manual refresh -> touch Button")

# ---------- 7. fragment_user.xml: 快捷按钮整行（tvUserHome）隐藏 (A7) ----------
# 父容器 GONE 后，onFragmentResume 里对子项（tvSearch/tvSetting）的重显示也不再生效。
# 做法与 v1.0.21 的 2b 相同（在开标签后插 visibility）。
p = pathlib.Path("app/src/main/res/layout/fragment_user.xml")
t = read(p)
m = re.search(r'(<LinearLayout\n        android:id="@\+id/tvUserHome"\n)', t)
assert m, "fragment_user tvUserHome anchor not found"
t = t[:m.end()] + '        android:visibility="gone"\n' + t[m.end():]
write(p, t)
print("fragment_user: tvUserHome hidden")

# ---------- 8. UserFragment: 分组计数 + 高亮 + 正在播放 + 标题行 + 来源行 (A3-A6, B3, C1-C2) ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = read(p)
# 8a. 新增字段：tab 签名（分组列表变化才重建）、正在播放的分组/台名、三行新视图。
anchor = '    private long homeLastTapMs = 0;'
assert t.count(anchor) == 1, "UserFragment homeLastTapMs anchor not found"
t = t.replace(anchor, anchor + "\n" + "\n".join([
    '    private String homeTabSignature = "";',
    '    private String homeNowGroupName = null;',
    '    private String homeNowChannelName = null;',
    '    private android.widget.TextView homeNowPlayingView = null;',
    '    private android.widget.TextView homeGroupTitleView = null;',
    '    private android.widget.TextView homeSourceView = null;',
    '    // HMTV v1.0.25r (R2): 选中分组持久化键 + 恢复标志（分组名是稳定标识，不存序号）。',
    '    private static final String HOME_SELECTED_GROUP_KEY = "home_selected_group";',
    '    private boolean homeGroupRestored = false;',
]))
# 8b. setupHomeChannelGrid：创建三行新视图（代码创建，tag 去重，复用既有容器）。
#     顺序：正在播放条（tab 行之前）、分组标题行（网格之前）、台单来源行（末尾）。
anchor = "\n".join([
    '                root.addView(homeStatusView, root.indexOfChild(tvHotListForGrid), sp);',
    '            }',
    '        }',
    '        applyHomeGridSpanCount();',
])
assert t.count(anchor) == 1, "UserFragment setupHomeChannelGrid status anchor not found"
new = "\n".join([
    '                root.addView(homeStatusView, root.indexOfChild(tvHotListForGrid), sp);',
    '            }',
    '            // HMTV v1.0.25: 正在播放条 / 分组标题行 / 台单来源行（代码创建，tag 去重，复用既有容器）',
    '            android.view.View existingNow = root.findViewWithTag("home_now_playing_view");',
    '            if (existingNow instanceof android.widget.TextView) {',
    '                homeNowPlayingView = (android.widget.TextView) existingNow;',
    '            } else {',
    '                homeNowPlayingView = new android.widget.TextView(mContext);',
    '                homeNowPlayingView.setTag("home_now_playing_view");',
    '                homeNowPlayingView.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 16);',
    '                homeNowPlayingView.setGravity(android.view.Gravity.CENTER_VERTICAL);',
    '                homeNowPlayingView.setPadding(homeDp(16), homeDp(10), homeDp(16), homeDp(10));',
    '                homeNowPlayingView.setTextColor(getResources().getColor(R.color.color_FFFFFF));',
    '                homeNowPlayingView.setVisibility(android.view.View.GONE);',
    '                homeNowPlayingView.setOnClickListener(new android.view.View.OnClickListener() {',
    '                    @Override',
    '                    public void onClick(android.view.View v) {',
    '                        playHomeNowChannel();',
    '                    }',
    '                });',
    '                android.widget.LinearLayout.LayoutParams np = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.MATCH_PARENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);',
    '                np.topMargin = homeDp(4);',
    '                np.bottomMargin = homeDp(4);',
    '                root.addView(homeNowPlayingView, root.indexOfChild(homeTabScroll), np);',
    '            }',
    '            android.view.View existingTitle = root.findViewWithTag("home_group_title_view");',
    '            if (existingTitle instanceof android.widget.TextView) {',
    '                homeGroupTitleView = (android.widget.TextView) existingTitle;',
    '            } else {',
    '                homeGroupTitleView = new android.widget.TextView(mContext);',
    '                homeGroupTitleView.setTag("home_group_title_view");',
    '                homeGroupTitleView.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 18);',
    '                homeGroupTitleView.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);',
    '                homeGroupTitleView.setGravity(android.view.Gravity.CENTER_VERTICAL);',
    '                homeGroupTitleView.setPadding(homeDp(16), homeDp(8), homeDp(16), homeDp(8));',
    '                homeGroupTitleView.setTextColor(getResources().getColor(R.color.color_FFFFFF));',
    '                homeGroupTitleView.setVisibility(android.view.View.GONE);',
    '                android.widget.LinearLayout.LayoutParams tp = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.MATCH_PARENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);',
    '                tp.topMargin = homeDp(8);',
    '                root.addView(homeGroupTitleView, root.indexOfChild(tvHotListForGrid), tp);',
    '            }',
    '            android.view.View existingSource = root.findViewWithTag("home_source_view");',
    '            if (existingSource instanceof android.widget.TextView) {',
    '                homeSourceView = (android.widget.TextView) existingSource;',
    '            } else {',
    '                homeSourceView = new android.widget.TextView(mContext);',
    '                homeSourceView.setTag("home_source_view");',
    '                homeSourceView.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 12);',
    '                homeSourceView.setGravity(android.view.Gravity.CENTER);',
    '                homeSourceView.setPadding(homeDp(16), homeDp(8), homeDp(16), homeDp(8));',
    '                homeSourceView.setTextColor(getResources().getColor(R.color.color_FFFFFF_70));',
    '                homeSourceView.setVisibility(android.view.View.GONE);',
    '                android.widget.LinearLayout.LayoutParams sp2 = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.MATCH_PARENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);',
    '                root.addView(homeSourceView, sp2);',
    '            }',
    '        }',
    '        applyHomeGridSpanCount();',
])
t = t.replace(anchor, new, 1)
# 8c. buildHomeGroupTabs：tab 文字加计数（取该组实际台数）；只在分组列表
#     （名称/顺序/台数）变化时重建，平时只更新高亮（C2：刷新/重进不丢选中态）。
anchor = "\n".join([
    '    private void buildHomeGroupTabs() {',
    '        if (homeTabRow == null) return;',
    '        homeTabRow.removeAllViews();',
    '        for (com.github.tvbox.osc.bean.LiveChannelGroup g : homeDisplayGroups) {',
    '            if (g == null || g.getGroupName() == null) continue;',
    '            final String name = g.getGroupName().trim();',
    '            android.widget.TextView tab = new android.widget.TextView(mContext);',
    '            tab.setText(name);',
    '            tab.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 18);',
    '            tab.setGravity(android.view.Gravity.CENTER);',
    '            tab.setPadding(homeDp(12), homeDp(8), homeDp(12), homeDp(8));',
    '            tab.setBackgroundResource(R.drawable.shape_user_home);',
    '            tab.setClickable(true);',
    '            tab.setFocusable(true);',
    '            tab.setFocusableInTouchMode(false);',
    '            tab.setTag(name);',
    '            tab.setOnClickListener(new android.view.View.OnClickListener() {',
    '                @Override',
    '                public void onClick(android.view.View v) {',
    '                    selectHomeGroup(name);',
    '                }',
    '            });',
    '            android.widget.LinearLayout.LayoutParams lp = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.WRAP_CONTENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);',
    '            lp.setMargins(homeDp(6), 0, homeDp(6), 0);',
    '            homeTabRow.addView(tab, lp);',
    '        }',
    '    }',
])
assert t.count(anchor) == 1, "UserFragment buildHomeGroupTabs anchor not found"
new = "\n".join([
    '    private void buildHomeGroupTabs() {',
    '        if (homeTabRow == null) return;',
    '        // HMTV v1.0.25: 分组列表（名称/顺序/台数）没变就不重建 —— 旧代码每次刷新',
    '        // 都 removeAllViews 重建，焦点丢回第一个（香港），高亮看起来“不动”。',
    '        StringBuilder homeSig = new StringBuilder();',
    '        for (com.github.tvbox.osc.bean.LiveChannelGroup g : homeDisplayGroups) {',
    '            if (g == null || g.getGroupName() == null) continue;',
    '            if (homeSig.length() > 0) homeSig.append("|");',
    '            homeSig.append(g.getGroupName().trim());',
    '            homeSig.append(":");',
    '            homeSig.append(g.getLiveChannels() == null ? 0 : g.getLiveChannels().size());',
    '        }',
    '        String sig = homeSig.toString();',
    '        if (sig.equals(homeTabSignature) && homeTabRow.getChildCount() > 0) return;',
    '        homeTabSignature = sig;',
    '        homeTabRow.removeAllViews();',
    '        for (com.github.tvbox.osc.bean.LiveChannelGroup g : homeDisplayGroups) {',
    '            if (g == null || g.getGroupName() == null) continue;',
    '            final String name = g.getGroupName().trim();',
    '            int count = g.getLiveChannels() == null ? 0 : g.getLiveChannels().size();',
    '            android.widget.TextView tab = new android.widget.TextView(mContext);',
    '            tab.setText(name + " " + count);',
    '            tab.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 18);',
    '            tab.setGravity(android.view.Gravity.CENTER);',
    '            tab.setPadding(homeDp(12), homeDp(8), homeDp(12), homeDp(8));',
    '            tab.setBackgroundResource(R.drawable.shape_user_home);',
    '            tab.setClickable(true);',
    '            tab.setFocusable(true);',
    '            tab.setFocusableInTouchMode(false);',
    '            tab.setTag(name);',
    '            tab.setOnClickListener(new android.view.View.OnClickListener() {',
    '                @Override',
    '                public void onClick(android.view.View v) {',
    '                    selectHomeGroup(name);',
    '                }',
    '            });',
    '            android.widget.LinearLayout.LayoutParams lp = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.WRAP_CONTENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);',
    '            lp.setMargins(homeDp(6), 0, homeDp(6), 0);',
    '            homeTabRow.addView(tab, lp);',
    '        }',
    '    }',
])
t = t.replace(anchor, new, 1)
# 8d. updateHomeTabHighlight：setSelected 切选中态（C1）。背景交给
#     shape_user_home.xml 的 state_selected（亮底 color_theme_40 + 白框
#     2dp）；state_focused 保留给电视遥控。这里只改文字颜色/粗体。
anchor = "\n".join([
    '    private void updateHomeTabHighlight() {',
    '        if (homeTabRow == null) return;',
    '        for (int i = 0; i < homeTabRow.getChildCount(); i++) {',
    '            android.view.View c = homeTabRow.getChildAt(i);',
    '            if (!(c instanceof android.widget.TextView)) continue;',
    '            android.widget.TextView tab = (android.widget.TextView) c;',
    '            Object tag = tab.getTag();',
    '            String name = (tag instanceof String) ? (String) tag : null;',
    '            if (name != null && name.equals(homeCurrentGroupName)) {',
    '                tab.setTextColor(android.graphics.Color.WHITE);',
    '                tab.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);',
    '            } else {',
    '                tab.setTextColor(getResources().getColor(R.color.color_FFFFFF_70));',
    '                tab.setTypeface(android.graphics.Typeface.DEFAULT);',
    '            }',
    '        }',
    '    }',
])
assert t.count(anchor) == 1, "UserFragment updateHomeTabHighlight anchor not found"
new = "\n".join([
    '    private void updateHomeTabHighlight() {',
    '        if (homeTabRow == null) return;',
    '        for (int i = 0; i < homeTabRow.getChildCount(); i++) {',
    '            android.view.View c = homeTabRow.getChildAt(i);',
    '            if (!(c instanceof android.widget.TextView)) continue;',
    '            android.widget.TextView tab = (android.widget.TextView) c;',
    '            Object tag = tab.getTag();',
    '            String name = (tag instanceof String) ? (String) tag : null;',
    '            // HMTV v1.0.25r (R4): 背景交给 shape_user_home 的 state_selected，',
    '            // setSelected 切选中态；state_focused 保留给电视遥控。这里只改文字。',
    '            boolean sel = name != null && name.equals(homeCurrentGroupName);',
    '            tab.setSelected(sel);',
    '            if (sel) {',
    '                tab.setTextColor(android.graphics.Color.WHITE);',
    '                tab.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);',
    '            } else {',
    '                tab.setTextColor(getResources().getColor(R.color.color_FFFFFF_70));',
    '                tab.setTypeface(android.graphics.Typeface.DEFAULT);',
    '            }',
    '        }',
    '    }',
])
t = t.replace(anchor, new, 1)
# 8e. 网格 adapter convert：正在播的台加“播放中”角标（A6，样稿样式）。
#     角标是 item_source_tag.xml 里的 playing_badge（tag 找，不新增 R.id），
#     播放时 VISIBLE + 红底 pill，否则 GONE；两分支每次绑定都重置，复用的
#     格子不会串台。红底红框保留。
anchor = '                    tv.setText(item.getChannelName());'
assert t.count(anchor) == 1, "UserFragment grid convert anchor not found"
new = "\n".join([
    '                    android.view.View playingBadge = helper.itemView.findViewWithTag("playing_badge");',
    '                    if (homeNowChannelName != null && homeNowChannelName.equals(item.getChannelName()) && homeNowGroupName != null && homeNowGroupName.equals(homeCurrentGroupName)) {',
    '                        tv.setText(item.getChannelName());',
    '                        android.graphics.drawable.GradientDrawable playingBg = new android.graphics.drawable.GradientDrawable();',
    '                        playingBg.setColor(getResources().getColor(R.color.color_theme_40));',
    '                        playingBg.setStroke(homeDp(2), getResources().getColor(R.color.color_theme));',
    '                        playingBg.setCornerRadius(homeDp(8));',
    '                        tv.setBackground(playingBg);',
    '                        if (playingBadge instanceof android.widget.TextView) {',
    '                            android.widget.TextView badgeTv = (android.widget.TextView) playingBadge;',
    '                            badgeTv.setText("播放中");',
    '                            android.graphics.drawable.GradientDrawable badgeBg = new android.graphics.drawable.GradientDrawable();',
    '                            badgeBg.setColor(getResources().getColor(R.color.color_theme));',
    '                            badgeBg.setCornerRadius(homeDp(8));',
    '                            badgeTv.setBackground(badgeBg);',
    '                            badgeTv.setVisibility(android.view.View.VISIBLE);',
    '                        }',
    '                    } else {',
    '                        tv.setText(item.getChannelName());',
    '                        tv.setBackgroundResource(R.drawable.shape_setting_model_focus);',
    '                        if (playingBadge instanceof android.widget.TextView) playingBadge.setVisibility(android.view.View.GONE);',
    '                    }',
])
t = t.replace(anchor, new, 1)
# 8f. updateHomeChannelGridUI 接线：先解析正在播放（setNewData 之前，adapter
#     才能看到），再更新来源行；空分组时隐藏正在播放条与标题行；有内容时更新两者。
anchor = '        buildHomeDisplayGroups();'
assert t.count(anchor) == 1, "UserFragment updateHomeChannelGridUI build anchor not found"
t = t.replace(anchor, anchor + "\n" + "\n".join([
    '        restoreHomeSelectedGroup();',
    '        resolveHomeNowPlaying();',
    '        updateHomeSourceView();',
]))
anchor = "\n".join([
    '                    homeStatusView.setText("暂无可用频道");',
    '                    homeStatusView.setClickable(false);',
    '                }',
    '            }',
    '            return;',
])
assert t.count(anchor) == 1, "UserFragment empty-branch anchor not found"
new = "\n".join([
    '                    homeStatusView.setText("暂无可用频道");',
    '                    homeStatusView.setClickable(false);',
    '                }',
    '            }',
    '            if (homeNowPlayingView != null) homeNowPlayingView.setVisibility(android.view.View.GONE);',
    '            if (homeGroupTitleView != null) homeGroupTitleView.setVisibility(android.view.View.GONE);',
    '            return;',
])
t = t.replace(anchor, new, 1)
anchor = "\n".join([
    '        homeChannelAdapter.setNewData(items);',
    '        updateHomeTabHighlight();',
])
assert t.count(anchor) == 1, "UserFragment setNewData anchor not found"
new = "\n".join([
    '        updateHomeNowPlayingView();',
    '        updateHomeGroupTitleView(selected);',
    '        homeChannelAdapter.setNewData(items);',
    '        updateHomeTabHighlight();',
])
t = t.replace(anchor, new, 1)
# 8g. 新增方法：正在播放解析 / 来源行 / 正在播放条 / 标题行 / 点条继续播。
anchor = "\n".join([
    '    private void selectHomeGroup(String name) {',
    '        if (name == null) return;',
    '        homeCurrentGroupName = name;',
    '        updateHomeChannelGridUI();',
    '    }',
])
assert t.count(anchor) == 1, "UserFragment selectHomeGroup anchor not found"
methods = "\n".join([
    '    private void selectHomeGroup(String name) {',
    '        if (name == null) return;',
    '        homeCurrentGroupName = name;',
    '        // HMTV v1.0.25r (R2): 选中分组持久化（分组名是稳定标识，不存 tab 序号）。',
    '        try { com.orhanobut.hawk.Hawk.put(HOME_SELECTED_GROUP_KEY, name); } catch (Throwable th) { }',
    '        updateHomeChannelGridUI();',
    '    }',
    '    // HMTV v1.0.25r (R2): 从 Hawk 恢复上次选中的分组（重启/重进后不掉回香港）。',
    '    // 只在分组列表非空时执行一次；保存的分组不在当前台单里时保持默认（香港）。',
    '    private void restoreHomeSelectedGroup() {',
    '        if (homeGroupRestored) return;',
    '        if (homeDisplayGroups == null || homeDisplayGroups.isEmpty()) return;',
    '        homeGroupRestored = true;',
    '        String saved = null;',
    '        try { saved = com.orhanobut.hawk.Hawk.get(HOME_SELECTED_GROUP_KEY, ""); } catch (Throwable th) { }',
    '        if (saved == null || saved.isEmpty()) return;',
    '        for (com.github.tvbox.osc.bean.LiveChannelGroup g : homeDisplayGroups) {',
    '            if (g != null && g.getGroupName() != null && saved.equals(g.getGroupName().trim())) {',
    '                homeCurrentGroupName = saved;',
    '                return;',
    '            }',
    '        }',
    '    }',
    '    // HMTV v1.0.25: 读上次播放的台 + 分组（HawkUtils），在当前分组列表里解析。',
    '    // 先分组 + 台名精确匹配；再按台名全局找一次（上次播放可能来自收藏组）。',
    '    private void resolveHomeNowPlaying() {',
    '        homeNowGroupName = null;',
    '        homeNowChannelName = null;',
    '        String lastChannel = "";',
    '        String lastGroup = "";',
    '        try {',
    '            lastChannel = com.github.tvbox.osc.util.HawkUtils.getLastLiveChannel();',
    '            lastGroup = com.github.tvbox.osc.util.HawkUtils.getLastLiveChannelGroup();',
    '        } catch (Throwable th) {',
    '            return;',
    '        }',
    '        if (lastChannel == null || lastChannel.isEmpty()) return;',
    '        if (lastGroup != null && !lastGroup.isEmpty()) {',
    '            for (com.github.tvbox.osc.bean.LiveChannelGroup g : homeDisplayGroups) {',
    '                if (g == null || g.getGroupName() == null || !lastGroup.equals(g.getGroupName().trim()) || g.getLiveChannels() == null) continue;',
    '                for (com.github.tvbox.osc.bean.LiveChannelItem item : g.getLiveChannels()) {',
    '                    if (item != null && lastChannel.equals(item.getChannelName())) {',
    '                        homeNowGroupName = g.getGroupName().trim();',
    '                        homeNowChannelName = item.getChannelName();',
    '                        return;',
    '                    }',
    '                }',
    '            }',
    '        }',
    '        for (com.github.tvbox.osc.bean.LiveChannelGroup g : homeDisplayGroups) {',
    '            if (g == null || g.getGroupName() == null || g.getLiveChannels() == null) continue;',
    '            for (com.github.tvbox.osc.bean.LiveChannelItem item : g.getLiveChannels()) {',
    '                if (item != null && lastChannel.equals(item.getChannelName())) {',
    '                    homeNowGroupName = g.getGroupName().trim();',
    '                    homeNowChannelName = item.getChannelName();',
    '                    return;',
    '                }',
    '            }',
    '        }',
    '        // HMTV v1.0.25r (R6): 两处都没找到 —— 上次播放的台已不在当前台单里，',
    '        // 显式清空，让正在播放条隐藏，别展示一个播不了的台。',
    '        homeNowGroupName = null;',
    '        homeNowChannelName = null;',
    '    }',
    '    // HMTV v1.0.25: 首页台单来源行（B3）。来源与同步时间是 v1.0.17 已存的 Hawk 记录。',
    '    private void updateHomeSourceView() {',
    '        if (homeSourceView == null) return;',
    '        String src = "";',
    '        long syncTime = 0L;',
    '        try {',
    '            src = com.orhanobut.hawk.Hawk.get(com.github.tvbox.osc.util.HawkConfig.CONFIG_SYNC_SOURCE, "");',
    '            syncTime = com.orhanobut.hawk.Hawk.get(com.github.tvbox.osc.util.HawkConfig.CONFIG_SYNC_TIME, 0L);',
    '        } catch (Throwable th) {',
    '        }',
    '        if (src == null) src = "";',
    '        if (syncTime <= 0L || src.isEmpty()) {',
    '            homeSourceView.setText("台单来源：本地缓存（未同步）");',
    '        } else {',
    '            java.text.SimpleDateFormat fmt = new java.text.SimpleDateFormat("MM-dd HH:mm", java.util.Locale.getDefault());',
    '            homeSourceView.setText("台单来源：" + src + " · " + fmt.format(new java.util.Date(syncTime)));',
    '        }',
    '        homeSourceView.setVisibility(android.view.View.VISIBLE);',
    '    }',
    '    private void updateHomeNowPlayingView() {',
    '        if (homeNowPlayingView == null) return;',
    '        if (homeNowChannelName == null || homeNowChannelName.isEmpty()) {',
    '            homeNowPlayingView.setVisibility(android.view.View.GONE);',
    '            return;',
    '        }',
    '        String text = "正在播放 " + homeNowChannelName;',
    '        if (homeNowGroupName != null && !homeNowGroupName.isEmpty()) text += " " + homeNowGroupName;',
    '        homeNowPlayingView.setText(text);',
    '        homeNowPlayingView.setVisibility(android.view.View.VISIBLE);',
    '    }',
    '    private void updateHomeGroupTitleView(com.github.tvbox.osc.bean.LiveChannelGroup selected) {',
    '        if (homeGroupTitleView == null) return;',
    '        if (selected == null || selected.getGroupName() == null) {',
    '            homeGroupTitleView.setVisibility(android.view.View.GONE);',
    '            return;',
    '        }',
    '        int n = selected.getLiveChannels() == null ? 0 : selected.getLiveChannels().size();',
    '        homeGroupTitleView.setText(selected.getGroupName().trim() + " 共 " + n + " 个频道");',
    '        homeGroupTitleView.setVisibility(android.view.View.VISIBLE);',
    '    }',
    '    // HMTV v1.0.25: 点“正在播放”条继续播该台（与点网格相同的 bundle，走同一校验门）。',
    '    private void playHomeNowChannel() {',
    '        if (homeNowChannelName == null || homeNowChannelName.isEmpty() || homeNowGroupName == null || homeNowGroupName.isEmpty()) return;',
    '        long now = android.os.SystemClock.uptimeMillis();',
    '        if (now - homeLastTapMs < 500) return;',
    '        homeLastTapMs = now;',
    '        com.github.tvbox.osc.bean.LiveChannelGroup g = null;',
    '        com.github.tvbox.osc.bean.LiveChannelItem target = null;',
    '        for (com.github.tvbox.osc.bean.LiveChannelGroup cand : homeDisplayGroups) {',
    '            if (cand == null || cand.getGroupName() == null || !homeNowGroupName.equals(cand.getGroupName().trim()) || cand.getLiveChannels() == null) continue;',
    '            for (com.github.tvbox.osc.bean.LiveChannelItem item : cand.getLiveChannels()) {',
    '                if (item != null && homeNowChannelName.equals(item.getChannelName())) { g = cand; target = item; break; }',
    '            }',
    '            if (target != null) break;',
    '        }',
    '        if (g == null || target == null) return;',
    '        android.os.Bundle bundle = new android.os.Bundle();',
    '        bundle.putInt("groupIndex", g.getGroupIndex());',
    '        bundle.putInt("channelIndex", target.getChannelIndex());',
    '        bundle.putString("groupName", g.getGroupName());',
    '        bundle.putString("channelName", target.getChannelName());',
    '        bundle.putInt("liveDataVersion", com.github.tvbox.osc.api.ApiConfig.getLiveDataVersion());',
    '        jumpActivity(LivePlayActivity.class, bundle);',
    '    }',
])
t = t.replace(anchor, methods, 1)
write(p, t)
print("UserFragment: group counts + highlight + now playing + title + source")

# ---------- 9. shape_user_home.xml: 加 state_selected 项 (R4) ----------
# 现 updateHomeTabHighlight 直接设静态背景，丢了 state_focused，电视遥控焦点
# 看不见。修法：selector 最前面加 state_selected 项（选中→亮底 color_theme_40
# + 白色 2mm 边框），state_focused 保留不动；selector 先匹配先生效，选中项
# 必须排在通用聚焦/默认项前面。tab 的 setSelected 由 updateHomeTabHighlight
# 控制（步骤 8d）。不要只调 setSelected 而不动 drawable（那样什么也不显示）。
p = pathlib.Path("app/src/main/res/drawable/shape_user_home.xml")
t = read(p)
anchor = "\n".join([
    '<selector xmlns:android="http://schemas.android.com/apk/res/android">',
    '    <item android:state_focused="true" android:state_pressed="true">',
])
assert t.count(anchor) == 1, "shape_user_home selector anchor not found"
new = "\n".join([
    '<selector xmlns:android="http://schemas.android.com/apk/res/android">',
    '    <!-- HMTV v1.0.25r (R4): 选中态（分组 tab 高亮）。先匹配先生效，放最前。-->',
    '    <item android:state_selected="true">',
    '        <shape>',
    '            <corners android:radius="15mm" />',
    '            <solid android:color="?attr/color_theme_40" />',
    '            <stroke android:width="2mm" android:color="@android:color/white" />',
    '        </shape>',
    '    </item>',
    '    <item android:state_focused="true" android:state_pressed="true">',
])
t = t.replace(anchor, new, 1)
write(p, t)
print("shape_user_home: state_selected added")

# ---------- 10. item_source_tag.xml: 根改 FrameLayout + 播放中角标 (R5) ----------
# 根原来就是单个 TextView，加不了子控件。改成 FrameLayout：原 TextView 保留
# （id 不变 item_source_tag，adapter 的 getView 不用动；宽 wrap_content、
# 高 @dimen/vs_40 与原来一致）；新增角标 TextView（tag 找，不新增 R.id），
# 红底由 adapter 代码设（步骤 8e），平时 GONE。HomeActivity 的旧源切换
# adapter 也用这个布局，它只碰 item_source_tag 这个 TextView，不受影响
# （且那行已被设 GONE）。
p = pathlib.Path("app/src/main/res/layout/item_source_tag.xml")
t = read(p)
anchor = '    android:id="@+id/item_source_tag"'
assert t.count(anchor) == 1, "item_source_tag id anchor not found"
new_layout = "\n".join([
    '<?xml version="1.0" encoding="utf-8"?>',
    '<FrameLayout xmlns:android="http://schemas.android.com/apk/res/android"',
    '    android:layout_width="wrap_content"',
    '    android:layout_height="@dimen/vs_40">',
    '    <TextView',
    '        android:id="@+id/item_source_tag"',
    '        android:layout_width="match_parent"',
    '        android:layout_height="match_parent"',
    '        android:background="@drawable/shape_setting_model_focus"',
    '        android:gravity="center"',
    '        android:paddingLeft="@dimen/vs_15"',
    '        android:paddingRight="@dimen/vs_15"',
    '        android:textColor="@android:color/white"',
    '        android:textSize="@dimen/ts_22" />',
    '    <TextView',
    '        android:tag="playing_badge"',
    '        android:layout_width="wrap_content"',
    '        android:layout_height="wrap_content"',
    '        android:layout_gravity="top|end"',
    '        android:layout_marginTop="2dp"',
    '        android:layout_marginEnd="2dp"',
    '        android:paddingLeft="6dp"',
    '        android:paddingRight="6dp"',
    '        android:paddingTop="1dp"',
    '        android:paddingBottom="1dp"',
    '        android:text="播放中"',
    '        android:textColor="@android:color/white"',
    '        android:textSize="10sp"',
    '        android:visibility="gone" />',
    '</FrameLayout>',
])
p.write_text(new_layout + "\n")
print("item_source_tag: FrameLayout root + playing badge")
print("v1.0.25 patch OK")

# ================= HMTV v1.0.26 (diagnostic only, 2026-12-05) =================
# 目的: 抓 1.0.25 在用户手机上启动闪退的真实崩溃堆栈。不改任何业务行为,
# 不回退任何 1.0.25 内容, 只做两件加法:
#   1) 新文件 HmtvCrashDiag: 全局未捕获异常处理器。App.onCreate 里在已有
#      CrashHandler 之后再挂一个, 捕获到异常先把"时间/版本/机型/异常/完整堆栈"
#      覆盖写到固定名文件 HMTV-crash.txt(两份: App 专属外部目录, 无需存储权限,
#      文件管理器可见; App 内部目录, 兜底), 再原样交给前一个处理器
#      (CrashHandler -> 系统默认), 不吞崩溃、不改崩溃行为。
#   2) HomeActivity 启动后 1.5 秒检查: 若有上次崩溃记录, 弹框显示异常类名+
#      信息、前 25 行文件内容与文件路径, 请用户截图; 展示后文件保留(不删除),
#      用 Hawk 记已展示时间戳, 同一份记录只弹一次。
# 注意: 上游本来就有 CrashHandler(写 /sdcard/Download/tvbox_crash/), 是
# 上游代码不是 HMTV 补丁; 但它写公共 Download 目录, Android 11+ 无存储权限会
# 静默失败, 所以这版再写一份 App 专属目录的固定名文件, 不依赖任何权限。
# 约定与前几轮一致: 10 格 YAML 缩进; Java 代码块用 "\n".join([...]) 的单引号
# Python 字符串拼(不用三引号, 会丢缩进); 不新增 R.id; 每步 assert 锚点计数。
# Java 字符串里的换行在 Python 源码里写成双反斜杠(生成的 Java 文件里是 \n)。

# ---------- 1. 新文件: HmtvCrashDiag.java ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/util/HmtvCrashDiag.java")
assert not p.exists(), "HmtvCrashDiag.java already exists"
code = "\n".join([
    'package com.github.tvbox.osc.util;',
    '',
    'import android.content.Context;',
    'import android.os.Build;',
    '',
    'import java.io.BufferedReader;',
    'import java.io.File;',
    'import java.io.FileOutputStream;',
    'import java.io.FileReader;',
    'import java.text.SimpleDateFormat;',
    'import java.util.Date;',
    'import java.util.Locale;',
    '',
    '/**',
    ' * HMTV v1.0.26 诊断版: 启动闪退抓堆栈。只做加法, 不改任何业务行为。',
    ' * install() 在 App.onCreate 里调用, 挂为默认未捕获异常处理器; 捕获到',
    ' * 的异常先写固定名文件, 再原样交给前一个处理器(CrashHandler -> 系统默认)。',
    ' * 文件覆盖写, 永远是最新一次崩溃; 下次启动 HomeActivity 读文件弹框展示。',
    ' */',
    'public class HmtvCrashDiag implements Thread.UncaughtExceptionHandler {',
    '',
    '    public static final String FILE_NAME = "HMTV-crash.txt";',
    '    public static final String SHOWN_KEY = "hmtv_crash_diag_shown_ts";',
    '',
    '    private static volatile HmtvCrashDiag instance;',
    '    private Thread.UncaughtExceptionHandler prevHandler;',
    '    private Context appContext;',
    '',
    '    public static HmtvCrashDiag getInstance() {',
    '        if (instance == null) {',
    '            synchronized (HmtvCrashDiag.class) {',
    '                if (instance == null) instance = new HmtvCrashDiag();',
    '            }',
    '        }',
    '        return instance;',
    '    }',
    '',
    '    public void install(Context ctx) {',
    '        try {',
    '            if (ctx != null) appContext = ctx.getApplicationContext();',
    '            prevHandler = Thread.getDefaultUncaughtExceptionHandler();',
    '            Thread.setDefaultUncaughtExceptionHandler(this);',
    '        } catch (Throwable ignored) {',
    '        }',
    '    }',
    '',
    '    @Override',
    '    public void uncaughtException(Thread t, Throwable e) {',
    '        try {',
    '            writeCrashFile(t, e);',
    '        } catch (Throwable ignored) {',
    '        }',
    '        if (prevHandler != null) {',
    '            try {',
    '                prevHandler.uncaughtException(t, e);',
    '            } catch (Throwable ignored) {',
    '                android.os.Process.killProcess(android.os.Process.myPid());',
    '            }',
    '        } else {',
    '            android.os.Process.killProcess(android.os.Process.myPid());',
    '        }',
    '    }',
    '',
    '    private void writeCrashFile(Thread t, Throwable e) {',
    '        String content = buildContent(t, e);',
    '        if (content == null) return;',
    '        try {',
    '            if (appContext != null) {',
    '                File ext = appContext.getExternalFilesDir(null);',
    '                if (ext != null) writeFile(new File(ext, FILE_NAME), content);',
    '            }',
    '        } catch (Throwable ignored) {',
    '        }',
    '        try {',
    '            if (appContext != null) {',
    '                writeFile(new File(appContext.getFilesDir(), FILE_NAME), content);',
    '            }',
    '        } catch (Throwable ignored) {',
    '        }',
    '    }',
    '',
    '    private String buildContent(Thread t, Throwable e) {',
    '        try {',
    '            StringBuilder sb = new StringBuilder();',
    '            sb.append("======== HMTV 启动崩溃记录 (v1.0.26 诊断版) ========\\n");',
    '            sb.append("时间: ").append(new SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.getDefault()).format(new Date())).append("\\n");',
    '            sb.append("App版本: ").append(getAppVersion()).append(" (").append(appContext != null ? appContext.getPackageName() : "?").append(")\\n");',
    '            sb.append("Android: ").append(Build.VERSION.RELEASE).append(" (SDK ").append(Build.VERSION.SDK_INT).append(") ").append(Build.BRAND).append(" ").append(Build.MODEL).append("\\n");',
    '            sb.append("线程: ").append(t != null ? t.getName() : "unknown").append("\\n");',
    '            sb.append("异常: ").append(e != null ? e.toString() : "null").append("\\n");',
    '            sb.append("堆栈:\\n");',
    '            if (e != null) {',
    '                for (StackTraceElement el : e.getStackTrace()) {',
    '                    sb.append("  at ").append(el.toString()).append("\\n");',
    '                }',
    '                Throwable cause = e.getCause();',
    '                while (cause != null) {',
    '                    sb.append("Caused by: ").append(cause.toString()).append("\\n");',
    '                    for (StackTraceElement el : cause.getStackTrace()) {',
    '                        sb.append("  at ").append(el.toString()).append("\\n");',
    '                    }',
    '                    cause = cause.getCause();',
    '                }',
    '            }',
    '            sb.append("================================================\\n");',
    '            return sb.toString();',
    '        } catch (Throwable ignored) {',
    '            return null;',
    '        }',
    '    }',
    '',
    '    private String getAppVersion() {',
    '        try {',
    '            if (appContext != null) {',
    '                return appContext.getPackageManager().getPackageInfo(appContext.getPackageName(), 0).versionName;',
    '            }',
    '        } catch (Throwable ignored) {',
    '        }',
    '        return "?";',
    '    }',
    '',
    '    private void writeFile(File f, String content) {',
    '        try {',
    '            FileOutputStream fos = new FileOutputStream(f, false);',
    '            try {',
    '                fos.write(content.getBytes("UTF-8"));',
    '                fos.flush();',
    '            } finally {',
    '                fos.close();',
    '            }',
    '        } catch (Throwable ignored) {',
    '        }',
    '    }',
    '',
    '    public static File getCrashFile(Context ctx) {',
    '        try {',
    '            if (ctx != null) {',
    '                File ext = ctx.getExternalFilesDir(null);',
    '                if (ext != null) {',
    '                    File f = new File(ext, FILE_NAME);',
    '                    if (f.exists() && f.length() > 0) return f;',
    '                }',
    '            }',
    '        } catch (Throwable ignored) {',
    '        }',
    '        try {',
    '            if (ctx != null) {',
    '                File f = new File(ctx.getFilesDir(), FILE_NAME);',
    '                if (f.exists() && f.length() > 0) return f;',
    '            }',
    '        } catch (Throwable ignored) {',
    '        }',
    '        return null;',
    '    }',
    '',
    '    public static String readCrashHead(Context ctx, int maxLines) {',
    '        try {',
    '            File f = getCrashFile(ctx);',
    '            if (f == null) return null;',
    '            StringBuilder sb = new StringBuilder();',
    '            BufferedReader br = new BufferedReader(new FileReader(f));',
    '            try {',
    '                String line;',
    '                int n = 0;',
    '                while ((line = br.readLine()) != null && n < maxLines) {',
    '                    sb.append(line).append("\\n");',
    '                    n++;',
    '                }',
    '            } finally {',
    '                br.close();',
    '            }',
    '            return sb.toString();',
    '        } catch (Throwable ignored) {',
    '            return null;',
    '        }',
    '    }',
    '}',
])
p.write_text(code + "\n")
print("HmtvCrashDiag.java: created")

# ---------- 2. App.onCreate: 在已有 CrashHandler 之后再挂诊断处理器 ----------
# 顺序: CrashHandler.init() 先把自己设为默认处理器并记下系统默认; 我再
# install, 记下 CrashHandler 为前一个处理器。崩溃链: HmtvCrashDiag 写
# 固定名文件 -> CrashHandler 写 /sdcard/Download/tvbox_crash/ -> 系统默认。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/base/App.java")
t = read(p)
anchor = "\n".join([
    '        // 崩溃日志: 全局捕获崩溃堆栈写入 /sdcard/Download/tvbox_crash/',
    '        try {',
    '            com.github.tvbox.osc.util.CrashHandler.getInstance().init();',
    '        } catch (Throwable ignored) {',
    '        }',
])
assert t.count(anchor) == 1, "App CrashHandler init anchor not found"
hook = "\n".join([
    '',
    '        // HMTV v1.0.26 诊断版: 再挂一个崩溃记录器(只做加法)。写固定名文件到',
    '        // App 专属目录(无需存储权限), 供下次启动弹框展示; 异常原样交给前一',
    '        // 个处理器, 不改崩溃行为。',
    '        try {',
    '            com.github.tvbox.osc.util.HmtvCrashDiag.getInstance().install(this);',
    '        } catch (Throwable ignored) {',
    '        }',
])
t = t.replace(anchor, anchor + hook, 1)
write(p, t)
print("App.onCreate: HmtvCrashDiag installed")

# ---------- 3. HomeActivity: 下次启动弹框展示上次崩溃记录 ----------
# 放在 init() 尾部 initData() 之后, 延时 1.5 秒(等首页起来; 若已自动进直播,
# 对话框挂在 HomeActivity 窗口上, 按返回回首页时可见)。只读展示, 不删文件;
# 同一份记录(Hawk 记文件 lastModified)只弹一次。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = read(p)
anchor = "\n".join([
    '        initData();',
    '    }',
    '',
    '    // takagen99: Added to allow read string',
])
assert t.count(anchor) == 1, "HomeActivity init() tail anchor not found"
hook = "\n".join([
    '        initData();',
    '        // HMTV v1.0.26 诊断版: 下次启动若有上次崩溃记录, 弹框展示(只读, 不删文件)。',
    '        mHandler.postDelayed(new Runnable() {',
    '            @Override',
    '            public void run() {',
    '                showHmtvCrashDiagIfAny();',
    '            }',
    '        }, 1500);',
    '    }',
    '',
    '    // takagen99: Added to allow read string',
])
t = t.replace(anchor, hook, 1)
anchor2 = '    private void initView() {'
assert t.count(anchor2) == 1, "HomeActivity initView anchor not found"
method = "\n".join([
    '    // HMTV v1.0.26 诊断版: 上次启动闪退过, 弹框展示崩溃记录(只读展示, 文件保留)。',
    '    private void showHmtvCrashDiagIfAny() {',
    '        try {',
    '            java.io.File f = com.github.tvbox.osc.util.HmtvCrashDiag.getCrashFile(this);',
    '            if (f == null) return;',
    '            long ts = f.lastModified();',
    '            long shown = Hawk.get(com.github.tvbox.osc.util.HmtvCrashDiag.SHOWN_KEY, 0L);',
    '            if (shown == ts) return;',
    '            String head = com.github.tvbox.osc.util.HmtvCrashDiag.readCrashHead(this, 25);',
    '            if (head == null || head.length() == 0) return;',
    '            if (isFinishing() || isDestroyed()) return;',
    '            Hawk.put(com.github.tvbox.osc.util.HmtvCrashDiag.SHOWN_KEY, ts);',
    '            String msg = "上次启动时 App 闪退了, 崩溃信息如下, 请截图发给开发者:\\n\\n" + head + "\\n文件位置:\\n" + f.getAbsolutePath() + "\\n(文件已保留, 不会自动删除; 若再次闪退会覆盖为最新记录)";',
    '            new android.app.AlertDialog.Builder(this)',
    '                    .setTitle("HMTV 启动崩溃记录")',
    '                    .setMessage(msg)',
    '                    .setPositiveButton("知道了", new android.content.DialogInterface.OnClickListener() {',
    '                        @Override',
    '                        public void onClick(android.content.DialogInterface dialog, int which) {',
    '                            dialog.dismiss();',
    '                        }',
    '                    })',
    '                    .setCancelable(true)',
    '                    .show();',
    '        } catch (Throwable ignored) {',
    '        }',
    '    }',
    '',
])
t = t.replace(anchor2, method + anchor2, 1)
write(p, t)
print("HomeActivity: crash dialog hooked")
print("v1.0.26 patch OK")

# ================= HMTV v1.0.27 (fix, 2026-12-05) =================
# 修用户在 1.0.25/1.0.26 上截图+录屏实证的 4 个 bug, 只修这 4 个, 不加
# 功能, 不动台单/配置, 保留 1.0.26 的诊断代码(HmtvCrashDiag + 弹框)。
#   1) P0 点“手动刷新源”就退出: 原地重拉, 不再 CLEAR_TASK 重启 Activity。
#      刷新源退出不是 Java 未捕获异常(诊断没抓到并弹框), 是重启本身清掉任务。
#   2) P1 分组标题压住第一行台: 标题 GONE->VISIBLE 时强制父布局重算。
#   3) P1 转屏后竖屏布局坏掉: 直播页加 onConfigurationChanged 重算视频与列表。
#   4) P1 直播列表台名截断: 列表加宽 + 字改小, 保证全称看得见。
# 约定与前几轮一致: 10 格 YAML 缩进; Java 用 "\n".join([...]) 单引号拼;
# 不新增 R.id; 每步 assert 锚点计数; 全限定类名已在上游源码核对。

# ---------- 1a. HomeActivity: 手动刷新标记字段 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = "    boolean useCacheConfig = true;"
assert t.count(old) == 1, "HomeActivity useCacheConfig field not found"
new = "\n".join([
    "    boolean useCacheConfig = true;",
    "    // HMTV v1.0.27: 手动刷新源改为原地重拉, 不再重启 Activity(CLEAR_TASK 会清掉",
    "    // 任务导致退到桌面)。homeManualRefresh 标记本次加载是手动刷新, 完成后留在",
    "    // 首页、不自动进直播; homeRefreshLastTapMs 防连续点按。",
    "    boolean homeManualRefresh = false;",
    "    long homeRefreshLastTapMs = 0L;",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: manual refresh fields")

# ---------- 1b. HomeActivity: 刷新按钮改原地重拉 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = "\n".join([
    "                // 手动刷新源：强制重新拉取配置（不用缓存），重进首页",
    "                android.content.Intent intent = new android.content.Intent(HomeActivity.this, HomeActivity.class);",
    "                intent.setFlags(android.content.Intent.FLAG_ACTIVITY_CLEAR_TASK | android.content.Intent.FLAG_ACTIVITY_NEW_TASK);",
    "                android.os.Bundle bundle = new android.os.Bundle();",
    "                bundle.putBoolean(\"useCache\", false);",
    "                intent.putExtras(bundle);",
    "                HomeActivity.this.startActivity(intent);",
])
assert t.count(old) == 1, "HomeActivity refresh CLEAR_TASK block not found"
new = "\n".join([
    "                // HMTV v1.0.27: 原地重拉, 不重启 Activity。useCache=false 强制重拉",
    "                // 当前主页配置 + 台单, 走既有 initData/loadConfig 流程; 加载完成",
    "                // 后留在首页(见 homeManualRefresh 分支), 不自动进直播。",
    "                try {",
    "                    long homeRefreshNow = android.os.SystemClock.uptimeMillis();",
    "                    if (homeRefreshNow - homeRefreshLastTapMs < 1000) return;",
    "                    homeRefreshLastTapMs = homeRefreshNow;",
    "                    homeManualRefresh = true;",
    "                    useCacheConfig = false;",
    "                    dataInitOk = false;",
    "                    initData();",
    "                } catch (Throwable th) {",
    "                    homeManualRefresh = false;",
    "                    useCacheConfig = true;",
    "                    try { android.widget.Toast.makeText(HomeActivity.this, \"刷新失败，请稍后重试\", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}",
    "                }",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: refresh button in-place reload")

# ---------- 1c. HomeActivity: 手动刷新完成后留在首页 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = "\n".join([
    "            if (Hawk.get(HawkConfig.HOME_DEFAULT_SHOW, true)) {",
    "                jumpActivity(LivePlayActivity.class);",
])
assert t.count(old) == 1, "HomeActivity auto-enter live anchor not found"
new = "\n".join([
    "            // HMTV v1.0.27: 手动刷新完成后留在首页, 不自动进直播(刷新前用户就在首页)。",
    "            // RefreshEvent 已在上面发出, 网格与来源/同步时间随之更新。",
    "            if (homeManualRefresh) {",
    "                homeManualRefresh = false;",
    "                useCacheConfig = true;",
    "                boolean homeRefreshOk = com.github.tvbox.osc.api.ApiConfig.getConfigLoadOk();",
    "                try { android.widget.Toast.makeText(HomeActivity.this, homeRefreshOk ? \"已刷新\" : \"刷新失败，请稍后重试\", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}",
    "                return;",
    "            }",
    "            if (Hawk.get(HawkConfig.HOME_DEFAULT_SHOW, true)) {",
    "                jumpActivity(LivePlayActivity.class);",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: manual refresh stays on home")

# ---------- 2a. UserFragment: 标题加下边距 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = p.read_text()
old = "                tp.topMargin = homeDp(8);"
assert t.count(old) == 1, "UserFragment title topMargin not found"
new = "\n".join([
    "                tp.topMargin = homeDp(8);",
    "                tp.bottomMargin = homeDp(8);",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("UserFragment: title bottom margin")

# ---------- 2b. UserFragment: 标题可见时强制父布局重算 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = p.read_text()
old = "        homeGroupTitleView.setVisibility(android.view.View.VISIBLE);"
assert t.count(old) == 1, "UserFragment title setVisible not found"
new = "\n".join([
    "        homeGroupTitleView.setVisibility(android.view.View.VISIBLE);",
    "        // HMTV v1.0.27: 标题由 GONE 变 VISIBLE 时强制父布局重算, 保证网格被顶下去。",
    "        // 只靠 visibility 变化时父布局可能不重算(切组后标题盖住第一行), 这里立即",
    "        // 重算一次, 再下一帧补一次, 切组与横竖屏切换后都不重叠。",
    "        try {",
    "            android.view.View homeTitleParent = (android.view.View) homeGroupTitleView.getParent();",
    "            if (homeTitleParent != null) {",
    "                homeTitleParent.requestLayout();",
    "                final android.view.View homeTitleParentView = homeTitleParent;",
    "                homeTitleParent.post(new Runnable() {",
    "                    @Override",
    "                    public void run() {",
    "                        try { homeTitleParentView.requestLayout(); } catch (Throwable ignored) {}",
    "                    }",
    "                });",
    "            }",
    "        } catch (Throwable ignored) {}",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("UserFragment: title force relayout")

# ---------- 3. LivePlayActivity: 转屏时重算视频与列表 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = p.read_text()
old = "\n".join([
    "    @Override",
    "    protected void onResume() {",
    "        super.onResume();",
    "        if (mVideoView != null) {",
    "            mVideoView.resume();",
    "        }",
    "    }",
])
assert t.count(old) == 1, "LivePlayActivity onResume anchor not found"
new = "\n".join([
    "    @Override",
    "    protected void onResume() {",
    "        super.onResume();",
    "        if (mVideoView != null) {",
    "            mVideoView.resume();",
    "        }",
    "    }",
    "",
    "    // HMTV v1.0.27: 转屏时重算视频与列表尺寸。直播页 sensor 方向且 configChanges",
    "    // 自己处理、又没有 onConfigurationChanged, 转屏后视频 surface 与列表都还是",
    "    // 旧方向的尺寸(竖屏变小窗、列表变细缝, 转回去斜着转半天)。这里强制视频按新",
    "    // 窗口重算, 再复用已有的 mUpdateLayout(255ms 后重算列表)把 SurfaceView 拉回来。",
    "    @Override",
    "    public void onConfigurationChanged(android.content.res.Configuration newConfig) {",
    "        super.onConfigurationChanged(newConfig);",
    "        try {",
    "            if (mVideoView != null) {",
    "                android.view.ViewGroup.LayoutParams homeVideoLp = mVideoView.getLayoutParams();",
    "                if (homeVideoLp != null) {",
    "                    homeVideoLp.width = android.view.ViewGroup.LayoutParams.MATCH_PARENT;",
    "                    homeVideoLp.height = android.view.ViewGroup.LayoutParams.MATCH_PARENT;",
    "                    mVideoView.setLayoutParams(homeVideoLp);",
    "                }",
    "                mVideoView.requestLayout();",
    "            }",
    "            android.view.View homeRootView = findViewById(android.R.id.content);",
    "            if (homeRootView != null) homeRootView.requestLayout();",
    "            mHandler.postDelayed(mUpdateLayout, 255);",
    "        } catch (Throwable ignored) {",
    "        }",
    "    }",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("LivePlayActivity: onConfigurationChanged relayout")

# ---------- 4a. 直播列表加宽(频道网格 vs_340 -> vs_480) ----------
p = pathlib.Path("app/src/main/res/layout/activity_live_play.xml")
t = p.read_text()
old = '            android:layout_width="@dimen/vs_340"'
assert t.count(old) == 1, "live channel grid width not found"
new = '            android:layout_width="@dimen/vs_480"'
t = t.replace(old, new, 1)
p.write_text(t)
print("activity_live_play: channel grid vs_340 -> vs_480")

# ---------- 4b. 直播列表字改小、序号栏收窄 ----------
p = pathlib.Path("app/src/main/res/layout/item_live_channel.xml")
t = p.read_text()
old = '        android:layout_width="60mm"'
assert t.count(old) == 1, "live channel num width not found"
t = t.replace(old, '        android:layout_width="40mm"', 1)
old = '        android:textSize="24mm"'
assert t.count(old) == 1, "live channel num textSize not found"
t = t.replace(old, '        android:textSize="16mm"', 1)
old = '        android:textSize="22mm"'
assert t.count(old) == 1, "live channel name textSize not found"
t = t.replace(old, '        android:textSize="15mm"', 1)
p.write_text(t)
print("item_live_channel: num 60mm/24mm -> 40mm/16mm, name 22mm -> 15mm")
print("v1.0.27 patch OK")
# ================= HMTV v1.0.28 (fix, 2026-12-05) =================
#   1) P0 1.0.27 回归: 点“手动刷新源”后首页全黑/全空, 一直不恢复。
#      原地重拉走 initData() 会调 showLoading(), 把 LoadingCallback
#      盖到内容区上; 盖子要靠 getSort 的 observer 调 showSuccess()
#      才拿掉, 一旦 observer 被 skipNextUpdate 吃掉就一直盖着。
#      修法: homeManualRefresh 分支里显式调 showSuccess(), 成功
#      失败都走得到(失败回调也把 dataInitOk/jarInitOk 置 true 再调
#      initData())。原地重拉本身不动, 不改回 CLEAR_TASK 重启。
#      1.0.27 的标题/转屏/列表三项修复与 1.0.26 诊断代码均不动。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = "\n".join([
    "            if (homeManualRefresh) {",
    "                homeManualRefresh = false;",
    "                useCacheConfig = true;",
    "                boolean homeRefreshOk = com.github.tvbox.osc.api.ApiConfig.getConfigLoadOk();",
])
assert t.count(old) == 1, "HomeActivity homeManualRefresh branch not found"
new = "\n".join([
    "            if (homeManualRefresh) {",
    "                homeManualRefresh = false;",
    "                useCacheConfig = true;",
    "                boolean homeRefreshOk = com.github.tvbox.osc.api.ApiConfig.getConfigLoadOk();",
    "                // HMTV v1.0.28: 显式拿掉 LoadingCallback 盖子。原地重拉走 initData()",
    "                // 会调 showLoading(), 盖子要靠 getSort 的 observer 调 showSuccess()",
    "                // 才拿掉; 一旦 observer 被 skipNextUpdate 吃掉, 盖子一直盖着, 首页",
    "                // 全黑/全空。这里直接调, 成功失败都走得到, showSuccess() 幂等,",
    "                // observer 万一也触发了再调一次无害。",
    "                try { showSuccess(); } catch (Throwable ignored) {}",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: manual refresh showSuccess (v1.0.28)")
print("v1.0.28 patch OK")
# ================= HMTV v1.0.29 (layout align + prune, 2026-12-05) =================
#   样稿: ts-spaces/hmtv-shou-ye-yang-gao/audits/latest/screenshot.png (1440x900 深色,
#   已定版式)。实机 1.0.27 有 6 处走样(拼图 hmtv-duibi-2026-12-05.png)。
#   本节只动首页版式 + 阉割非直播入口 + 底部提示行 + 设置页重建（D）; 不动直播播放/收藏,
#   不动 1.0.26 诊断、1.0.27 标题/转屏/列表、1.0.28 showSuccess; 不改台单与配置。
#   A1 刷新 pill 改内容宽 + 右侧同步时间 (HomeActivity.java)
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = "\n".join([
    "    boolean homeManualRefresh = false;",
    "    long homeRefreshLastTapMs = 0L;",
])
assert t.count(old) == 1, "HomeActivity refresh fields not found"
new = "\n".join([
    "    boolean homeManualRefresh = false;",
    "    long homeRefreshLastTapMs = 0L;",
    "    private android.widget.TextView homeTopSyncView = null;",
    "    // HMTV v1.0.29: 顶栏同步时间(与 UserFragment.updateHomeSourceView 同一 Hawk 记录)。",
    "    private void updateHomeTopSyncView() {",
    "        if (homeTopSyncView == null) return;",
    "        String homeSyncSrc = \"\";",
    "        long homeSyncTime = 0L;",
    "        try {",
    "            homeSyncSrc = com.orhanobut.hawk.Hawk.get(com.github.tvbox.osc.util.HawkConfig.CONFIG_SYNC_SOURCE, \"\");",
    "            homeSyncTime = com.orhanobut.hawk.Hawk.get(com.github.tvbox.osc.util.HawkConfig.CONFIG_SYNC_TIME, 0L);",
    "        } catch (Throwable th) { }",
    "        if (homeSyncSrc == null) homeSyncSrc = \"\";",
    "        if (homeSyncTime > 0L) {",
    "            java.text.SimpleDateFormat homeSyncFmt = new java.text.SimpleDateFormat(\"HH:mm\", java.util.Locale.getDefault());",
    "            homeTopSyncView.setText(\"本地缓存 · 上次同步 \" + homeSyncFmt.format(new java.util.Date(homeSyncTime)));",
    "        } else {",
    "            homeTopSyncView.setText(\"本地缓存 · 未同步\");",
    "        }",
    "    }",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: homeTopSyncView field+method (v1.0.29 A1)")
# A1-2: 刷新行改横向 LinearLayout(占 mGridViewSource 的位置, LayoutParams 不动);
# 按钮 WRAP_CONTENT(红色背景/圆角/文字不动) + 右侧 14sp 灰字同步时间, tag 去重。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = "\n".join([
    "        android.view.ViewGroup homeRefreshParent = (android.view.ViewGroup) mGridViewSource.getParent();",
    "        if (homeRefreshParent != null) {",
    "            android.view.ViewGroup.LayoutParams homeRefreshLp = mGridViewSource.getLayoutParams();",
    "            if (homeRefreshLp instanceof androidx.constraintlayout.widget.ConstraintLayout.LayoutParams) {",
    "                homeRefreshLp = new androidx.constraintlayout.widget.ConstraintLayout.LayoutParams((androidx.constraintlayout.widget.ConstraintLayout.LayoutParams) homeRefreshLp);",
    "            }",
    "            homeRefreshParent.addView(homeRefreshBtn, homeRefreshParent.indexOfChild(mGridViewSource), homeRefreshLp);",
    "        }",
])
assert t.count(old) == 1, "HomeActivity refresh button insert not found"
new = "\n".join([
    "        android.view.ViewGroup homeRefreshParent = (android.view.ViewGroup) mGridViewSource.getParent();",
    "        if (homeRefreshParent != null) {",
    "            android.view.ViewGroup.LayoutParams homeRefreshLp = mGridViewSource.getLayoutParams();",
    "            if (homeRefreshLp instanceof androidx.constraintlayout.widget.ConstraintLayout.LayoutParams) {",
    "                homeRefreshLp = new androidx.constraintlayout.widget.ConstraintLayout.LayoutParams((androidx.constraintlayout.widget.ConstraintLayout.LayoutParams) homeRefreshLp);",
    "            }",
    "            android.view.View homeTopBarOld = homeRefreshParent.findViewWithTag(\"home_top_bar\");",
    "            if (homeTopBarOld == null) {",
    "                android.widget.LinearLayout homeTopBar = new android.widget.LinearLayout(this.mContext);",
    "                homeTopBar.setTag(\"home_top_bar\");",
    "                homeTopBar.setOrientation(android.widget.LinearLayout.HORIZONTAL);",
    "                homeTopBar.setGravity(android.view.Gravity.CENTER_VERTICAL);",
    "                android.widget.LinearLayout.LayoutParams homeTopBtnLp = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.WRAP_CONTENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);",
    "                homeTopBar.addView(homeRefreshBtn, homeTopBtnLp);",
    "                homeTopSyncView = new android.widget.TextView(this.mContext);",
    "                homeTopSyncView.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 14);",
    "                homeTopSyncView.setTextColor(getResources().getColor(R.color.color_FFFFFF_70));",
    "                homeTopSyncView.setGravity(android.view.Gravity.CENTER_VERTICAL);",
    "                android.widget.LinearLayout.LayoutParams homeTopSyncLp = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.WRAP_CONTENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);",
    "                homeTopSyncLp.setMarginStart(AutoSizeUtils.dp2px(this.mContext, 16.0f));",
    "                homeTopBar.addView(homeTopSyncView, homeTopSyncLp);",
    "                homeRefreshParent.addView(homeTopBar, homeRefreshParent.indexOfChild(mGridViewSource), homeRefreshLp);",
    "                updateHomeTopSyncView();",
    "            }",
    "        }",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: refresh top bar row (v1.0.29 A1)")
# A1-3: 手动刷新分支 Toast 后刷新顶栏同步时间(1.0.28 已在 Toast 前插 showSuccess, 锚点用 Toast 行)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = '                try { android.widget.Toast.makeText(HomeActivity.this, homeRefreshOk ? "已刷新" : "刷新失败，请稍后重试", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}'
assert t.count(old) == 1, "HomeActivity manual refresh Toast not found"
new = old + "\n                updateHomeTopSyncView();"
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: updateHomeTopSyncView after manual refresh Toast (v1.0.29 A1)")
# A1-4: sortResult observer 里 showSuccess() 后刷新顶栏同步时间。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = "\n".join([
    "                showSuccess();",
    "                if (absXml != null && absXml.classes != null && absXml.classes.sortList != null) {",
])
assert t.count(old) == 1, "HomeActivity sortResult observer not found"
new = "\n".join([
    "                showSuccess();",
    "                updateHomeTopSyncView();",
    "                if (absXml != null && absXml.classes != null && absXml.classes.sortList != null) {",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: updateHomeTopSyncView in sortResult observer (v1.0.29 A1)")
# A2 正在播放改回带框横条、放分组下方 (UserFragment.java: 插入位置 + 背景 + 红点)
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = p.read_text()
old = "                root.addView(homeNowPlayingView, root.indexOfChild(homeTabScroll), np);"
assert t.count(old) == 1, "homeNowPlayingView insert not found"
t = t.replace(old, "                root.addView(homeNowPlayingView, root.indexOfChild(homeTabScroll) + 1, np);", 1)
old = "\n".join([
    "                homeNowPlayingView.setTextColor(getResources().getColor(R.color.color_FFFFFF));",
    "                homeNowPlayingView.setVisibility(android.view.View.GONE);",
])
assert t.count(old) == 1, "homeNowPlayingView creation not found"
new = "\n".join([
    "                homeNowPlayingView.setTextColor(getResources().getColor(R.color.color_FFFFFF));",
    "                android.graphics.drawable.GradientDrawable homeNowBg = new android.graphics.drawable.GradientDrawable();",
    "                homeNowBg.setColor(0xFF1D1D21);",
    "                homeNowBg.setStroke(homeDp(1), 0xFF2B2B31);",
    "                homeNowBg.setCornerRadius(homeDp(8));",
    "                homeNowPlayingView.setBackground(homeNowBg);",
    "                homeNowPlayingView.setVisibility(android.view.View.GONE);",
])
t = t.replace(old, new, 1)
old = "\n".join([
    '        String text = "正在播放 " + homeNowChannelName;',
    '        if (homeNowGroupName != null && !homeNowGroupName.isEmpty()) text += " " + homeNowGroupName;',
    "        homeNowPlayingView.setText(text);",
])
assert t.count(old) == 1, "updateHomeNowPlayingView text not found"
new = "\n".join([
    '        String text = "● 正在播放 " + homeNowChannelName;',
    '        if (homeNowGroupName != null && !homeNowGroupName.isEmpty()) text += " " + homeNowGroupName;',
    "        android.text.SpannableStringBuilder homeNowSb = new android.text.SpannableStringBuilder(text);",
    "        homeNowSb.setSpan(new android.text.style.ForegroundColorSpan(getResources().getColor(R.color.color_theme)), 0, 1, android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);",
    "        homeNowPlayingView.setText(homeNowSb);",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("UserFragment: now playing framed bar below groups + red dot (v1.0.29 A2)")
# A3 分组改回一行 4 张两行卡片, 横屏 1 行 4 张、竖屏 2x2 (UserFragment.java: 字段)
# homeTabScroll 改成 GridLayout(容器本身, tag 沿用 home_group_bar); homeTabRow 字段
# 删除, 其引用点全部改到 homeTabScroll。标题字段类型改 LinearLayout(见 A4), 来源行
# 字段删除、改放提示行(见 C)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = p.read_text()
old = "\n".join([
    "    private android.widget.HorizontalScrollView homeTabScroll;",
    "    private android.widget.LinearLayout homeTabRow;",
])
assert t.count(old) == 1, "homeTab fields not found"
new = "\n".join([
    "    private android.widget.GridLayout homeTabScroll;",
])
t = t.replace(old, new, 1)
old = "\n".join([
    "    private android.widget.TextView homeNowPlayingView = null;",
    "    private android.widget.TextView homeGroupTitleView = null;",
    "    private android.widget.TextView homeSourceView = null;",
])
assert t.count(old) == 1, "home title/source fields not found"
new = "\n".join([
    "    private android.widget.TextView homeNowPlayingView = null;",
    "    private android.widget.LinearLayout homeGroupTitleView = null;",
    "    private android.widget.TextView homeGroupTitleNameView = null;",
    "    private android.widget.TextView homeGroupTitleCountView = null;",
    "    private android.widget.TextView homeHintView = null;",
])
t = t.replace(old, new, 1)
# A3-2: 样稿 canonical 频道顺序(静态表, App 端排序用, 不改台单文件)。
old = '    private static final java.util.List<String> HOME_GROUP_ORDER = java.util.Arrays.asList("香港", "澳门", "台湾", "国内");'
assert t.count(old) == 1, "HOME_GROUP_ORDER not found"
new = old + "\n" + "\n".join([
    "    // HMTV v1.0.29: 样稿 canonical 频道顺序(App 端排序用, 不改台单文件)。",
    "    private static final java.util.Map<String, java.util.List<String>> HOME_CHANNEL_ORDER = new java.util.HashMap<String, java.util.List<String>>() {{",
    '        put("香港", java.util.Arrays.asList("HOY TV", "HOY资讯台", "NOW新闻台", "TVB Plus", "TVB1", "TVB亚洲武侠", "TVB娱乐新闻台", "TVB星河", "ViuTV", "凤凰卫视中文台", "凤凰卫视资讯台", "明珠台", "有線新聞台", "港台電視31", "港台電視32", "無綫新聞台", "翡翠台", "龙华电影"));',
    '        put("澳门", java.util.Arrays.asList("Lotus TV", "澳視澳門", "澳視衛星"));',
    '        put("台湾", java.util.Arrays.asList("TVBS-Asia", "民視新聞", "台視新聞", "東森超視", "東森美洲", "中旺電視", "客家電視台", "原住民族電視台", "TVBS新聞", "三立新聞", "東森新聞", "中視新聞", "華視綜合台", "華視新聞資訊台", "TVBS新聞台", "東森新聞美洲台", "東森財經新聞台", "寰宇新聞台", "非凡新聞台", "中天新聞台"));',
    '        put("国内", java.util.Arrays.asList("CCTV-1 综合", "CCTV-2 财经", "CCTV-3 综艺", "CCTV-4 中文国际", "CCTV-5 体育", "CCTV-5+ 体育赛事", "CCTV-6 电影", "CCTV-7 国防军事", "CCTV-8 电视剧", "CCTV-9 纪录", "CCTV-10 科教", "CCTV-11 戏曲", "CCTV-12 社会与法", "CCTV-13 新闻", "CCTV-14 少儿", "CCTV-15 音乐", "CCTV-16 奥林匹克", "CCTV-17 农业农村", "东方卫视", "北京卫视", "安徽卫视", "山东卫视", "广东卫视", "江苏卫视", "河北卫视", "河南卫视", "浙江卫视", "浙江卫视国际频道", "湖南卫视", "湖南卫视国际频道"));',
    "    }};",
])
t = t.replace(old, new, 1)
# A3-3: 辅助方法 —— 分组列数(横 4 / 竖 2)与 canonical 下标(不在表里放最后)。
old = "\n".join([
    "    private int homeDp(int dp) {",
    "        return (int) (dp * getResources().getDisplayMetrics().density + 0.5f);",
    "    }",
])
assert t.count(old) == 1, "homeDp not found"
new = old + "\n" + "\n".join([
    "    // HMTV v1.0.29: 分组卡片列数 —— 横屏 4 张一行, 竖屏 2x2。",
    "    private int homeGroupGridColumns() {",
    "        try {",
    "            if (getResources().getConfiguration().orientation == android.content.res.Configuration.ORIENTATION_PORTRAIT) return 2;",
    "        } catch (Throwable th) {",
    "        }",
    "        return 4;",
    "    }",
    "    // HMTV v1.0.29: 样稿 canonical 顺序下标; 不在表里放最后(稳定排序保原相对顺序)。",
    "    private static int homeOrderIndex(java.util.List<String> order, com.github.tvbox.osc.bean.LiveChannelItem item) {",
    "        if (item == null || item.getChannelName() == null) return Integer.MAX_VALUE;",
    "        int i = order.indexOf(item.getChannelName().trim());",
    "        return i >= 0 ? i : Integer.MAX_VALUE;",
    "    }",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("UserFragment: group GridLayout fields + canonical order + helpers (v1.0.29 A3/A5)")
# A3-4: tab bar 创建改 GridLayout(复用分支只改列数, 不重建卡片)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = p.read_text()
old = "\n".join([
    '            android.view.View existingBar = root.findViewWithTag("home_group_bar");',
    "            if (existingBar instanceof android.widget.HorizontalScrollView) {",
    "                homeTabScroll = (android.widget.HorizontalScrollView) existingBar;",
    "                if (homeTabScroll.getChildCount() > 0 && homeTabScroll.getChildAt(0) instanceof android.widget.LinearLayout) {",
    "                    homeTabRow = (android.widget.LinearLayout) homeTabScroll.getChildAt(0);",
    "                }",
    "            } else {",
    "                homeTabScroll = new android.widget.HorizontalScrollView(mContext);",
    '                homeTabScroll.setTag("home_group_bar");',
    "                homeTabScroll.setHorizontalScrollBarEnabled(false);",
    "                homeTabRow = new android.widget.LinearLayout(mContext);",
    "                homeTabRow.setOrientation(android.widget.LinearLayout.HORIZONTAL);",
    "                homeTabScroll.addView(homeTabRow, new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.WRAP_CONTENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT));",
    "                android.widget.LinearLayout.LayoutParams rp = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.MATCH_PARENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);",
    "                rp.topMargin = homeDp(10);",
    "                rp.bottomMargin = homeDp(4);",
    "                root.addView(homeTabScroll, root.indexOfChild(tvHotListForGrid), rp);",
    "            }",
])
assert t.count(old) == 1, "home group bar creation not found"
new = "\n".join([
    '            android.view.View existingBar = root.findViewWithTag("home_group_bar");',
    "            if (existingBar instanceof android.widget.GridLayout) {",
    "                homeTabScroll = (android.widget.GridLayout) existingBar;",
    "                homeTabScroll.setColumnCount(homeGroupGridColumns());",
    "            } else {",
    "                homeTabScroll = new android.widget.GridLayout(mContext);",
    '                homeTabScroll.setTag("home_group_bar");',
    "                homeTabScroll.setColumnCount(homeGroupGridColumns());",
    "                android.widget.LinearLayout.LayoutParams rp = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.MATCH_PARENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);",
    "                rp.topMargin = homeDp(10);",
    "                rp.bottomMargin = homeDp(4);",
    "                root.addView(homeTabScroll, root.indexOfChild(tvHotListForGrid), rp);",
    "            }",
])
t = t.replace(old, new, 1)
# A3-5: 转屏同步改分组列数(卡片不重建, 只改列数重排)。
old = "\n".join([
    "    public void onConfigurationChanged(android.content.res.Configuration newConfig) {",
    "        super.onConfigurationChanged(newConfig);",
    "        applyHomeGridSpanCount();",
    "    }",
])
assert t.count(old) == 1, "onConfigurationChanged not found"
new = "\n".join([
    "    public void onConfigurationChanged(android.content.res.Configuration newConfig) {",
    "        super.onConfigurationChanged(newConfig);",
    "        applyHomeGridSpanCount();",
    "        // HMTV v1.0.29: 转屏同步改分组列数(横 4 / 竖 2), 卡片不重建, 只改列数重排。",
    "        if (homeTabScroll != null) {",
    "            homeTabScroll.setColumnCount(homeGroupGridColumns());",
    "            homeTabScroll.requestLayout();",
    "        }",
    "    }",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("UserFragment: group bar GridLayout + rotation columns (v1.0.29 A3)")
# A3-6: buildHomeGroupTabs 改两行卡片(组名 18sp + 计数 12sp, 等宽 weight 1f)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = p.read_text()
old = "\n".join([
    "    private void buildHomeGroupTabs() {",
    "        if (homeTabRow == null) return;",
])
assert t.count(old) == 1, "buildHomeGroupTabs guard not found"
new = "\n".join([
    "    private void buildHomeGroupTabs() {",
    "        if (homeTabScroll == null) return;",
])
t = t.replace(old, new, 1)
old = "        if (sig.equals(homeTabSignature) && homeTabRow.getChildCount() > 0) return;"
assert t.count(old) == 1, "buildHomeGroupTabs signature guard not found"
t = t.replace(old, "        if (sig.equals(homeTabSignature) && homeTabScroll.getChildCount() > 0) return;", 1)
old = "\n".join([
    "        homeTabRow.removeAllViews();",
    "        for (com.github.tvbox.osc.bean.LiveChannelGroup g : homeDisplayGroups) {",
    "            if (g == null || g.getGroupName() == null) continue;",
    "            final String name = g.getGroupName().trim();",
    "            int count = g.getLiveChannels() == null ? 0 : g.getLiveChannels().size();",
    "            android.widget.TextView tab = new android.widget.TextView(mContext);",
    '            tab.setText(name + " " + count);',
    "            tab.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 18);",
    "            tab.setGravity(android.view.Gravity.CENTER);",
    "            tab.setPadding(homeDp(12), homeDp(8), homeDp(12), homeDp(8));",
    "            tab.setBackgroundResource(R.drawable.shape_user_home);",
    "            tab.setClickable(true);",
    "            tab.setFocusable(true);",
    "            tab.setFocusableInTouchMode(false);",
    "            tab.setTag(name);",
    "            tab.setOnClickListener(new android.view.View.OnClickListener() {",
    "                @Override",
    "                public void onClick(android.view.View v) {",
    "                    selectHomeGroup(name);",
    "                }",
    "            });",
    "            android.widget.LinearLayout.LayoutParams lp = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.WRAP_CONTENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);",
    "            lp.setMargins(homeDp(6), 0, homeDp(6), 0);",
    "            homeTabRow.addView(tab, lp);",
    "        }",
    "    }",
])
assert t.count(old) == 1, "buildHomeGroupTabs loop not found"
new = "\n".join([
    "        homeTabScroll.removeAllViews();",
    "        for (com.github.tvbox.osc.bean.LiveChannelGroup g : homeDisplayGroups) {",
    "            if (g == null || g.getGroupName() == null) continue;",
    "            final String name = g.getGroupName().trim();",
    "            int count = g.getLiveChannels() == null ? 0 : g.getLiveChannels().size();",
    "            android.widget.LinearLayout card = new android.widget.LinearLayout(mContext);",
    "            card.setOrientation(android.widget.LinearLayout.VERTICAL);",
    "            card.setGravity(android.view.Gravity.CENTER);",
    "            card.setPadding(homeDp(12), homeDp(10), homeDp(12), homeDp(10));",
    "            card.setBackgroundResource(R.drawable.shape_user_home);",
    "            card.setClickable(true);",
    "            card.setFocusable(true);",
    "            card.setFocusableInTouchMode(false);",
    "            card.setTag(name);",
    "            card.setOnClickListener(new android.view.View.OnClickListener() {",
    "                @Override",
    "                public void onClick(android.view.View v) {",
    "                    selectHomeGroup(name);",
    "                }",
    "            });",
    "            android.widget.TextView cardName = new android.widget.TextView(mContext);",
    "            cardName.setText(name);",
    "            cardName.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 18);",
    "            cardName.setGravity(android.view.Gravity.CENTER);",
    "            card.addView(cardName, new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.WRAP_CONTENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT));",
    "            android.widget.TextView cardCount = new android.widget.TextView(mContext);",
    '            cardCount.setText(count + " 个频道");',
    "            cardCount.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 12);",
    "            cardCount.setGravity(android.view.Gravity.CENTER);",
    "            cardCount.setTextColor(getResources().getColor(R.color.color_FFFFFF_70));",
    "            card.addView(cardCount, new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.WRAP_CONTENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT));",
    "            android.widget.GridLayout.LayoutParams lp = new android.widget.GridLayout.LayoutParams();",
    "            lp.columnSpec = android.widget.GridLayout.spec(android.widget.GridLayout.UNDEFINED, 1f);",
    "            lp.width = 0;",
    "            lp.setGravity(android.view.Gravity.FILL_HORIZONTAL);",
    "            lp.setMargins(homeDp(6), homeDp(6), homeDp(6), homeDp(6));",
    "            homeTabScroll.addView(card, lp);",
    "        }",
    "    }",
])
t = t.replace(old, new, 1)
# A3-7: updateHomeTabHighlight 改遍历卡片(LinearLayout 子项), 只改组名字色与粗细。
old = "\n".join([
    "    private void updateHomeTabHighlight() {",
    "        if (homeTabRow == null) return;",
    "        for (int i = 0; i < homeTabRow.getChildCount(); i++) {",
    "            android.view.View c = homeTabRow.getChildAt(i);",
    "            if (!(c instanceof android.widget.TextView)) continue;",
    "            android.widget.TextView tab = (android.widget.TextView) c;",
    "            Object tag = tab.getTag();",
    "            String name = (tag instanceof String) ? (String) tag : null;",
    "            // HMTV v1.0.25r (R4): 背景交给 shape_user_home 的 state_selected，",
    "            // setSelected 切选中态；state_focused 保留给电视遥控。这里只改文字。",
    "            boolean sel = name != null && name.equals(homeCurrentGroupName);",
    "            tab.setSelected(sel);",
    "            if (sel) {",
    "                tab.setTextColor(android.graphics.Color.WHITE);",
    "                tab.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);",
    "            } else {",
    "                tab.setTextColor(getResources().getColor(R.color.color_FFFFFF_70));",
    "                tab.setTypeface(android.graphics.Typeface.DEFAULT);",
    "            }",
    "        }",
    "    }",
])
assert t.count(old) == 1, "updateHomeTabHighlight not found"
new = "\n".join([
    "    private void updateHomeTabHighlight() {",
    "        if (homeTabScroll == null) return;",
    "        for (int i = 0; i < homeTabScroll.getChildCount(); i++) {",
    "            android.view.View c = homeTabScroll.getChildAt(i);",
    "            if (!(c instanceof android.widget.LinearLayout)) continue;",
    "            android.widget.LinearLayout card = (android.widget.LinearLayout) c;",
    "            Object tag = card.getTag();",
    "            String name = (tag instanceof String) ? (String) tag : null;",
    "            // HMTV v1.0.25r (R4): 背景交给 shape_user_home 的 state_selected，",
    "            // setSelected 切选中态；state_focused 保留给电视遥控。这里只改文字。",
    "            boolean sel = name != null && name.equals(homeCurrentGroupName);",
    "            card.setSelected(sel);",
    "            if (card.getChildCount() > 0 && card.getChildAt(0) instanceof android.widget.TextView) {",
    "                android.widget.TextView cardName = (android.widget.TextView) card.getChildAt(0);",
    "                if (sel) {",
    "                    cardName.setTextColor(android.graphics.Color.WHITE);",
    "                    cardName.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);",
    "                } else {",
    "                    cardName.setTextColor(getResources().getColor(R.color.color_FFFFFF_70));",
    "                    cardName.setTypeface(android.graphics.Typeface.DEFAULT);",
    "                }",
    "            }",
    "        }",
    "    }",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("UserFragment: group cards 2-line + highlight (v1.0.29 A3)")
# A4 网格标题改回两段式(组名 20sp 加粗 + 计数 14sp 灰字, 容器 tag 沿用)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = p.read_text()
old = "\n".join([
    '            android.view.View existingTitle = root.findViewWithTag("home_group_title_view");',
    "            if (existingTitle instanceof android.widget.TextView) {",
    "                homeGroupTitleView = (android.widget.TextView) existingTitle;",
    "            } else {",
    "                homeGroupTitleView = new android.widget.TextView(mContext);",
    '                homeGroupTitleView.setTag("home_group_title_view");',
    "                homeGroupTitleView.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 18);",
    "                homeGroupTitleView.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);",
    "                homeGroupTitleView.setGravity(android.view.Gravity.CENTER_VERTICAL);",
    "                homeGroupTitleView.setPadding(homeDp(16), homeDp(8), homeDp(16), homeDp(8));",
    "                homeGroupTitleView.setTextColor(getResources().getColor(R.color.color_FFFFFF));",
    "                homeGroupTitleView.setVisibility(android.view.View.GONE);",
    "                android.widget.LinearLayout.LayoutParams tp = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.MATCH_PARENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);",
    "                tp.topMargin = homeDp(8);",
    "                tp.bottomMargin = homeDp(8);",
    "                root.addView(homeGroupTitleView, root.indexOfChild(tvHotListForGrid), tp);",
    "            }",
])
assert t.count(old) == 1, "homeGroupTitleView creation not found"
new = "\n".join([
    '            android.view.View existingTitle = root.findViewWithTag("home_group_title_view");',
    "            if (existingTitle instanceof android.widget.LinearLayout) {",
    "                homeGroupTitleView = (android.widget.LinearLayout) existingTitle;",
    "                if (homeGroupTitleView.getChildCount() > 0 && homeGroupTitleView.getChildAt(0) instanceof android.widget.TextView) {",
    "                    homeGroupTitleNameView = (android.widget.TextView) homeGroupTitleView.getChildAt(0);",
    "                }",
    "                if (homeGroupTitleView.getChildCount() > 1 && homeGroupTitleView.getChildAt(1) instanceof android.widget.TextView) {",
    "                    homeGroupTitleCountView = (android.widget.TextView) homeGroupTitleView.getChildAt(1);",
    "                }",
    "            } else {",
    "                homeGroupTitleView = new android.widget.LinearLayout(mContext);",
    '                homeGroupTitleView.setTag("home_group_title_view");',
    "                homeGroupTitleView.setOrientation(android.widget.LinearLayout.HORIZONTAL);",
    "                homeGroupTitleView.setGravity(android.view.Gravity.CENTER_VERTICAL);",
    "                homeGroupTitleView.setPadding(homeDp(16), homeDp(8), homeDp(16), homeDp(8));",
    "                homeGroupTitleView.setVisibility(android.view.View.GONE);",
    "                homeGroupTitleNameView = new android.widget.TextView(mContext);",
    "                homeGroupTitleNameView.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 20);",
    "                homeGroupTitleNameView.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);",
    "                homeGroupTitleNameView.setTextColor(getResources().getColor(R.color.color_FFFFFF));",
    "                homeGroupTitleView.addView(homeGroupTitleNameView, new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.WRAP_CONTENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT));",
    "                homeGroupTitleCountView = new android.widget.TextView(mContext);",
    "                homeGroupTitleCountView.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 14);",
    "                homeGroupTitleCountView.setTextColor(getResources().getColor(R.color.color_FFFFFF_70));",
    "                homeGroupTitleCountView.setGravity(android.view.Gravity.CENTER_VERTICAL);",
    "                android.widget.LinearLayout.LayoutParams homeTitleCountLp = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.WRAP_CONTENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);",
    "                homeTitleCountLp.setMarginStart(homeDp(8));",
    "                homeTitleCountLp.gravity = android.view.Gravity.CENTER_VERTICAL;",
    "                homeGroupTitleView.addView(homeGroupTitleCountView, homeTitleCountLp);",
    "                android.widget.LinearLayout.LayoutParams tp = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.MATCH_PARENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);",
    "                tp.topMargin = homeDp(8);",
    "                tp.bottomMargin = homeDp(8);",
    "                root.addView(homeGroupTitleView, root.indexOfChild(tvHotListForGrid), tp);",
    "            }",
])
t = t.replace(old, new, 1)
old = '        homeGroupTitleView.setText(selected.getGroupName().trim() + " 共 " + n + " 个频道");'
assert t.count(old) == 1, "updateHomeGroupTitleView setText not found"
new = "\n".join([
    '        if (homeGroupTitleNameView != null) homeGroupTitleNameView.setText(selected.getGroupName().trim());',
    '        if (homeGroupTitleCountView != null) homeGroupTitleCountView.setText("共 " + n + " 个频道");',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("UserFragment: group title 2-part (v1.0.29 A4)")
# A5(b) 列数按内容宽算(全屏宽减 170dp 侧栏, 每格至少 120dp, 夹 [2, 6]); 竖屏仍 2。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = p.read_text()
old = "\n".join([
    "        int span = widthDp / 110;",
    "        if (span < 2) span = 2;",
    "        if (span > 5) span = 5;",
    "        return span;",
])
assert t.count(old) == 1, "homeGridSpanCount not found"
new = "\n".join([
    "        // HMTV v1.0.29: 按内容宽算列数(screenWidthDp 是全屏宽, 含约 170dp 侧栏,",
    "        // 直接除会高估)。每格至少 120dp 才放得下 7 字台名 14sp + padding 不截断;",
    "        // 夹在 [2, 6]。样稿 6 列是桌面 1440 宽; 手机横屏内容宽约 630dp 时",
    "        // span=5, 6 列会截断最长台名, 所以 5 列是保全称的上限、不是偷懒。",
    "        int contentDp = widthDp - 170;",
    "        if (contentDp < 240) contentDp = 240;",
    "        int span = contentDp / 120;",
    "        if (span < 2) span = 2;",
    "        if (span > 6) span = 6;",
    "        return span;",
])
t = t.replace(old, new, 1)
# A5(c) 频道顺序按样稿 canonical 排(只排 items 拷贝, 不动 group 原列表)。
old = "\n".join([
    "        java.util.List<com.github.tvbox.osc.bean.LiveChannelItem> items = new java.util.ArrayList<>();",
    "        if (selected.getLiveChannels() != null) items.addAll(selected.getLiveChannels());",
])
assert t.count(old) == 1, "updateHomeChannelGridUI items not found"
new = old + "\n" + "\n".join([
    "        // HMTV v1.0.29: 按样稿 canonical 顺序排(只排 items 这个拷贝, 不动 group 原列表;",
    "        // 不在表里的放最后、稳定排序保原相对顺序)。",
    "        final java.util.List<String> homeOrder = HOME_CHANNEL_ORDER.get(selected.getGroupName() == null ? \"\" : selected.getGroupName().trim());",
    "        if (homeOrder != null) {",
    "            java.util.Collections.sort(items, new java.util.Comparator<com.github.tvbox.osc.bean.LiveChannelItem>() {",
    "                @Override",
    "                public int compare(com.github.tvbox.osc.bean.LiveChannelItem a, com.github.tvbox.osc.bean.LiveChannelItem b) {",
    "                    return Integer.compare(homeOrderIndex(homeOrder, a), homeOrderIndex(homeOrder, b));",
    "                }",
    "            });",
    "        }",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("UserFragment: span by content width + canonical order (v1.0.29 A5)")
# A5(a) 瓷砖填满格: item_source_tag 根 FrameLayout wrap_content -> match_parent。
# 该布局还被 HomeActivity 的 mGridViewSource adapter 用, 但那是 GONE 的源切换列表, 无可见影响。
p = pathlib.Path("app/src/main/res/layout/item_source_tag.xml")
t = p.read_text()
old = "\n".join([
    '<FrameLayout xmlns:android="http://schemas.android.com/apk/res/android"',
    '    android:layout_width="wrap_content"',
])
assert t.count(old) == 1, "item_source_tag root width not found"
new = "\n".join([
    '<FrameLayout xmlns:android="http://schemas.android.com/apk/res/android"',
    '    android:layout_width="match_parent"',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("item_source_tag: root width match_parent (v1.0.29 A5)")
# A3-8: 选中红框 —— shape_user_home state_selected 的描边白 -> color_theme 红。
# state_focused 保持白框(电视遥控焦点态, 别动)。
p = pathlib.Path("app/src/main/res/drawable/shape_user_home.xml")
t = p.read_text()
old = "\n".join([
    '    <item android:state_selected="true">',
    "        <shape>",
    '            <corners android:radius="15mm" />',
    '            <solid android:color="?attr/color_theme_40" />',
    '            <stroke android:width="2mm" android:color="@android:color/white" />',
])
assert t.count(old) == 1, "shape_user_home selected state not found"
new = old.replace("@android:color/white", "@color/color_theme")
t = t.replace(old, new, 1)
p.write_text(t)
print("shape_user_home: selected stroke -> color_theme (v1.0.29 A3)")
# B 阉割: 删 initHomeHotVod 调用(豆瓣热播网络请求)。VOD adapter 创建与点击监听是
# 死代码(随即被直播 adapter 覆盖), 不动。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = p.read_text()
old = "        initHomeHotVod(homeHotVodAdapter);"
assert t.count(old) == 1, "initHomeHotVod call not found"
new = "\n".join([
    "        // HMTV v1.0.29 (阉割): 豆瓣热播网络请求已裁 —— VOD adapter 建完随即被",
    "        // 直播 adapter 覆盖, 调用它纯属浪费; adapter 创建与点击监听是死代码, 留着不动。",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("UserFragment: initHomeHotVod call removed (v1.0.29 B)")
# C 底部提示行: 台单来源行已移除(同步信息移入顶栏 A1), 其位置改放样稿提示行。
# 同时删 updateHomeSourceView 调用与方法(字段已在 A3 字段改动里删)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = p.read_text()
old = "\n".join([
    '            android.view.View existingSource = root.findViewWithTag("home_source_view");',
    "            if (existingSource instanceof android.widget.TextView) {",
    "                homeSourceView = (android.widget.TextView) existingSource;",
    "            } else {",
    "                homeSourceView = new android.widget.TextView(mContext);",
    '                homeSourceView.setTag("home_source_view");',
    "                homeSourceView.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 12);",
    "                homeSourceView.setGravity(android.view.Gravity.CENTER);",
    "                homeSourceView.setPadding(homeDp(16), homeDp(8), homeDp(16), homeDp(8));",
    "                homeSourceView.setTextColor(getResources().getColor(R.color.color_FFFFFF_70));",
    "                homeSourceView.setVisibility(android.view.View.GONE);",
    "                android.widget.LinearLayout.LayoutParams sp2 = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.MATCH_PARENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);",
    "                root.addView(homeSourceView, sp2);",
    "            }",
])
assert t.count(old) == 1, "homeSourceView creation not found"
new = "\n".join([
    "            // HMTV v1.0.29: 底部提示行(样稿底部文案); 台单来源行已移入顶栏同步时间(A1)。",
    '            android.view.View existingHint = root.findViewWithTag("home_hint_view");',
    "            if (existingHint instanceof android.widget.TextView) {",
    "                homeHintView = (android.widget.TextView) existingHint;",
    "            } else {",
    "                homeHintView = new android.widget.TextView(mContext);",
    '                homeHintView.setTag("home_hint_view");',
    "                homeHintView.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 12);",
    "                homeHintView.setGravity(android.view.Gravity.CENTER);",
    "                homeHintView.setPadding(homeDp(16), homeDp(8), homeDp(16), homeDp(8));",
    "                homeHintView.setTextColor(getResources().getColor(R.color.color_FFFFFF_70));",
    '                homeHintView.setText("遥控器 / 方向键可在频道间移动，回车切换播放。");',
    "                homeHintView.setVisibility(android.view.View.VISIBLE);",
    "                android.widget.LinearLayout.LayoutParams sp2 = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.MATCH_PARENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);",
    "                root.addView(homeHintView, sp2);",
    "            }",
])
t = t.replace(old, new, 1)
old = "        updateHomeSourceView();\n"
assert t.count(old) == 1, "updateHomeSourceView call not found"
t = t.replace(old, "", 1)
old = "\n".join([
    "    // HMTV v1.0.25: 首页台单来源行（B3）。来源与同步时间是 v1.0.17 已存的 Hawk 记录。",
    "    private void updateHomeSourceView() {",
    "        if (homeSourceView == null) return;",
    '        String src = "";',
    "        long syncTime = 0L;",
    "        try {",
    '            src = com.orhanobut.hawk.Hawk.get(com.github.tvbox.osc.util.HawkConfig.CONFIG_SYNC_SOURCE, "");',
    "            syncTime = com.orhanobut.hawk.Hawk.get(com.github.tvbox.osc.util.HawkConfig.CONFIG_SYNC_TIME, 0L);",
    "        } catch (Throwable th) {",
    "        }",
    '        if (src == null) src = "";',
    "        if (syncTime <= 0L || src.isEmpty()) {",
    '            homeSourceView.setText("台单来源：本地缓存（未同步）");',
    "        } else {",
    '            java.text.SimpleDateFormat fmt = new java.text.SimpleDateFormat("MM-dd HH:mm", java.util.Locale.getDefault());',
    '            homeSourceView.setText("台单来源：" + src + " · " + fmt.format(new java.util.Date(syncTime)));',
    "        }",
    "        homeSourceView.setVisibility(android.view.View.VISIBLE);",
    "    }",
])
assert t.count(old) == 1, "updateHomeSourceView method not found"
new = "\n".join([
    "    // HMTV v1.0.29 (阉割/合并): 首页台单来源行已移除 —— 同步信息已移入顶栏",
    "    // (HomeActivity.updateHomeTopSyncView), 底部位置改放样稿提示行(homeHintView)。",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("UserFragment: hint row + source row removed (v1.0.29 C)")
# A6 侧栏改回图标+文字横排(activity_home.xml, 7 项一并改, 隐藏项也保持一致)。
# Logo 区(navTitle)已是横排, 不动。
p = pathlib.Path("app/src/main/res/layout/activity_home.xml")
t = p.read_text()
for navId, tvId, navGone in [("navHome", "tvNavHome", False), ("navCategory", "tvNavCategory", True), ("navSearch", "tvNavSearch", True), ("navCollect", "tvNavCollect", False), ("navHistory", "tvNavHistory", True), ("navCache", "tvNavCache", True), ("navSetting", "tvNavSetting", False)]:
    visLine = '                android:visibility="gone"\n' if navGone else ""
    old = (
        '                android:id="@+id/' + navId + '"\n' + visLine +
        '                android:layout_width="match_parent"\n'
        '                android:layout_height="0dp"\n'
        '                android:layout_weight="1"\n'
        '                android:layout_marginLeft="@dimen/vs_15"\n'
        '                android:layout_marginRight="@dimen/vs_15"\n'
        '                android:layout_marginTop="@dimen/vs_5"\n'
        '                android:layout_marginBottom="@dimen/vs_5"\n'
        '                android:background="@drawable/button_home_select"\n'
        '                android:clickable="true"\n'
        '                android:focusable="true"\n'
        '                android:gravity="center"\n'
        '                android:orientation="vertical">'
    )
    assert t.count(old) == 1, "nav " + navId + " orientation not found"
    t = t.replace(old, old.replace('android:orientation="vertical"', 'android:orientation="horizontal"'), 1)
    oldTv = "\n".join([
        '                    android:id="@+id/' + tvId + '"',
        '                    android:layout_width="wrap_content"',
        '                    android:layout_height="wrap_content"',
        '                    android:layout_marginTop="@dimen/vs_4"',
    ])
    assert t.count(oldTv) == 1, "nav " + navId + " text margin not found"
    newTv = "\n".join([
        '                    android:id="@+id/' + tvId + '"',
        '                    android:layout_width="wrap_content"',
        '                    android:layout_height="wrap_content"',
        '                    android:layout_marginStart="@dimen/vs_8"',
        '                    android:layout_marginLeft="@dimen/vs_8"',
    ])
    t = t.replace(oldTv, newTv, 1)
# B 阉割: mGridViewCategory(VOD 分类横排)显式裁掉 —— XML 里默认可见, 虽在
# switchNav(0)/(1) 里被置 GONE 且纯直播配置下分类列表为空所以实机看不到, 仍显式裁。
old = "\n".join([
    '            android:id="@+id/mGridViewCategory"',
    '            android:layout_width="match_parent"',
])
assert t.count(old) == 1, "mGridViewCategory not found"
new = "\n".join([
    '            android:id="@+id/mGridViewCategory"',
    '            android:visibility="gone"',
    '            android:layout_width="match_parent"',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("activity_home: nav horizontal + mGridViewCategory gone (v1.0.29 A6/B)")
print("v1.0.29 patch OK")
# ================= HMTV v1.0.29 设置页重建 (D, 2026-12-05) =================
#   用户三遍定死“按原稿”：设置页按样稿 5 行信息页重建（方案文档 v1.0.29 节
#   旧 D 结论“只做低风险对齐、不重建”作废）。SettingActivity 的左栏菜单 +
#   ViewPager 三页（Home/Play/SystemSettingFragment）入口去掉，内容换成单页
#   5 行信息页；activity_setting.xml 不动（程序化建 view，不加新 R.id）；
#   三页 Fragment 与 SettingMenuAdapter/SettingPageAdapter 不删（死代码，
#   留着不碰）；HomeActivity/UserFragment/直播/收藏/诊断/台单/配置不动。
#   行值全部读真实来源（见各行注释），样稿的 HMTV 1.0.21 是旧演示数据，绝不照抄。
# D0: ApiConfig 增加 getConfigSourceHost() —— 读 CONFIG_MIRRORS 表实值。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    "    private String mirrorLabel() {",
    "        if (configMirrorIndex >= 0 && configMirrorIndex < CONFIG_MIRRORS.length) return CONFIG_MIRRORS[configMirrorIndex][2];",
    '        return "";',
    "    }",
])
assert t.count(old) == 1, "ApiConfig mirrorLabel not found"
new = "\n".join([
    "    private String mirrorLabel() {",
    "        if (configMirrorIndex >= 0 && configMirrorIndex < CONFIG_MIRRORS.length) return CONFIG_MIRRORS[configMirrorIndex][2];",
    '        return "";',
    "    }",
    "",
    "    // HMTV v1.0.29 (设置页 D): 配置源展示用 —— 最近一次成功同步的线路 host,",
    "    // 无同步记录时取首选线路; 读 CONFIG_MIRRORS 表实值, 不写死。",
    "    public static String getConfigSourceHost() {",
    "        try {",
    '            String label = com.orhanobut.hawk.Hawk.get(com.github.tvbox.osc.util.HawkConfig.CONFIG_SYNC_SOURCE, "");',
    "            if (label != null && !label.isEmpty()) {",
    "                for (String[] m : CONFIG_MIRRORS) {",
    "                    if (label.equals(m[2])) {",
    "                        String host = android.net.Uri.parse(m[0]).getHost();",
    "                        if (host != null && !host.isEmpty()) return host;",
    "                    }",
    "                }",
    "            }",
    "        } catch (Throwable th) { }",
    "        try {",
    "            if (CONFIG_MIRRORS.length > 0) {",
    "                String host = android.net.Uri.parse(CONFIG_MIRRORS[0][0]).getHost();",
    "                if (host != null && !host.isEmpty()) return host;",
    "            }",
    "        } catch (Throwable th) { }",
    '        return "";',
    "    }",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: getConfigSourceHost (v1.0.29 settings D0)")
# D1: SettingActivity 字段 —— 只留 mHandler（开发模式 "0000" 计时用），
# 其余（左栏/翻页/三页状态/进入时快照）随 ViewPager 一并删。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
t = p.read_text()
old = "\n".join([
    "    private TvRecyclerView mGridView;",
    "    private ViewPager mViewPager;",
    "    private SettingMenuAdapter sortAdapter;",
    "    private SettingPageAdapter pageAdapter;",
    "    private List<BaseLazyFragment> fragments = new ArrayList<>();",
    "    private boolean sortChange = false;",
    "    private int defaultSelected = 0;",
    "    private int sortFocused = 0;",
    "    private Handler mHandler = new Handler();",
    "    private String homeSourceKey;",
    "    private String currentApi;",
    "    private String currentLive;",
    "    private int homeRec;",
    "    private int dnsOpt;",
])
assert t.count(old) == 1, "SettingActivity fields not found"
t = t.replace(old, "    private Handler mHandler = new Handler();", 1)
p.write_text(t)
print("SettingActivity: fields pruned (v1.0.29 settings D1)")
# D2: initView() 换成单页 5 行信息页（样稿设置视图）+ 建行方法 + 各行取值。
# 样稿：标题“设置”24px；每行左右两栏卡片（flex space-between、gap 24px、
# padding 20px 22px、背景 #1d1d21、圆角 14px、margin-bottom 12px）；左栏
# 名称 18px 加粗、下行说明 14.5px 灰字；右栏值 16.5px 灰字、不换行。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
t = p.read_text()
start_anchor = "    private void initView() {"
end_anchor = "    private void initData() {"
assert t.count(start_anchor) == 1, "SettingActivity initView anchor not found"
assert t.count(end_anchor) == 1, "SettingActivity initData anchor not found"
new = "\n".join([
    "    private void initView() {",
    "        // HMTV v1.0.29 (设置页 D): 单页 5 行信息页(样稿设置视图) —— 程序化建 view,",
    "        // 不加新 R.id; 旧 activity_setting.xml 的左栏 + ViewPager 从 content 根移除。",
    "        android.view.ViewGroup content = (android.view.ViewGroup) findViewById(android.R.id.content);",
    "        if (content == null) return;",
    "        content.removeAllViews();",
    "        android.widget.ScrollView scroll = new android.widget.ScrollView(this.mContext);",
    "        scroll.setLayoutParams(new android.view.ViewGroup.LayoutParams(android.view.ViewGroup.LayoutParams.MATCH_PARENT, android.view.ViewGroup.LayoutParams.MATCH_PARENT));",
    "        android.widget.LinearLayout root = new android.widget.LinearLayout(this.mContext);",
    "        root.setOrientation(android.widget.LinearLayout.VERTICAL);",
    "        root.setLayoutParams(new android.widget.ScrollView.LayoutParams(android.widget.ScrollView.LayoutParams.MATCH_PARENT, android.widget.ScrollView.LayoutParams.WRAP_CONTENT));",
    "        root.setPadding(dp(18), dp(30), dp(18), dp(16));",
    "        android.widget.TextView title = new android.widget.TextView(this.mContext);",
    '        title.setText("设置");',
    "        title.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 24);",
    "        title.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);",
    "        title.setTextColor(0xFFF4F4F5);",
    "        android.widget.LinearLayout.LayoutParams titleLp = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.WRAP_CONTENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);",
    "        titleLp.bottomMargin = dp(20);",
    "        root.addView(title, titleLp);",
    '        addSettingRow(root, "配置源", "频道配置与台单由此地址拉取", getConfigSourceHostText());',
    '        addSettingRow(root, "同步状态", "打开应用时优先读本地缓存，后台静默更新", getSyncText());',
    '        addSettingRow(root, "自动更新", "后台每小时检查一次新配置", "已开启");',
    '        addSettingRow(root, "频道总数", "香港 · 澳门 · 台湾 · 国内", getTotalText());',
    '        addSettingRow(root, "版本", "纯直播版", getVersionText());',
    "        scroll.addView(root);",
    "        content.addView(scroll);",
    "    }",
    "",
    "    // 样稿 .setting-row: 左右两栏卡片(flex space-between, gap 24, padding 20/22,",
    "    // 背景 #1d1d21, 圆角 14, margin-bottom 12); 名称 18 加粗、说明 14.5 灰字、值 16.5 灰字不换行。",
    "    private void addSettingRow(android.widget.LinearLayout root, String name, String desc, String value) {",
    "        android.widget.LinearLayout row = new android.widget.LinearLayout(this.mContext);",
    "        row.setOrientation(android.widget.LinearLayout.HORIZONTAL);",
    "        row.setGravity(android.view.Gravity.CENTER_VERTICAL);",
    "        android.graphics.drawable.GradientDrawable bg = new android.graphics.drawable.GradientDrawable();",
    "        bg.setColor(0xFF1D1D21);",
    "        bg.setCornerRadius(dp(14));",
    "        row.setBackground(bg);",
    "        row.setPadding(dp(22), dp(20), dp(22), dp(20));",
    "        android.widget.LinearLayout.LayoutParams rowLp = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.MATCH_PARENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);",
    "        rowLp.bottomMargin = dp(12);",
    "        android.widget.LinearLayout left = new android.widget.LinearLayout(this.mContext);",
    "        left.setOrientation(android.widget.LinearLayout.VERTICAL);",
    "        android.widget.LinearLayout.LayoutParams leftLp = new android.widget.LinearLayout.LayoutParams(0, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT, 1f);",
    "        android.widget.TextView tvName = new android.widget.TextView(this.mContext);",
    "        tvName.setText(name);",
    "        tvName.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 18);",
    "        tvName.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);",
    "        tvName.setTextColor(0xFFF4F4F5);",
    "        android.widget.TextView tvDesc = new android.widget.TextView(this.mContext);",
    "        tvDesc.setText(desc);",
    "        tvDesc.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 14.5f);",
    "        tvDesc.setTextColor(0xFFA7A7B0);",
    "        android.widget.LinearLayout.LayoutParams descLp = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.WRAP_CONTENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);",
    "        descLp.topMargin = dp(4);",
    "        left.addView(tvName);",
    "        left.addView(tvDesc, descLp);",
    "        row.addView(left, leftLp);",
    "        android.widget.TextView tvValue = new android.widget.TextView(this.mContext);",
    "        tvValue.setText(value);",
    "        tvValue.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 16.5f);",
    "        tvValue.setTextColor(0xFFA7A7B0);",
    "        tvValue.setSingleLine(true);",
    "        tvValue.setEllipsize(android.text.TextUtils.TruncateAt.END);",
    "        android.widget.LinearLayout.LayoutParams valueLp = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.WRAP_CONTENT, android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);",
    "        valueLp.setMarginStart(dp(24));",
    "        row.addView(tvValue, valueLp);",
    "        root.addView(row, rowLp);",
    "    }",
    "",
    "    // 行 1 配置源: ApiConfig.getConfigSourceHost() 读 CONFIG_MIRRORS 表实值(最近同步线路, 无记录取首位)。",
    "    private String getConfigSourceHostText() {",
    "        try {",
    "            String host = com.github.tvbox.osc.api.ApiConfig.getConfigSourceHost();",
    "            if (host != null && !host.isEmpty()) return host;",
    "        } catch (Throwable th) { }",
    '        return "—";',
    "    }",
    "",
    "    // 行 2 同步状态: 与 A1 updateHomeTopSyncView 同一 Hawk 记录、同一口径。",
    "    private String getSyncText() {",
    '        String src = "";',
    "        long syncTime = 0L;",
    "        try {",
    '            src = com.orhanobut.hawk.Hawk.get(com.github.tvbox.osc.util.HawkConfig.CONFIG_SYNC_SOURCE, "");',
    "            syncTime = com.orhanobut.hawk.Hawk.get(com.github.tvbox.osc.util.HawkConfig.CONFIG_SYNC_TIME, 0L);",
    "        } catch (Throwable th) { }",
    '        if (src == null) src = "";',
    "        if (syncTime > 0L) {",
    '            java.text.SimpleDateFormat fmt = new java.text.SimpleDateFormat("HH:mm", java.util.Locale.getDefault());',
    '            return "本地缓存 · 上次同步 " + fmt.format(new java.util.Date(syncTime));',
    "        } else {",
    '            return "本地缓存 · 未同步";',
    "        }",
    "    }",
    "",
    "    // 行 4 频道总数: ApiConfig 分组列表实时汇总, 不写死。",
    "    private String getTotalText() {",
    "        int total = 0;",
    "        try {",
    "            java.util.List<com.github.tvbox.osc.bean.LiveChannelGroup> groups = com.github.tvbox.osc.api.ApiConfig.get().getChannelGroupList();",
    "            if (groups != null) {",
    "                for (com.github.tvbox.osc.bean.LiveChannelGroup g : groups) {",
    "                    if (g == null || g.getLiveChannels() == null) continue;",
    "                    total += g.getLiveChannels().size();",
    "                }",
    "            }",
    "        } catch (Throwable th) { }",
    '        return total + " 台";',
    "    }",
    "",
    "    // 行 5 版本: getPackageInfo().versionName(经 DefaultConfig.getAppVersionName), 绝不用样稿旧演示数据。",
    "    private String getVersionText() {",
    '        String v = "";',
    "        try {",
    "            v = com.github.tvbox.osc.util.DefaultConfig.getAppVersionName(this.mContext);",
    "        } catch (Throwable th) { }",
    '        if (v == null || v.isEmpty()) return "HMTV";',
    '        return "HMTV " + v;',
    "    }",
])
t = t[:t.index(start_anchor)] + new + "\n\n" + t[t.index(end_anchor):]
p.write_text(t)
print("SettingActivity: initView rebuilt as 5-row info page (v1.0.29 settings D2)")
# D3: initData() 无事可做 —— 信息页无可改配置，各行值在建行时实时读取。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
t = p.read_text()
old = "\n".join([
    "    private void initData() {",
    '        currentApi = Hawk.get(HawkConfig.API_URL, "");',
    '        currentLive = Hawk.get(HawkConfig.LIVE_URL, "");',
    "        homeSourceKey = ApiConfig.get().getHomeSourceBean().getKey();",
    "        homeRec = Hawk.get(HawkConfig.HOME_REC, 0);",
    "        dnsOpt = Hawk.get(HawkConfig.DOH_URL, 0);",
    "        // 可滑动的多页设置菜单",
    "        List<String> sortList = new ArrayList<>();",
    '        sortList.add("主页设置");',
    '        sortList.add("播放设置");',
    '        sortList.add("系统设置");',
    "        sortAdapter.setNewData(sortList);",
    "        initViewPager();",
    "    }",
])
assert t.count(old) == 1, "SettingActivity initData not found"
new = "\n".join([
    "    private void initData() {",
    "        // HMTV v1.0.29 (设置页 D): 信息页无可改配置, 各行值在建行时实时读取(initView), 这里无事可做。",
    "    }",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("SettingActivity: initData no-op (v1.0.29 settings D3)")
# D4: initViewPager() + 底部页数指示器（字段/initIndicator/updateIndicator/applyDot）移除。
# dp() 保留（新信息页建行用）。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
t = p.read_text()
start_anchor = "    private void initViewPager() {"
end_anchor = "    private int dp(float v) {"
assert t.count(start_anchor) == 1, "SettingActivity initViewPager anchor not found"
assert t.count(end_anchor) == 1, "SettingActivity dp anchor not found"
new = "    // HMTV v1.0.29 (设置页 D): 多页 ViewPager、底部页数指示器已移除 —— 设置页是单页 5 行信息页。"
t = t[:t.index(start_anchor)] + new + "\n" + t[t.index(end_anchor):]
p.write_text(t)
print("SettingActivity: initViewPager + indicator removed (v1.0.29 settings D4)")
# D5: 左栏菜单高亮 highlightMenu() 移除（连同其 javadoc）。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
t = p.read_text()
old = "\n".join([
    "    /**",
    "     * 左栏菜单文字高亮: 当前页白色, 其他页半透明",
    "     */",
    "    private void highlightMenu(int position) {",
    "        try {",
    "            int count = mGridView.getChildCount();",
    "            for (int i = 0; i < count; i++) {",
    "                View child = mGridView.getChildAt(i);",
    "                if (child == null) continue;",
    "                TextView tvName = child.findViewById(R.id.tvName);",
    "                if (tvName == null) continue;",
    "                int pos = mGridView.getChildAdapterPosition(child);",
    "                tvName.setTextColor(getResources().getColor(pos == position ? R.color.color_FFFFFF : R.color.color_FFFFFF_70));",
    "            }",
    "        } catch (Throwable th) {",
    "            th.printStackTrace();",
    "        }",
    "    }",
])
assert t.count(old) == 1, "SettingActivity highlightMenu not found"
new = "    // HMTV v1.0.29 (设置页 D): 左栏菜单高亮已随 ViewPager 一并移除。"
t = t.replace(old, new, 1)
p.write_text(t)
print("SettingActivity: highlightMenu removed (v1.0.29 settings D5)")
# D6: 排序联动 mDataRunnable 移除（只服务 ViewPager 切页）。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
t = p.read_text()
old = "\n".join([
    "    private final Runnable mDataRunnable = new Runnable() {",
    "        @Override",
    "        public void run() {",
    "            if (sortChange) {",
    "                sortChange = false;",
    "                if (sortFocused != defaultSelected) {",
    "                    defaultSelected = sortFocused;",
    "                    mViewPager.setCurrentItem(sortFocused, false);",
    "                }",
    "            }",
    "        }",
    "    };",
])
assert t.count(old) == 1, "SettingActivity mDataRunnable not found"
new = "    // HMTV v1.0.29 (设置页 D): 排序联动 mDataRunnable 已移除（只服务 ViewPager 切页）。"
t = t.replace(old, new, 1)
p.write_text(t)
print("SettingActivity: mDataRunnable removed (v1.0.29 settings D6)")
# D7: dispatchKeyEvent() 只留开发模式 "0000" 回调桩 —— HomeSettingFragment
# （不动它）仍引用 SettingActivity.callback / DevModeCallback，删了会炸编译；
# 该 Fragment 不再被实例化，回调实际走不到。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
t = p.read_text()
old = "\n".join([
    "    @Override",
    "    public boolean dispatchKeyEvent(KeyEvent event) {",
    "        if (event.getAction() == KeyEvent.ACTION_DOWN) {",
    "            mHandler.removeCallbacks(mDataRunnable);",
    "            int keyCode = event.getKeyCode();",
    "            switch (keyCode) {",
    "                case KeyEvent.KEYCODE_0:",
    "                    mHandler.removeCallbacks(mDevModeRun);",
    '                    devMode += "0";',
    "                    mHandler.postDelayed(mDevModeRun, 200);",
    "                    if (devMode.length() >= 4) {",
    "                        if (callback != null) {",
    "                            callback.onChange();",
    "                        }",
    "                    }",
    "                    break;",
    "            }",
    "        } else if (event.getAction() == KeyEvent.ACTION_UP) {",
    "            mHandler.postDelayed(mDataRunnable, 200);",
    "        }",
    "        return super.dispatchKeyEvent(event);",
    "    }",
])
assert t.count(old) == 1, "SettingActivity dispatchKeyEvent not found"
new = "\n".join([
    "    // HMTV v1.0.29 (设置页 D): 开发模式 \"0000\" 回调桩保留 —— HomeSettingFragment",
    "    // (不动它) 仍引用 SettingActivity.callback / DevModeCallback, 删了会炸编译;",
    "    // 该 Fragment 不再被实例化, 回调实际走不到。排序联动的 mDataRunnable 已删。",
    "    @Override",
    "    public boolean dispatchKeyEvent(KeyEvent event) {",
    "        if (event.getAction() == KeyEvent.ACTION_DOWN) {",
    "            int keyCode = event.getKeyCode();",
    "            switch (keyCode) {",
    "                case KeyEvent.KEYCODE_0:",
    "                    mHandler.removeCallbacks(mDevModeRun);",
    '                    devMode += "0";',
    "                    mHandler.postDelayed(mDevModeRun, 200);",
    "                    if (devMode.length() >= 4) {",
    "                        if (callback != null) {",
    "                            callback.onChange();",
    "                        }",
    "                    }",
    "                    break;",
    "            }",
    "        }",
    "        return super.dispatchKeyEvent(event);",
    "    }",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("SettingActivity: dispatchKeyEvent dev-mode only (v1.0.29 settings D7)")
# D8: onBackPressed() 移除 —— 信息页不改任何配置，返回直接走默认行为，
# 不再比对快照、不再重启 HomeActivity。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
t = p.read_text()
old = "\n".join([
    "    @Override",
    "    public void onBackPressed() {",
    '        if ((homeSourceKey != null && !homeSourceKey.equals(Hawk.get(HawkConfig.HOME_API, ""))) ||',
    '                !currentApi.equals(Hawk.get(HawkConfig.API_URL, "")) || !currentLive.equals(Hawk.get(HawkConfig.LIVE_URL, "")) ||',
    "                homeRec != Hawk.get(HawkConfig.HOME_REC, 0) ||",
    "                dnsOpt != Hawk.get(HawkConfig.DOH_URL, 0)) {",
    "            AppManager.getInstance().finishAllActivity();",
    '            if (currentApi.equals(Hawk.get(HawkConfig.API_URL, "")) & (currentLive.equals(Hawk.get(HawkConfig.LIVE_URL, "")))) {',
    "                Bundle bundle = new Bundle();",
    '                bundle.putBoolean("useCache", true);',
    "                jumpActivity(HomeActivity.class, bundle);",
    "            } else {",
    "                jumpActivity(HomeActivity.class);",
    "            }",
    "        } else {",
    "            super.onBackPressed();",
    "        }",
    "    }",
])
assert t.count(old) == 1, "SettingActivity onBackPressed not found"
new = "    // HMTV v1.0.29 (设置页 D): 信息页不改任何配置, 返回直接走默认行为, 不再重启 HomeActivity。"
t = t.replace(old, new, 1)
p.write_text(t)
print("SettingActivity: onBackPressed removed (v1.0.29 settings D8)")
print("v1.0.29-settings patch OK")
# ================= HMTV v1.0.30 (fix, 2026-12-05) =================
#   用户真机录屏证实 1.0.28 修法无效: 点"手动刷新源", 弹"已刷新", 首页分组/
#   正在播放/频道网格一直空; 5 秒后、进直播返回后、进设置返回后依然空。
#   定位(代码 + 实测, 详见方案文档 v1.0.30 节):
#   - 配置拉取本身成功: 设置页同步时间已到 15:01, Worker 配置 sites 为空是
#     纯直播设计的既有状态, m3u 首行 version="20261205" 过 R1 门。断点在
#     配置拉取之后。
#   - 首页网格不靠 sortResult observer 回填: 纯直播配置 sites=[] 导致
#     getHomeSourceBean() 恒为 emptyHome、key 为 null, getSort(null) 只会
#     post null; observer 收到 null 仍会建 [my0] 骨架 fragment, 所以
#     getSort/observer/skipNextUpdate 都不是网格空白的主因, 1.0.28 的
#     showSuccess 盖子也从不是病因(转圈已消失、Toast 已出)。
#   - 真断点在共享台单加载器: 单次失败即进 LIVE_STATE_FAILED 且粘滞;
#     UserFragment.ensureHomeLiveList / onFragmentResume 见 FAILED 就
#     直接返回、不再重拉; 刷新分支原来只调 getSort、不碰台单加载器, 所以
#     一次失败后刷新按钮永远救不回首页。LiveData 按 version 派发(不比值),
#     postValue(null) 也会派发; skipNextUpdate 唯一置位点是 refreshEmpty
#     <- onBackPressed(isLoading), 录屏无此操作, 但它是真实的单点吞包陷阱。
#   修法(只在既有流程内, 不动版式/设置页/台单/配置, 不动 CLEAR_TASK,
#   不动 1.0.27 标题/转屏/列表与 1.0.26 诊断):
#   1) ApiConfig.reloadHomeLiveListForManualRefresh(): 从配置留下的台单占位
#      组里解出当前台单地址(Hawk LIVE_URL 兜底), 以 force=true 强制重拉;
#      完成时走既有 finishLiveLoad + TYPE_HOME_LIVE_CHANGED 事件。
#   2) homeManualRefresh 分支: 配置成功就强制重拉台单; Toast 不再同步发,
#      改由延时复核 runnable 落定后按真实结果报("已刷新"仅当共享列表里有
#      真台单; FAILED 只强制重试一次, 仍失败才报"频道加载失败，请重试")。
#      复核成功时补发一次 TYPE_HOME_LIVE_CHANGED, 兜住事件丢失。
#   3) 点按处清掉 skipNextUpdate: 新的显式刷新必须收得到回包。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "    public List<IJKCode> getIjkCodes() {"
assert t.count(old) == 1, "ApiConfig getIjkCodes not found"
new = "\n".join([
    "    // HMTV v1.0.30: 手动刷新源时强制重拉台单。共享台单加载器是单次尝试:",
    "    // 一次失败即进 LIVE_STATE_FAILED, 而 UserFragment.ensureHomeLiveList /",
    "    // onFragmentResume 见 FAILED 就直接返回、不再重拉; 刷新分支原来只调",
    "    // getSort —— 纯直播配置 sites 为空, getHomeSourceBean() 恒为 emptyHome,",
    "    // getSort(null) 只会 post null, 与台单无关 —— 所以一次失败后刷新按钮",
    "    // 永远救不回首页。force=true 绕开状态机: 即使 FAILED/LOADING 也重拉",
    "    // 当前配置的台单地址; 完成时走既有 finishLiveLoad + TYPE_HOME_LIVE_CHANGED,",
    "    // UserFragment 随之重绘。找不到台单地址时直接返回, 由调用方延时复核报失败。",
    "    public static void reloadHomeLiveListForManualRefresh() {",
    "        String liveUrl = null;",
    "        try {",
    "            java.util.List<com.github.tvbox.osc.bean.LiveChannelGroup> groups = ApiConfig.get().getChannelGroupList();",
    "            if (groups != null) {",
    "                for (com.github.tvbox.osc.bean.LiveChannelGroup g : groups) {",
    "                    if (g != null && g.getGroupName() != null && g.getGroupName().trim().startsWith(\"http://127.0.0.1\")) {",
    "                        android.net.Uri parsed = android.net.Uri.parse(g.getGroupName().trim());",
    "                        String ext = parsed.getQueryParameter(\"ext\");",
    "                        if (ext != null && !ext.isEmpty()) {",
    "                            liveUrl = new String(android.util.Base64.decode(ext, android.util.Base64.DEFAULT | android.util.Base64.URL_SAFE | android.util.Base64.NO_WRAP), \"UTF-8\").trim();",
    "                        }",
    "                        break;",
    "                    }",
    "                }",
    "            }",
    "        } catch (Throwable th) {",
    "            th.printStackTrace();",
    "        }",
    "        if (liveUrl == null || liveUrl.isEmpty()) {",
    "            // 配置解析没留下台单占位组时退回 Hawk 里记的台单地址(解析成功时由",
    "            // parseJson 写入, 与配置同一地址); 再没有才放弃, 调用方会报失败。",
    "            try { liveUrl = com.orhanobut.hawk.Hawk.get(com.github.tvbox.osc.util.HawkConfig.LIVE_URL, \"\"); } catch (Throwable th) { liveUrl = null; }",
    "        }",
    "        if (liveUrl == null || liveUrl.trim().isEmpty()) return;",
    "        requestLiveList(liveUrl.trim(), true, null);",
    "    }",
    "    public List<IJKCode> getIjkCodes() {",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: reloadHomeLiveListForManualRefresh (v1.0.30)")
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = "\n".join([
    "    boolean homeManualRefresh = false;",
    "    long homeRefreshLastTapMs = 0L;",
])
assert t.count(old) == 1, "HomeActivity homeManualRefresh fields not found"
new = "\n".join([
    "    boolean homeManualRefresh = false;",
    "    long homeRefreshLastTapMs = 0L;",
    "    // HMTV v1.0.30: 手动刷新延时复核的状态。同步 Toast 证明不了回填, 只有等",
    "    // 台单加载器落定后再看共享列表里有没有真台单才算数; 失败只重试一次。",
    "    private int homeRefreshCheckCount = 0;",
    "    private boolean homeRefreshRetried = false;",
    "    private final Runnable homeRefreshCheckRunnable = new Runnable() {",
    "        @Override",
    "        public void run() {",
    "            try {",
    "                if (isFinishing() || isDestroyed()) return;",
    "                if (!com.github.tvbox.osc.api.ApiConfig.getConfigLoadOk()) {",
    "                    try { android.widget.Toast.makeText(HomeActivity.this, \"刷新失败，请稍后重试\", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}",
    "                    return;",
    "                }",
    "                if (com.github.tvbox.osc.api.ApiConfig.hasRealLiveList()) {",
    "                    // 补发一次事件: 兜住刷新分支发事件时 fragment 尚未注册/创建的丢失情况;",
    "                    // updateHomeChannelGridUI 幂等, 重复发无害。",
    "                    try { org.greenrobot.eventbus.EventBus.getDefault().post(new com.github.tvbox.osc.event.RefreshEvent(com.github.tvbox.osc.event.RefreshEvent.TYPE_HOME_LIVE_CHANGED)); } catch (Throwable ignored) {}",
    "                    try { android.widget.Toast.makeText(HomeActivity.this, \"已刷新\", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}",
    "                    try { updateHomeTopSyncView(); } catch (Throwable ignored) {}",
    "                    return;",
    "                }",
    "                int homeLiveState = com.github.tvbox.osc.api.ApiConfig.getLiveState();",
    "                if (homeLiveState == com.github.tvbox.osc.api.ApiConfig.LIVE_STATE_LOADING && homeRefreshCheckCount < 5) {",
    "                    homeRefreshCheckCount++;",
    "                    mHandler.postDelayed(homeRefreshCheckRunnable, 1500);",
    "                    return;",
    "                }",
    "                if (homeLiveState == com.github.tvbox.osc.api.ApiConfig.LIVE_STATE_FAILED && !homeRefreshRetried) {",
    "                    homeRefreshRetried = true;",
    "                    try { com.github.tvbox.osc.api.ApiConfig.reloadHomeLiveListForManualRefresh(); } catch (Throwable ignored) {}",
    "                    mHandler.postDelayed(homeRefreshCheckRunnable, 2000);",
    "                    return;",
    "                }",
    "                // 仍无真台单: 失败已重试过、或加载超过约 7.5 秒未落定。报失败; 若加载",
    "                // 随后完成, 网格仍会通过 TYPE_HOME_LIVE_CHANGED 事件回来。",
    "                try { android.widget.Toast.makeText(HomeActivity.this, \"频道加载失败，请重试\", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}",
    "            } catch (Throwable ignored) {}",
    "        }",
    "    };",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: homeRefreshCheckRunnable fields (v1.0.30)")
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = "\n".join([
    "                    homeManualRefresh = true;",
    "                    useCacheConfig = false;",
])
assert t.count(old) == 1, "HomeActivity manual refresh click not found"
new = "\n".join([
    "                    homeManualRefresh = true;",
    "                    // HMTV v1.0.30: 清掉上次中断加载留下的 skipNextUpdate。refreshEmpty()",
    "                    // (返回键打断加载时) 置起它, 本意是吃掉那次已作废的 getSort 回包; 但它",
    "                    // 不清零就会吃掉本次手动刷新的唯一一次回包, 网格永不回填。本次是用户",
    "                    // 显式点的新刷新, 必须收得到回包。",
    "                    skipNextUpdate = false;",
    "                    useCacheConfig = false;",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: skipNextUpdate cleared on manual refresh tap (v1.0.30)")
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = "\n".join([
    "                try { showSuccess(); } catch (Throwable ignored) {}",
    "                try { android.widget.Toast.makeText(HomeActivity.this, homeRefreshOk ? \"已刷新\" : \"刷新失败，请稍后重试\", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}",
    "                updateHomeTopSyncView();",
    "                return;",
])
assert t.count(old) == 1, "HomeActivity homeManualRefresh branch Toast not found"
new = "\n".join([
    "                try { showSuccess(); } catch (Throwable ignored) {}",
    "                // HMTV v1.0.30: 真修法 —— 配置拉取成功只证明配置回来了, 不证明台单回来了。",
    "                // 首页分组/正在播放/频道网格全在 UserFragment 里, 由共享台单加载器供数;",
    "                // 该加载器单次失败即进 LIVE_STATE_FAILED, 而 ensureHomeLiveList /",
    "                // onFragmentResume 见 FAILED 就直接返回、不再重拉; 原分支只调 getSort,",
    "                // 纯直播配置 sites 为空、getSort(null) 只会 post null, 与台单无关, 所以",
    "                // 一次失败后刷新按钮永远救不回首页(1.0.28 只拿掉盖子, 盖子从不是病因)。",
    "                // 配置成功就以 force=true 强制重拉当前台单, 再延时复核回填结果, 成功",
    "                // 才报\"已刷新\"; 失败再强制重试一次, 仍失败才报失败。Toast 不再同步发。",
    "                if (homeRefreshOk) {",
    "                    try { com.github.tvbox.osc.api.ApiConfig.reloadHomeLiveListForManualRefresh(); } catch (Throwable ignored) {}",
    "                }",
    "                updateHomeTopSyncView();",
    "                try {",
    "                    mHandler.removeCallbacks(homeRefreshCheckRunnable);",
    "                    homeRefreshCheckCount = 0;",
    "                    homeRefreshRetried = false;",
    "                    mHandler.postDelayed(homeRefreshCheckRunnable, 1500);",
    "                } catch (Throwable ignored) {}",
    "                return;",
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: manual refresh force live reload + delayed verify (v1.0.30)")
print("v1.0.30 patch OK")
# ================= HMTV v1.0.31 (urgent fix, 2026-12-05) =================
#   用户真机 1.0.30（Samsung SM-S9380 / Android 16）证实三处回归：
#   1) 点“手动刷新源”弹“源地址为空”，随后首页全空、设置页频道总数 0 台，看不了；
#   2) 转屏闪退：GridLayout.setColumnCount 抛 IllegalArgumentException
#      （columnCount 必须 >= 最大列下标+span），HMTV-crash.txt 15:49:25；
#   3) 设置页“配置源”行点不动——1.0.29 D 改成只读信息页后 ApiDialog 再无入口，
#      配置地址丢了用户在 App 里改不了。
#   根因（代码可证，详见方案文档 v1.0.31 节）：
#   1) ConfigManager.syncLegacyApiUrl() 在无启用配置时把 "" 写进 Hawk API_URL；
#      此后 Hawk.get(API_URL, 默认值) 读到 "" 而不是默认值，resolveApiUrl 返回 ""，
#      loadConfig 报“源地址为空”；崩溃重启后配置从未加载，频道 0 台。
#      修法：resolveApiUrl 空地址退回内嵌默认值；syncLegacyApiUrl 不写空地址；
#      刷新失败时若内存已有真台单，补发事件保住旧台单、不清零。
#   2) 1.0.29 A3 的 GridLayout 分组卡片：横屏 4 列时卡片占 0-3 列，转屏竖屏改 2 列
#      直接 setColumnCount 会校验现有子项列下标而抛异常。修法：改列数前先
#      removeAllViews，再设列数，再重建卡片（两方向转屏都不崩）。
#   3) 设置页配置源行加点击，打开既有 ApiDialog 改地址；其它 4 行保持只读。
# B1: ApiConfig.resolveApiUrl — 空地址退回内嵌默认值，永不返回空。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '    private String resolveApiUrl() {',
    '        String apiUrl = Hawk.get(HawkConfig.API_URL, HomeActivity.getRes().getString(R.string.app_source));',
    '        List<ConfigBean> enabledConfigs = ConfigManager.getEnabledConfigs();',
    '        if (!enabledConfigs.isEmpty()) {',
    '            String cfgApi = enabledConfigs.get(0).apiUrl;',
    '            if (cfgApi != null && !cfgApi.trim().isEmpty()) {',
    '                apiUrl = cfgApi.trim();',
    '            }',
    '        }',
    '        return apiUrl;',
    '    }',
])
assert t.count(old) == 1, "ApiConfig resolveApiUrl not found"
new = "\n".join([
    '    private String resolveApiUrl() {',
    '        String apiUrl = Hawk.get(HawkConfig.API_URL, HomeActivity.getRes().getString(R.string.app_source));',
    '        List<ConfigBean> enabledConfigs = ConfigManager.getEnabledConfigs();',
    '        if (!enabledConfigs.isEmpty()) {',
    '            String cfgApi = enabledConfigs.get(0).apiUrl;',
    '            if (cfgApi != null && !cfgApi.trim().isEmpty()) {',
    '                apiUrl = cfgApi.trim();',
    '            }',
    '        }',
    '        // HMTV v1.0.31: 永不返回空地址。syncLegacyApiUrl() 曾在无启用配置时把 "" 写进',
    '        // Hawk，之后 Hawk.get(API_URL, 默认值) 读到 "" 而不是默认值，loadConfig 报',
    '        // “源地址为空”，刷新后频道归零（2026-12-05 用户真机 1.0.30）。空地址一律',
    '        // 退回内嵌默认值（cfg.jpower.cc.cd/tvbox-config.json）。',
    '        if (apiUrl == null || apiUrl.trim().isEmpty()) {',
    '            try { apiUrl = HomeActivity.getRes().getString(R.string.app_source); } catch (Throwable ignored) {}',
    '            if (apiUrl == null) apiUrl = "";',
    '        }',
    '        return apiUrl;',
    '    }',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: resolveApiUrl never-empty fallback (v1.0.31 B1)")
# B2: ConfigManager.syncLegacyApiUrl — 无启用配置时不写空地址，不再毒化 Hawk。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/util/ConfigManager.java")
t = p.read_text()
old = "\n".join([
    '    private static void syncLegacyApiUrl() {',
    '        List<ConfigBean> enabled = getEnabledConfigs();',
    '        String api = enabled.isEmpty() ? "" : enabled.get(0).apiUrl;',
    '        if (api == null) api = "";',
    '        Hawk.put(HawkConfig.API_URL, api.trim());',
    '    }',
])
assert t.count(old) == 1, "ConfigManager syncLegacyApiUrl not found"
new = "\n".join([
    '    private static void syncLegacyApiUrl() {',
    '        List<ConfigBean> enabled = getEnabledConfigs();',
    '        String api = enabled.isEmpty() ? "" : enabled.get(0).apiUrl;',
    '        if (api == null) api = "";',
    '        api = api.trim();',
    '        // HMTV v1.0.31: 无启用配置时不写空地址。旧逻辑把 "" 写进 Hawk，之后',
    '        // resolveApiUrl 读到 "" 而不是内嵌默认值，loadConfig 报“源地址为空”，',
    '        // 刷新后频道归零（2026-12-05 用户真机 1.0.30）。只在有真实地址时写。',
    '        if (api.isEmpty()) return;',
    '        Hawk.put(HawkConfig.API_URL, api);',
    '    }',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ConfigManager: syncLegacyApiUrl never writes empty (v1.0.31 B2)")
# B3: UserFragment.onConfigurationChanged — 转屏改列数前先清空子项再重建卡片。
#   1.0.29 A3 把分组栏改成 GridLayout（横 4 列 / 竖 2 列），转屏时只调
#   setColumnCount。GridLayout.setColumnCount 会校验现有子项的列下标；
#   横屏 4 列时卡片占 0-3 列，竖屏改 2 列直接调会抛 IllegalArgumentException
#   （columnCount 必须 >= 最大列下标+span），2026-12-05 15:49 用户真机转屏闪退。
#   修法：先 removeAllViews 再设列数，再重建卡片。buildHomeGroupTabs 自带签名
#   去重：刚清空后 childCount 为 0，不会提前返回，一定重建。两方向都不崩。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = p.read_text()
old = "\n".join([
    '    public void onConfigurationChanged(android.content.res.Configuration newConfig) {',
    '        super.onConfigurationChanged(newConfig);',
    '        applyHomeGridSpanCount();',
    '        // HMTV v1.0.29: 转屏同步改分组列数(横 4 / 竖 2), 卡片不重建, 只改列数重排。',
    '        if (homeTabScroll != null) {',
    '            homeTabScroll.setColumnCount(homeGroupGridColumns());',
    '            homeTabScroll.requestLayout();',
    '        }',
    '    }',
])
assert t.count(old) == 1, "UserFragment onConfigurationChanged not found"
new = "\n".join([
    '    public void onConfigurationChanged(android.content.res.Configuration newConfig) {',
    '        super.onConfigurationChanged(newConfig);',
    '        applyHomeGridSpanCount();',
    '        // HMTV v1.0.31: 转屏改列数前先清空子项再重建卡片。GridLayout.setColumnCount',
    '        // 会校验现有子项的列下标；横屏 4 列时卡片占 0-3 列，竖屏改 2 列直接调会抛',
    '        // IllegalArgumentException（columnCount 必须 >= 最大列下标+span），',
    '        // 2026-12-05 15:49 用户真机转屏闪退（HMTV-crash.txt）。先 removeAllViews',
    '        // 再设列数，再重建卡片，两方向转屏都不崩。buildHomeGroupTabs 自带签名去重：',
    '        // 刚清空后 childCount 为 0，不会提前返回，一定重建。',
    '        if (homeTabScroll != null) {',
    '            try {',
    '                homeTabScroll.removeAllViews();',
    '                homeTabScroll.setColumnCount(homeGroupGridColumns());',
    '                homeTabScroll.requestLayout();',
    '            } catch (Throwable ignored) {}',
    '            try { buildHomeGroupTabs(); } catch (Throwable ignored) {}',
    '            try { updateHomeTabHighlight(); } catch (Throwable ignored) {}',
    '        }',
    '    }',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("UserFragment: onConfigurationChanged clear-then-recount (v1.0.31 B3)")
# B4: UserFragment.setupHomeChannelGrid 复用分支 — 改列数前同样先清空子项。
#   视图重建时复用到带子项的旧 GridLayout，若方向变了列数减小，直接
#   setColumnCount 同样会抛（与 B3 同一根因）。清空后设列数，卡片随后由
#   buildHomeGroupTabs 重建。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = p.read_text()
old = "\n".join([
    '            if (existingBar instanceof android.widget.GridLayout) {',
    '                homeTabScroll = (android.widget.GridLayout) existingBar;',
    '                homeTabScroll.setColumnCount(homeGroupGridColumns());',
    '            } else {',
])
assert t.count(old) == 1, "UserFragment group bar reuse branch not found"
new = "\n".join([
    '            if (existingBar instanceof android.widget.GridLayout) {',
    '                homeTabScroll = (android.widget.GridLayout) existingBar;',
    '                // HMTV v1.0.31: 复用旧 GridLayout 改列数前先清空子项，理由同 B3',
    '                //（setColumnCount 会校验现有子项列下标，列数减小时抛异常）。',
    '                try { homeTabScroll.removeAllViews(); } catch (Throwable ignored) {}',
    '                homeTabScroll.setColumnCount(homeGroupGridColumns());',
    '            } else {',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("UserFragment: group bar reuse clear-then-recount (v1.0.31 B4)")
# B5: HomeActivity 延时复核 runnable — 配置失败时保住内存里已有的真台单。
#   1.0.30 的复核在配置失败时只报 Toast；若用户此前已有台单在内存里，刷新
#   失败不应让网格空着。失败时若 hasRealLiveList() 为真，补发一次
#   TYPE_HOME_LIVE_CHANGED 让网格重绘旧台单（updateHomeChannelGridUI 幂等），
#   再报失败 Toast。没有真台单时无事可保，只报 Toast。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = "\n".join([
    '                if (!com.github.tvbox.osc.api.ApiConfig.getConfigLoadOk()) {',
    '                    try { android.widget.Toast.makeText(HomeActivity.this, "刷新失败，请稍后重试", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}',
    '                    return;',
    '                }',
])
assert t.count(old) == 1, "HomeActivity refresh-check config-fail branch not found"
new = "\n".join([
    '                if (!com.github.tvbox.osc.api.ApiConfig.getConfigLoadOk()) {',
    '                    // HMTV v1.0.31: 刷新失败不破坏已有台单。若内存里已有真台单，补发一次',
    '                    // 事件让网格重绘旧台单（不要清成 0 台）；只报失败 Toast。',
    '                    try {',
    '                        if (com.github.tvbox.osc.api.ApiConfig.hasRealLiveList()) {',
    '                            org.greenrobot.eventbus.EventBus.getDefault().post(new com.github.tvbox.osc.event.RefreshEvent(com.github.tvbox.osc.event.RefreshEvent.TYPE_HOME_LIVE_CHANGED));',
    '                        }',
    '                    } catch (Throwable ignored) {}',
    '                    try { android.widget.Toast.makeText(HomeActivity.this, "刷新失败，请稍后重试", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}',
    '                    return;',
    '                }',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: failed refresh keeps old live list (v1.0.31 B5)")
# B6: SettingActivity.addSettingRow — 返回行 view，供配置源行挂点击。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
t = p.read_text()
old = "    private void addSettingRow(android.widget.LinearLayout root, String name, String desc, String value) {"
assert t.count(old) == 1, "SettingActivity addSettingRow signature not found"
new = "    private android.widget.LinearLayout addSettingRow(android.widget.LinearLayout root, String name, String desc, String value) {"
t = t.replace(old, new, 1)
old = "\n".join([
    '        row.addView(tvValue, valueLp);',
    '        root.addView(row, rowLp);',
    '    }',
])
assert t.count(old) == 1, "SettingActivity addSettingRow end not found"
new = "\n".join([
    '        row.addView(tvValue, valueLp);',
    '        root.addView(row, rowLp);',
    '        return row;',
    '    }',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("SettingActivity: addSettingRow returns row (v1.0.31 B6)")
# B7: SettingActivity.initView — 配置源行可点，打开既有 ApiDialog 改配置地址。
#   1.0.29 D 把设置页改成只读信息页后 ApiDialog 再无入口，配置地址一旦丢了
#   用户在 App 里改不了（用户 2026-12-05 真机：“设置中的配置源也无法点选”）。
#   其它 4 行保持只读（样稿如此）。ApiDialog 构造时从 Hawk 预填当前地址，
#   改完点确定经 applyNewConfigApi 保存并同步到配置列表，回首页点手动刷新源生效。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
t = p.read_text()
old = '        addSettingRow(root, "配置源", "频道配置与台单由此地址拉取", getConfigSourceHostText());'
assert t.count(old) == 1, "SettingActivity config source row call not found"
new = "\n".join([
    '        android.widget.LinearLayout configSourceRow = addSettingRow(root, "配置源", "频道配置与台单由此地址拉取", getConfigSourceHostText());',
    '        // HMTV v1.0.31: 配置源行可点 —— 打开既有 ApiDialog 改配置地址。1.0.29 D',
    '        // 把设置页改成只读信息页后 ApiDialog 再无入口，配置地址一旦丢了用户在 App',
    '        // 里改不了。其它 4 行保持只读（样稿如此）。ApiDialog 构造时从 Hawk 预填',
    '        // 当前地址，改完点确定经 applyNewConfigApi 保存并同步到配置列表，回首页',
    '        // 点手动刷新源生效。',
    '        try {',
    '            configSourceRow.setClickable(true);',
    '            configSourceRow.setOnClickListener(new android.view.View.OnClickListener() {',
    '                @Override',
    '                public void onClick(android.view.View v) {',
    '                    try {',
    '                        com.github.tvbox.osc.ui.dialog.ApiDialog dialog = new com.github.tvbox.osc.ui.dialog.ApiDialog(SettingActivity.this);',
    '                        dialog.setOnListener(new com.github.tvbox.osc.ui.dialog.ApiDialog.OnListener() {',
    '                            @Override',
    '                            public void onchange(String api) {',
    '                                applyNewConfigApi(api);',
    '                            }',
    '                        });',
    '                        dialog.show();',
    '                    } catch (Throwable ignored) {}',
    '                }',
    '            });',
    '        } catch (Throwable ignored) {}',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("SettingActivity: config source row opens ApiDialog (v1.0.31 B7)")
# B8: SettingActivity.applyNewConfigApi — ApiDialog 回来的新地址落盘。
#   写进配置列表（首条启用/主页配置，没有就新建）并同步 Hawk API_URL，否则
#   下次 syncLegacyApiUrl 会用旧/空值把新地址覆盖掉。用户手改的地址不是内嵌
#   地址时改名“手动配置”，免得 migrateFromLegacy 又把它钉回内嵌地址。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
t = p.read_text()
old = "\n".join([
    '    // 行 1 配置源: ApiConfig.getConfigSourceHost() 读 CONFIG_MIRRORS 表实值(最近同步线路, 无记录取首位)。',
    '    private String getConfigSourceHostText() {',
])
assert t.count(old) == 1, "SettingActivity getConfigSourceHostText anchor not found"
new = "\n".join([
    '    // HMTV v1.0.31: ApiDialog 回来的新配置地址 —— 写进配置列表（首条启用/主页配置，',
    '    // 没有就新建）并同步 Hawk API_URL，否则下次 syncLegacyApiUrl 会用旧/空值覆盖。',
    '    // 用户手改的地址不是内嵌地址时改名“手动配置”，免得 migrateFromLegacy 又把它',
    '    // 钉回内嵌地址。',
    '    private void applyNewConfigApi(String api) {',
    '        try {',
    '            String newApi = api == null ? "" : api.trim();',
    '            if (newApi.isEmpty()) return;',
    '            java.util.List<com.github.tvbox.osc.bean.ConfigBean> configs = com.github.tvbox.osc.util.ConfigManager.getConfigs();',
    '            com.github.tvbox.osc.bean.ConfigBean target = null;',
    '            String homeId = com.github.tvbox.osc.util.ConfigManager.getHomeConfigId();',
    '            if (homeId != null && !homeId.isEmpty()) {',
    '                for (com.github.tvbox.osc.bean.ConfigBean cb : configs) {',
    '                    if (cb != null && homeId.equals(cb.id)) { target = cb; break; }',
    '                }',
    '            }',
    '            if (target == null) {',
    '                for (com.github.tvbox.osc.bean.ConfigBean cb : configs) {',
    '                    if (cb != null && cb.enabled) { target = cb; break; }',
    '                }',
    '            }',
    '            if (target == null) {',
    '                target = new com.github.tvbox.osc.bean.ConfigBean("手动配置", newApi);',
    '                configs.add(target);',
    '                com.github.tvbox.osc.util.ConfigManager.setHomeConfigId(target.id);',
    '            }',
    '            target.apiUrl = newApi;',
    '            target.enabled = true;',
    '            String baked = "";',
    '            try { baked = getString(com.github.tvbox.osc.R.string.app_source); } catch (Throwable ignored) {}',
    '            if (baked == null) baked = "";',
    '            if (!newApi.equals(baked.trim()) && "默认配置".equals(target.name)) target.name = "手动配置";',
    '            com.github.tvbox.osc.util.ConfigManager.saveConfigs(configs);',
    '            com.orhanobut.hawk.Hawk.put(com.github.tvbox.osc.util.HawkConfig.API_URL, newApi);',
    '            try { android.widget.Toast.makeText(this, "配置地址已更新，回首页点手动刷新源生效", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}',
    '        } catch (Throwable ignored) {}',
    '    }',
    '',
    '    // 行 1 配置源: ApiConfig.getConfigSourceHost() 读 CONFIG_MIRRORS 表实值(最近同步线路, 无记录取首位)。',
    '    private String getConfigSourceHostText() {',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("SettingActivity: applyNewConfigApi helper (v1.0.31 B8)")
print("v1.0.31 patch OK")
# ================= HMTV v1.0.32 (bulletproof, 2026-12-05) =================
#   1.0.31 的 B1 在用户真机（1.0.31，设置页 0 台、上次同步仍 15:01）上未修好
#   “源地址为空”。B1 的兜底依赖 HomeActivity.getRes() 取 R.string.app_source，
#   但静态 Resources 字段 res 只在 HomeActivity.init() 里赋值；配置加载若早于它，
#   getRes() 为 null，兜底抛异常被 try/catch 吞掉，地址仍为空。1.0.32 不再绕：
#   默认地址改写成 ApiConfig 里的 Java 字面量常量（不依赖 Resources/Hawk/
#   ConfigManager/生命周期），resolveApiUrl 永不返回空；loadConfig 再加纵深兜底，
#   “源地址为空”不可达；网络拉取/解析失败时退回磁盘缓存；并写诊断文件备查。
# C1: ApiConfig — 字面量常量 + resolveApiUrl 永不返回空。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '    private String resolveApiUrl() {',
    '        String apiUrl = Hawk.get(HawkConfig.API_URL, HomeActivity.getRes().getString(R.string.app_source));',
    '        List<ConfigBean> enabledConfigs = ConfigManager.getEnabledConfigs();',
    '        if (!enabledConfigs.isEmpty()) {',
    '            String cfgApi = enabledConfigs.get(0).apiUrl;',
    '            if (cfgApi != null && !cfgApi.trim().isEmpty()) {',
    '                apiUrl = cfgApi.trim();',
    '            }',
    '        }',
    '        // HMTV v1.0.31: 永不返回空地址。syncLegacyApiUrl() 曾在无启用配置时把 "" 写进',
    '        // Hawk，之后 Hawk.get(API_URL, 默认值) 读到 "" 而不是默认值，loadConfig 报',
    '        // “源地址为空”，刷新后频道归零（2026-12-05 用户真机 1.0.30）。空地址一律',
    '        // 退回内嵌默认值（cfg.jpower.cc.cd/tvbox-config.json）。',
    '        if (apiUrl == null || apiUrl.trim().isEmpty()) {',
    '            try { apiUrl = HomeActivity.getRes().getString(R.string.app_source); } catch (Throwable ignored) {}',
    '            if (apiUrl == null) apiUrl = "";',
    '        }',
    '        return apiUrl;',
    '    }',
])
assert t.count(old) == 1, "ApiConfig resolveApiUrl (B1) not found"
new = "\n".join([
    '    // HMTV v1.0.32: 内嵌默认配置地址（字面量）。1.0.31 的 B1 用 HomeActivity.getRes()',
    '    // 取 R.string.app_source 做兜底，真机上仍报“源地址为空”——静态 Resources 字段 res',
    '    // 只在 HomeActivity.init() 里赋值，配置加载若早于它就为 null，兜底抛异常被吞掉，',
    '    // 地址仍为空。字面量不依赖 Resources/Hawk/ConfigManager/生命周期，永不为空。',
    '    private static final String HMTV_DEFAULT_API_URL = "https://cfg.jpower.cc.cd/tvbox-config.json";',
    '    private String resolveApiUrl() {',
    '        String apiUrl = Hawk.get(HawkConfig.API_URL, HMTV_DEFAULT_API_URL);',
    '        List<ConfigBean> enabledConfigs = ConfigManager.getEnabledConfigs();',
    '        if (!enabledConfigs.isEmpty()) {',
    '            String cfgApi = enabledConfigs.get(0).apiUrl;',
    '            if (cfgApi != null && !cfgApi.trim().isEmpty()) {',
    '                apiUrl = cfgApi.trim();',
    '            }',
    '        }',
    '        if (apiUrl == null || apiUrl.trim().isEmpty()) {',
    '            apiUrl = HMTV_DEFAULT_API_URL;',
    '        }',
    '        return apiUrl;',
    '    }',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: resolveApiUrl hardcoded literal (v1.0.32 C1)")
# C2: ApiConfig.loadConfig — 纵深兜底 + 诊断。空地址直接用字面量，不再报“源地址为空”。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '        // Embedded Source : Update in Strings.xml if required',
    '        final String apiUrl = resolveApiUrl();',
    '        if (apiUrl.isEmpty()) {',
    '            callback.error("源地址为空");',
    '            return;',
    '        }',
])
assert t.count(old) == 1, "ApiConfig loadConfig empty check not found"
new = "\n".join([
    '        // Embedded Source : Update in Strings.xml if required',
    '        String apiUrl = resolveApiUrl();',
    '        // HMTV v1.0.32: 纵深兜底。resolveApiUrl 已保证不返回空；此处若仍为空（任何',
    '        // 意外路径），直接用内嵌字面量地址，绝不报“源地址为空”。该错误至此不可达。',
    '        if (apiUrl == null || apiUrl.trim().isEmpty()) {',
    '            apiUrl = HMTV_DEFAULT_API_URL;',
    '        }',
    '        writeConfigDiag(apiUrl, "loadConfig-start");',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: loadConfig never-empty + diag (v1.0.32 C2)")
# C4: ApiConfig.writeConfigDiag — 配置加载诊断（只写地址与结果，不写令牌/凭证）。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '    public void loadConfig(boolean useCache, LoadConfigCallback callback, Activity activity) {',
])
assert t.count(old) == 1, "ApiConfig loadConfig signature not found"
new = "\n".join([
    '    // HMTV v1.0.32: 配置加载诊断。每次加载写一行到 HMTV-config-diag.txt（files 目录），',
    '    // 并打一条 Log。只记录解析出的地址、Hawk 原值、启用配置情况与加载结果，不写任何',
    '    // 令牌/凭证。诊断本身绝不能打断加载，全程 try/catch。',
    '    private void writeConfigDiag(String resolvedUrl, String outcome) {',
    '        try {',
    '            String rawHawk = "UNKNOWN";',
    '            try {',
    '                String v = Hawk.get(HawkConfig.API_URL, (String) null);',
    '                if (v == null) rawHawk = "MISSING";',
    '                else if (v.isEmpty()) rawHawk = "EMPTY";',
    '                else rawHawk = v;',
    '            } catch (Throwable th) { rawHawk = "UNKNOWN"; }',
    '            String cfgInfo = "none";',
    '            try {',
    '                java.util.List<ConfigBean> enabled = ConfigManager.getEnabledConfigs();',
    '                if (enabled != null && !enabled.isEmpty() && enabled.get(0) != null) {',
    '                    String a = enabled.get(0).apiUrl;',
    '                    cfgInfo = "enabled=" + enabled.size() + " first=" + (a == null ? "null" : (a.isEmpty() ? "EMPTY" : a));',
    '                }',
    '            } catch (Throwable th) { cfgInfo = "UNKNOWN"; }',
    '            String line = "HMTV-config-diag " + new java.text.SimpleDateFormat("yyyy-MM-dd HH:mm:ss", java.util.Locale.US).format(new java.util.Date())',
    '                    + " resolved=" + (resolvedUrl == null || resolvedUrl.isEmpty() ? "EMPTY" : resolvedUrl)',
    '                    + " hawk_api_url=" + rawHawk',
    '                    + " " + cfgInfo',
    '                    + " outcome=" + outcome;',
    '            android.util.Log.i("HMTV", line);',
    '            java.io.File f = new java.io.File(App.getInstance().getFilesDir(), "HMTV-config-diag.txt");',
    '            java.io.FileOutputStream fos = new java.io.FileOutputStream(f, true);',
    '            fos.write(line.getBytes("UTF-8"));',
    '            fos.write(10);',
    '            fos.flush();',
    '            fos.close();',
    '        } catch (Throwable ignored) { }',
    '    }',
    '',
    '    public void loadConfig(boolean useCache, LoadConfigCallback callback, Activity activity) {',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: writeConfigDiag helper (v1.0.32 C4)")
# C3: ApiConfig.fetchConfig onSuccess — 新配置解析失败时退回磁盘缓存，保住旧台单。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '                            callback.success();',
    '                        } catch (Throwable th) {',
    '                            th.printStackTrace();',
    '                            callback.error("解析配置失败");',
    '                        }',
])
assert t.count(old) == 1, "ApiConfig fetchConfig onSuccess parse-fail not found"
new = "\n".join([
    '                            callback.success();',
    '                        } catch (Throwable th) {',
    '                            th.printStackTrace();',
    '                            // HMTV v1.0.32: 新配置解析失败时退回磁盘缓存，保住旧台单。',
    '                            if (cache.exists()) {',
    '                                try {',
    '                                    parseJson(apiUrl, cache);',
    '                                    writeConfigDiag(apiUrl, "parse-failed-cache-ok");',
    '                                    callback.success();',
    '                                    return;',
    '                                } catch (Throwable ignored) {',
    '                                }',
    '                            }',
    '                            writeConfigDiag(apiUrl, "parse-failed");',
    '                            callback.error("解析配置失败");',
    '                        }',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: fetchConfig parse-fail cache fallback (v1.0.32 C3)")
# C4a: ApiConfig.fetchConfig onError — 缓存兜底成功时记诊断。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '                        if (cache.exists()) {',
    '                            try {',
    '                                parseJson(apiUrl, cache);',
    '                                callback.success();',
    '                                return;',
    '                            } catch (Throwable th) {',
    '                                th.printStackTrace();',
    '                            }',
    '                        }',
])
assert t.count(old) == 1, "ApiConfig fetchConfig onError cache block not found"
new = "\n".join([
    '                        if (cache.exists()) {',
    '                            try {',
    '                                parseJson(apiUrl, cache);',
    '                                writeConfigDiag(apiUrl, "fetch-failed-cache-ok");',
    '                                callback.success();',
    '                                return;',
    '                            } catch (Throwable th) {',
    '                                th.printStackTrace();',
    '                            }',
    '                        }',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: fetchConfig onError cache diag (v1.0.32 C4a)")
# C4b: ApiConfig.fetchConfig onError — 最终拉取失败时记诊断。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '                        callback.error("拉取配置失败\\n" + (response.getException() != null ? response.getException().getMessage() : ""));',
])
assert t.count(old) == 1, "ApiConfig fetchConfig onError final error not found"
new = "\n".join([
    '                        writeConfigDiag(apiUrl, "fetch-failed");',
    '                        callback.error("拉取配置失败\\n" + (response.getException() != null ? response.getException().getMessage() : ""));',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: fetchConfig onError final diag (v1.0.32 C4b)")
# C4c: ApiConfig.fetchConfig onSuccess — 拉取成功时记诊断。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '                            Hawk.put(HawkConfig.CONFIG_SYNC_TIME, System.currentTimeMillis());',
    '                            callback.success();',
])
assert t.count(old) == 1, "ApiConfig fetchConfig onSuccess sync-time not found"
new = "\n".join([
    '                            Hawk.put(HawkConfig.CONFIG_SYNC_TIME, System.currentTimeMillis());',
    '                            writeConfigDiag(apiUrl, "success");',
    '                            callback.success();',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: fetchConfig onSuccess diag (v1.0.32 C4c)")
print("v1.0.32 patch OK")
# ================= HMTV v1.0.33 (manual refresh wipes home, 2026-12-05) =================
#   用户真机证实(1.0.32): 打开 App 首页完整(分组+正在播放+网格); 点“手动刷新源”后
#   首页全空(同步时间更新到 17:23, 不再报“源地址为空”——配置地址修住了); 关掉重进,
#   首页又完整回来。所以启动路径、配置、台单都没问题, 毛病只在手动刷新这条路。
#   根因(代码可证): parseJson 每次加载都清共享台单列表(isFirst=true, 单配置
#   parseJson(apiUrl, json) 调 5 参版传 true, ApiConfig:882); 刷新成功后
#   1.0.30 的 reloadHomeLiveListForManualRefresh() 从占位组(http://127.0.0.1
#   代理组, ext 参数 Base64 解台单地址)或 Hawk LIVE_URL 找台单地址, 找不着就
#   直接返回、requestLiveList 永不调用, 真分组永不回填。1.0.31 B5 只保“刷新失败”
#   (getConfigLoadOk()==false)时重绘旧台单; 配置成功但台单没回来时, 状态还是旧
#   的 READY(既不 LOADING 也不 FAILED), B5 不触发, 复核直接掉到“频道加载失败”
#   Toast、首页一直空。
#   D1: 刷新重拉台单先用刚解析出的 lives[0].url(D1a 记到字段, D1b/D1c 在 parseJson
#   里写); 占位组扫描与 Hawk 只是后备。D2: 复核补“配置成功但列表空”的缺口, 再强
#   制重拉一次并重新复核。D3: Hawk 自愈(空地址回写默认)。D4: 诊断脱敏+限大小+
#   记最终来源与频道数。D5: 设置页加“诊断信息”行, App 内可看可复制(分区存储挡
#   住文件管理器进 data 目录, 用户拿不到诊断文件)。
# D1a: ApiConfig — 记本次解析出的台单地址(字段)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "    private static final String HMTV_DEFAULT_API_URL = \"https://cfg.jpower.cc.cd/tvbox-config.json\";"
assert t.count(old) == 1, "ApiConfig HMTV_DEFAULT_API_URL declaration not found"
new = "\n".join([
    '    private static final String HMTV_DEFAULT_API_URL = "https://cfg.jpower.cc.cd/tvbox-config.json";',
    '    // HMTV v1.0.33 D1: 本次解析出的台单地址(parseJson 里 lives[0].url 的原始',
    '    // 地址, 未 Base64 包装)。刷新重拉台单时先用它; 占位组扫描/Hawk 只是后备,',
    '    // 只靠它们找不着地址就直接返回、台单永不重拉。',
    '    private static volatile String sLastConfigLiveUrl = null;',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: sLastConfigLiveUrl field (v1.0.33 D1)")
# D1b: ApiConfig.parseJson FongMi 分支(type 0, 明文 url)——记台单地址。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '                                Hawk.put(HawkConfig.LIVE_URL, url);',
    '',
    '                                // Final Live URL',
    '                                liveURL_final = url;',
])
assert t.count(old) == 1, "ApiConfig parseJson FongMi live URL block not found"
new = "\n".join([
    '                                Hawk.put(HawkConfig.LIVE_URL, url);',
    '',
    '                                // Final Live URL',
    '                                liveURL_final = url;',
    '                                sLastConfigLiveUrl = url;',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: parseJson FongMi records live URL (v1.0.33 D1)")
# D1c: ApiConfig.parseJson proxy 分支(ext 参数解出的地址)——记台单地址。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '                        Hawk.put(HawkConfig.LIVE_URL, extUrlFix);',
    '',
    '                        // Final Live URL',
    '                        liveURL_final = extUrlFix;',
])
assert t.count(old) == 1, "ApiConfig parseJson proxy live URL block not found"
new = "\n".join([
    '                        Hawk.put(HawkConfig.LIVE_URL, extUrlFix);',
    '',
    '                        // Final Live URL',
    '                        liveURL_final = extUrlFix;',
    '                        sLastConfigLiveUrl = extUrlFix;',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: parseJson proxy records live URL (v1.0.33 D1)")
# D1d: reloadHomeLiveListForManualRefresh — 先用刚解析出的地址(方法头)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '    public static void reloadHomeLiveListForManualRefresh() {',
    '        String liveUrl = null;',
    '        try {',
])
assert t.count(old) == 1, "ApiConfig reloadHomeLiveListForManualRefresh head not found"
new = "\n".join([
    '    public static void reloadHomeLiveListForManualRefresh() {',
    '        String liveUrl = null;',
    '        // HMTV v1.0.33 D1: 先用本次解析出的台单地址(sLastConfigLiveUrl, 刚解析',
    '        // 的配置里 lives[0].url)。占位组扫描只是后备, 只在字段为空时才跑。',
    '        try { liveUrl = sLastConfigLiveUrl; } catch (Throwable ignored) {}',
    '        if (liveUrl == null || liveUrl.trim().isEmpty()) {',
    '        try {',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: reload uses parsed live URL first (v1.0.33 D1)")
# D1e: reloadHomeLiveListForManualRefresh — 合上 D1d 的 if(后备扫描结束)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '        } catch (Throwable th) {',
    '            th.printStackTrace();',
    '        }',
    '        if (liveUrl == null || liveUrl.isEmpty()) {',
])
assert t.count(old) == 1, "ApiConfig reload scan catch + Hawk fallback not found"
new = "\n".join([
    '        } catch (Throwable th) {',
    '            th.printStackTrace();',
    '        }',
    '        }',
    '        if (liveUrl == null || liveUrl.isEmpty()) {',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: reload fallback if closed (v1.0.33 D1)")
# D2a: HomeActivity — 缺口重试的状态字段。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = "\n".join([
    '    private int homeRefreshCheckCount = 0;',
    '    private boolean homeRefreshRetried = false;',
])
assert t.count(old) == 1, "HomeActivity refresh check fields not found"
new = "\n".join([
    '    private int homeRefreshCheckCount = 0;',
    '    private boolean homeRefreshRetried = false;',
    '    // HMTV v1.0.33 D2: 刷新前内存里是否有真台单 + 缺口重试只补一次。parseJson',
    '    // 每次加载都清共享列表(isFirst=true), 刷新后列表空不代表用户本来就没台单。',
    '    private boolean homeRefreshHadRealList = false;',
    '    private boolean homeRefreshGapRetried = false;',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: refresh gap-retry fields (v1.0.33 D2)")
# D2b: HomeActivity 刷新点按处 —— 刷新前先记下内存里是否有真台单。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = "\n".join([
    '                    homeManualRefresh = true;',
    '                    // HMTV v1.0.30: 清掉上次中断加载留下的 skipNextUpdate。refreshEmpty()',
])
assert t.count(old) == 1, "HomeActivity manual refresh click not found"
new = "\n".join([
    '                    homeManualRefresh = true;',
    '                    // HMTV v1.0.33 D2: 刷新前先记下内存里是否有真台单(随后 parseJson',
    '                    // 会清列表)。复核时配置成功但列表空, 且刷新前有台单, 说明是刷新把',
    '                    // 台单弄丢了, 值得再强制重拉一次而不是直接报失败。',
    '                    try { homeRefreshHadRealList = com.github.tvbox.osc.api.ApiConfig.hasRealLiveList(); } catch (Throwable ignored) { homeRefreshHadRealList = false; }',
    '                    // HMTV v1.0.30: 清掉上次中断加载留下的 skipNextUpdate。refreshEmpty()',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: capture pre-refresh real list (v1.0.33 D2)")
# D2c: HomeActivity 复核重发处 —— 缺口重试标志随复核周期复位。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = "\n".join([
    '                    homeRefreshCheckCount = 0;',
    '                    homeRefreshRetried = false;',
])
assert t.count(old) == 1, "HomeActivity refresh check reset not found"
new = "\n".join([
    '                    homeRefreshCheckCount = 0;',
    '                    homeRefreshRetried = false;',
    '                    homeRefreshGapRetried = false;',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: gap-retry flag reset (v1.0.33 D2)")
# D2d: HomeActivity 延时复核 —— 配置成功但列表空的缺口, 再强制重拉一次。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = "\n".join([
    '                if (homeLiveState == com.github.tvbox.osc.api.ApiConfig.LIVE_STATE_FAILED && !homeRefreshRetried) {',
    '                    homeRefreshRetried = true;',
    '                    try { com.github.tvbox.osc.api.ApiConfig.reloadHomeLiveListForManualRefresh(); } catch (Throwable ignored) {}',
    '                    mHandler.postDelayed(homeRefreshCheckRunnable, 2000);',
    '                    return;',
    '                }',
    '                // 仍无真台单: 失败已重试过、或加载超过约 7.5 秒未落定。报失败; 若加载',
])
assert t.count(old) == 1, "HomeActivity refresh check FAILED retry not found"
new = "\n".join([
    '                if (homeLiveState == com.github.tvbox.osc.api.ApiConfig.LIVE_STATE_FAILED && !homeRefreshRetried) {',
    '                    homeRefreshRetried = true;',
    '                    try { com.github.tvbox.osc.api.ApiConfig.reloadHomeLiveListForManualRefresh(); } catch (Throwable ignored) {}',
    '                    mHandler.postDelayed(homeRefreshCheckRunnable, 2000);',
    '                    return;',
    '                }',
    '                // HMTV v1.0.33 D2: 配置成功但列表空的缺口。parseJson 每次加载都清共享',
    '                // 列表(isFirst=true), 若重拉台单没跑起来(地址找不着直接返回), 状态仍是',
    '                // 旧的 READY, 既不 LOADING 也不 FAILED, 上面两条都不触发, 直接掉到',
    '                // 失败 Toast、首页一直空。刷新前有真台单时再强制重拉一次(D1 已保证地址',
    '                // 取自刚解析的配置), 重新复核; 只补一次。注意: 旧列表已被 parseJson 清',
    '                // 掉, 这里没有可“重绘”的旧台单, 只能靠重拉台单把它拉回来, 绝不能在列表',
    '                // 空时报“已刷新”。',
    '                if (homeRefreshHadRealList && !homeRefreshGapRetried) {',
    '                    homeRefreshGapRetried = true;',
    '                    try { com.github.tvbox.osc.api.ApiConfig.reloadHomeLiveListForManualRefresh(); } catch (Throwable ignored) {}',
    '                    mHandler.postDelayed(homeRefreshCheckRunnable, 2000);',
    '                    return;',
    '                }',
    '                // 仍无真台单: 失败已重试过、或加载超过约 7.5 秒未落定。报失败; 若加载',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: refresh gap retry (v1.0.33 D2)")
# D3: ApiConfig.resolveApiUrl — 空地址回写进 Hawk, 自愈毒化的 ""。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '        if (apiUrl == null || apiUrl.trim().isEmpty()) {',
    '            apiUrl = HMTV_DEFAULT_API_URL;',
    '        }',
    '        return apiUrl;',
])
assert t.count(old) == 1, "ApiConfig resolveApiUrl empty fallback not found"
new = "\n".join([
    '        if (apiUrl == null || apiUrl.trim().isEmpty()) {',
    '            apiUrl = HMTV_DEFAULT_API_URL;',
    '            // HMTV v1.0.33 D3: 状态自愈 —— 空地址回写进 Hawk, 洗掉毒化的 ""。',
    '            // 否则 Hawk.API_URL 永久是 "", 设置框预填空白、直读 Hawk 的代码仍拿空串。',
    '            try { Hawk.put(HawkConfig.API_URL, HMTV_DEFAULT_API_URL); } catch (Throwable ignored) {}',
    '        }',
    '        return apiUrl;',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: resolveApiUrl self-heals Hawk (v1.0.33 D3)")
# D4a: ApiConfig — 诊断 URL 脱敏 helper。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = '    private void writeConfigDiag(String resolvedUrl, String outcome) {'
assert t.count(old) == 1, "ApiConfig writeConfigDiag signature not found"
new = "\n".join([
    '    // HMTV v1.0.33 D4: 诊断 URL 脱敏。token=/auth= 参数值写进文件会泄漏凭证, 记成 ***。',
    '    private static String redactDiagUrl(String u) {',
    '        if (u == null) return null;',
    '        String out = u;',
    '        try {',
    '            for (String key : new String[]{"token=", "auth="}) {',
    '                int qi = out.indexOf("?" + key);',
    '                if (qi < 0) qi = out.indexOf("&" + key);',
    '                if (qi >= 0) {',
    '                    int v = qi + 1 + key.length();',
    '                    int e = out.indexOf("&", v);',
    '                    if (e < 0) e = out.length();',
    '                    out = out.substring(0, v) + "***" + out.substring(e);',
    '                }',
    '            }',
    '        } catch (Throwable ignored) {}',
    '        return out;',
    '    }',
    '    private void writeConfigDiag(String resolvedUrl, String outcome) {',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: redactDiagUrl helper (v1.0.33 D4)")
# D4b: ApiConfig.writeConfigDiag — 启用配置地址脱敏。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = '                    cfgInfo = "enabled=" + enabled.size() + " first=" + (a == null ? "null" : (a.isEmpty() ? "EMPTY" : a));'
assert t.count(old) == 1, "ApiConfig writeConfigDiag cfgInfo not found"
new = '                    cfgInfo = "enabled=" + enabled.size() + " first=" + (a == null ? "null" : (a.isEmpty() ? "EMPTY" : redactDiagUrl(a)));'
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: diag cfgInfo redacted (v1.0.33 D4)")
# D4c: ApiConfig.writeConfigDiag — 行内地址脱敏 + 记最终来源与频道数。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '            String line = "HMTV-config-diag " + new java.text.SimpleDateFormat("yyyy-MM-dd HH:mm:ss", java.util.Locale.US).format(new java.util.Date())',
    '                    + " resolved=" + (resolvedUrl == null || resolvedUrl.isEmpty() ? "EMPTY" : resolvedUrl)',
    '                    + " hawk_api_url=" + rawHawk',
    '                    + " " + cfgInfo',
    '                    + " outcome=" + outcome;',
])
assert t.count(old) == 1, "ApiConfig writeConfigDiag line build not found"
new = "\n".join([
    '            String line = "HMTV-config-diag " + new java.text.SimpleDateFormat("yyyy-MM-dd HH:mm:ss", java.util.Locale.US).format(new java.util.Date())',
    '                    + " resolved=" + (resolvedUrl == null || resolvedUrl.isEmpty() ? "EMPTY" : redactDiagUrl(resolvedUrl))',
    '                    + " hawk_api_url=" + redactDiagUrl(rawHawk)',
    '                    + " " + cfgInfo',
    '                    + " outcome=" + outcome;',
    '            // HMTV v1.0.33 D4: 记最终来源(网络/缓存/无)与当时共享列表里的频道数。',
    '            // success=网络拉取成功; 带 cache-ok=用了缓存; fetch/parse-failed=都没拿到。',
    '            String diagSrc = "unknown";',
    '            if ("success".equals(outcome)) diagSrc = "network";',
    '            else if (outcome != null && outcome.contains("cache-ok")) diagSrc = "cache";',
    '            else if ("fetch-failed".equals(outcome) || "parse-failed".equals(outcome)) diagSrc = "none";',
    '            int diagChannels = -1;',
    '            try {',
    '                java.util.List<com.github.tvbox.osc.bean.LiveChannelGroup> diagGroups = getChannelGroupList();',
    '                diagChannels = 0;',
    '                if (diagGroups != null) {',
    '                    for (com.github.tvbox.osc.bean.LiveChannelGroup dg : diagGroups) {',
    '                        if (dg != null && dg.getLiveChannels() != null) diagChannels += dg.getLiveChannels().size();',
    '                    }',
    '                }',
    '            } catch (Throwable ignored) {}',
    '            line = line + " src=" + diagSrc + " channels=" + diagChannels;',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: diag final source + channels (v1.0.33 D4)")
# D4d: ApiConfig.writeConfigDiag — 文件限大小, 超 128KB 从头重写。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '            java.io.File f = new java.io.File(App.getInstance().getFilesDir(), "HMTV-config-diag.txt");',
    '            java.io.FileOutputStream fos = new java.io.FileOutputStream(f, true);',
])
assert t.count(old) == 1, "ApiConfig writeConfigDiag file append not found"
new = "\n".join([
    '            java.io.File f = new java.io.File(App.getInstance().getFilesDir(), "HMTV-config-diag.txt");',
    '            // HMTV v1.0.33 D4: 诊断文件限大小 —— 超过 128KB 就删掉从头重写, 免得无限膨胀。',
    '            try { if (f.exists() && f.length() > 128L * 1024L) f.delete(); } catch (Throwable ignored) {}',
    '            java.io.FileOutputStream fos = new java.io.FileOutputStream(f, true);',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: diag file size cap (v1.0.33 D4)")
# D5a: SettingActivity — 设置页加“诊断信息”行(5 行下面, 不动样稿版式)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
t = p.read_text()
old = '        addSettingRow(root, "版本", "纯直播版", getVersionText());'
assert t.count(old) == 1, "SettingActivity version row not found"
new = "\n".join([
    '        addSettingRow(root, "版本", "纯直播版", getVersionText());',
    '        // HMTV v1.0.33 D5: 诊断信息行 —— Android 11+ 分区存储挡住文件管理器进别的',
    '        // App 的 data 目录, 用户拿不到 HMTV-config-diag.txt。加在 5 行下面, 不动',
    '        // 样稿的 5 行版式; 点开对话框显示诊断全文, 底部“复制”进剪贴板。',
    '        android.widget.LinearLayout diagRow = addSettingRow(root, "诊断信息", "查看配置加载诊断记录", "查看");',
    '        try {',
    '            diagRow.setClickable(true);',
    '            diagRow.setOnClickListener(new android.view.View.OnClickListener() {',
    '                @Override',
    '                public void onClick(android.view.View v) {',
    '                    try { showDiagDialog(); } catch (Throwable ignored) {}',
    '                }',
    '            });',
    '        } catch (Throwable ignored) {}',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("SettingActivity: diag row (v1.0.33 D5)")
# D5b: SettingActivity — 诊断对话框 + 读文件(系统 AlertDialog, 不引新布局)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
t = p.read_text()
old = "\n".join([
    '        return row;',
    '    }',
])
assert t.count(old) == 1, "SettingActivity addSettingRow end not found"
new = "\n".join([
    '        return row;',
    '    }',
    '',
    '    // HMTV v1.0.33 D5: 诊断对话框 —— 系统 AlertDialog + ScrollView + TextView,',
    '    // 不引新布局、不加新 R.id; 读不到文件显示“暂无诊断记录”; “复制”进剪贴板。',
    '    private void showDiagDialog() {',
    '        try {',
    '            final String text = readDiagText();',
    '            final String show = (text == null || text.isEmpty()) ? "暂无诊断记录" : text;',
    '            android.widget.TextView tv = new android.widget.TextView(this.mContext);',
    '            tv.setText(show);',
    '            tv.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 13);',
    '            tv.setTextColor(0xFFF4F4F5);',
    '            int pad = dp(16);',
    '            tv.setPadding(pad, pad, pad, pad);',
    '            android.widget.ScrollView sv = new android.widget.ScrollView(this.mContext);',
    '            sv.addView(tv);',
    '            android.widget.LinearLayout.LayoutParams lp = new android.widget.LinearLayout.LayoutParams(android.widget.LinearLayout.LayoutParams.MATCH_PARENT, dp(400));',
    '            sv.setLayoutParams(lp);',
    '            new android.app.AlertDialog.Builder(SettingActivity.this)',
    '                    .setTitle("诊断信息")',
    '                    .setView(sv)',
    '                    .setPositiveButton("复制", new android.content.DialogInterface.OnClickListener() {',
    '                        @Override',
    '                        public void onClick(android.content.DialogInterface dialog, int which) {',
    '                            try {',
    '                                android.content.ClipboardManager cm = (android.content.ClipboardManager) getSystemService(android.content.Context.CLIPBOARD_SERVICE);',
    '                                if (cm != null) cm.setPrimaryClip(android.content.ClipData.newPlainText("HMTV诊断", show));',
    '                                android.widget.Toast.makeText(SettingActivity.this, "已复制", android.widget.Toast.LENGTH_SHORT).show();',
    '                            } catch (Throwable ignored) {}',
    '                        }',
    '                    })',
    '                    .setNegativeButton("关闭", null)',
    '                    .show();',
    '        } catch (Throwable ignored) {}',
    '    }',
    '    private String readDiagText() {',
    '        try {',
    '            java.io.File f = new java.io.File(com.github.tvbox.osc.base.App.getInstance().getFilesDir(), "HMTV-config-diag.txt");',
    '            if (f == null || !f.exists() || f.length() <= 0) return null;',
    '            long len = f.length();',
    '            if (len > 256L * 1024L) len = 256L * 1024L;',
    '            byte[] buf = new byte[(int) len];',
    '            java.io.FileInputStream fis = new java.io.FileInputStream(f);',
    '            int n = 0;',
    '            int r;',
    '            while (n < buf.length && (r = fis.read(buf, n, buf.length - n)) > 0) n += r;',
    '            try { fis.close(); } catch (Throwable ignored) {}',
    '            return new String(buf, 0, n, "UTF-8");',
    '        } catch (Throwable ignored) {',
    '            return null;',
    '        }',
    '    }',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("SettingActivity: diag dialog (v1.0.33 D5)")
print("v1.0.33 patch OK")
# ================= HMTV v1.0.34 (non-destructive refresh, 2026-12-05) =================
#   用户真机证实(1.0.33): 配置加载成功(诊断 outcome=success src=network)、Hawk 已自愈,
#   但频道 72→0、首页仍空; 点手动刷新源后首页立即变空、30 秒后仍空、进直播返回仍空。
#   Gemini + ChatGPT 两路独立复核已收敛(结论一致, 详见方案文档 v1.0.34 节):
#   - 结构性根因(源码可证): parseJson 每次加载都清共享台单列表(isFirst=true,
#     ApiConfig:882), 新台单还没拉回来就先把 72 频道清零; commitLiveList 的回滚
#     快照是清空后拍的, 滚回去也只有占位组。1.0.33 D1/D2 只修了“找不到台单地址”
#     这一种失败, 对“地址找到了但列表没回填”毫无作用。
#   - D2 另有竞态: 复核轮询 5 次(约 7.5 秒)还 LOADING 就强制开新请求, 新请求
#     generation+1 顶掉正在跑的旧请求(OkGo 默认超时 10 秒), 旧请求就算成功也
#     被丢弃, 只能靠新请求, 新请求再失败首页就一直空。
#   修法(只做评审结论的最小修复, 不加第三套重试, 不猜新根因):
#   A. 非破坏性解析: 外部 M3U 配置(FongMi type-0 / proxy)解析时不清旧频道,
#      只记台单地址, 真频道由 finishLiveLoad 校验通过、commitLiveList 成功时
#      才替换; 内嵌 JSON 仍用原 loadLives, 但加失败保护(失败恢复解析前快照)。
#      解析开始先清 sLastConfigLiveUrl(防旧地址当新地址用); 旧占位组随新地址换掉。
#   B. D2 缺口重试只在 IDLE 时补位; LOADING 继续等(轮询延到 8 次约 12 秒, 盖住
#      10 秒超时); 成功须同时满足 READY 与有真台单(1.0.34 A 起旧频道还在, 只看
#      hasReal 会在新台单没回来时误报“已刷新”); READY 但列表空是异常, 只记日志。
#   C. finishLiveLoad 提交成功后无条件发一次 TYPE_HOME_LIVE_CHANGED(READY→READY
#      时 changed=false, 只靠 changed 发事件会漏掉这次重绘)。
#   D. 诊断扩到重拉那步: 请求入口 / 版本门决策 / 提交结果 / 事件是否发出, 各记一行。
# A2: ApiConfig.parseJson 开始 —— 先清掉上次的台单地址(防旧地址当新地址用)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '    private void parseJson(String apiUrl, String jsonStr, String configPrefix, String configName, boolean isFirst) {',
    '        boolean isMulti = configPrefix != null && !configPrefix.isEmpty();',
])
assert t.count(old) == 1, "ApiConfig parseJson 5-arg head not found"
new = "\n".join([
    '    private void parseJson(String apiUrl, String jsonStr, String configPrefix, String configName, boolean isFirst) {',
    '        // HMTV v1.0.34: 每次解析开始先清掉上次的台单地址 —— 新配置若没 lives、或解析',
    '        // 失败, 绝不能让旧地址当新地址用(重拉会拉到旧台单)。新地址由下面的 FongMi /',
    '        // proxy 分支重新记进 sLastConfigLiveUrl(1.0.33 D1)。',
    '        try { sLastConfigLiveUrl = null; } catch (Throwable ignored) {}',
    '        boolean isMulti = configPrefix != null && !configPrefix.isEmpty();',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: parseJson clears stale live URL (v1.0.34 A)")
# A1: ApiConfig.parseJson —— 外部 M3U 配置解析时不清旧频道(非破坏性解析)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '        // takagen99: Check if Live URL is setup in Settings, if no, get from File Config',
    '        if (isFirst) liveChannelGroupList.clear();           //修复从后台切换重复加载频道列表',
])
assert t.count(old) == 1, "ApiConfig parseJson live clear not found"
new = "\n".join([
    '        // takagen99: Check if Live URL is setup in Settings, if no, get from File Config',
    '        // HMTV v1.0.34 A: 非破坏性解析 —— 旧频道先留着, 别在解析阶段清掉。parseJson 每次',
    '        // 加载都清共享列表(isFirst=true), 新台单还没拉回来就先把 72 频道清零; 若随后',
    '        // requestLiveList 没跑起来/失败, 首页一直空, 且 commitLiveList 的回滚快照是',
    '        // 清空后拍的, 滚回去也只有占位组。外部 M3U 配置(FongMi type-0 / proxy)只记',
    '        // 台单地址, 真频道由 finishLiveLoad 校验通过、commitLiveList 成功时才替换。',
    '        boolean hmtvExternalM3u = false;',
    '        java.util.List<com.github.tvbox.osc.bean.LiveChannelGroup> hmtvPreParseGroups = null;',
    '        try { hmtvPreParseGroups = new java.util.ArrayList<>(liveChannelGroupList); } catch (Throwable ignored) {}',
    '        if (isFirst) {',
    '            try {',
    '                if (infoJson.has("lives") && infoJson.get("lives").getAsJsonArray() != null && infoJson.get("lives").getAsJsonArray().size() > 0) {',
    '                    com.google.gson.JsonObject hmtvLives0 = infoJson.get("lives").getAsJsonArray().get(0).getAsJsonObject();',
    '                    String hmtvLivesStr = hmtvLives0.toString();',
    '                    if (hmtvLivesStr.contains("proxy://")) {',
    '                        hmtvExternalM3u = true;',
    '                    } else if (hmtvLives0.has("type") && "0".equals(hmtvLives0.get("type").getAsString()) && hmtvLives0.has("url")) {',
    '                        String hmtvU = hmtvLives0.get("url").getAsString();',
    '                        if (hmtvU != null && hmtvU.trim().startsWith("http")) hmtvExternalM3u = true;',
    '                    }',
    '                }',
    '            } catch (Throwable ignored) {}',
    '            // 外部 M3U: 不清旧频道(等新台单提交成功再替换); 内嵌 JSON/无 lives: 原样清掉重建。',
    '            if (!hmtvExternalM3u) liveChannelGroupList.clear();',
    '        }',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: parseJson non-destructive clear (v1.0.34 A)")
# A3: ApiConfig.parseJson 内嵌 JSON —— loadLives 加失败保护(失败恢复解析前快照)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '                    // if FongMi Live URL Formatting exists',
    '                    if (!lives.contains("type")) {',
    '                        loadLives(infoJson.get("lives").getAsJsonArray());',
    '                        synchronized (LIVE_LOAD_LOCK) { liveDataVersion++; }',
    '                    } else {',
])
assert t.count(old) == 1, "ApiConfig parseJson embedded loadLives not found"
new = "\n".join([
    '                    // if FongMi Live URL Formatting exists',
    '                    if (!lives.contains("type")) {',
    '                        // HMTV v1.0.34 A: 内嵌 JSON 仍用原 loadLives, 但加失败保护 ——',
    '                        // loadLives 先清列表再逐条解析, 中途抛异常会把旧列表毁成半空。',
    '                        // 失败时恢复解析前的快照, 绝不比解析前更空。',
    '                        try {',
    '                            loadLives(infoJson.get("lives").getAsJsonArray());',
    '                            synchronized (LIVE_LOAD_LOCK) { liveDataVersion++; }',
    '                        } catch (Throwable hmtvTh) {',
    '                            hmtvTh.printStackTrace();',
    '                            try {',
    '                                if (hmtvPreParseGroups != null) {',
    '                                    liveChannelGroupList.clear();',
    '                                    liveChannelGroupList.addAll(hmtvPreParseGroups);',
    '                                }',
    '                            } catch (Throwable ignored) {}',
    '                        }',
    '                    } else {',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: embedded loadLives failure protection (v1.0.34 A)")
# A4: ApiConfig.parseJson —— 旧占位组随新地址换掉(防重拉扫描拿到旧地址)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '                // 去重: 多配置模式下相同直播地址不重复添加',
    '                boolean liveDup = false;',
    '                for (LiveChannelGroup exist : liveChannelGroupList) {',
    '                    if (exist.getGroupName() != null && exist.getGroupName().equals(liveURL_final)) { liveDup = true; break; }',
    '                }',
])
assert t.count(old) == 1, "ApiConfig placeholder dedupe not found"
new = "\n".join([
    '                // HMTV v1.0.34 A: 旧占位组先清掉 —— 1.0.34 起解析不再清旧频道, 若台单地址',
    '                // 换了, 旧占位组(旧地址)会留在列表里; 重拉的占位扫描取第一个, 会拿到旧地址。',
    '                // 只清占位组(http://127.0.0.1 开头), 真频道不动; 再按新地址去重添加。',
    '                try {',
    '                    java.util.Iterator<com.github.tvbox.osc.bean.LiveChannelGroup> hmtvIt = liveChannelGroupList.iterator();',
    '                    while (hmtvIt.hasNext()) {',
    '                        com.github.tvbox.osc.bean.LiveChannelGroup hmtvG = hmtvIt.next();',
    '                        if (hmtvG != null && hmtvG.getGroupName() != null && hmtvG.getGroupName().trim().startsWith("http://127.0.0.1") && !hmtvG.getGroupName().equals(liveURL_final)) hmtvIt.remove();',
    '                    }',
    '                } catch (Throwable ignored) {}',
    '                // 去重: 多配置模式下相同直播地址不重复添加',
    '                boolean liveDup = false;',
    '                for (LiveChannelGroup exist : liveChannelGroupList) {',
    '                    if (exist.getGroupName() != null && exist.getGroupName().equals(liveURL_final)) { liveDup = true; break; }',
    '                }',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: stale placeholder cleanup (v1.0.34 A)")
# D0: ApiConfig —— 台单加载诊断 helper(与 writeConfigDiag 同一文件、同一 128KB 上限)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = '    private void writeConfigDiag(String resolvedUrl, String outcome) {'
assert t.count(old) == 1, "ApiConfig writeConfigDiag signature not found"
new = "\n".join([
    '    // HMTV v1.0.34: 台单加载诊断行 —— 与 writeConfigDiag 同一文件(HMTV-config-diag.txt),',
    '    // 同一 128KB 上限, 只记加载过程(请求/版本门/提交/事件), 不写令牌/凭证。绝不能抛。',
    '    private static void writeLiveDiag(String detail) {',
    '        try {',
    '            if (detail == null) detail = "";',
    '            String line = "HMTV-config-diag " + new java.text.SimpleDateFormat("yyyy-MM-dd HH:mm:ss", java.util.Locale.US).format(new java.util.Date()) + " " + detail;',
    '            android.util.Log.i("HMTV", line);',
    '            java.io.File f = new java.io.File(App.getInstance().getFilesDir(), "HMTV-config-diag.txt");',
    '            try { if (f.exists() && f.length() > 128L * 1024L) f.delete(); } catch (Throwable ignored) {}',
    '            java.io.FileOutputStream fos = new java.io.FileOutputStream(f, true);',
    '            fos.write(line.getBytes("UTF-8"));',
    '            fos.write(10);',
    '            fos.flush();',
    '            fos.close();',
    '        } catch (Throwable ignored) {}',
    '    }',
    '    // HMTV v1.0.34: 数共享列表里的频道总数(诊断用, 提交前后对照)。',
    '    private static int countLiveChannels() {',
    '        try {',
    '            java.util.List<com.github.tvbox.osc.bean.LiveChannelGroup> hmtvGs = com.github.tvbox.osc.api.ApiConfig.get().getChannelGroupList();',
    '            int hmtvN = 0;',
    '            if (hmtvGs != null) {',
    '                for (com.github.tvbox.osc.bean.LiveChannelGroup hmtvG : hmtvGs) {',
    '                    if (hmtvG != null && hmtvG.getLiveChannels() != null) hmtvN += hmtvG.getLiveChannels().size();',
    '                }',
    '            }',
    '            return hmtvN;',
    '        } catch (Throwable ignored) {',
    '            return -1;',
    '        }',
    '    }',
    '    private void writeConfigDiag(String resolvedUrl, String outcome) {',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: live diag helpers (v1.0.34 D)")
# D1: ApiConfig.requestLiveList —— 请求入口诊断(URL、force、generation)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '        final int gen = genTmp;',
    '        setLiveState(LIVE_STATE_LOADING);',
])
assert t.count(old) == 1, "ApiConfig requestLiveList gen not found"
new = "\n".join([
    '        final int gen = genTmp;',
    '        // HMTV v1.0.34 diag: 重拉入口 —— 记 URL、force、generation。',
    '        writeLiveDiag("live-request url=" + redactDiagUrl(url) + " force=" + force + " gen=" + gen);',
    '        setLiveState(LIVE_STATE_LOADING);',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: live-request diag (v1.0.34 D)")
# D3a: ApiConfig.finishLiveLoad —— 记提交前状态与频道数、版本门变量。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '    private static void finishLiveLoad(int gen, String url, String body, boolean httpOk) {',
    '        com.google.gson.JsonArray arr = null;',
    '        boolean valid = false;',
])
assert t.count(old) == 1, "ApiConfig finishLiveLoad head not found"
new = "\n".join([
    '    private static void finishLiveLoad(int gen, String url, String body, boolean httpOk) {',
    '        // HMTV v1.0.34 diag: 记提交前状态与频道数(与提交后对照)、版本门变量。',
    '        int hmtvStateBefore = getLiveState();',
    '        int hmtvChannelsBefore = countLiveChannels();',
    '        String hmtvVer = "";',
    '        boolean hmtvVerChecked = false;',
    '        boolean hmtvVerOk = true;',
    '        com.google.gson.JsonArray arr = null;',
    '        boolean valid = false;',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: finishLiveLoad before-values (v1.0.34 D)")
# D2: ApiConfig.finishLiveLoad —— 版本门决策诊断(URL、解析出的版本、通过/拒绝)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = '                if (valid && !isPlaylistVersionAcceptable(body, url)) valid = false;'
assert t.count(old) == 1, "ApiConfig version gate not found"
new = "\n".join([
    '                // HMTV v1.0.34 diag: 版本门决策。只在 valid 时查门; 门不过则 valid=false。',
    '                try { hmtvVer = parsePlaylistVersion(body); } catch (Throwable ignored) {}',
    '                if (valid) {',
    '                    hmtvVerChecked = true;',
    '                    hmtvVerOk = isPlaylistVersionAcceptable(body, url);',
    '                    if (!hmtvVerOk) valid = false;',
    '                }',
    '                writeLiveDiag("live-version url=" + redactDiagUrl(url) + " version=" + (hmtvVer == null || hmtvVer.isEmpty() ? "MISSING" : hmtvVer) + " accepted=" + (hmtvVerChecked ? String.valueOf(hmtvVerOk) : "skipped") + " valid=" + valid);',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: version-gate diag (v1.0.34 D)")
# D3c: ApiConfig.finishLiveLoad —— 世代过期丢弃也记一行。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '            if (gen != liveRequestGeneration) {',
    '                // Stale: superseded by a newer request or a config change. Its',
    '                // waiters were already notified SUPERSEDED; notify nobody here.',
    '                return;',
    '            }',
])
assert t.count(old) == 1, "ApiConfig finishLiveLoad stale return not found"
new = "\n".join([
    '            if (gen != liveRequestGeneration) {',
    '                // Stale: superseded by a newer request or a config change. Its',
    '                // waiters were already notified SUPERSEDED; notify nobody here.',
    '                // HMTV v1.0.34 diag: 世代过期丢弃(旧请求的成功也被丢弃, 只能靠新请求)。',
    '                writeLiveDiag("live-finish gen=" + gen + "/" + liveRequestGeneration + " discarded=stale httpOk=" + httpOk + " valid=" + valid + " channelsBefore=" + hmtvChannelsBefore + " stateBefore=" + hmtvStateBefore);',
    '                return;',
    '            }',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: stale-discard diag (v1.0.34 D)")
# D3d + C: ApiConfig.finishLiveLoad —— 提交结果诊断 + 提交成功后无条件发事件。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = p.read_text()
old = "\n".join([
    '        LiveLoadResult result = ok ? LiveLoadResult.SUCCESS : LiveLoadResult.FAILED;',
    '        for (LiveLoadCallback c : toNotify) {',
    '            try {',
    '                c.onLiveListLoaded(result);',
    '            } catch (Throwable th) {',
    '                th.printStackTrace();',
    '            }',
    '        }',
    '        if (changed) postLiveChanged();',
])
assert t.count(old) == 1, "ApiConfig finishLiveLoad notify tail not found"
new = "\n".join([
    '        LiveLoadResult result = ok ? LiveLoadResult.SUCCESS : LiveLoadResult.FAILED;',
    '        for (LiveLoadCallback c : toNotify) {',
    '            try {',
    '                c.onLiveListLoaded(result);',
    '            } catch (Throwable th) {',
    '                th.printStackTrace();',
    '            }',
    '        }',
    '        // HMTV v1.0.34 diag: 提交结果 —— gen 对 currentGen、valid、版本门、commit、',
    '        // 提交前后频道数、提交前后状态。',
    '        int hmtvStateAfter = getLiveState();',
    '        int hmtvChannelsAfter = countLiveChannels();',
    '        String hmtvCommit = !valid ? "skipped" : (ok ? "ok" : "failed");',
    '        writeLiveDiag("live-finish gen=" + gen + "/" + getLiveRequestGeneration() + " httpOk=" + httpOk + " valid=" + valid + " versionOk=" + (hmtvVerChecked ? String.valueOf(hmtvVerOk) : "skipped") + " commit=" + hmtvCommit + " channels=" + hmtvChannelsBefore + "->" + hmtvChannelsAfter + " state=" + hmtvStateBefore + "->" + hmtvStateAfter);',
    '        // HMTV v1.0.34 C: 提交成功后无条件发一次事件。state 若本来已是 READY、提交后',
    '        // 仍是 READY, changed=false, 只靠 changed 发事件会漏掉这次重绘, 列表已换新',
    '        // 但网格不刷新。ok 时必发一次; changed||ok 合并成一次调用, 不重复发。',
    '        boolean hmtvPosted = (changed || ok);',
    '        if (hmtvPosted) postLiveChanged();',
    '        // HMTV v1.0.34 diag: 事件是否发出。',
    '        writeLiveDiag("live-event posted=" + hmtvPosted + " changed=" + changed + " ok=" + ok);',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("ApiConfig: finish diag + unconditional event (v1.0.34 C/D)")
# B1: HomeActivity 复核 —— 成功须同时满足 READY 与有真台单(防旧频道误报)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = "\n".join([
    '                if (com.github.tvbox.osc.api.ApiConfig.hasRealLiveList()) {',
    '                    // 补发一次事件: 兜住刷新分支发事件时 fragment 尚未注册/创建的丢失情况;',
])
assert t.count(old) == 1, "HomeActivity refresh check success not found"
new = "\n".join([
    '                // HMTV v1.0.34 B: 成功须同时满足 READY 与有真台单。1.0.34 A 起解析不再',
    '                // 清旧频道, 刷新中旧频道还在, 只看 hasReal 会在新台单还没回来时误报“已刷新”。',
    '                if (com.github.tvbox.osc.api.ApiConfig.hasRealLiveList() && com.github.tvbox.osc.api.ApiConfig.getLiveState() == com.github.tvbox.osc.api.ApiConfig.LIVE_STATE_READY) {',
    '                    // 补发一次事件: 兜住刷新分支发事件时 fragment 尚未注册/创建的丢失情况;',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: refresh success needs READY+real list (v1.0.34 B)")
# B2: HomeActivity 复核 —— READY 但列表空是异常状态, 只记日志。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = '                int homeLiveState = com.github.tvbox.osc.api.ApiConfig.getLiveState();'
assert t.count(old) == 1, "HomeActivity homeLiveState decl not found"
new = "\n".join([
    '                int homeLiveState = com.github.tvbox.osc.api.ApiConfig.getLiveState();',
    '                // HMTV v1.0.34 B: READY 但列表空是异常状态(正常 READY 应有真台单), 只记',
    '                // 日志, 不当成功、也不在这里重试; 下面按 LOADING/FAILED/IDLE 分流处理。',
    '                if (homeLiveState == com.github.tvbox.osc.api.ApiConfig.LIVE_STATE_READY) {',
    '                    try { android.util.Log.w("HMTV", "refresh check: READY but no real live list"); } catch (Throwable ignored) {}',
    '                }',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: READY-but-empty log (v1.0.34 B)")
# B3: HomeActivity 复核 —— LOADING 继续等, 轮询延到 8 次(盖住 10 秒超时)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = '                if (homeLiveState == com.github.tvbox.osc.api.ApiConfig.LIVE_STATE_LOADING && homeRefreshCheckCount < 5) {'
assert t.count(old) == 1, "HomeActivity LOADING poll not found"
new = "\n".join([
    '                // HMTV v1.0.34 B: LOADING 继续等 —— OkGo 默认超时 10 秒, 5 次轮询(7.5 秒)',
    '                // 就停会把还没超时的请求误判为“没跑起来”。8 次(12 秒)盖住 10 秒超时。',
    '                if (homeLiveState == com.github.tvbox.osc.api.ApiConfig.LIVE_STATE_LOADING && homeRefreshCheckCount < 8) {',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: LOADING poll extended (v1.0.34 B)")
# B4: HomeActivity 复核 —— 缺口重试只在 IDLE 时补位(修 D2 竞态)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = "\n".join([
    '                // HMTV v1.0.33 D2: 配置成功但列表空的缺口。parseJson 每次加载都清共享',
    '                // 列表(isFirst=true), 若重拉台单没跑起来(地址找不着直接返回), 状态仍是',
    '                // 旧的 READY, 既不 LOADING 也不 FAILED, 上面两条都不触发, 直接掉到',
    '                // 失败 Toast、首页一直空。刷新前有真台单时再强制重拉一次(D1 已保证地址',
    '                // 取自刚解析的配置), 重新复核; 只补一次。注意: 旧列表已被 parseJson 清',
    '                // 掉, 这里没有可“重绘”的旧台单, 只能靠重拉台单把它拉回来, 绝不能在列表',
    '                // 空时报“已刷新”。',
    '                if (homeRefreshHadRealList && !homeRefreshGapRetried) {',
    '                    homeRefreshGapRetried = true;',
    '                    try { com.github.tvbox.osc.api.ApiConfig.reloadHomeLiveListForManualRefresh(); } catch (Throwable ignored) {}',
    '                    mHandler.postDelayed(homeRefreshCheckRunnable, 2000);',
    '                    return;',
    '                }',
])
assert t.count(old) == 1, "HomeActivity D2 gap retry not found"
new = "\n".join([
    '                // HMTV v1.0.34 B: 缺口重试只在 IDLE 时补位。刷新前 invalidateLiveLoad-',
    '                // ForConfigChange 已把状态置成 IDLE, 所以“配置成功但列表空”时状态应是',
    '                // IDLE(请求根本没发起), 而不是 1.0.33 假设的“旧 READY”。LOADING 时绝不',
    '                // 能强制开新请求(新请求 generation+1 会顶掉正在跑的旧请求, 旧请求就算',
    '                // 成功也被丢弃; OkGo 默认超时 10 秒, 轮询 7.5 秒就重试会丢掉一次本可',
    '                // 成功的回包); FAILED 已有上面的一次重试; READY 但列表空是异常状态,',
    '                // 只记日志不重试。刷新前有真台单时再强制重拉一次(D1 已保证地址取自刚',
    '                // 解析的配置), 重新复核; 只补一次。',
    '                if (homeLiveState == com.github.tvbox.osc.api.ApiConfig.LIVE_STATE_IDLE && homeRefreshHadRealList && !homeRefreshGapRetried) {',
    '                    homeRefreshGapRetried = true;',
    '                    try { com.github.tvbox.osc.api.ApiConfig.reloadHomeLiveListForManualRefresh(); } catch (Throwable ignored) {}',
    '                    mHandler.postDelayed(homeRefreshCheckRunnable, 2000);',
    '                    return;',
    '                }',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: gap retry IDLE-only (v1.0.34 B)")
# B5: HomeActivity 复核 —— 失败文案里的轮询时长随 B3 改成约 12 秒。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = '                // 仍无真台单: 失败已重试过、或加载超过约 7.5 秒未落定。报失败; 若加载'
assert t.count(old) == 1, "HomeActivity 7.5s comment not found"
new = '                // 仍无真台单: 失败已重试过、或加载超过约 12 秒未落定。报失败; 若加载'
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: poll timeout comment (v1.0.34 B)")
print("v1.0.34 patch OK")
# ================= HMTV v1.0.35 (manual refresh does not rebuild ViewPager, 2026-12-05) =================
#   模拟器实测(1.0.34, Appetize Pixel 7 / Android 13): 点手动刷新源, 同步时间更新
#   (刷新执行了), 但首页立刻变空、等 20 秒仍空、点直播导航也不恢复, 只有重启才回来;
#   诊断 live-finish 却显示 commit=ok、频道 0->72、事件 posted=true —— 数据到了,
#   网格没重画。两路调查员并行追查, 根因收敛(详见方案文档 v1.0.35 节):
#   - 每次刷新必走 getSort → sortResult 观察者 → initViewPager 重建 ViewPager。
#     adjustSort 恒补一个 "my0", sort 永非空, initViewPager 每次刷新必跑; 它只
#     append 不 clear、换新 adapter; setAdapter → removeAllViews() 摘掉正在显示
#     的 UserFragment 的 view; HomePageAdapter.destroyItem 只 hide 不 detach,
#     view 成孤儿永不加回; 数据重绘画进孤儿视图, 屏幕空白; 只有重启(新进程、只建
#     一次 adapter)能恢复。1.0.28/1.0.33/1.0.34 修的都是数据、事件层, 不在这一层。
#   Gemini + ChatGPT 两路独立复核(结论一致, 详见方案文档 v1.0.35 节):
#   - 孤儿化机制大方向成立, 但未完全证实(缺判别实验; 数据层空 / LoadSir 盖子同症状
#     未排除); 原先三项捆绑修法全部否决: 修复 1 按原文写会恒等、连首次启动都跳过,
#     且只比 id 太粗; 修复 2 “全新 fragment”是错的(clear 清不掉 FragmentManager
#     里的旧 fragment, 按 tag 仍复用旧实例), 且改 destroyItem 有切页副作用;
#     修复 3 前提在 main 分支定位不到 Fix A 原文、与本次空白无关。
#   - 两路首选同一个最小修法: 手动刷新根本不重建 ViewPager, 只重新拉数据、发事件
#     让已有的 UserFragment 原地重画网格。
#   修法(只做这一项最小修法, 不捆绑、不多做):
#   C1. initViewPager 只在首次构建时执行: 入口处守卫 —— mViewPager 已有 adapter
#      时直接 return; 只有 adapter 为空(首次构建)才往下走。观察者照常更新 sortAdapter
#      (setNewData), 刷新只走数据事件(TYPE_HOME_LIVE_CHANGED → UserFragment.refresh()
#      → refreshHomeChannelGrid() 原地重画, 每次重读共享列表, 台单变了能联动)。
#      refreshEmpty() 的恢复路径不受影响: 它调 initViewPager(null) 时若 adapter 为
#      空仍可建; 若 adapter 已存在但首页为空, 靠事件重画恢复, 不走重建。
#      不碰 HomePageAdapter.destroyItem, 不改 parseJson 的 type 判断(Fix A 加固拆出,
#      以后单独做)。1.0.34 的诊断(live-request/live-version/live-finish/live-event、
#      D1/D3/D5)全部保留。
# C1: HomeActivity.initViewPager —— 只在首次构建时执行(手动刷新不重建 ViewPager)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = p.read_text()
old = "\n".join([
    '    private void initViewPager(AbsSortXml absXml) {',
    '        if (sortAdapter.getData().size() > 0) {',
])
assert t.count(old) == 1, "HomeActivity initViewPager head not found"
new = "\n".join([
    '    private void initViewPager(AbsSortXml absXml) {',
    '        // HMTV v1.0.35: 只在首次构建时执行 —— 手动刷新不重建 ViewPager。',
    '        // 每次刷新都调 initViewPager 会换新 adapter, setAdapter → removeAllViews()',
    '        // 摘掉正在显示的 UserFragment 的 view; HomePageAdapter.destroyItem 只 hide',
    '        // 不 detach, view 成孤儿永不加回, 数据重绘也画进孤儿视图, 首页空白, 只有',
    '        // 重启恢复。纯直播 sort 恒为 ["my0"], 分类不会变, 首次建好后不需要重建;',
    '        // 台单变化走 TYPE_HOME_LIVE_CHANGED 事件, 已有的 UserFragment 原地重画网格',
    '        // (refreshHomeChannelGrid 每次重读共享列表), 联动不受影响。refreshEmpty()',
    '        // 的恢复路径不受影响: 它调 initViewPager(null) 时若 adapter 为空仍可建;',
    '        // 若 adapter 已存在但首页为空, 靠事件重画恢复, 不走重建。',
    '        if (mViewPager != null && mViewPager.getAdapter() != null) return;',
    '        if (sortAdapter.getData().size() > 0) {',
])
t = t.replace(old, new, 1)
p.write_text(t)
print("HomeActivity: initViewPager first-build-only (v1.0.35)")
print("v1.0.35 patch OK")
# ================= HMTV v1.0.36 (sidebar 收藏 opens the 收藏 group, 2026-12-06) =================
#   故障: 侧边栏点“收藏”直接进播放器、只见正在播的频道, 看不到收藏列表。
#   长按收藏本身正常(Hawk 已存、Toast 正常、收藏组已生成)。
#   根因(两路评审 Gemini + ChatGPT 独立确认, 结论一致):
#   - HomeActivity switchNav(3) 无参调 jumpActivity(LivePlayActivity.class)。
#   - LivePlayActivity 没有 showFav 处理; initLiveState() 结尾把左面板设为
#     INVISIBLE, 并选中上次播放的分组, 不是收藏组。
#   - 收藏组 injectFavGroup() 确实在分组列表 0 号位生成了, 但被隐藏且未被选中。
#   修法: 方案 B(两路评审一致推荐)——不新增 flag, 复用已有的 groupIndex /
#   channelIndex 参数, channelIndex = -1 表示“只选组、不切台”的浏览信号。
#   但按任务书字面写方案 B 会失败, 写补丁前逐行核对上游 + 已打补丁代码后发现三处
#   必须补的缺口(均已证实, 非推测):
#   缺口 1(方案 B 前提不成立, 且有害): 任务书称“首页算不出收藏组下标, 须把注入
#     点上移到共享层”。实际 injectFavGroup() 只在收藏非空时插入, 且固定
#     add(0, favGroup) + reindexGroups(), 所以播放器列表里收藏组恒为 0 号位,
#     首页只读 Hawk 判空即可算出下标 0, 不需要共享层注入; 而注入共享层会让首页
#     网格(UserFragment.refreshHomeChannelGrid 读 ApiConfig 共享列表)多出一格
#     “收藏”, 破坏已确认的样稿版式, 且共享层收藏会随长按切换而变旧(播放器每次
#     入口重建, 共享层不重建)。所以不做共享层注入; 按名校验放在播放器侧(见 F2)。
#   缺口 2(-1 会被吃掉): 已打补丁的 initLiveState() 有两处拦截 -1——v1.0.23
#     round 3 旧入口分支把 -1 判越界、用 homeSafeLastChannel() 换成上次播放;
#     round 5 终点检查见 -1 就 Toast“暂无可播放频道”并 finish()。不改这两处,
#     -1 到不了 selectChannelGroup(), 故障原样复发。F2a/F2b 只放行“组名确为
#     收藏”的 -1, 其余照旧。
#   缺口 3(showChannelList 会盖掉收藏组): showChannelList() 按“当前正在播的
#     台”(静态 currentChannelGroupIndex, 上次播放的分组)重载频道列表并聚焦,
#     若直接在 selectChannelGroup(收藏, -1) 后调用它, 面板显示的是上次播放的
#     分组, 不是收藏。F2c 先把 current* 指向收藏组(第 1 条用于聚焦, 此时并未
#     播放; 选台后 playChannel() 会重写), 再调 showChannelList()。
#   不做的: 不新增 Intent extra 键、不改 INVISIBLE 收尾、不碰定时器、不碰
#   AndroidManifest 启动模式、不引入 onNewIntent、不改 injectFavGroup()/Hawk。
# F1: HomeActivity.switchNav(3) —— 先判空, 非空带 groupIndex=0 / channelIndex=-1 进播放器。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = read(p)
old = "\n".join([
    '        if (index == 3) {',
    '            jumpActivity(LivePlayActivity.class);',
    '            return;',
    '        }',
])
assert t.count(old) == 1, "HomeActivity switchNav(3) anchor not found"
new = "\n".join([
    '        if (index == 3) {',
    '            // HMTV v1.0.36: 侧栏“收藏”直接定位到直播收藏分组浏览, 不切台。',
    '            // 收藏组在播放器列表里恒为 0 号位(injectFavGroup() 只在收藏非空时插入,',
    '            // 且固定 add(0, favGroup) + reindexGroups(); 共享层不含收藏组, 不做',
    '            // 共享层注入, 首页网格也不因此多出一格)。先判空: 无收藏不启动播放器。',
    '            java.util.Set<String> favNames = Hawk.get("live_fav_channels", new java.util.HashSet<String>());',
    '            if (favNames == null || favNames.isEmpty()) {',
    '                Toast.makeText(HomeActivity.this, "暂无收藏", Toast.LENGTH_SHORT).show();',
    '                return;',
    '            }',
    '            // channelIndex = -1 是“只选组、不切台”的浏览信号(已有参数, 不新增 extra 键);',
    '            // 播放器侧 initLiveState() 认 -1: 只加载收藏组数据、展开左面板, 不播放。',
    '            android.os.Bundle favBundle = new android.os.Bundle();',
    '            favBundle.putInt("groupIndex", 0);',
    '            favBundle.putInt("channelIndex", -1);',
    '            jumpActivity(LivePlayActivity.class, favBundle);',
    '            return;',
    '        }',
])
t = t.replace(old, new, 1)
write(p, t)
print("HomeActivity: switchNav(3) -> fav group browse (v1.0.36)")
# F2a: LivePlayActivity.initLiveState() 旧入口分支 —— “收藏”组的 -1 浏览信号放行。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
old = "\n".join([
    '            } else {',
    '                // 旧入口（无名字）：只校验下标范围；越界则按上次播放恢复（结果再做一次越界校验）',
])
assert t.count(old) == 1, "initLiveState() old-entry anchor not found"
new = "\n".join([
    '            } else if (lastLiveChannelIndex == -1 && lastChannelGroupIndex >= 0 && lastChannelGroupIndex < liveChannelGroupList.size()',
    '                    && liveChannelGroupList.get(lastChannelGroupIndex) != null',
    '                    && "收藏".equals(liveChannelGroupList.get(lastChannelGroupIndex).getGroupName())) {',
    '                // HMTV v1.0.36: 浏览模式(首页侧栏“收藏”带 channelIndex=-1 进来)——只选组、不切台。',
    '                // -1 是已有 groupIndex/channelIndex 参数的合法取值, 不是新增 extra 键;',
    '                // 组名按名校验: 只有该下标确实是 injectFavGroup() 插入的“收藏”组才保留 -1',
    '                // (收藏为空或改名导致收藏组不存在时, 下标 0 是真实分组, 必须回退上次播放)。',
    '            } else {',
    '                // 旧入口（无名字）：只校验下标范围；越界则按上次播放恢复（结果再做一次越界校验）',
])
t = t.replace(old, new, 1)
write(p, t)
print("LivePlayActivity: initLiveState() fav browse passthrough (v1.0.36)")
# F2b: LivePlayActivity.initLiveState() 终点检查 —— “收藏”组的 -1 不触发退出。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
old = "\n".join([
    '        com.github.tvbox.osc.bean.LiveChannelGroup homeLastGroup = liveChannelGroupList.get(lastChannelGroupIndex);',
    '        if (homeLastGroup == null || homeLastGroup.getLiveChannels() == null || lastLiveChannelIndex < 0 || lastLiveChannelIndex >= homeLastGroup.getLiveChannels().size()) {',
])
assert t.count(old) == 1, "initLiveState() final check anchor not found"
new = "\n".join([
    '        com.github.tvbox.osc.bean.LiveChannelGroup homeLastGroup = liveChannelGroupList.get(lastChannelGroupIndex);',
    '        // HMTV v1.0.36: 浏览模式(channelIndex == -1 且该组是“收藏”组)是合法的——',
    '        // selectChannelGroup(group, false, -1) 只加载分组数据、不切台; -1 在此放行,',
    '        // 不触发“暂无可播放频道”退出。其余情况仍按原有规则校验频道下标。',
    '        boolean homeBrowseFav = lastLiveChannelIndex == -1 && homeLastGroup != null && "收藏".equals(homeLastGroup.getGroupName());',
    '        if (homeLastGroup == null || homeLastGroup.getLiveChannels() == null || (!homeBrowseFav && (lastLiveChannelIndex < 0 || lastLiveChannelIndex >= homeLastGroup.getLiveChannels().size()))) {',
])
t = t.replace(old, new, 1)
write(p, t)
print("LivePlayActivity: initLiveState() final check allows fav browse (v1.0.36)")
# F2c: LivePlayActivity.initLiveState() 结尾 —— 浏览模式展开左面板。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
old = "\n".join([
    '        liveChannelGroupAdapter.setNewData(liveChannelGroupList);',
    '        selectChannelGroup(lastChannelGroupIndex, false, lastLiveChannelIndex);',
    '    }',
])
assert t.count(old) == 1, "initLiveState() tail anchor not found"
new = "\n".join([
    '        liveChannelGroupAdapter.setNewData(liveChannelGroupList);',
    '        selectChannelGroup(lastChannelGroupIndex, false, lastLiveChannelIndex);',
    '        // HMTV v1.0.36: 浏览模式(channelIndex == -1)——上面只加载了收藏组数据、没切台;',
    '        // 把“当前分组”指向收藏组后走既有路径展开左面板, 让用户直接看到收藏列表。',
    '        // 不直接 setVisibility(VISIBLE): showChannelList() 负责滚动定位、焦点、250ms',
    '        // 滑入动画和 6 秒自动隐藏(与正常打开频道列表一致; 方向键/滚动会重新计时)。',
    '        // currentLiveChannelIndex 置 0 只为让面板聚焦到收藏第 1 条(可上下导航、点按播',
    '        // 放); 此时并未播放任何频道, 选台后 playChannel() 会重写这两个值。',
    '        if (lastLiveChannelIndex == -1 && lastChannelGroupIndex >= 0 && lastChannelGroupIndex < liveChannelGroupList.size()',
    '                && liveChannelGroupList.get(lastChannelGroupIndex) != null',
    '                && "收藏".equals(liveChannelGroupList.get(lastChannelGroupIndex).getGroupName())) {',
    '            currentChannelGroupIndex = lastChannelGroupIndex;',
    '            currentLiveChannelIndex = 0;',
    '            showChannelList();',
    '        }',
    '    }',
])
t = t.replace(old, new, 1)
write(p, t)
print("LivePlayActivity: initLiveState() fav browse shows panel (v1.0.36)")
print("v1.0.36 patch OK")
# ================= HMTV v1.0.37 (favorites: -1 browse is explicit, never silent fallback, 2026-12-06) =================
#   故障(1.0.36 真机验收 2026-12-06 09:23 不通过):
#   第 2 项: 空收藏点侧栏“收藏”仍跳入播放器(3 次复现); 第 4 项: 有收藏后点“收藏”完全无反应。
#   调查定论(dex 实测 + androguard 独立复核): 补丁真在包里, F1/F2a/F2b/F2c 全部正确。
#   第 2 项根因是谓词错位: F1 只验 Hawk 集合非空, F2a 要求收藏名与当前台单逐字匹配才拼出
#   收藏组; 陈旧收藏名(台改名/下线)导致 F1 放行、F2a 否决, 旧入口分支静默回退到上次播放。
#   第 4 项降级为“最可能假设、待复测区分”(会话到期首选; 另有 mGridView==null 静默返回、
#   2 秒 Toast 被错过两条“表面零反应”路径)。
#   两路评审(Gemini 对抗 + ChatGPT 第二意见)结论一致: 有条件通过, 不可按原简报照搬。
#   定稿改动:
#   改动 1(必做): -1 在旧入口 else 分支内拦截, Toast + finish() + return, 绝不静默回退。
#     落点必须是 F2a 否决后、homeSafeLastChannel() 改写下标之前; 只改 F2b 终点检查完全无效。
#   改动 2(有条件): F1 跳转前用共享台单校验, 仅 fail-open, 且必须与 injectFavGroup()
#     共用同一判定函数 hasDisplayableFav(逐字复用其全部过滤条件); 共享台单未就绪/为空时不拦截。
#   改动 3(禁止项): F2a/F2b/F2c 语义不动。尤其禁止把 F2b 的 if-nez 改成 if-eqz——
#     Dalvik if-nez(0x39)是寄存器 != 0 时跳转, 偏移 890 处 if-nez v6 在 v6==1(浏览模式)
#     时跳到 914(继续执行); 改成 if-eqz 会亲手制造取反 bug。
#   改动 4: 三处临时日志(验证通过后删除)——F1 fav 数、injectFavGroup 匹配数/是否插入、
#     F2a 判定点组名; 均用临时 Toast(带 DBG 前缀), 因 BrowserStack 手动测试看不到 logcat。
#   改动 5: 复测流程见复测简报(单会话单项、清数据、陈旧收藏用例、面板稳定可见断言)。
#   不做的: 不新增 Intent extra 键、不改共享层注入、不动 AndroidManifest 启动模式、
#   不引入 onNewIntent、不改 injectFavGroup() 的匹配语义(仅使其与 F1 共用同一判定,
#   插组条件由 !favItems.isEmpty() 换成等价的 displayableFav)、显式 extra(browseFav)重构暂缓。
# G1: LivePlayActivity.initLiveState() 旧入口分支 —— -1 是显式浏览信号, 绝不静默回退。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
old = "\n".join([
    '            } else {',
    '                // 旧入口（无名字）：只校验下标范围；越界则按上次播放恢复（结果再做一次越界校验）',
    '                boolean homeIndexOk = lastChannelGroupIndex >= 0 && lastChannelGroupIndex < liveChannelGroupList.size();',
])
assert t.count(old) == 1, "initLiveState() old-entry anchor not found"
new = "\n".join([
    '            } else {',
    '                // HMTV v1.0.37: -1 是显式浏览信号(F1 带 channelIndex=-1 进来); 走到这里',
    '                // 说明 F2a 已否决(该下标的组不是“收藏”组, 即收藏组根本没拼出来), 绝不',
    '                // 能调用 homeSafeLastChannel() 回退到上次播放。Toast 提示并 finish() 回',
    '                // 首页。Toast 用 App 级 Context, 否则 finish() 后 Toast 可能随 Activity 消失。',
    '                // 只判 int 值, 不取组名/下标, 台单为空也不会越界。',
    '                if (lastLiveChannelIndex == -1) {',
    '                    android.widget.Toast.makeText(App.getInstance(), "收藏的频道已不在台单中", android.widget.Toast.LENGTH_SHORT).show();',
    '                    finish();',
    '                    return;',
    '                }',
    '                // 旧入口（无名字）：只校验下标范围；越界则按上次播放恢复（结果再做一次越界校验）',
    '                boolean homeIndexOk = lastChannelGroupIndex >= 0 && lastChannelGroupIndex < liveChannelGroupList.size();',
])
t = t.replace(old, new, 1)
write(p, t)
print("LivePlayActivity: initLiveState() fav browse -1 intercepted, no silent fallback (v1.0.37)")
# G2: LivePlayActivity.java —— “可展示收藏是否存在”唯一判定, F1 与 injectFavGroup() 共用。
#   口径与 injectFavGroup() 的过滤条件逐字一致: 逐字相等、无 trim、getChannelUrls() != null、
#   组/频道/列表非空。只读比对, 不注入、不改列表(共享判定函数不等于共享层注入)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
old = "\n".join([
    '    private void injectFavGroup() {',
])
assert t.count(old) == 1, "injectFavGroup() anchor not found"
new = "\n".join([
    '    // HMTV v1.0.37: “可展示收藏是否存在”唯一判定, F1(HomeActivity)与 injectFavGroup() 共用。',
    '    // 口径与 injectFavGroup() 的过滤条件逐字一致: 逐字相等、无 trim、getChannelUrls() != null、',
    '    // 组/频道/列表非空。只读比对, 不注入、不改列表。',
    '    public static boolean hasDisplayableFav(java.util.Set<String> fav, java.util.List<LiveChannelGroup> groups) {',
    '        if (fav == null || fav.isEmpty() || groups == null || groups.isEmpty()) return false;',
    '        for (LiveChannelGroup g : groups) {',
    '            if (g == null || g.getLiveChannels() == null) continue;',
    '            for (LiveChannelItem item : g.getLiveChannels()) {',
    '                if (item == null || item.getChannelName() == null || item.getChannelUrls() == null) continue;',
    '                if (fav.contains(item.getChannelName())) return true;',
    '            }',
    '        }',
    '        return false;',
    '    }',
    '    private void injectFavGroup() {',
])
t = t.replace(old, new, 1)
write(p, t)
print("LivePlayActivity: hasDisplayableFav() shared predicate added (v1.0.37)")
# G3: injectFavGroup() 用共享判定(与原逻辑等价: displayableFav ⟺ 至少一条匹配 ⟺ favItems 非空)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
old = "\n".join([
    '        java.util.Set<String> fav = getFavChannelNames();',
    '        if (fav.isEmpty()) { reindexGroups(); return; }',
])
assert t.count(old) == 1, "injectFavGroup() fav-empty anchor not found"
new = "\n".join([
    '        java.util.Set<String> fav = getFavChannelNames();',
    '        if (fav.isEmpty()) { reindexGroups(); return; }',
    '        // HMTV v1.0.37: 与 F1 共用同一判定(见 hasDisplayableFav); displayableFav 为真',
    '        // 当且仅当至少一条收藏名匹配上(过滤条件与下面循环逐字一致), 故插组条件等价。',
    '        boolean displayableFav = hasDisplayableFav(fav, liveChannelGroupList);',
])
t = t.replace(old, new, 1)
write(p, t)
print("LivePlayActivity: injectFavGroup() uses shared predicate (v1.0.37)")
# G4: HomeActivity.switchNav(3) F1 —— 跳转前用共享台单校验, 仅 fail-open, 共用同一判定。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = read(p)
old = "\n".join([
    '            if (favNames == null || favNames.isEmpty()) {',
    '                Toast.makeText(HomeActivity.this, "暂无收藏", Toast.LENGTH_SHORT).show();',
    '                return;',
    '            }',
    '            // channelIndex = -1 是“只选组、不切台”的浏览信号(已有参数, 不新增 extra 键);',
])
assert t.count(old) == 1, "HomeActivity F1 anchor not found"
new = "\n".join([
    '            if (favNames == null || favNames.isEmpty()) {',
    '                Toast.makeText(HomeActivity.this, "暂无收藏", Toast.LENGTH_SHORT).show();',
    '                return;',
    '            }',
    '            // HMTV v1.0.37: 用共享台单校验“可展示收藏是否存在”, 与 injectFavGroup()',
    '            // 共用同一判定(LivePlayActivity.hasDisplayableFav, 不复制谓词)。fail-open:',
    '            // 共享台单未就绪/为空时不拦截, 放行并交播放器侧改动 1 裁决; 绝不能把“列表为',
    '            // 空”当成“零匹配”。共享层不含“收藏”组, 只查频道名、不查组名。',
    '            java.util.List<com.github.tvbox.osc.bean.LiveChannelGroup> sharedGroups = com.github.tvbox.osc.api.ApiConfig.get().getChannelGroupList();',
    '            boolean sharedReady = sharedGroups != null && !sharedGroups.isEmpty();',
    '            boolean displayableFav = sharedReady && com.github.tvbox.osc.ui.activity.LivePlayActivity.hasDisplayableFav(favNames, sharedGroups);',
    '            // HMTV v1.0.37 DBG(临时, 验证通过后删除): F1 读数。fav=集合大小, disp=可展示收藏',
    '            // (Y 有 / N 无 / ? 共享台单未就绪, 此时不拦截)。',
    '            Toast.makeText(HomeActivity.this, "DBG fav=" + favNames.size() + " disp=" + (sharedReady ? (displayableFav ? "Y" : "N") : "?"), Toast.LENGTH_SHORT).show();',
    '            if (sharedReady && !displayableFav) {',
    '                Toast.makeText(HomeActivity.this, "收藏的频道已不在台单中", Toast.LENGTH_SHORT).show();',
    '                return;',
    '            }',
    '            // channelIndex = -1 是“只选组、不切台”的浏览信号(已有参数, 不新增 extra 键);',
])
t = t.replace(old, new, 1)
write(p, t)
print("HomeActivity: F1 shared-playlist check, fail-open (v1.0.37)")
# G5: injectFavGroup() 临时日志(验证通过后删除)——匹配数与是否插入收藏组; 插组条件换成等价的共享判定。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
old = "\n".join([
    '                favItems.add(copy);',
    '            }',
    '        }',
    '        if (!favItems.isEmpty()) {',
])
assert t.count(old) == 1, "injectFavGroup() favItems anchor not found"
new = "\n".join([
    '                favItems.add(copy);',
    '            }',
    '        }',
    '        // HMTV v1.0.37 DBG(临时, 验证通过后删除): injectFavGroup 读数。match=匹配上的收藏',
    '        // 台数, ins=是否插入“收藏”组(Y/N)。与 F1 的 fav 数、F2a 的组名同框定夺。',
    '        android.widget.Toast.makeText(App.getInstance(), "DBG inject match=" + favItems.size() + " ins=" + (displayableFav ? "Y" : "N"), android.widget.Toast.LENGTH_SHORT).show();',
    '        if (displayableFav) {',
])
t = t.replace(old, new, 1)
write(p, t)
print("LivePlayActivity: injectFavGroup() temp debug toast (v1.0.37)")
# G6: initLiveState() 临时日志(验证通过后删除)——F2a 判定点组名与 channelIndex。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
old = "\n".join([
    '            lastChannelGroupIndex = bundle.getInt("groupIndex", 0);',
    '            lastLiveChannelIndex = bundle.getInt("channelIndex", 0);',
])
assert t.count(old) == 1, "initLiveState() extras anchor not found"
new = "\n".join([
    '            lastChannelGroupIndex = bundle.getInt("groupIndex", 0);',
    '            lastLiveChannelIndex = bundle.getInt("channelIndex", 0);',
    '            // HMTV v1.0.37 DBG(临时, 验证通过后删除): F2a 判定点读数。g=该下标的组名',
    '            // (OOB 表示下标越界/组不存在), ch=channelIndex(-1 即 F1 的浏览信号)。',
    '            android.widget.Toast.makeText(App.getInstance(), "DBG F2a g=" + (lastChannelGroupIndex >= 0 && lastChannelGroupIndex < liveChannelGroupList.size() && liveChannelGroupList.get(lastChannelGroupIndex) != null && liveChannelGroupList.get(lastChannelGroupIndex).getGroupName() != null ? liveChannelGroupList.get(lastChannelGroupIndex).getGroupName() : "OOB") + " ch=" + lastLiveChannelIndex, android.widget.Toast.LENGTH_SHORT).show();',
])
t = t.replace(old, new, 1)
write(p, t)
print("LivePlayActivity: initLiveState() temp debug toast (v1.0.37)")
print("v1.0.37 patch OK")
# ================= HMTV v1.0.40 (favorites NPE: null groupPassword + remove ManualDialog, 2026-12-06) =================
#   故障(1.0.39 真机复测 2026-12-06 12:35 不通过, 未交付):
#   有收藏时点侧栏“收藏”: DBG fav=1 disp=Y 出现后应用退出到桌面, 播放器与收藏面板均未出现,
#   DBG ②③未观察到, 两次复现。冷启动正常, 空收藏正常。
#   根因(确定性 NPE, 协调员诊断 + 总负责逐行核实): LivePlayActivity.isNeedInputPassword()
#   行 2244 `liveChannelGroupList.get(groupIndex).getGroupPassword().isEmpty()`; 收藏组由
#   injectFavGroup() 现场拼出(只设组名+台)从未调 setGroupPassword(), 字段默认 null; 全部真实
#   分组在 ApiConfig 解析时都设了密码("" 或值); selectChannelGroup(0,false,-1) 内层 if 无条件
#   调 isNeedInputPassword(0) → NPE → 进程死 → 回桌面。-1 本身各处有守卫, 不是凶手。
#   两路评审(Gemini 对抗 + ChatGPT 第二意见, 中档推理)一致: 诊断最自洽但无堆栈、未证实(非唯一
#   解); 不同意 (A) 单独修、也不同意 (A)+(B) 原样; 主修应改 LiveChannelGroup.getGroupPassword()
#   做空值合并(null→""), 一行覆盖全部调用方与未来/反序列化 null; (A) 只堵一个构造口、(B) 挡不
#   住直接调 getGroupPassword().isEmpty() 的地方(findLiveLastChannel 回退、getNextChannel 跨组
#   循环、getFirstNoPasswordChannelGroup)。总负责核实: ApiConfig:998 还有第二个不设密码的构造
#   点(代理 URL 组; HMTV 配置 lives[0] 含 type:0 且 url 为 http, 走 FongMi 分支可达, 但为过渡
#   态——loadProxyLives 成功回调里 clear()+addAll(解析后分组)替换掉它, 失败则 finish(), 故正常
#   流程到不了密码判断; getter 主修一并覆盖); findLiveLastChannel 回退分支直接调
#   it.groupPassword.isEmpty(), 在 injectFavGroup 之后跑、会撞上 0 号收藏组。
#   定稿改动(只做以下三件):
#   H1(主修): LiveChannelGroup.getGroupPassword() 空值合并(null→"")。
#   H2(写入侧): LiveChannelGroup.setGroupPassword() null 转 ""。
#   H3(表意): injectFavGroup() 拼收藏组时显式 setGroupPassword("")。
#   不做的: 窄化 (B)(只改 isNeedInputPassword 加 null 判断)——getter 已使它永不返回 null,
#   多余重复; 越界守卫——findLiveLastChannel 永不返回 -1, F1 传 0, 此路当前不可达, 记 backlog。
#   M1: 删首次启动“使用手册”弹窗整段(App.java 调用+方法、ManualDialog 类、dialog_manual.xml
#   布局、HawkConfig MANUAL_SHOWN)。上游 TVBox 内容(配配置地址/饭太硬/肥猫接口、点播缓存
#   下载、设置页三页)与 HMTV 纯直播定位完全不搭; 仅 App.java 一处调用, 无其他引用。
#   保留: 三处 DBG Toast(G4/G5/G6)一行都不删——1.0.40 复测版的唯一现场观测(无 logcat),
#   复测通过后 1.0.41 再删。
#   禁止项: 不碰 F2a/F2b/F2c、不碰 isNeedInputPassword() 本体、不改 loadChannelGroupDataAndPlay/
#   selectChannelGroup/findLiveLastChannel/getNextChannel/getFirstNoPasswordChannelGroup。
# H1: LiveChannelGroup.getGroupPassword() —— null 时返回 ""(模型唯一的读取边界)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/bean/LiveChannelGroup.java")
t = read(p)
old = "\n".join([
    '    public String getGroupPassword() {',
    '        return groupPassword;',
    '    }',
])
assert t.count(old) == 1, "LiveChannelGroup.getGroupPassword() anchor not found"
new = "\n".join([
    '    public String getGroupPassword() {',
    '        // HMTV v1.0.40: 空值合并——任何构造/反序列化路径留下的 null 密码都按“无密码”处理,',
    '        // 一行覆盖 isNeedInputPassword/getLiveChannels/getNextChannel/getFirstNoPassword-',
    '        // ChannelGroup/findLiveLastChannel 回退等全部直接调用点。正常分组密码非空时行为不变。',
    '        return groupPassword == null ? "" : groupPassword;',
    '    }',
])
t = t.replace(old, new, 1)
write(p, t)
print("LiveChannelGroup: getGroupPassword() null-coalescing (v1.0.40)")
# H2: LiveChannelGroup.setGroupPassword() —— 写入侧 null 转 ""。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/bean/LiveChannelGroup.java")
t = read(p)
old = "\n".join([
    '    public void setGroupPassword(String groupPassword) {',
    '        this.groupPassword = groupPassword;',
    '    }',
])
assert t.count(old) == 1, "LiveChannelGroup.setGroupPassword() anchor not found"
new = "\n".join([
    '    public void setGroupPassword(String groupPassword) {',
    '        // HMTV v1.0.40: 写入侧 null 转 ""——与 getter 的空值合并配对, 防写入侧再造 null。',
    '        this.groupPassword = groupPassword == null ? "" : groupPassword;',
    '    }',
])
t = t.replace(old, new, 1)
write(p, t)
print("LiveChannelGroup: setGroupPassword() null-to-empty on write (v1.0.40)")
# H3: injectFavGroup() —— 拼收藏组时显式 setGroupPassword("")(表意: 新建对象本身合规)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
old = "\n".join([
    '            favGroup.setGroupName("收藏");',
    '            favGroup.setLiveChannels(favItems);',
])
assert t.count(old) == 1, "injectFavGroup() favGroup anchor not found"
new = "\n".join([
    '            favGroup.setGroupName("收藏");',
    '            // HMTV v1.0.40: 收藏组显式无密码——与 ApiConfig 解析组“必设密码(可为空串)”的约定',
    '            // 一致。即使没有 H1 的 getter 兜底, 本对象也不再是 null 密码; H1 覆盖其他构造口。',
    '            favGroup.setGroupPassword("");',
    '            favGroup.setLiveChannels(favItems);',
])
t = t.replace(old, new, 1)
write(p, t)
print("LivePlayActivity: injectFavGroup() fav group explicit empty password (v1.0.40)")
# M1a: App.java —— 删 showManualIfFirst() 方法整段(含方法上注释)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/base/App.java")
t = read(p)
old = "\n".join([
    '    /**',
    '     * 首次使用: 弹出使用手册(如何配置地址), 只弹一次',
    '     */',
    '    private void showManualIfFirst() {',
    '        try {',
    '            if (Hawk.get(HawkConfig.MANUAL_SHOWN, false)) return;',
    '            Activity top = AppManager.getInstance().currentActivity();',
    '            if (top == null) return;',
    '            Hawk.put(HawkConfig.MANUAL_SHOWN, true);',
    '            new com.github.tvbox.osc.ui.dialog.ManualDialog(top).show();',
    '        } catch (Throwable th) {',
    '            th.printStackTrace();',
    '        }',
    '    }',
])
assert t.count(old) == 1, "App.showManualIfFirst() anchor not found"
new = ""
t = t.replace(old, new, 1)
write(p, t)
print("App: showManualIfFirst() method removed (v1.0.40)")
# M1b: App.java onCreate —— 删 postDelayed(this::showManualIfFirst, 1200) 调用整行(含其上注释)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/base/App.java")
t = read(p)
old = "\n".join([
    '        // 首次使用: 弹出使用手册(如何配置地址), 只弹一次',
    '        handler.postDelayed(this::showManualIfFirst, 1200);',
])
assert t.count(old) == 1, "App.showManualIfFirst call anchor not found"
new = ""
t = t.replace(old, new, 1)
write(p, t)
print("App: showManualIfFirst() call removed (v1.0.40)")
# M1c: HawkConfig.java —— 删 MANUAL_SHOWN 标记位整行(含其上注释)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/util/HawkConfig.java")
t = read(p)
old = "\n".join([
    '// 首次使用手册已展示',
    'public static final String MANUAL_SHOWN = "manual_shown";',
])
assert t.count(old) == 1, "HawkConfig.MANUAL_SHOWN anchor not found"
new = ""
t = t.replace(old, new, 1)
write(p, t)
print("HawkConfig: MANUAL_SHOWN flag removed (v1.0.40)")
# M1d: 删 ManualDialog.java 与 dialog_manual.xml 整个文件。
for _f in [
    "app/src/main/java/com/github/tvbox/osc/ui/dialog/ManualDialog.java",
    "app/src/main/res/layout/dialog_manual.xml",
]:
    _p = pathlib.Path(_f)
    assert _p.exists(), f"manual dialog file missing: {_f}"
    _p.unlink()
print("ManualDialog: class + layout deleted (v1.0.40)")
print("v1.0.40 patch OK")
# ================= HMTV v1.0.41 (favorites black screen: A' + guarded auto-play #1 + clickSettingItem guard, 2026-12-06) =================
#   故障(1.0.40 真机复测 2026-12-06 13:25-14:04 不通过, 未交付; 非崩溃):
#   崩溃已修好(4 会话零退桌面、零系统对话框), 但收藏路径黑屏不播流: R2 进收藏面板打开、
#   播放器黑屏 0.00 Mbps(显示“Channel 1”/“源 1/1”); R3 面板点按收藏也不播。R0/R1/R7 通过。
#   诊断(逐行定点, 两路评审一致认同): (a) -1 路径从不调 playChannel(), 新开播放器实例无流
#   可播——1.0.36 方案 B 的设计假设错误(“播放器会继续播进入前的台”, 但新实例没有“之前频道”);
#   (b) playChannel() 守卫(行 985-988)把点按吞了——F2c 把 current* 置为 (0,0)(聚焦下标),
#   点收藏第 1 条(下标 0)时守卫误判“就是正在播的台”直接 return; 只影响第 1 条。
#   用户 2026-12-06 14:25 拍板: 进收藏就播第 1 条(方案 ③“只开面板黑屏等用户点”被否决)。
#   两路评审(Gemini 对抗 + ChatGPT 第二意见, 中档推理) + 全文核查定稿(修正版):
#   改动 1(A', 根因, 修 R3): F2c 块内只删 `currentLiveChannelIndex = 0;` 一行, 保留分组
#   赋值; 守卫一字不动。两行全删不可行: showChannelList() 按 static 残留的 currentChannelGroupIndex
#   重载列表, 删了分组赋值面板会显示上次播放分组的台单(1.0.36“缺口 3”注释原文)。
#   改动 2(防御, 零行为变化): playChannel() 守卫第二析取加 `currentLiveChannelItem != null`。
#   改动 3(B, 入口, 修 R2): F2c 块内 showChannelList() 后加带防护的播收藏第 1 条 + 播后重置
#   6 秒面板隐藏定时器。直接调 playChannel, 不走 clickLiveChannel(后者会立即隐藏面板)。
#   改动 4(潜伏崩溃, 顺手修): clickSettingItem() 内只对 case 0/1/2 加守卫
#   `if (settingGroupIndex <= 2 && !isCurrentLiveChannelValid()) return;`——浏览态下 case 0/1/2 解引用会空指针崩溃, 复测未覆盖; case 3-6 不解引用, 不拦。
#   不做: DBG Toast 保留(1.0.42 再删); 失败重置(无现成钩子); Hawk 延后(需重构 playChannel);
#   不碰 F2a/F2b/F2c 判定语义; 不碰 isNeedInputPassword() 本体; 不引入新 Activity/新 extra。
# 改动 1+3: F2c 块——A' 只删索引赋值一行 + B 带防护播收藏第 1 条(同一次替换, 避免锚点冲突)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
old = "\n".join([
    '        // HMTV v1.0.36: 浏览模式(channelIndex == -1)——上面只加载了收藏组数据、没切台;',
    '        // 把“当前分组”指向收藏组后走既有路径展开左面板, 让用户直接看到收藏列表。',
    '        // 不直接 setVisibility(VISIBLE): showChannelList() 负责滚动定位、焦点、250ms',
    '        // 滑入动画和 6 秒自动隐藏(与正常打开频道列表一致; 方向键/滚动会重新计时)。',
    '        // currentLiveChannelIndex 置 0 只为让面板聚焦到收藏第 1 条(可上下导航、点按播',
    '        // 放); 此时并未播放任何频道, 选台后 playChannel() 会重写这两个值。',
    '        if (lastLiveChannelIndex == -1 && lastChannelGroupIndex >= 0 && lastChannelGroupIndex < liveChannelGroupList.size()',
    '                && liveChannelGroupList.get(lastChannelGroupIndex) != null',
    '                && "收藏".equals(liveChannelGroupList.get(lastChannelGroupIndex).getGroupName())) {',
    '            currentChannelGroupIndex = lastChannelGroupIndex;',
    '            currentLiveChannelIndex = 0;',
    '            showChannelList();',
    '        }',
])
assert t.count(old) == 1, "initLiveState() F2c anchor not found"
new = "\n".join([
    '        // HMTV v1.0.36: 浏览模式(channelIndex == -1)——上面只加载了收藏组数据、没切台;',
    '        // 把“当前分组”指向收藏组后走既有路径展开左面板, 让用户直接看到收藏列表。',
    '        // 不直接 setVisibility(VISIBLE): showChannelList() 负责滚动定位、焦点、250ms',
    '        // 滑入动画和 6 秒自动隐藏(与正常打开频道列表一致; 方向键/滚动会重新计时)。',
    '        // HMTV v1.0.41: currentLiveChannelIndex 保持 -1 直到真正播放——不再置 0 冒充播放态',
    '        // (置 0 会让 playChannel() 守卫把面板点按第 1 条误判为“正在播”而吞掉); 面板第 1 条',
    '        // 暂无聚焦/高亮(已知局限; 触屏点按不受影响, 电视遥控起始无焦点)。currentChannelGroupIndex',
    '        // 仍须指向收藏组(showChannelList 按它重载列表, 删了会显示错组), 不可删。',
    '        if (lastLiveChannelIndex == -1 && lastChannelGroupIndex >= 0 && lastChannelGroupIndex < liveChannelGroupList.size()',
    '                && liveChannelGroupList.get(lastChannelGroupIndex) != null',
    '                && "收藏".equals(liveChannelGroupList.get(lastChannelGroupIndex).getGroupName())) {',
    '            currentChannelGroupIndex = lastChannelGroupIndex;',
    '            showChannelList();',
    '            // HMTV v1.0.41: 浏览进入时播收藏第 1 条(用户 2026-12-06 已确认接受自动播第 1 条)——新开播放器',
    '            // 实例没有“之前频道”可续播, -1 路径从不调 playChannel, 留黑屏; 播的是第 1 条',
    '            // 收藏(不是上次频道), 面板已打开可另选。直接调 playChannel, 不走 clickLiveChannel',
    '            // (后者会立即隐藏面板)。防护: 空列表/空 URL/sourceIndex 非法时只开面板、不播。',
    '            java.util.ArrayList<LiveChannelItem> favList41 = getLiveChannels(lastChannelGroupIndex);',
    '            if (favList41 != null && !favList41.isEmpty() && favList41.get(0) != null',
    '                    && favList41.get(0).getChannelUrls() != null && !favList41.get(0).getChannelUrls().isEmpty()',
    '                    && favList41.get(0).getSourceIndex() >= 0 && favList41.get(0).getSourceIndex() < favList41.get(0).getChannelUrls().size()',
    '                    && favList41.get(0).getUrl() != null && !favList41.get(0).getUrl().isEmpty()) {',
    '                playChannel(lastChannelGroupIndex, 0, false);',
    '                // 播后重置 6 秒面板隐藏定时, 否则面板在画面出现(约 10-15 秒缓冲)前自动隐藏。',
    '                mHandler.removeCallbacks(mHideChannelListRun);',
    '                mHandler.postDelayed(mHideChannelListRun, 6000);',
    '            }',
    '        }',
])
t = t.replace(old, new, 1)
write(p, t)
print("LivePlayActivity: initLiveState() F2c A-prime + guarded auto-play fav #1 (v1.0.41)")
# 改动 2: playChannel() 守卫第二析取加空判断(防御性, 零行为变化)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
old = "\n".join([
    '    private boolean playChannel(int channelGroupIndex, int liveChannelIndex, boolean changeSource) {',
    '        if ((channelGroupIndex == currentChannelGroupIndex && liveChannelIndex == currentLiveChannelIndex && !changeSource)',
    '                || (changeSource && currentLiveChannelItem.getSourceNum() == 1)) {',
])
assert t.count(old) == 1, "playChannel() guard anchor not found"
new = "\n".join([
    '    private boolean playChannel(int channelGroupIndex, int liveChannelIndex, boolean changeSource) {',
    '        // HMTV v1.0.41: 第二析取加 currentLiveChannelItem != null(防御性; 现有调用方均已守卫, 零行为变化)——',
    '        // 守卫本身的无防护解引用是 latent 缺陷, item==null 且 changeSource==true 时会空指针。',
    '        if ((channelGroupIndex == currentChannelGroupIndex && liveChannelIndex == currentLiveChannelIndex && !changeSource)',
    '                || (changeSource && currentLiveChannelItem != null && currentLiveChannelItem.getSourceNum() == 1)) {',
])
t = t.replace(old, new, 1)
write(p, t)
print("LivePlayActivity: playChannel() guard second disjunct null check (v1.0.41)")
# 改动 4: clickSettingItem() 浏览态守卫(潜伏崩溃: 浏览态 item==null 时 case 0/1/2 直接解引用; 只拦 0/1/2)。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/LivePlayActivity.java")
t = read(p)
old = "\n".join([
    '    private void clickSettingItem(int position) {',
    '        int settingGroupIndex = liveSettingGroupAdapter.getSelectedGroupIndex();',
])
assert t.count(old) == 1, "clickSettingItem() anchor not found"
new = "\n".join([
    '    private void clickSettingItem(int position) {',
    '        int settingGroupIndex = liveSettingGroupAdapter.getSelectedGroupIndex();',
    '        // HMTV v1.0.41: 浏览态(item==null)下 case 0/1/2 直接解引用 currentLiveChannelItem',
    '        // (线路切换/画面比例/播放解码)会空指针; case 3/4/5/6 不解引用, 不拦。条件用分组编号',
    '        // settingGroupIndex(不可用 position<=2——position 是组内条目下标, 会误拦/漏拦)。',
    '        if (settingGroupIndex <= 2 && !isCurrentLiveChannelValid()) return;',
])
t = t.replace(old, new, 1)
write(p, t)
print("LivePlayActivity: clickSettingItem() browse-state guard (v1.0.41)")
print("v1.0.41 patch OK")
# ================= HMTV v1.0.46 (真阉割第一刀: 删 Crosswalk + 迅雷, 2026-12-06) =================
#   背景(用户 2026-12-06 15:34 当面指出): 此前“阉割”只是界面层(藏点播入口、删使用手册
#   弹窗、配置 JSON 置空), 点播/解析代码与大库全在包里, 包大小基本不动(arm64 约 77.46MB)。
#   用户指令“自己先试吧”: 做真正的代码级阉割, 自己测好(包变小、直播还能播)再发用户。
#   两路评审(Gemini 对抗 + ChatGPT 中档第二意见)高度收敛: 第一刀只做 Crosswalk + 迅雷
#   (+ QuickJS 仅当核查通过才跟进); 其余全部延后。
#   本刀删除:
#     Crosswalk: libxwalkcore.so(62MB) + res 数据 k2.dat/1E.pak(约 8MB, 随 AAR 排除自动
#       消失) + XWalkUtils/XWalkInitDialog/dialog_xwalk + PlayActivity/PlayFragment/
#       VodController/SystemSettingFragment 内全部 XWalk 分支(改走系统 WebView) +
#       Manifest 两个 xwalk meta-data + build.gradle fileTree 排除 crosswalk*.aar。
#     迅雷: jniLibs 两 ABI 的 libxl_thunder_sdk.so + libxl_stat.so + thunder.jar +
#       util/thunder/(Thunder.java/Jianpian.java) + Detail/PlayActivity/PlayFragment/
#       SourceViewModel 内全部 Thunder/Jianpian 引用。
#   本刀不动(延后, 原因见评审简报 hmtv-zhen-yan-ge-ping-shen-jian-bao-2026-12-06.md):
#     QuickJS + util/js/ + ApiConfig jsLoader(闭包横跨 6 文件 19 处, 含 ApiConfig 核心类,
#       与点播 dex 移除交织; 收益仅约 1.2MB/包; 第二轮与点播 dex 一起做)。
#     ua.db(通用 UA 库, 非 JS 专属; 调用方含图片/通用 HTTP/下载, 删后全站共用一条硬编码 UA)。
#     VLC(42MB)、阿里云播放器(约 11MB)、P2P(5.3MB, 港澳台源大量用 p2p:// 等协议经
#       App.getp2p() 中转, 盲删会让这类频道全灭)、Exo FFmpeg 扩展 nextlib /
#       libavcodec.so、点播 dex 代码、IJK、系统播放器/Exo、Conscrypt、dec-0.1.2.jar。
#     更新弹窗“迅雷下载”按钮(纯外链, 不含 SDK, 砍掉等于砍更新入口, 是产品决策, 第二轮再议)。
#   防御: PlayerHelper 未知 pl 值一律回落 pl=1 IJK(防 Hawk 历史配置存过 pl=3/4/10 等旧值)。
#   注意: App.java 的 PARSE_WEBVIEW putDefault(true) 与 HawkConfig.java:71 的注释保留——
#   键本身保留作默认 true(系统 WebView), 设置页选项已移除, 旧值 false 再无入口可写。
#   预期收益只是估算(第一刀预计 77MB→约 48MB), 以实测为准, 不对外承诺任何数字。
def _rep46(t, old, new, n=1):
    c = t.count(old)
    assert c == n, "v1.0.46 anchor count %d != %d: %r" % (c, n, old[:90])
    return t.replace(old, new)
def _resub46(t, pat, repl):
    t2, c = re.subn(pat, repl, t, count=1, flags=re.S)
    assert c == 1, "v1.0.46 regex anchor failed: %r" % pat[:90]
    return t2
# ---- A. build.gradle: fileTree 排除 Crosswalk AAR(工作流仍下载进 app/libs/, 但不再打包) ----
p = pathlib.Path("app/build.gradle")
t = read(p)
t = _rep46(t, """    api fileTree(dir: "libs", include: ['*.jar', '*.aar'])""",
"""    api fileTree(dir: "libs", include: ['*.jar', '*.aar'], exclude: ['crosswalk*'])""")
write(p, t)
print("v1.0.46: build.gradle fileTree excludes crosswalk*")
# ---- B. AndroidManifest: 删两个 xwalk meta-data ----
p = pathlib.Path("app/src/main/AndroidManifest.xml")
t = read(p)
t = _rep46(t, """        <meta-data
            android:name="xwalk_enable_download_mode"
            android:value="enable" />
        <meta-data
            android:name="xwalk_verify"
            android:value="disable" />
""", "")
write(p, t)
print("v1.0.46: Manifest xwalk meta-data removed")
# ---- C. PlayerHelper: 未知 pl 值一律回落 pl=1 IJK ----
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/util/PlayerHelper.java")
t = read(p)
t = _rep46(t, """        if (forcePlayerType >= 0) playerType = forcePlayerType;""",
"""        if (forcePlayerType >= 0) playerType = forcePlayerType;
        // HMTV 真阉割第一刀: 未知 pl 值一律回落到 IJK (pl=1), 防 Hawk 历史配置存过旧值导致无分支/无声
        if (playerType != 0 && playerType != 1 && playerType != 2 && playerType != 3 && playerType != 4) playerType = 1;""")
t = _rep46(t, """        int playType = Hawk.get(HawkConfig.PLAY_TYPE, 0);""",
"""        int playType = Hawk.get(HawkConfig.PLAY_TYPE, 0);
        // HMTV 真阉割第一刀: 未知 pl 值一律回落到 IJK (pl=1), 防 Hawk 历史配置存过旧值导致无分支/无声
        if (playType != 0 && playType != 1 && playType != 2 && playType != 3 && playType != 4) playType = 1;""")
write(p, t)
print("v1.0.46: PlayerHelper unknown-pl fallback to IJK")
# ---- D. VodController: evaluateScript 去 XWalk 参数 ----
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/player/controller/VodController.java")
t = read(p)
t = _rep46(t, """import org.xwalk.core.XWalkView;
""", "")
t = _rep46(t, """    public void evaluateScript(SourceBean sourceBean,String url, WebView web_view, XWalkView xWalk_view){""",
"""    public void evaluateScript(SourceBean sourceBean,String url, WebView web_view){""")
t = _rep46(t, """            if(xWalk_view!=null){
                //4.0+开始全部支持这种写法
                xWalk_view.evaluateJavascript(js, null);
            }
""", "")
write(p, t)
assert "XWalk" not in t and "xwalk" not in t, "v1.0.46: VodController still has XWalk refs"
print("v1.0.46: VodController XWalk removed")
# ---- E. SystemSettingFragment: 删嗅探内核选项(字段+初始化+点击监听)与 XWalkInitDialog import ----
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/SystemSettingFragment.java")
t = read(p)
t = _rep46(t, """import com.github.tvbox.osc.ui.dialog.XWalkInitDialog;
""", "")
t = _rep46(t, """    private TextView tvParseWebView;
""", "")
t = _rep46(t, """        tvParseWebView = findViewById(R.id.tvParseWebView);
        tvParseWebView.setText(Hawk.get(HawkConfig.PARSE_WEBVIEW, true) ? "系统自带" : "XWalkView");
""", "")
t = _rep46(t, """        // 嗅探Webview
        findViewById(R.id.llParseWebVew).setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                FastClickCheckUtil.check(v);
                boolean useSystem = !Hawk.get(HawkConfig.PARSE_WEBVIEW, true);
                Hawk.put(HawkConfig.PARSE_WEBVIEW, useSystem);
                tvParseWebView.setText(Hawk.get(HawkConfig.PARSE_WEBVIEW, true) ? "系统自带" : "XWalkView");
                if (!useSystem) {
                    Toast.makeText(mContext, "注意: XWalkView只适用于部分低Android版本，Android5.0以上推荐使用系统自带", Toast.LENGTH_LONG).show();
                    XWalkInitDialog dialog = new XWalkInitDialog(mContext);
                    dialog.setOnListener(new XWalkInitDialog.OnListener() {
                        @Override
                        public void onchange() {
                        }
                    });
                    dialog.show();
                }
            }
        });
""", "")
write(p, t)
assert "XWalk" not in t and "xwalk" not in t and "tvParseWebView" not in t and "llParseWebVew" not in t, "v1.0.46: SystemSettingFragment still has XWalk refs"
print("v1.0.46: SystemSettingFragment sniff option removed")
# ---- F. fragment_system.xml (layout/ 与 layout-v21/ 两份): 删 llParseWebVew 整块 ----
for _f in ["app/src/main/res/layout/fragment_system.xml", "app/src/main/res/layout-v21/fragment_system.xml"]:
    p = pathlib.Path(_f)
    t = read(p)
    t = _resub46(t, r'                        <LinearLayout\n                            android:id="@\+id/llParseWebVew".*?\n                        </LinearLayout>\n', "")
    write(p, t)
    assert "llParseWebVew" not in t and "tvParseWebView" not in t, "v1.0.46: %s still has ParseWebVew" % _f
print("v1.0.46: fragment_system.xml (layout + layout-v21) sniff row removed")
# ---- G. PlayActivity: 删全部 XWalk(导入/字段/loadWebView/initWebView/loadUrl/stopLoadWebView/MyXWalkView/configWebViewX5/XWalkWebClient) + 迅雷 ----
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/PlayActivity.java")
t = read(p)
t = _rep46(t, """import com.github.tvbox.osc.util.XWalkUtils;
""", "")
t = _rep46(t, """import com.github.tvbox.osc.util.thunder.Jianpian;
import com.github.tvbox.osc.util.thunder.Thunder;
""", "")
t = _rep46(t, """import org.xwalk.core.XWalkJavascriptResult;
import org.xwalk.core.XWalkResourceClient;
import org.xwalk.core.XWalkSettings;
import org.xwalk.core.XWalkUIClient;
import org.xwalk.core.XWalkView;
import org.xwalk.core.XWalkWebResourceRequest;
import org.xwalk.core.XWalkWebResourceResponse;
""", "")
t = _rep46(t, """import android.webkit.ValueCallback;
""", "")
t = _rep46(t, """import java.io.ByteArrayInputStream;
""", "")
t = _rep46(t, """    private XWalkView mXwalkWebView;
    private XWalkWebClient mX5WebClient;
""", "")
t = _rep46(t, """    void loadWebView(String url) {
        if (mSysWebView == null && mXwalkWebView == null) {
            boolean useSystemWebView = Hawk.get(HawkConfig.PARSE_WEBVIEW, true);
            if (!useSystemWebView) {
                XWalkUtils.tryUseXWalk(mContext, new XWalkUtils.XWalkState() {
                    @Override
                    public void success() {
                        initWebView(!sourceBean.getClickSelector().isEmpty());
                        loadUrl(url);
                    }

                    @Override
                    public void fail() {
                        Toast.makeText(mContext, "XWalkView不兼容，已替换为系统自带WebView", Toast.LENGTH_SHORT).show();
                        initWebView(true);
                        loadUrl(url);
                    }

                    @Override
                    public void ignore() {
                        Toast.makeText(mContext, "XWalkView运行组件未下载，已替换为系统自带WebView", Toast.LENGTH_SHORT).show();
                        initWebView(true);
                        loadUrl(url);
                    }
                });
            } else {
                initWebView(true);
                loadUrl(url);
            }
        } else {
            loadUrl(url);
        }
    }""",
"""    void loadWebView(String url) {
        // HMTV 真阉割第一刀: Crosswalk 已删, 一律用系统 WebView
        if (mSysWebView == null) {
            initWebView(true);
            loadUrl(url);
        } else {
            loadUrl(url);
        }
    }""")
t = _rep46(t, """    void initWebView(boolean useSystemWebView) {
        if (useSystemWebView) {
            mSysWebView = new MyWebView(mContext);
            configWebViewSys(mSysWebView);
        } else {
            mXwalkWebView = new MyXWalkView(mContext);
            configWebViewX5(mXwalkWebView);
        }
    }""",
"""    void initWebView(boolean useSystemWebView) {
        // HMTV 真阉割第一刀: Crosswalk 已删, 参数保留仅为兼容调用方, 一律建系统 WebView
        if (mSysWebView == null) {
            mSysWebView = new MyWebView(mContext);
            configWebViewSys(mSysWebView);
        }
    }""")
t = _rep46(t, """                if (mXwalkWebView != null) {
                    mXwalkWebView.stopLoading();
                    if (webUserAgent != null) {
                        mXwalkWebView.getSettings().setUserAgentString(webUserAgent);
                    }
                    //mXwalkWebView.clearCache(true);
                    if (webHeaderMap != null) {
                        mXwalkWebView.loadUrl(url, webHeaderMap);
                    } else {
                        mXwalkWebView.loadUrl(url);
                    }
                }
""", "")
t = _rep46(t, """                if (mXwalkWebView != null) {
                    mXwalkWebView.stopLoading();
                    mXwalkWebView.loadUrl("about:blank");
                    if (destroy) {
//                        mXwalkWebView.clearCache(true);
                        mXwalkWebView.removeAllViews();
                        mXwalkWebView.onDestroy();
                        mXwalkWebView = null;
                    }
                }
""", "")
t = _resub46(t, r'''    class MyXWalkView extends XWalkView \{.*?\n    \}\n\n    @SuppressLint\("SetJavaScriptEnabled"\)\n    private void configWebViewSys''', '''    @SuppressLint("SetJavaScriptEnabled")
    private void configWebViewSys''')
t = _resub46(t, r'''    @SuppressLint\("SetJavaScriptEnabled"\)\n    private void configWebViewX5\(XWalkView webView\) \{.*?\n    \}\n\n    private class XWalkWebClient extends XWalkResourceClient \{''', '''    private class XWalkWebClient extends XWalkResourceClient {''')
t = _resub46(t, r'''    private class XWalkWebClient extends XWalkResourceClient \{.*\n    \}\n\n\}''', '''}''')
t = _rep46(t, """                mController.evaluateScript(sourceBean,url,view,null);""",
"""                mController.evaluateScript(sourceBean,url,view);""")
t = _rep46(t, """        Thunder.stop(false); // 停止磁力下载
        Jianpian.finish();//停止p2p下载
""", "")
t = _rep46(t, """        if(Jianpian.isJpUrl(vs.url)){//荐片地址特殊判断
            String jp_url= vs.url;
            mController.showParse(false);
            if(vs.url.startsWith("tvbox-xg:")){
                playUrl(Jianpian.JPUrlDec(jp_url.substring(9)), null);
            }else {
                playUrl(Jianpian.JPUrlDec(jp_url), null);
            }
            return;
        }
        if (Thunder.play(vs.url, new Thunder.ThunderCallback() {
            @Override
            public void status(int code, String info) {
                if (code < 0) {
                    setTip(info, false, true);
                } else {
                    setTip(info, true, false);
                }
            }

            @Override
            public void list(Map<Integer, String> urlMap) {
            }

            @Override
            public void play(String url) {
                playUrl(url, null);
            }
        })) {
            mController.showParse(false);
            return;
        }
""", "")
write(p, t)
assert "XWalk" not in t and "xwalk" not in t and "Thunder" not in t and "Jianpian" not in t, "v1.0.46: PlayActivity still has XWalk/Thunder refs"
print("v1.0.46: PlayActivity XWalk + Thunder removed")
# ---- H. PlayFragment: 与 PlayActivity 同构(6 处文本差异: success 分支 initWebView(false); loadUrl/stopLoadWebView 的 isAdded 守卫; MyXWalkView 用 PlayFragment.this) ----
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/PlayFragment.java")
t = read(p)
t = _rep46(t, """import com.github.tvbox.osc.util.XWalkUtils;
""", "")
t = _rep46(t, """import com.github.tvbox.osc.util.thunder.Jianpian;
import com.github.tvbox.osc.util.thunder.Thunder;
""", "")
t = _rep46(t, """import org.xwalk.core.XWalkJavascriptResult;
import org.xwalk.core.XWalkResourceClient;
import org.xwalk.core.XWalkSettings;
import org.xwalk.core.XWalkUIClient;
import org.xwalk.core.XWalkView;
import org.xwalk.core.XWalkWebResourceRequest;
import org.xwalk.core.XWalkWebResourceResponse;
""", "")
t = _rep46(t, """import android.webkit.ValueCallback;
""", "")
t = _rep46(t, """import java.io.ByteArrayInputStream;
""", "")
t = _rep46(t, """    private XWalkView mXwalkWebView;
    private XWalkWebClient mX5WebClient;
""", "")
t = _rep46(t, """    void loadWebView(String url) {
        if (mSysWebView == null && mXwalkWebView == null) {
            boolean useSystemWebView = Hawk.get(HawkConfig.PARSE_WEBVIEW, true);
            if (!useSystemWebView) {
                XWalkUtils.tryUseXWalk(mContext, new XWalkUtils.XWalkState() {
                    @Override
                    public void success() {
                        initWebView(false);
                        loadUrl(url);
                    }

                    @Override
                    public void fail() {
                        Toast.makeText(mContext, "XWalkView不兼容，已替换为系统自带WebView", Toast.LENGTH_SHORT).show();
                        initWebView(true);
                        loadUrl(url);
                    }

                    @Override
                    public void ignore() {
                        Toast.makeText(mContext, "XWalkView运行组件未下载，已替换为系统自带WebView", Toast.LENGTH_SHORT).show();
                        initWebView(true);
                        loadUrl(url);
                    }
                });
            } else {
                initWebView(true);
                loadUrl(url);
            }
        } else {
            loadUrl(url);
        }
    }""",
"""    void loadWebView(String url) {
        // HMTV 真阉割第一刀: Crosswalk 已删, 一律用系统 WebView
        if (mSysWebView == null) {
            initWebView(true);
            loadUrl(url);
        } else {
            loadUrl(url);
        }
    }""")
t = _rep46(t, """    void initWebView(boolean useSystemWebView) {
        if (useSystemWebView) {
            mSysWebView = new MyWebView(mContext);
            configWebViewSys(mSysWebView);
        } else {
            mXwalkWebView = new MyXWalkView(mContext);
            configWebViewX5(mXwalkWebView);
        }
    }""",
"""    void initWebView(boolean useSystemWebView) {
        // HMTV 真阉割第一刀: Crosswalk 已删, 参数保留仅为兼容调用方, 一律建系统 WebView
        if (mSysWebView == null) {
            mSysWebView = new MyWebView(mContext);
            configWebViewSys(mSysWebView);
        }
    }""")
t = _rep46(t, """                if (mXwalkWebView != null) {
                    mXwalkWebView.stopLoading();
                    if (webUserAgent != null) {
                        mXwalkWebView.getSettings().setUserAgentString(webUserAgent);
                    }
                    //mXwalkWebView.clearCache(true);
                    if (webHeaderMap != null) {
                        mXwalkWebView.loadUrl(url, webHeaderMap);
                    } else {
                        mXwalkWebView.loadUrl(url);
                    }
                }
""", "")
t = _rep46(t, """                if (mXwalkWebView != null) {
                    mXwalkWebView.stopLoading();
                    mXwalkWebView.loadUrl("about:blank");
                    if (destroy) {
//                        mXwalkWebView.clearCache(true);
                        mXwalkWebView.removeAllViews();
                        mXwalkWebView.onDestroy();
                        mXwalkWebView = null;
                    }
                }
""", "")
t = _resub46(t, r'''    class MyXWalkView extends XWalkView \{.*?\n    \}\n\n    @SuppressLint\("SetJavaScriptEnabled"\)\n    private void configWebViewSys''', '''    @SuppressLint("SetJavaScriptEnabled")
    private void configWebViewSys''')
t = _resub46(t, r'''    @SuppressLint\("SetJavaScriptEnabled"\)\n    private void configWebViewX5\(XWalkView webView\) \{.*?\n    \}\n\n    private class XWalkWebClient extends XWalkResourceClient \{''', '''    private class XWalkWebClient extends XWalkResourceClient {''')
t = _resub46(t, r'''    private class XWalkWebClient extends XWalkResourceClient \{.*\n    \}\n\n?\}''', '''}''')
t = _rep46(t, """                mController.evaluateScript(sourceBean,url,view,null);""",
"""                mController.evaluateScript(sourceBean,url,view);""")
t = _rep46(t, """        Thunder.stop(true); // 停止磁力下载
        Jianpian.finish();//停止p2p下载
""", "")
t = _rep46(t, """        if(Jianpian.isJpUrl(vs.url)){//荐片地址特殊判断
            String jp_url= vs.url;
            mController.showParse(false);
            if(vs.url.startsWith("tvbox-xg:")){
                playUrl(Jianpian.JPUrlDec(jp_url.substring(9)), null);
            }else {
                playUrl(Jianpian.JPUrlDec(jp_url), null);
            }
            return;
        }
        if (Thunder.play(vs.url, new Thunder.ThunderCallback() {
            @Override
            public void status(int code, String info) {
                if (code < 0) {
                    setTip(info, false, true);
                } else {
                    setTip(info, true, false);
                }
            }

            @Override
            public void list(Map<Integer, String> urlMap) {
            }

            @Override
            public void play(String url) {
                playUrl(url, null);
            }
        })) {
            mController.showParse(false);
            return;
        }
""", "")
write(p, t)
assert "XWalk" not in t and "xwalk" not in t and "Thunder" not in t and "Jianpian" not in t, "v1.0.46: PlayFragment still has XWalk/Thunder refs"
print("v1.0.46: PlayFragment XWalk + Thunder removed")
# ---- I. DetailActivity: 删 Thunder import 与 onDestroy 调用 ----
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/DetailActivity.java")
t = read(p)
t = _rep46(t, """import com.github.tvbox.osc.util.thunder.Thunder;
""", "")
t = _rep46(t, """        if (!showPreview) Thunder.stop(true);
""", "")
write(p, t)
assert "Thunder" not in t and "Jianpian" not in t, "v1.0.46: DetailActivity still has Thunder refs"
print("v1.0.46: DetailActivity Thunder removed")
# ---- J. SourceViewModel: 删 Thunder import + checkThunder() 整方法 + 两处调用点(直接 post, 语义等价) ----
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/viewmodel/SourceViewModel.java")
t = read(p)
t = _rep46(t, """import com.github.tvbox.osc.util.thunder.Thunder;
""", "")
t = _resub46(t, r'''    public void checkThunder\(AbsXml data, int index\) \{.*?\n    \}\n\n    private AbsXml xml\(''', '''    private AbsXml xml(''')
t = _rep46(t, """                    checkThunder(data, 0);""",
"""                    detailResult.postValue(data);""", n=2)
write(p, t)
assert "Thunder" not in t and "Jianpian" not in t, "v1.0.46: SourceViewModel still has Thunder refs"
print("v1.0.46: SourceViewModel Thunder removed")
# ---- K. 整文件删除(assert exists, 沿用 1.0.40 M1d 写法) ----
for _f in [
    "app/src/main/java/com/github/tvbox/osc/util/XWalkUtils.java",
    "app/src/main/java/com/github/tvbox/osc/ui/dialog/XWalkInitDialog.java",
    "app/src/main/res/layout/dialog_xwalk.xml",
    "app/src/main/java/com/github/tvbox/osc/util/thunder/Thunder.java",
    "app/src/main/java/com/github/tvbox/osc/util/thunder/Jianpian.java",
    "app/src/main/jniLibs/arm64-v8a/libxl_thunder_sdk.so",
    "app/src/main/jniLibs/arm64-v8a/libxl_stat.so",
    "app/src/main/jniLibs/armeabi-v7a/libxl_thunder_sdk.so",
    "app/src/main/jniLibs/armeabi-v7a/libxl_stat.so",
    "app/libs/thunder.jar",
]:
    _p = pathlib.Path(_f)
    assert _p.exists(), "v1.0.46 file missing: %s" % _f
    _p.unlink()
    print("v1.0.46 deleted: " + _f)
pathlib.Path("app/src/main/java/com/github/tvbox/osc/util/thunder").rmdir()
print("v1.0.46: util/thunder/ dir removed")
print("v1.0.46 patch OK")

# ================= HMTV v1.0.47 (2026-12-14) =================
# 故障：1.0.46 全新安装首启弹窗“拉取配置失败 / Expected URL scheme
# 'http' or 'https' but no colon was found”，手动刷新后正常；设置页
# “配置源”行点了无效（遥控无焦点、异常被吞、保存不重拉）。
# 修法范围（已定死，不扩缩）：
#   1) 默认地址单一事实来源：只认 ApiConfig.HMTV_DEFAULT_API_URL 字面量，
#      代码不再读 strings.xml 的 app_source；资源里若有不合法覆盖，构建失败。
#   2) 地址合法性闸门集中在 ApiConfig：规范化/校验/自愈/手动保存/恢复默认
#      都走同一决策，设置页与首页不再各自写存储。
#   3) 设置页第一行改“配置管理”真入口：可聚焦、可点、显示完整生效地址，
#      程序化对话框保存/恢复默认后立即重拉；诊断行同样可聚焦。
#   4) 首启失败弹窗加“恢复默认配置”入口，默认焦点在“重试”。
#   5) 诊断记录 rawUrl/来源/分支/规范化结果，地址脱敏去掉 query。
# 明确不做：不加自动重试；不恢复完整 ConfigManageActivity；不改台单/播放/收藏。
import html as _html47

def _rep47(t, old, new, label):
    assert t.count(old) == 1, "v1.0.47 anchor not found or not unique: " + label
    return t.replace(old, new, 1)

def _resub47(t, pattern, new, label):
    found = re.findall(pattern, t, flags=re.S)
    assert len(found) == 1, "v1.0.47 regex anchor not found or not unique: " + label
    return re.sub(pattern, lambda _m: new, t, count=1, flags=re.S)

# ---------- 0. 资源断言：app_source 覆盖值不合法则构建失败 ----------
# 代码已断开 strings.xml（见下），但 values-zh 等覆盖若留着空值/无 scheme
# 的坏地址，说明资源层仍有毒源；不静默继续，构建直接失败逼人修资源。
def _hmtv47_legal_resource_url(value):
    if value is None:
        return False
    v = value.strip()
    if not v or any(ch.isspace() for ch in v):
        return False
    m = re.match(r"^(https?)://([^/?#]+)(?:[/?#].*)?$", v, flags=re.I)
    if not m:
        return False
    authority = m.group(2)
    if "@" in authority:
        authority = authority.rsplit("@", 1)[1]
    if authority.startswith("["):
        end = authority.find("]")
        if end <= 1:
            return False
        host = authority[1:end]
        rest = authority[end + 1:]
        if rest:
            if not rest.startswith(":") or not rest[1:].isdigit():
                return False
            if int(rest[1:]) > 65535:
                return False
        return bool(host)
    if ":" in authority:
        host, port = authority.rsplit(":", 1)
        if not port.isdigit() or int(port) > 65535:
            return False
    else:
        host = authority
    if not host or host.startswith(".") or host.endswith("."):
        return False
    if host.lower() == "localhost":
        return True
    labels = host.split(".")
    if len(labels) < 2:
        return False
    return all(re.fullmatch(r"[A-Za-z0-9-]+", label or "") for label in labels)

_hmtv47_default_url = "https://cfg.jpower.cc.cd/tvbox-config.json"
# 2026-12-14 构建 #47 实证真凶：values-zh/strings.xml 的 app_source 是空串，
# 中文 locale 设备读到的 baked 地址为空，全新安装首启播种坏条目、拉配置报
# "no colon was found"，手动刷新靠第二次迁移自愈。代码已断开 R.string.app_source，
# 这里把不合法的资源覆盖直接修复为默认地址（不只断言失败），修完再断言全合法。
for _strings47 in sorted(pathlib.Path("app/src/main/res").glob("values*/strings.xml")):
    _text47 = _strings47.read_text()
    _changed47 = False
    def _fix47(_m47):
        global _changed47
        _raw47 = _m47.group(1)
        if _raw47 is None:
            _value47 = ""
        else:
            _value47 = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", _raw47, flags=re.S)
            _value47 = re.sub(r"<[^>]+>", "", _value47)
            _value47 = _html47.unescape(_value47).strip()
        if _hmtv47_legal_resource_url(_value47):
            if _value47 != _hmtv47_default_url:
                print("v1.0.47 WARNING: app_source in %s differs from default (code no longer reads it): %s" % (_strings47, _value47))
            return _m47.group(0)
        _changed47 = True
        print("v1.0.47 REPAIR: illegal app_source override in %s: %r -> default" % (_strings47, _value47))
        return '<string name="app_source">%s</string>' % _hmtv47_default_url
    _new47 = re.sub(r'<string\s+name="app_source"(?:\s[^>]*)?>(.*?)</string>|<string\s+name="app_source"(?:\s[^>]*)?/>', _fix47, _text47, flags=re.S)
    if _changed47:
        _strings47.write_text(_new47)
    for _m47 in re.finditer(r'<string\s+name="app_source"(?:\s[^>]*)?>(.*?)</string>|<string\s+name="app_source"(?:\s[^>]*)?/>', _strings47.read_text(), flags=re.S):
        _raw47 = _m47.group(1)
        _value47 = "" if _raw47 is None else _html47.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", _raw47, flags=re.S))).strip()
        assert _hmtv47_legal_resource_url(_value47), (
            "v1.0.47: illegal app_source override remains in %s: %r" % (_strings47, _value47)
        )
print("v1.0.47: app_source resource overrides legal (repaired if needed)")

# ---------- 1. ApiConfig：地址闸门 + 集中存储决策 ----------
# 锚点：v1.0.32 C1 的字面量常量 + v1.0.33 D1 的 sLastConfigLiveUrl 字段。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = read(p)
old = "\n".join([
    '    private static final String HMTV_DEFAULT_API_URL = "https://cfg.jpower.cc.cd/tvbox-config.json";',
    '    // HMTV v1.0.33 D1: 本次解析出的台单地址(parseJson 里 lives[0].url 的原始',
    '    // 地址, 未 Base64 包装)。刷新重拉台单时先用它; 占位组扫描/Hawk 只是后备,',
    '    // 只靠它们找不着地址就直接返回、台单永不重拉。',
    '    private static volatile String sLastConfigLiveUrl = null;',
])
new = r'''    // HMTV v1.0.47: 默认配置地址单一事实来源。所有播种/迁移/显示/恢复默认
    // 都读这个字面量，彻底断开 strings.xml，避免语言资源覆盖把空值或无
    // scheme 的坏地址带进首启。字面量不依赖 Resources/Hawk/生命周期。
    public static final String HMTV_DEFAULT_API_URL = "https://cfg.jpower.cc.cd/tvbox-config.json";
    // HMTV v1.0.33 D1: 本次解析出的台单地址(parseJson 里 lives[0].url 的原始
    // 地址, 未 Base64 包装)。刷新重拉台单时先用它; 占位组扫描/Hawk 只是后备,
    // 只靠它们找不着地址就直接返回、台单永不重拉。
    private static volatile String sLastConfigLiveUrl = null;

    // HMTV v1.0.47: 地址闸门决策结果。valid=false 只发生在手动配置不合法时，
    // 此时 url 为 null，调用方必须拒绝保存并保留原生效配置，不得覆盖。
    public static final class ConfigUrlDecision {
        public final boolean valid;
        public final String url;
        public final String rawUrl;
        public final String source;
        public final String branch;

        public ConfigUrlDecision(boolean valid, String url, String rawUrl, String source, String branch) {
            this.valid = valid;
            this.url = url;
            this.rawUrl = rawUrl == null ? "" : rawUrl;
            this.source = source == null || source.isEmpty() ? "unknown" : source;
            this.branch = branch == null || branch.isEmpty() ? "unknown" : branch;
        }
    }

    private static volatile String sLastConfigRawUrl = "";
    private static volatile String sLastConfigSource = "unknown";
    private static volatile String sLastConfigBranch = "unknown";
    private static volatile String sLastConfigNormalizedUrl = HMTV_DEFAULT_API_URL;

    private static void rememberConfigDecision(ConfigUrlDecision decision) {
        if (decision == null) return;
        sLastConfigRawUrl = decision.rawUrl;
        sLastConfigSource = decision.source;
        sLastConfigBranch = decision.branch;
        sLastConfigNormalizedUrl = decision.valid && decision.url != null ? decision.url : HMTV_DEFAULT_API_URL;
    }

    // HMTV v1.0.47: 统一规范化/校验。defaultSource=true 表示默认配置来源，
    // 不合法时退回默认地址供调用方自愈；手动来源不合法则拒绝（valid=false）。
    // clan:// 与 ;pk; 保持上游既有解析路径，闸门只管普通地址，不原样送 OkHttp。
    public static ConfigUrlDecision normalizeConfigUrl(String rawUrl, boolean defaultSource, String source) {
        String raw = rawUrl == null ? "" : rawUrl.trim();
        String src = source == null || source.isEmpty() ? "unknown" : source;
        if (raw.isEmpty()) {
            return new ConfigUrlDecision(true, HMTV_DEFAULT_API_URL, raw, src, "empty-default");
        }
        for (int i = 0; i < raw.length(); i++) {
            char c = raw.charAt(i);
            if (Character.isWhitespace(c) || Character.isISOControl(c)) {
                return new ConfigUrlDecision(defaultSource, defaultSource ? HMTV_DEFAULT_API_URL : null, raw, src, "invalid-whitespace");
            }
        }
        String lower = raw.toLowerCase(java.util.Locale.US);
        if (lower.startsWith("clan://")) {
            if (raw.length() > "clan://".length()) {
                return new ConfigUrlDecision(true, raw, raw, src, "legacy-clan");
            }
            return new ConfigUrlDecision(defaultSource, defaultSource ? HMTV_DEFAULT_API_URL : null, raw, src, "invalid-clan");
        }
        int pk = raw.indexOf(";pk;");
        if (pk > 0 && pk + 4 < raw.length()) {
            return new ConfigUrlDecision(true, raw, raw, src, "legacy-pk");
        }
        if (pk == 0) {
            return new ConfigUrlDecision(defaultSource, defaultSource ? HMTV_DEFAULT_API_URL : null, raw, src, "invalid-pk");
        }
        if (lower.startsWith("http://") || lower.startsWith("https://")) {
            if (isValidHttpConfigUrl(raw)) {
                return new ConfigUrlDecision(true, raw, raw, src, "http-valid");
            }
            return new ConfigUrlDecision(defaultSource, defaultSource ? HMTV_DEFAULT_API_URL : null, raw, src, "invalid-http");
        }
        if (raw.contains("://") || lower.equals("http") || lower.equals("https")
                || lower.startsWith("http:") || lower.startsWith("https:")) {
            return new ConfigUrlDecision(defaultSource, defaultSource ? HMTV_DEFAULT_API_URL : null, raw, src, "invalid-scheme");
        }
        int colon = raw.indexOf(':');
        int slash = raw.indexOf('/');
        if (colon > 0 && (slash < 0 || colon < slash)) {
            String afterColon = raw.substring(colon + 1);
            if (afterColon.isEmpty() || !Character.isDigit(afterColon.charAt(0))) {
                return new ConfigUrlDecision(defaultSource, defaultSource ? HMTV_DEFAULT_API_URL : null, raw, src, "invalid-scheme");
            }
        }
        String candidate = raw.startsWith("//") ? "https:" + raw : "https://" + raw;
        if (isValidHttpConfigUrl(candidate)) {
            return new ConfigUrlDecision(true, candidate, raw, src, "scheme-added");
        }
        return new ConfigUrlDecision(defaultSource, defaultSource ? HMTV_DEFAULT_API_URL : null, raw, src, "invalid-host");
    }

    private static boolean isValidHttpConfigUrl(String value) {
        try {
            java.net.URI uri = new java.net.URI(value);
            String scheme = uri.getScheme();
            if (!"http".equalsIgnoreCase(scheme) && !"https".equalsIgnoreCase(scheme)) return false;
            String host = uri.getHost();
            if (host == null || host.isEmpty()) return false;
            int port = uri.getPort();
            if (port < -1 || port > 65535) return false;
            return isValidConfigHost(host, true);
        } catch (Throwable ignored) {
            return false;
        }
    }

    private static boolean isValidConfigHost(String host, boolean allowSingleLabel) {
        if (host == null || host.isEmpty()) return false;
        if ("localhost".equalsIgnoreCase(host)) return true;
        if (host.contains(":")) return true;
        if (host.startsWith(".") || host.endsWith(".")) return false;
        String[] labels = host.split("\\.");
        if (!allowSingleLabel && labels.length < 2) return false;
        boolean allNumeric = true;
        for (String label : labels) {
            if (label == null || label.isEmpty() || label.startsWith("-") || label.endsWith("-")) return false;
            if (!label.matches("[A-Za-z0-9-]+")) return false;
            for (int i = 0; i < label.length(); i++) {
                if (!Character.isDigit(label.charAt(i))) allNumeric = false;
            }
        }
        if (allNumeric) {
            if (labels.length != 4) return false;
            for (String label : labels) {
                try {
                    if (Integer.parseInt(label) > 255) return false;
                } catch (Throwable ignored) {
                    return false;
                }
            }
        }
        return true;
    }

    // HMTV v1.0.47: 错误信息/诊断用的脱敏地址，去掉 query 参数与 ;pk; 密钥。
    public static String redactConfigUrlForDisplay(String url) {
        String out = redactDiagUrl(url);
        return out == null ? "" : out;
    }

    public static String getLastConfigDiagSummary() {
        return "原始地址：" + redactConfigUrlForDisplay(sLastConfigRawUrl)
                + "\n来源：" + sLastConfigSource
                + "\n处理：" + sLastConfigBranch
                + "\n生效地址：" + redactConfigUrlForDisplay(sLastConfigNormalizedUrl);
    }

    // HMTV v1.0.47: 设置页/首页点击异常也要留诊断，不静默吞掉。
    public static void noteConfigDiag(String outcome) {
        try {
            get().writeConfigDiag(sLastConfigNormalizedUrl, outcome == null ? "note" : outcome);
        } catch (Throwable ignored) {
        }
    }

    private static java.util.List<ConfigBean> safeEnabledConfigs() {
        try {
            java.util.List<ConfigBean> enabled = ConfigManager.getEnabledConfigs();
            return enabled == null ? new java.util.ArrayList<ConfigBean>() : enabled;
        } catch (Throwable ignored) {
            return new java.util.ArrayList<ConfigBean>();
        }
    }

    private static String safeHawkApiUrl() {
        try {
            return Hawk.get(HawkConfig.API_URL, (String) null);
        } catch (Throwable ignored) {
            return null;
        }
    }

    private static void syncHawkConfigUrl(String url) {
        try {
            Hawk.put(HawkConfig.API_URL, url);
        } catch (Throwable ignored) {
        }
    }

    private static ConfigBean findConfigInList(java.util.List<ConfigBean> configs, ConfigBean wanted) {
        if (configs == null || wanted == null) return null;
        if (wanted.id != null && !wanted.id.isEmpty()) {
            for (ConfigBean cb : configs) {
                if (cb != null && wanted.id.equals(cb.id)) return cb;
            }
        }
        for (ConfigBean cb : configs) {
            if (cb == null) continue;
            boolean sameName = wanted.name == null ? cb.name == null : wanted.name.equals(cb.name);
            boolean sameUrl = wanted.apiUrl == null ? cb.apiUrl == null : wanted.apiUrl.equals(cb.apiUrl);
            if (sameName && sameUrl) return cb;
        }
        return null;
    }

    // HMTV v1.0.47: 自愈时同步写回配置条目，避免请求地址与设置页显示分裂。
    private static void healConfigEntry(ConfigBean enabled, String url, boolean renameDefault) {
        try {
            java.util.List<ConfigBean> configs = ConfigManager.getConfigs();
            if (configs == null) configs = new java.util.ArrayList<ConfigBean>();
            ConfigBean target = findConfigInList(configs, enabled);
            if (target == null) {
                if (!configs.isEmpty()) return;
                target = new ConfigBean("默认配置", url);
                configs.add(target);
                try {
                    if (target.id != null && !target.id.isEmpty()) ConfigManager.setHomeConfigId(target.id);
                } catch (Throwable ignored) {
                }
            }
            target.apiUrl = url;
            target.enabled = true;
            if (renameDefault) target.name = "默认配置";
            ConfigManager.saveConfigs(configs);
        } catch (Throwable ignored) {
        }
    }

    private static void healDefaultConfigEntryIfPresent(String url) {
        try {
            java.util.List<ConfigBean> configs = ConfigManager.getConfigs();
            if (configs == null) configs = new java.util.ArrayList<ConfigBean>();
            ConfigBean target = null;
            for (ConfigBean cb : configs) {
                if (cb != null && "默认配置".equals(cb.name)) {
                    target = cb;
                    break;
                }
            }
            if (target == null) {
                if (!configs.isEmpty()) return;
                target = new ConfigBean("默认配置", url);
                target.enabled = true;
                configs.add(target);
                try {
                    if (target.id != null && !target.id.isEmpty()) ConfigManager.setHomeConfigId(target.id);
                } catch (Throwable ignored) {
                }
            }
            target.apiUrl = url;
            ConfigManager.saveConfigs(configs);
        } catch (Throwable ignored) {
        }
    }

    private static void storeEffectiveConfigUrl(String url, boolean defaultName) {
        java.util.List<ConfigBean> configs = ConfigManager.getConfigs();
        if (configs == null) configs = new java.util.ArrayList<ConfigBean>();
        ConfigBean target = null;
        String homeId = ConfigManager.getHomeConfigId();
        if (homeId != null && !homeId.isEmpty()) {
            for (ConfigBean cb : configs) {
                if (cb != null && homeId.equals(cb.id)) {
                    target = cb;
                    break;
                }
            }
        }
        if (target == null) {
            for (ConfigBean cb : configs) {
                if (cb != null && cb.enabled) {
                    target = cb;
                    break;
                }
            }
        }
        if (target == null) {
            target = new ConfigBean(defaultName ? "默认配置" : "手动配置", url);
            configs.add(target);
        }
        target.apiUrl = url;
        target.enabled = true;
        if (defaultName) {
            target.name = "默认配置";
        } else if ("默认配置".equals(target.name)) {
            target.name = "手动配置";
        }
        if (target.id != null && !target.id.isEmpty()) {
            ConfigManager.setHomeConfigId(target.id);
        }
        ConfigManager.saveConfigs(configs);
        Hawk.put(HawkConfig.API_URL, url);
    }

    // HMTV v1.0.47: 手动保存集中走闸门。不合法拒绝且不写任何存储，保留原配置。
    public static ConfigUrlDecision applyManualConfigUrl(String rawUrl) {
        ConfigUrlDecision decision = normalizeConfigUrl(rawUrl, false, "manual-input");
        rememberConfigDecision(decision);
        if (!decision.valid) return decision;
        storeEffectiveConfigUrl(decision.url, HMTV_DEFAULT_API_URL.equals(decision.url));
        return decision;
    }

    // HMTV v1.0.47: 一键恢复默认，写默认地址并同步 Hawk/条目，调用方随即重拉。
    public static ConfigUrlDecision restoreDefaultConfigUrl() {
        ConfigUrlDecision decision = new ConfigUrlDecision(true, HMTV_DEFAULT_API_URL, HMTV_DEFAULT_API_URL, "restore-default", "restore-default");
        rememberConfigDecision(decision);
        storeEffectiveConfigUrl(HMTV_DEFAULT_API_URL, true);
        return decision;
    }

    public static String getEffectiveConfigUrl() {
        return get().resolveApiUrl();
    }

    // HMTV v1.0.47: 单/多配置分支之前先把每条启用配置过同一闸门。默认配置
    // 不合法/无 scheme 就地自愈；手动配置只规范化合法地址，不合法保留原条目
    // 不覆盖，后续 fetchConfig 最终校验会拒绝发请求并报原始坏值。
    private void normalizeEnabledConfigUrlsForLoad() {
        try {
            java.util.List<ConfigBean> configs = ConfigManager.getConfigs();
            if (configs == null || configs.isEmpty()) return;
            boolean changed = false;
            for (ConfigBean cb : configs) {
                if (cb == null || !cb.enabled) continue;
                boolean defaultSource = "默认配置".equals(cb.name);
                ConfigUrlDecision decision = normalizeConfigUrl(cb.apiUrl, defaultSource,
                        defaultSource ? "enabled-default" : "enabled-manual");
                rememberConfigDecision(decision);
                if (decision.valid) {
                    if (!decision.url.equals(cb.apiUrl)) {
                        cb.apiUrl = decision.url;
                        if (defaultSource) cb.name = "默认配置";
                        changed = true;
                        writeConfigDiag(decision.url, "config-url-normalized");
                    }
                } else {
                    writeConfigDiag(decision.rawUrl, "config-url-invalid-manual");
                }
            }
            if (changed) ConfigManager.saveConfigs(configs);
        } catch (Throwable th) {
            try {
                writeConfigDiag(sLastConfigNormalizedUrl, "config-url-precheck-failed");
            } catch (Throwable ignored) {
            }
        }
    }
'''
t = _rep47(t, old, new, "ApiConfig default constant + config url gate")
write(p, t)
print("ApiConfig: config url gate + centralized storage (v1.0.47)")

# ---------- 2. ApiConfig.resolveApiUrl：改用闸门，不再只防空 ----------
# 锚点：v1.0.32 C1 的 resolveApiUrl + v1.0.33 D3 的 Hawk 自愈段。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = read(p)
old = "\n".join([
    '    private String resolveApiUrl() {',
    '        String apiUrl = Hawk.get(HawkConfig.API_URL, HMTV_DEFAULT_API_URL);',
    '        List<ConfigBean> enabledConfigs = ConfigManager.getEnabledConfigs();',
    '        if (!enabledConfigs.isEmpty()) {',
    '            String cfgApi = enabledConfigs.get(0).apiUrl;',
    '            if (cfgApi != null && !cfgApi.trim().isEmpty()) {',
    '                apiUrl = cfgApi.trim();',
    '            }',
    '        }',
    '        if (apiUrl == null || apiUrl.trim().isEmpty()) {',
    '            apiUrl = HMTV_DEFAULT_API_URL;',
    '            // HMTV v1.0.33 D3: 状态自愈 —— 空地址回写进 Hawk, 洗掉毒化的 ""。',
    '            // 否则 Hawk.API_URL 永久是 "", 设置框预填空白、直读 Hawk 的代码仍拿空串。',
    '            try { Hawk.put(HawkConfig.API_URL, HMTV_DEFAULT_API_URL); } catch (Throwable ignored) {}',
    '        }',
    '        return apiUrl;',
    '    }',
])
new = r'''    // HMTV v1.0.47: 生效地址只从闸门出。启用首条优先；默认配置不合法自愈
    // Hawk 与条目；手动配置不合法不覆盖原条目，退回 Hawk/默认地址发请求，
    // 设置页显示的也是这个返回值，不许请求与显示静默分裂。
    public String resolveApiUrl() {
        java.util.List<ConfigBean> enabledConfigs = safeEnabledConfigs();
        if (!enabledConfigs.isEmpty() && enabledConfigs.get(0) != null) {
            ConfigBean first = enabledConfigs.get(0);
            boolean defaultSource = "默认配置".equals(first.name);
            ConfigUrlDecision decision = normalizeConfigUrl(first.apiUrl, defaultSource,
                    defaultSource ? "enabled-default" : "enabled-manual");
            rememberConfigDecision(decision);
            if (decision.valid) {
                boolean wasEmpty = first.apiUrl == null || first.apiUrl.trim().isEmpty();
                if (!decision.url.equals(first.apiUrl)) {
                    healConfigEntry(first, decision.url, wasEmpty);
                }
                syncHawkConfigUrl(decision.url);
                return decision.url;
            }
            String hawkRaw = safeHawkApiUrl();
            ConfigUrlDecision hawkDecision = normalizeConfigUrl(hawkRaw, false, "hawk-fallback");
            if (hawkDecision.valid && hawkRaw != null && !hawkRaw.trim().isEmpty()) {
                ConfigUrlDecision fallback = new ConfigUrlDecision(true, hawkDecision.url,
                        decision.rawUrl, decision.source, "manual-invalid-fallback-hawk");
                rememberConfigDecision(fallback);
                syncHawkConfigUrl(fallback.url);
                return fallback.url;
            }
            ConfigUrlDecision fallback = new ConfigUrlDecision(true, HMTV_DEFAULT_API_URL,
                    decision.rawUrl, decision.source, "manual-invalid-fallback-default");
            rememberConfigDecision(fallback);
            syncHawkConfigUrl(HMTV_DEFAULT_API_URL);
            return HMTV_DEFAULT_API_URL;
        }
        String hawkRaw = safeHawkApiUrl();
        ConfigUrlDecision decision = normalizeConfigUrl(hawkRaw, true, "hawk");
        rememberConfigDecision(decision);
        healDefaultConfigEntryIfPresent(decision.url);
        syncHawkConfigUrl(decision.url);
        return decision.url;
    }'''
t = _rep47(t, old, new, "ApiConfig resolveApiUrl gate")
write(p, t)
print("ApiConfig: resolveApiUrl uses gate (v1.0.47)")

# ---------- 3. ApiConfig.loadConfig：分支前预检 + 纵深闸门 ----------
# 锚点：v1.0.25 插入的 migrateLegacyHomeConfig 调用（单/多分支之前）。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = read(p)
old = "\n".join([
    '        ConfigManager.migrateFromLegacy();',
    '        ConfigManager.migrateLegacyHomeConfig();',
])
new = "\n".join([
    '        ConfigManager.migrateFromLegacy();',
    '        ConfigManager.migrateLegacyHomeConfig();',
    '        // HMTV v1.0.47: 单/多配置分支之前，每条启用配置先过同一闸门。',
    '        normalizeEnabledConfigUrlsForLoad();',
])
t = _rep47(t, old, new, "ApiConfig loadConfig precheck")
# 锚点：v1.0.32 C2 的 loadConfig 纵深兜底段。
old = "\n".join([
    '        // Embedded Source : Update in Strings.xml if required',
    '        String apiUrl = resolveApiUrl();',
    '        // HMTV v1.0.32: 纵深兜底。resolveApiUrl 已保证不返回空；此处若仍为空（任何',
    '        // 意外路径），直接用内嵌字面量地址，绝不报“源地址为空”。该错误至此不可达。',
    '        if (apiUrl == null || apiUrl.trim().isEmpty()) {',
    '            apiUrl = HMTV_DEFAULT_API_URL;',
    '        }',
    '        writeConfigDiag(apiUrl, "loadConfig-start");',
])
new = "\n".join([
    '        // Embedded Source : Update in Strings.xml if required',
    '        String apiUrl = resolveApiUrl();',
    '        // HMTV v1.0.47: 纵深闸门。resolveApiUrl 已保证合法；此处再验一次，',
    '        // 任何意外路径拿到不合法地址都退回默认，绝不把坏地址送进 OkHttp。',
    '        ConfigUrlDecision loadGate = normalizeConfigUrl(apiUrl, true, "loadConfig");',
    '        rememberConfigDecision(loadGate);',
    '        apiUrl = loadGate.valid ? loadGate.url : HMTV_DEFAULT_API_URL;',
    '        writeConfigDiag(apiUrl, "loadConfig-start");',
])
t = _rep47(t, old, new, "ApiConfig loadConfig gate")
write(p, t)
print("ApiConfig: loadConfig precheck + gate (v1.0.47)")

# ---------- 4. ApiConfig.fetchConfig：发请求前最终严格校验 + 修归一化 bug ----------
# 锚点：v1.0.15 3b 生成的 fetchConfig 签名；归一化 bug 行同出 3b。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = read(p)
old = '    private void fetchConfig(final String apiUrl, final boolean useCache, final LoadConfigCallback callback) {'
new = "\n".join([
    '    private void fetchConfig(final String apiUrl, final boolean useCache, final LoadConfigCallback callback) {',
    '        // HMTV v1.0.47: 发请求前最终严格校验。不合法或未规范化的普通地址',
    '        // 不发请求、不读缓存，直接回调错误并带原始坏值（脱敏去掉 query）。',
    '        ConfigUrlDecision fetchGate = normalizeConfigUrl(apiUrl, false, "fetchConfig");',
    '        rememberConfigDecision(fetchGate);',
    '        if (!fetchGate.valid || fetchGate.url == null || !fetchGate.url.equals(apiUrl)) {',
    '            writeConfigDiag(apiUrl, "invalid-config-url");',
    '            callback.error("拉取配置失败\\n配置地址不合法：" + redactConfigUrlForDisplay(apiUrl));',
    '            return;',
    '        }',
])
t = _rep47(t, old, new, "ApiConfig fetchConfig strict gate")
old = '            configUrl = "http://" + configUrl;'
new = '            configUrl = "http://" + fetchUrl; // HMTV v1.0.47: 修归一化 bug，原代码拼的是空的 configUrl 本身'
t = _rep47(t, old, new, "ApiConfig fetchConfig normalization bug")
write(p, t)
print("ApiConfig: fetchConfig strict gate + normalization fix (v1.0.47)")

# ---------- 5. ApiConfig 诊断：脱敏去 query + 记录 raw/来源/分支/规范化 ----------
# 锚点：v1.0.33 D4a 的 redactDiagUrl 方法。只替换该方法本身：v1.0.34 的
# writeLiveDiag/countLiveChannels 就插在它与 writeConfigDiag 之间，正则若
# 跨到 writeConfigDiag 会把两个 helper 一起吞掉（构建 #51 编译失败实证）。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = read(p)
new = r'''    // HMTV v1.0.47: 诊断/错误地址脱敏。query 参数与 ;pk; 密钥一律去掉，
    // 只留 scheme/host/path，避免 token 写进诊断文件或弹窗。
    private static String redactDiagUrl(String u) {
        if (u == null) return null;
        String out = u.trim();
        int pk = out.indexOf(";pk;");
        if (pk >= 0) out = out.substring(0, pk) + ";pk;***";
        int q = out.indexOf('?');
        if (q >= 0) out = out.substring(0, q);
        int f = out.indexOf('#');
        if (f >= 0) out = out.substring(0, f);
        return out;
    }
'''
t = _resub47(t, r"    private static String redactDiagUrl\(String u\) \{.*?\n    \}\n",
             new, "ApiConfig redactDiagUrl")
assert "private static void writeLiveDiag(String detail)" in t, "v1.0.47: writeLiveDiag helper lost"
assert "private static int countLiveChannels()" in t, "v1.0.47: countLiveChannels helper lost"
# 锚点：v1.0.33 D4c 的诊断行拼接段。
old = "\n".join([
    '            String line = "HMTV-config-diag " + new java.text.SimpleDateFormat("yyyy-MM-dd HH:mm:ss", java.util.Locale.US).format(new java.util.Date())',
    '                    + " resolved=" + (resolvedUrl == null || resolvedUrl.isEmpty() ? "EMPTY" : redactDiagUrl(resolvedUrl))',
    '                    + " hawk_api_url=" + redactDiagUrl(rawHawk)',
    '                    + " " + cfgInfo',
    '                    + " outcome=" + outcome;',
])
new = "\n".join([
    '            String line = "HMTV-config-diag " + new java.text.SimpleDateFormat("yyyy-MM-dd HH:mm:ss", java.util.Locale.US).format(new java.util.Date())',
    '                    + " resolved=" + (resolvedUrl == null || resolvedUrl.isEmpty() ? "EMPTY" : redactDiagUrl(resolvedUrl))',
    '                    + " hawk_api_url=" + redactDiagUrl(rawHawk)',
    '                    + " " + cfgInfo',
    '                    + " raw_url=" + redactDiagUrl(sLastConfigRawUrl)',
    '                    + " source=" + sLastConfigSource',
    '                    + " branch=" + sLastConfigBranch',
    '                    + " normalized=" + redactDiagUrl(sLastConfigNormalizedUrl)',
    '                    + " outcome=" + outcome;',
])
t = _rep47(t, old, new, "ApiConfig writeConfigDiag gate fields")
write(p, t)
print("ApiConfig: diag redaction + gate fields (v1.0.47)")

# ---------- 6. ApiConfig 镜像首位 + 配置源 host 显示改读生效地址 ----------
# 锚点：v1.0.17 4a 的 CONFIG_MIRRORS 首行；v1.0.29 D0 的 getConfigSourceHost。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = read(p)
old = '            {"https://cfg.jpower.cc.cd/tvbox-config.json", "https://cfg.jpower.cc.cd/", "Cloudflare"},'
new = '            {HMTV_DEFAULT_API_URL, "https://cfg.jpower.cc.cd/", "Cloudflare"},'
t = _rep47(t, old, new, "ApiConfig CONFIG_MIRRORS default literal")
old = "\n".join([
    '    // HMTV v1.0.29 (设置页 D): 配置源展示用 —— 最近一次成功同步的线路 host,',
    '    // 无同步记录时取首选线路; 读 CONFIG_MIRRORS 表实值, 不写死。',
    '    public static String getConfigSourceHost() {',
    '        try {',
    '            String label = com.orhanobut.hawk.Hawk.get(com.github.tvbox.osc.util.HawkConfig.CONFIG_SYNC_SOURCE, "");',
    '            if (label != null && !label.isEmpty()) {',
    '                for (String[] m : CONFIG_MIRRORS) {',
    '                    if (label.equals(m[2])) {',
    '                        String host = android.net.Uri.parse(m[0]).getHost();',
    '                        if (host != null && !host.isEmpty()) return host;',
    '                    }',
    '                }',
    '            }',
    '        } catch (Throwable th) { }',
    '        try {',
    '            if (CONFIG_MIRRORS.length > 0) {',
    '                String host = android.net.Uri.parse(CONFIG_MIRRORS[0][0]).getHost();',
    '                if (host != null && !host.isEmpty()) return host;',
    '            }',
    '        } catch (Throwable th) { }',
    '        return "";',
    '    }',
])
new = "\n".join([
    '    // HMTV v1.0.47: 配置源 host 展示改读当前生效地址，与实际请求同一来源，',
    '    // 不再按最近同步线路猜，避免显示与请求分裂。',
    '    public static String getConfigSourceHost() {',
    '        try {',
    '            String host = android.net.Uri.parse(getEffectiveConfigUrl()).getHost();',
    '            if (host != null && !host.isEmpty()) return host;',
    '        } catch (Throwable th) { }',
    '        try {',
    '            String host = android.net.Uri.parse(HMTV_DEFAULT_API_URL).getHost();',
    '            if (host != null && !host.isEmpty()) return host;',
    '        } catch (Throwable th) { }',
    '        return "";',
    '    }',
])
t = _rep47(t, old, new, "ApiConfig getConfigSourceHost effective url")
write(p, t)
print("ApiConfig: mirror default + source host from effective url (v1.0.47)")

# ---------- 7. ConfigManager：播种/迁移/sync 全部改读常量并过闸门 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/util/ConfigManager.java")
t = read(p)
# 锚点：v1.0.15 播种迁移里读 strings.xml 的 baked 行。
old = '            String baked = App.getInstance().getString(R.string.app_source);'
new = '            String baked = com.github.tvbox.osc.api.ApiConfig.HMTV_DEFAULT_API_URL; // HMTV v1.0.47: 默认地址只认字面量常量，断开 strings.xml'
t = _rep47(t, old, new, "ConfigManager migrateFromLegacy baked literal")
# 锚点：v1.0.15 默认配置条目回钉条件。空/不合法的默认条目也要自愈，不能跳过。
old = '                if ("\\u9ed8\\u8ba4\\u914d\\u7f6e".equals(cb.name) && cb.apiUrl != null && !cb.apiUrl.trim().isEmpty() && !cb.apiUrl.trim().equals(baked)) {'
new = '                if ("\\u9ed8\\u8ba4\\u914d\\u7f6e".equals(cb.name) && (cb.apiUrl == null || !cb.apiUrl.trim().equals(baked))) { // HMTV v1.0.47: 默认条目空/坏地址一并自愈到默认'
t = _rep47(t, old, new, "ConfigManager default entry heal condition")
# 锚点：上游播种行（v1.0.25 迁移锚点证实）。legacyApi 先过闸门再播种。
old = '        ConfigBean bean = new ConfigBean("默认配置", legacyApi.trim());'
new = '        ConfigBean bean = new ConfigBean("默认配置", com.github.tvbox.osc.api.ApiConfig.normalizeConfigUrl(legacyApi, true, "seed-default").url); // HMTV v1.0.47: 播种地址先过闸门，空/坏值退回默认'
t = _rep47(t, old, new, "ConfigManager seed gate")
# 锚点：上游 migrateFromLegacy 播种行（2026-12-14 构建 #48 收尾断言抓到漏网：
# 这一行没换，zh locale 下 Hawk 为空时 legacyApi 读到空 app_source 直接 return，
# 默认条目根本播种不出来）。改读字面量常量，播种永不为空。
old = '        String legacyApi = Hawk.get(HawkConfig.API_URL, App.getInstance().getString(R.string.app_source));'
new = '        String legacyApi = Hawk.get(HawkConfig.API_URL, com.github.tvbox.osc.api.ApiConfig.HMTV_DEFAULT_API_URL); // HMTV v1.0.47: 播种默认地址只认字面量常量，断开 strings.xml'
t = _rep47(t, old, new, "ConfigManager migrateFromLegacy legacyApi literal")
# 锚点：v1.0.25 migrateLegacyHomeConfig 的 cfgUrl 字面量。
old = '        String cfgUrl = "https://cfg.jpower.cc.cd/tvbox-config.json";'
new = '        String cfgUrl = com.github.tvbox.osc.api.ApiConfig.HMTV_DEFAULT_API_URL; // HMTV v1.0.47: 默认地址单一事实来源'
t = _rep47(t, old, new, "ConfigManager migrateLegacyHomeConfig literal")
# 锚点：v1.0.31 B2 的 syncLegacyApiUrl。同步 Hawk 前先过闸门，
# 手动配置不合法时不覆盖 Hawk 里原生效地址。
old = "\n".join([
    '    private static void syncLegacyApiUrl() {',
    '        List<ConfigBean> enabled = getEnabledConfigs();',
    '        String api = enabled.isEmpty() ? "" : enabled.get(0).apiUrl;',
    '        if (api == null) api = "";',
    '        api = api.trim();',
    '        // HMTV v1.0.31: 无启用配置时不写空地址。旧逻辑把 "" 写进 Hawk，之后',
    '        // resolveApiUrl 读到 "" 而不是内嵌默认值，loadConfig 报“源地址为空”，',
    '        // 刷新后频道归零（2026-12-05 用户真机 1.0.30）。只在有真实地址时写。',
    '        if (api.isEmpty()) return;',
    '        Hawk.put(HawkConfig.API_URL, api);',
    '    }',
])
new = "\n".join([
    '    private static void syncLegacyApiUrl() {',
    '        List<ConfigBean> enabled = getEnabledConfigs();',
    '        if (enabled.isEmpty() || enabled.get(0) == null) return;',
    '        ConfigBean first = enabled.get(0);',
    '        boolean defaultSource = "默认配置".equals(first.name);',
    '        // HMTV v1.0.47: 同步 Hawk 前先过闸门。默认配置不合法退回默认；手动',
    '        // 配置不合法拒绝同步，保留 Hawk 里原生效地址，不把坏值扩散出去。',
    '        com.github.tvbox.osc.api.ApiConfig.ConfigUrlDecision decision =',
    '                com.github.tvbox.osc.api.ApiConfig.normalizeConfigUrl(first.apiUrl, defaultSource,',
    '                        defaultSource ? "sync-default" : "sync-manual");',
    '        if (!decision.valid) return;',
    '        Hawk.put(HawkConfig.API_URL, decision.url);',
    '    }',
])
t = _rep47(t, old, new, "ConfigManager syncLegacyApiUrl gate")
write(p, t)
print("ConfigManager: seed/migrate/sync through gate (v1.0.47)")

# ---------- 8. ConfigManageActivity 内置地址改读常量（不恢复该页面） ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/ConfigManageActivity.java")
t = read(p)
new = 'private static final String[][] BUILTIN_CONFIGS = {\n            {"\\u6e2f\\u6fb3\\u53f0\\u76f4\\u64ad", com.github.tvbox.osc.api.ApiConfig.HMTV_DEFAULT_API_URL}\n    };'
t = _resub47(t, r"private static final String\[\]\[\] BUILTIN_CONFIGS = \{.*?\};", new,
             "ConfigManageActivity BUILTIN_CONFIGS literal")
write(p, t)
print("ConfigManageActivity: builtin url from constant (v1.0.47)")

# ---------- 9. SettingActivity：配置管理真入口（焦点/完整地址/对话框/重拉） ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
t = read(p)
# 锚点：v1.0.29 D1 后保留的 mHandler 字段。
old = '    private Handler mHandler = new Handler();'
new = "\n".join([
    '    private Handler mHandler = new Handler();',
    '    // HMTV v1.0.47: 配置管理行与地址值 view，保存/取消后更新显示与回焦点。',
    '    private android.widget.LinearLayout configManageRow = null;',
    '    private android.widget.TextView configManageValueView = null;',
])
t = _rep47(t, old, new, "SettingActivity config manage fields")
# 锚点：v1.0.29 D2 的 ScrollView/root 建立段。父布局不阻断子行焦点。
old = "\n".join([
    '        android.widget.ScrollView scroll = new android.widget.ScrollView(this.mContext);',
    '        scroll.setLayoutParams(new android.view.ViewGroup.LayoutParams(android.view.ViewGroup.LayoutParams.MATCH_PARENT, android.view.ViewGroup.LayoutParams.MATCH_PARENT));',
    '        android.widget.LinearLayout root = new android.widget.LinearLayout(this.mContext);',
    '        root.setOrientation(android.widget.LinearLayout.VERTICAL);',
])
new = "\n".join([
    '        android.widget.ScrollView scroll = new android.widget.ScrollView(this.mContext);',
    '        scroll.setLayoutParams(new android.view.ViewGroup.LayoutParams(android.view.ViewGroup.LayoutParams.MATCH_PARENT, android.view.ViewGroup.LayoutParams.MATCH_PARENT));',
    '        // HMTV v1.0.47: 父布局不抢焦点，遥控焦点落到配置管理/诊断行本身。',
    '        scroll.setFocusable(false);',
    '        scroll.setDescendantFocusability(android.view.ViewGroup.FOCUS_AFTER_DESCENDANTS);',
    '        android.widget.LinearLayout root = new android.widget.LinearLayout(this.mContext);',
    '        root.setOrientation(android.widget.LinearLayout.VERTICAL);',
    '        root.setFocusable(false);',
    '        root.setDescendantFocusability(android.view.ViewGroup.FOCUS_AFTER_DESCENDANTS);',
])
t = _rep47(t, old, new, "SettingActivity focusable parents")
# 锚点：v1.0.31 B7 的配置源行 + ApiDialog 点击整段，换成配置管理真入口。
old = "\n".join([
    '        android.widget.LinearLayout configSourceRow = addSettingRow(root, "配置源", "频道配置与台单由此地址拉取", getConfigSourceHostText());',
    '        // HMTV v1.0.31: 配置源行可点 —— 打开既有 ApiDialog 改配置地址。1.0.29 D',
    '        // 把设置页改成只读信息页后 ApiDialog 再无入口，配置地址一旦丢了用户在 App',
    '        // 里改不了。其它 4 行保持只读（样稿如此）。ApiDialog 构造时从 Hawk 预填',
    '        // 当前地址，改完点确定经 applyNewConfigApi 保存并同步到配置列表，回首页',
    '        // 点手动刷新源生效。',
    '        try {',
    '            configSourceRow.setClickable(true);',
    '            configSourceRow.setOnClickListener(new android.view.View.OnClickListener() {',
    '                @Override',
    '                public void onClick(android.view.View v) {',
    '                    try {',
    '                        com.github.tvbox.osc.ui.dialog.ApiDialog dialog = new com.github.tvbox.osc.ui.dialog.ApiDialog(SettingActivity.this);',
    '                        dialog.setOnListener(new com.github.tvbox.osc.ui.dialog.ApiDialog.OnListener() {',
    '                            @Override',
    '                            public void onchange(String api) {',
    '                                applyNewConfigApi(api);',
    '                            }',
    '                        });',
    '                        dialog.show();',
    '                    } catch (Throwable ignored) {}',
    '                }',
    '            });',
    '        } catch (Throwable ignored) {}',
])
new = "\n".join([
    '        // HMTV v1.0.47: 第一行改“配置管理”真入口，显示完整生效地址，',
    '        // 可聚焦可点，打开程序化对话框保存/恢复默认后立即重拉。',
    '        android.widget.LinearLayout configSourceRow = addConfigManageRow(root);',
])
t = _rep47(t, old, new, "SettingActivity config manage row")
# 锚点：v1.0.29 D2 的 initView 收尾。进设置页默认聚焦第一行。
old = "\n".join([
    '        scroll.addView(root);',
    '        content.addView(scroll);',
    '    }',
])
new = "\n".join([
    '        scroll.addView(root);',
    '        content.addView(scroll);',
    '        // HMTV v1.0.47: 进设置页默认聚焦配置管理行，遥控可直接确认打开。',
    '        if (configSourceRow != null) {',
    '            configSourceRow.post(new Runnable() {',
    '                @Override',
    '                public void run() {',
    '                    try { configSourceRow.requestFocus(); } catch (Throwable ignored) {}',
    '                }',
    '            });',
    '        }',
    '    }',
])
t = _rep47(t, old, new, "SettingActivity default focus config row")
# 锚点：v1.0.33 D5a 的诊断行点击段。诊断行同样可聚焦，异常不吞。
old = "\n".join([
    '        android.widget.LinearLayout diagRow = addSettingRow(root, "诊断信息", "查看配置加载诊断记录", "查看");',
    '        try {',
    '            diagRow.setClickable(true);',
    '            diagRow.setOnClickListener(new android.view.View.OnClickListener() {',
    '                @Override',
    '                public void onClick(android.view.View v) {',
    '                    try { showDiagDialog(); } catch (Throwable ignored) {}',
    '                }',
    '            });',
    '        } catch (Throwable ignored) {}',
])
new = "\n".join([
    '        android.widget.LinearLayout diagRow = addSettingRow(root, "诊断信息", "查看配置加载诊断记录", "查看");',
    '        // HMTV v1.0.47: 诊断行同样可聚焦可点，焦点高亮，异常 Toast+诊断。',
    '        diagRow.setFocusable(true);',
    '        diagRow.setClickable(true);',
    '        diagRow.setFocusableInTouchMode(false);',
    '        diagRow.setDescendantFocusability(android.view.ViewGroup.FOCUS_BLOCK_DESCENDANTS);',
    '        diagRow.setBackground(makeSettingFocusBackground());',
    '        diagRow.setOnClickListener(new android.view.View.OnClickListener() {',
    '            @Override',
    '            public void onClick(android.view.View v) {',
    '                try {',
    '                    showDiagDialog();',
    '                } catch (Throwable th) {',
    '                    com.github.tvbox.osc.api.ApiConfig.noteConfigDiag("setting-diag-click-failed");',
    '                    try { android.widget.Toast.makeText(SettingActivity.this, "诊断信息打开失败", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}',
    '                }',
    '            }',
    '        });',
])
t = _rep47(t, old, new, "SettingActivity diag row focusable")
write(p, t)
print("SettingActivity: config manage row + diag focus (v1.0.47)")

# 锚点：v1.0.31 B8 的 applyNewConfigApi + v1.0.29 的 getConfigSourceHostText
# 整段（正则替换到同步状态注释为止），换成配置管理对话框与集中存储调用。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
t = read(p)
new = r'''    // HMTV v1.0.47: 设置行焦点高亮背景。聚焦红描边，普通保持样稿深灰卡片。
    private android.graphics.drawable.StateListDrawable makeSettingFocusBackground() {
        android.graphics.drawable.GradientDrawable focused = new android.graphics.drawable.GradientDrawable();
        focused.setColor(0xFF2A2A30);
        focused.setCornerRadius(dp(14));
        focused.setStroke(dp(2), 0xFFE50914);
        android.graphics.drawable.GradientDrawable pressed = new android.graphics.drawable.GradientDrawable();
        pressed.setColor(0xFF34343B);
        pressed.setCornerRadius(dp(14));
        pressed.setStroke(dp(2), 0xFFE50914);
        android.graphics.drawable.GradientDrawable normal = new android.graphics.drawable.GradientDrawable();
        normal.setColor(0xFF1D1D21);
        normal.setCornerRadius(dp(14));
        android.graphics.drawable.StateListDrawable states = new android.graphics.drawable.StateListDrawable();
        states.addState(new int[]{android.R.attr.state_focused}, focused);
        states.addState(new int[]{android.R.attr.state_pressed}, pressed);
        states.addState(new int[]{}, normal);
        return states;
    }

    private android.graphics.drawable.StateListDrawable makeConfigButtonBackground() {
        android.graphics.drawable.GradientDrawable focused = new android.graphics.drawable.GradientDrawable();
        focused.setColor(0xFFE50914);
        focused.setCornerRadius(dp(10));
        android.graphics.drawable.GradientDrawable pressed = new android.graphics.drawable.GradientDrawable();
        pressed.setColor(0xFFB20710);
        pressed.setCornerRadius(dp(10));
        android.graphics.drawable.GradientDrawable normal = new android.graphics.drawable.GradientDrawable();
        normal.setColor(0xFF2A2A30);
        normal.setCornerRadius(dp(10));
        android.graphics.drawable.StateListDrawable states = new android.graphics.drawable.StateListDrawable();
        states.addState(new int[]{android.R.attr.state_focused}, focused);
        states.addState(new int[]{android.R.attr.state_pressed}, pressed);
        states.addState(new int[]{}, normal);
        return states;
    }

    // HMTV v1.0.47: 当前完整生效地址，与实际请求同一来源（ApiConfig 闸门）。
    private String getEffectiveConfigUrlText() {
        try {
            String url = com.github.tvbox.osc.api.ApiConfig.getEffectiveConfigUrl();
            if (url != null && !url.isEmpty()) return url;
        } catch (Throwable th) {
            com.github.tvbox.osc.api.ApiConfig.noteConfigDiag("setting-effective-url-failed");
        }
        return com.github.tvbox.osc.api.ApiConfig.HMTV_DEFAULT_API_URL;
    }

    // HMTV v1.0.47: 配置管理行。纵向卡片显示完整地址，窄屏允许折行；
    // 行本身可聚焦可点，子 TextView 不抢焦点。
    private android.widget.LinearLayout addConfigManageRow(android.widget.LinearLayout root) {
        android.widget.LinearLayout row = new android.widget.LinearLayout(this.mContext);
        row.setOrientation(android.widget.LinearLayout.VERTICAL);
        row.setBackground(makeSettingFocusBackground());
        row.setPadding(dp(22), dp(20), dp(22), dp(20));
        row.setFocusable(true);
        row.setClickable(true);
        row.setFocusableInTouchMode(false);
        row.setDescendantFocusability(android.view.ViewGroup.FOCUS_BLOCK_DESCENDANTS);
        row.setContentDescription("配置管理");
        android.widget.LinearLayout.LayoutParams rowLp = new android.widget.LinearLayout.LayoutParams(
                android.widget.LinearLayout.LayoutParams.MATCH_PARENT,
                android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);
        rowLp.bottomMargin = dp(12);
        android.widget.TextView tvName = new android.widget.TextView(this.mContext);
        tvName.setText("配置管理");
        tvName.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 18);
        tvName.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);
        tvName.setTextColor(0xFFF4F4F5);
        android.widget.TextView tvDesc = new android.widget.TextView(this.mContext);
        tvDesc.setText("频道配置与台单由此地址拉取，点击修改");
        tvDesc.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 14.5f);
        tvDesc.setTextColor(0xFFA7A7B0);
        android.widget.LinearLayout.LayoutParams descLp = new android.widget.LinearLayout.LayoutParams(
                android.widget.LinearLayout.LayoutParams.WRAP_CONTENT,
                android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);
        descLp.topMargin = dp(4);
        android.widget.TextView tvValue = new android.widget.TextView(this.mContext);
        tvValue.setText(getEffectiveConfigUrlText());
        tvValue.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 16.5f);
        tvValue.setTextColor(0xFFA7A7B0);
        tvValue.setSingleLine(false);
        tvValue.setEllipsize(null);
        if (android.os.Build.VERSION.SDK_INT >= 23) {
            tvValue.setBreakStrategy(android.text.Layout.BREAK_STRATEGY_SIMPLE);
        }
        android.widget.LinearLayout.LayoutParams valueLp = new android.widget.LinearLayout.LayoutParams(
                android.widget.LinearLayout.LayoutParams.MATCH_PARENT,
                android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);
        valueLp.topMargin = dp(8);
        row.addView(tvName);
        row.addView(tvDesc, descLp);
        row.addView(tvValue, valueLp);
        root.addView(row, rowLp);
        configManageRow = row;
        configManageValueView = tvValue;
        row.setOnClickListener(new android.view.View.OnClickListener() {
            @Override
            public void onClick(android.view.View v) {
                try {
                    showConfigManageDialog(v);
                } catch (Throwable th) {
                    com.github.tvbox.osc.api.ApiConfig.noteConfigDiag("setting-config-click-failed");
                    try { android.widget.Toast.makeText(SettingActivity.this, "配置管理打开失败", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}
                }
            }
        });
        return row;
    }

    private android.widget.Button makeConfigDialogButton(String text) {
        android.widget.Button button = new android.widget.Button(this.mContext);
        button.setText(text);
        button.setTextColor(0xFFFFFFFF);
        button.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 16);
        button.setFocusable(true);
        button.setClickable(true);
        button.setFocusableInTouchMode(false);
        button.setBackground(makeConfigButtonBackground());
        button.setPadding(dp(16), dp(12), dp(16), dp(12));
        return button;
    }

    // HMTV v1.0.47: 保存/恢复默认后重启 Home 且 useCache=false，立即重拉配置。
    private void restartHomeForConfigReload() {
        try {
            AppManager.getInstance().finishAllActivity();
            Bundle bundle = new Bundle();
            bundle.putBoolean("useCache", false);
            jumpActivity(HomeActivity.class, bundle);
        } catch (Throwable th) {
            com.github.tvbox.osc.api.ApiConfig.noteConfigDiag("setting-restart-home-failed");
            try { android.widget.Toast.makeText(SettingActivity.this, "配置已保存，重启首页失败，请返回首页手动刷新", android.widget.Toast.LENGTH_LONG).show(); } catch (Throwable ignored) {}
        }
    }

    // HMTV v1.0.47: 程序化配置管理对话框，不用旧对话框。保存先过闸门，
    // 不合法 Toast 并保留原配置；合法落盘后立即重拉。取消焦点回配置管理行。
    private void showConfigManageDialog(final android.view.View row) {
        try {
            final String current = getEffectiveConfigUrlText();
            android.widget.LinearLayout box = new android.widget.LinearLayout(this.mContext);
            box.setOrientation(android.widget.LinearLayout.VERTICAL);
            box.setDescendantFocusability(android.view.ViewGroup.FOCUS_AFTER_DESCENDANTS);
            int pad = dp(20);
            box.setPadding(pad, pad, pad, pad);
            android.widget.TextView hint = new android.widget.TextView(this.mContext);
            hint.setText("当前生效地址如下。保存后立即重新拉取；地址不合法不会覆盖原配置。");
            hint.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 14);
            box.addView(hint);
            final android.widget.EditText input = new android.widget.EditText(this.mContext);
            input.setId(android.view.View.generateViewId());
            input.setText(current);
            input.setHint("https://example.com/tvbox-config.json");
            input.setSingleLine(false);
            input.setMinLines(2);
            input.setFocusable(true);
            input.setFocusableInTouchMode(true);
            android.widget.LinearLayout.LayoutParams inputLp = new android.widget.LinearLayout.LayoutParams(
                    android.widget.LinearLayout.LayoutParams.MATCH_PARENT,
                    android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);
            inputLp.topMargin = dp(12);
            box.addView(input, inputLp);
            final android.widget.Button saveBtn = makeConfigDialogButton("保存并重新拉取");
            saveBtn.setId(android.view.View.generateViewId());
            final android.widget.Button restoreBtn = makeConfigDialogButton("恢复默认并重新拉取");
            restoreBtn.setId(android.view.View.generateViewId());
            final android.widget.Button cancelBtn = makeConfigDialogButton("取消");
            cancelBtn.setId(android.view.View.generateViewId());
            input.setNextFocusDownId(saveBtn.getId());
            saveBtn.setNextFocusUpId(input.getId());
            saveBtn.setNextFocusDownId(restoreBtn.getId());
            restoreBtn.setNextFocusUpId(saveBtn.getId());
            restoreBtn.setNextFocusDownId(cancelBtn.getId());
            cancelBtn.setNextFocusUpId(restoreBtn.getId());
            android.widget.LinearLayout.LayoutParams btnLp = new android.widget.LinearLayout.LayoutParams(
                    android.widget.LinearLayout.LayoutParams.MATCH_PARENT,
                    android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);
            btnLp.topMargin = dp(12);
            box.addView(saveBtn, btnLp);
            android.widget.LinearLayout.LayoutParams btnLp2 = new android.widget.LinearLayout.LayoutParams(
                    android.widget.LinearLayout.LayoutParams.MATCH_PARENT,
                    android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);
            btnLp2.topMargin = dp(10);
            box.addView(restoreBtn, btnLp2);
            android.widget.LinearLayout.LayoutParams btnLp3 = new android.widget.LinearLayout.LayoutParams(
                    android.widget.LinearLayout.LayoutParams.MATCH_PARENT,
                    android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);
            btnLp3.topMargin = dp(10);
            box.addView(cancelBtn, btnLp3);
            final android.app.AlertDialog[] holder = new android.app.AlertDialog[1];
            saveBtn.setOnClickListener(new android.view.View.OnClickListener() {
                @Override
                public void onClick(android.view.View v) {
                    try {
                        String raw = input.getText() == null ? "" : input.getText().toString();
                        com.github.tvbox.osc.api.ApiConfig.ConfigUrlDecision decision =
                                com.github.tvbox.osc.api.ApiConfig.applyManualConfigUrl(raw);
                        if (!decision.valid) {
                            com.github.tvbox.osc.api.ApiConfig.noteConfigDiag("manual-config-invalid");
                            android.widget.Toast.makeText(SettingActivity.this,
                                    "配置地址不合法，未保存：" + com.github.tvbox.osc.api.ApiConfig.redactConfigUrlForDisplay(raw),
                                    android.widget.Toast.LENGTH_LONG).show();
                            input.requestFocus();
                            input.selectAll();
                            return;
                        }
                        if (configManageValueView != null) configManageValueView.setText(decision.url);
                        android.widget.Toast.makeText(SettingActivity.this, "配置地址已保存，正在重新拉取", android.widget.Toast.LENGTH_SHORT).show();
                        if (holder[0] != null) holder[0].dismiss();
                        restartHomeForConfigReload();
                    } catch (Throwable th) {
                        com.github.tvbox.osc.api.ApiConfig.noteConfigDiag("manual-config-save-failed");
                        try { android.widget.Toast.makeText(SettingActivity.this, "配置保存失败，原配置未改动", android.widget.Toast.LENGTH_LONG).show(); } catch (Throwable ignored) {}
                    }
                }
            });
            restoreBtn.setOnClickListener(new android.view.View.OnClickListener() {
                @Override
                public void onClick(android.view.View v) {
                    try {
                        com.github.tvbox.osc.api.ApiConfig.ConfigUrlDecision decision =
                                com.github.tvbox.osc.api.ApiConfig.restoreDefaultConfigUrl();
                        if (configManageValueView != null) configManageValueView.setText(decision.url);
                        android.widget.Toast.makeText(SettingActivity.this, "已恢复默认配置，正在重新拉取", android.widget.Toast.LENGTH_SHORT).show();
                        if (holder[0] != null) holder[0].dismiss();
                        restartHomeForConfigReload();
                    } catch (Throwable th) {
                        com.github.tvbox.osc.api.ApiConfig.noteConfigDiag("restore-default-failed");
                        try { android.widget.Toast.makeText(SettingActivity.this, "恢复默认失败，原配置未改动", android.widget.Toast.LENGTH_LONG).show(); } catch (Throwable ignored) {}
                    }
                }
            });
            cancelBtn.setOnClickListener(new android.view.View.OnClickListener() {
                @Override
                public void onClick(android.view.View v) {
                    if (holder[0] != null) holder[0].dismiss();
                    if (row != null) row.post(new Runnable() {
                        @Override
                        public void run() {
                            try { row.requestFocus(); } catch (Throwable ignored) {}
                        }
                    });
                }
            });
            android.app.AlertDialog dialog = new android.app.AlertDialog.Builder(SettingActivity.this)
                    .setTitle("配置管理")
                    .setView(box)
                    .setCancelable(true)
                    .setOnCancelListener(new android.content.DialogInterface.OnCancelListener() {
                        @Override
                        public void onCancel(android.content.DialogInterface dialog) {
                            if (row != null) row.post(new Runnable() {
                                @Override
                                public void run() {
                                    try { row.requestFocus(); } catch (Throwable ignored) {}
                                }
                            });
                        }
                    })
                    .create();
            holder[0] = dialog;
            dialog.show();
            input.post(new Runnable() {
                @Override
                public void run() {
                    try {
                        input.requestFocus();
                        input.setSelection(input.getText() == null ? 0 : input.getText().length());
                    } catch (Throwable ignored) {}
                }
            });
        } catch (Throwable th) {
            com.github.tvbox.osc.api.ApiConfig.noteConfigDiag("setting-config-dialog-failed");
            try { android.widget.Toast.makeText(SettingActivity.this, "配置管理打开失败", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}
        }
    }

    // 行 2 同步状态'''
t = _resub47(t, r"    // HMTV v1\.0\.31: ApiDialog.*?    // 行 2 同步状态", new,
             "SettingActivity applyNewConfigApi + getConfigSourceHostText")
# 锚点：v1.0.33 D5b 诊断对话框收尾 catch。异常不吞，Toast+诊断。
old = "\n".join([
    '                    .setNegativeButton("关闭", null)',
    '                    .show();',
    '        } catch (Throwable ignored) {}',
    '    }',
    '    private String readDiagText() {',
])
new = "\n".join([
    '                    .setNegativeButton("关闭", null)',
    '                    .show();',
    '        } catch (Throwable th) {',
    '            com.github.tvbox.osc.api.ApiConfig.noteConfigDiag("setting-diag-dialog-failed");',
    '            try { android.widget.Toast.makeText(SettingActivity.this, "诊断信息打开失败", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}',
    '        }',
    '    }',
    '    private String readDiagText() {',
])
t = _rep47(t, old, new, "SettingActivity diag dialog catch")
assert "ApiDialog" not in t, "v1.0.47: SettingActivity still references ApiDialog"
write(p, t)
print("SettingActivity: config manage dialog + restart reload (v1.0.47)")

# ---------- 10. HomeActivity：首启失败弹窗加恢复默认入口 ----------
# 锚点：v1.0.26 证实的 HomeActivity.initView 签名（唯一），在其前插入方法。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = read(p)
old = '    private void initView() {'
new = r'''    // HMTV v1.0.47: 配置失败弹窗按钮背景，聚焦红色，遥控可见。
    private android.graphics.drawable.StateListDrawable makeHomeConfigButtonBackground() {
        android.graphics.drawable.GradientDrawable focused = new android.graphics.drawable.GradientDrawable();
        focused.setColor(0xFFE50914);
        focused.setCornerRadius(AutoSizeUtils.dp2px(this.mContext, 10.0f));
        android.graphics.drawable.GradientDrawable pressed = new android.graphics.drawable.GradientDrawable();
        pressed.setColor(0xFFB20710);
        pressed.setCornerRadius(AutoSizeUtils.dp2px(this.mContext, 10.0f));
        android.graphics.drawable.GradientDrawable normal = new android.graphics.drawable.GradientDrawable();
        normal.setColor(0xFF2A2A30);
        normal.setCornerRadius(AutoSizeUtils.dp2px(this.mContext, 10.0f));
        android.graphics.drawable.StateListDrawable states = new android.graphics.drawable.StateListDrawable();
        states.addState(new int[]{android.R.attr.state_focused}, focused);
        states.addState(new int[]{android.R.attr.state_pressed}, pressed);
        states.addState(new int[]{}, normal);
        return states;
    }

    private android.widget.Button makeHomeConfigButton(String text) {
        android.widget.Button button = new android.widget.Button(this.mContext);
        button.setText(text);
        button.setTextColor(0xFFFFFFFF);
        button.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 16);
        button.setFocusable(true);
        button.setClickable(true);
        button.setFocusableInTouchMode(false);
        button.setBackground(makeHomeConfigButtonBackground());
        int pad = AutoSizeUtils.dp2px(this.mContext, 12.0f);
        button.setPadding(pad, pad, pad, pad);
        return button;
    }

    // HMTV v1.0.47: 弹窗重试/恢复默认都走原地重拉（useCache=false），
    // 不重启 Activity；恢复默认先经 ApiConfig 集中存储写默认地址。
    private boolean reloadHomeConfigAfterError(boolean restoreDefault) {
        try {
            if (restoreDefault) {
                com.github.tvbox.osc.api.ApiConfig.restoreDefaultConfigUrl();
                try { android.widget.Toast.makeText(HomeActivity.this, "已恢复默认配置，正在重新拉取", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}
            }
            homeManualRefresh = false;
            useCacheConfig = false;
            skipNextUpdate = false;
            dataInitOk = false;
            initData();
            return true;
        } catch (Throwable th) {
            com.github.tvbox.osc.api.ApiConfig.noteConfigDiag(restoreDefault ? "home-restore-default-failed" : "home-config-retry-failed");
            try { android.widget.Toast.makeText(HomeActivity.this, restoreDefault ? "恢复默认失败" : "重试失败", android.widget.Toast.LENGTH_LONG).show(); } catch (Throwable ignored) {}
            return false;
        }
    }

    // HMTV v1.0.47: 首启配置失败弹窗。按钮含重试/恢复默认配置/取消，
    // 默认焦点在重试；错误信息带原始坏地址（脱敏）与闸门来源/分支。
    // 返回 false 时调用方回退上游弹窗，绝不把用户晾在无弹窗状态。
    private boolean showHmtvConfigErrorDialog(String msg) {
        try {
            if (isFinishing() || isDestroyed()) return false;
            android.widget.LinearLayout box = new android.widget.LinearLayout(this.mContext);
            box.setOrientation(android.widget.LinearLayout.VERTICAL);
            box.setDescendantFocusability(android.view.ViewGroup.FOCUS_AFTER_DESCENDANTS);
            int pad = AutoSizeUtils.dp2px(this.mContext, 20.0f);
            box.setPadding(pad, pad, pad, pad);
            android.widget.TextView tv = new android.widget.TextView(this.mContext);
            String detail = (msg == null || msg.isEmpty() ? "拉取配置失败" : msg)
                    + "\n\n" + com.github.tvbox.osc.api.ApiConfig.getLastConfigDiagSummary();
            tv.setText(detail);
            tv.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 15);
            box.addView(tv);
            final android.widget.Button retryBtn = makeHomeConfigButton("重试");
            retryBtn.setId(android.view.View.generateViewId());
            final android.widget.Button restoreBtn = makeHomeConfigButton("恢复默认配置");
            restoreBtn.setId(android.view.View.generateViewId());
            final android.widget.Button cancelBtn = makeHomeConfigButton("取消");
            cancelBtn.setId(android.view.View.generateViewId());
            retryBtn.setNextFocusDownId(restoreBtn.getId());
            restoreBtn.setNextFocusUpId(retryBtn.getId());
            restoreBtn.setNextFocusDownId(cancelBtn.getId());
            cancelBtn.setNextFocusUpId(restoreBtn.getId());
            android.widget.LinearLayout.LayoutParams btnLp = new android.widget.LinearLayout.LayoutParams(
                    android.widget.LinearLayout.LayoutParams.MATCH_PARENT,
                    android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);
            btnLp.topMargin = AutoSizeUtils.dp2px(this.mContext, 16.0f);
            box.addView(retryBtn, btnLp);
            android.widget.LinearLayout.LayoutParams btnLp2 = new android.widget.LinearLayout.LayoutParams(
                    android.widget.LinearLayout.LayoutParams.MATCH_PARENT,
                    android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);
            btnLp2.topMargin = AutoSizeUtils.dp2px(this.mContext, 10.0f);
            box.addView(restoreBtn, btnLp2);
            android.widget.LinearLayout.LayoutParams btnLp3 = new android.widget.LinearLayout.LayoutParams(
                    android.widget.LinearLayout.LayoutParams.MATCH_PARENT,
                    android.widget.LinearLayout.LayoutParams.WRAP_CONTENT);
            btnLp3.topMargin = AutoSizeUtils.dp2px(this.mContext, 10.0f);
            box.addView(cancelBtn, btnLp3);
            final android.app.AlertDialog[] holder = new android.app.AlertDialog[1];
            retryBtn.setOnClickListener(new android.view.View.OnClickListener() {
                @Override
                public void onClick(android.view.View v) {
                    if (holder[0] != null) holder[0].dismiss();
                    reloadHomeConfigAfterError(false);
                }
            });
            restoreBtn.setOnClickListener(new android.view.View.OnClickListener() {
                @Override
                public void onClick(android.view.View v) {
                    if (holder[0] != null) holder[0].dismiss();
                    reloadHomeConfigAfterError(true);
                }
            });
            cancelBtn.setOnClickListener(new android.view.View.OnClickListener() {
                @Override
                public void onClick(android.view.View v) {
                    if (holder[0] != null) holder[0].dismiss();
                    try {
                        dataInitOk = true;
                        initData();
                    } catch (Throwable th) {
                        com.github.tvbox.osc.api.ApiConfig.noteConfigDiag("home-config-cancel-failed");
                    }
                }
            });
            android.app.AlertDialog dialog = new android.app.AlertDialog.Builder(HomeActivity.this)
                    .setTitle("拉取配置失败")
                    .setView(box)
                    .setCancelable(false)
                    .create();
            holder[0] = dialog;
            dialog.show();
            retryBtn.post(new Runnable() {
                @Override
                public void run() {
                    try { retryBtn.requestFocus(); } catch (Throwable ignored) {}
                }
            });
            return true;
        } catch (Throwable th) {
            com.github.tvbox.osc.api.ApiConfig.noteConfigDiag("home-config-dialog-failed");
            return false;
        }
    }

    private void initView() {'''
t = _rep47(t, old, new, "HomeActivity config error dialog methods")
# 锚点：loadConfig error 回调头（v1.0.23 round 5 后形态）。
# 非 "-1" 失败先走新弹窗（含恢复默认），弹窗失败才回退上游弹窗。
old = "\n".join([
    '            public void error(String msg) {',
    '                if (isFinishing() || isDestroyed()) return;',
    '                com.github.tvbox.osc.api.ApiConfig.setConfigLoadOk(false);',
    '                if (msg.equalsIgnoreCase("-1")) {',
])
new = "\n".join([
    '            public void error(String msg) {',
    '                if (isFinishing() || isDestroyed()) return;',
    '                com.github.tvbox.osc.api.ApiConfig.setConfigLoadOk(false);',
    '                // HMTV v1.0.47: 首启失败弹窗加恢复默认入口，默认焦点在重试。',
    '                if (msg == null || !msg.equalsIgnoreCase("-1")) {',
    '                    if (showHmtvConfigErrorDialog(msg)) return;',
    '                }',
    '                if (msg != null && msg.equalsIgnoreCase("-1")) {',
])
t = _rep47(t, old, new, "HomeActivity loadConfig error dialog hook")
write(p, t)
print("HomeActivity: config error dialog with restore default (v1.0.47)")

# ---------- 11. 收尾扫尾 + 断言：代码不再读 app_source ----------
# 逐文件打补丁容易漏网（构建 #48 漏 migrateFromLegacy 播种行、#49 又冒出
# 另一文件）。收尾做一次全树正则扫尾：任何残留的 getString(R.string.app_source)
# 形态统一换成字面量常量并打印文件，随后断言零残留。
# 注意接收者链：HomeActivity.getRes().getString(...) / App.getInstance().getString(...)
# 必须整链吃掉，只换 .getString(...) 会留下 getRes()常量 的语法错误（构建 #50）。
_sweep47 = re.compile(r"(?:[\w]+\s*(?:\([^()]*\))?\s*\.\s*)*getString\(\s*(?:com\.github\.tvbox\.osc\.)?R\.string\.app_source\s*\)")
for _java47 in sorted(pathlib.Path("app/src/main/java").rglob("*.java")):
    _text47 = _java47.read_text()
    _new47, _n47 = _sweep47.subn("com.github.tvbox.osc.api.ApiConfig.HMTV_DEFAULT_API_URL", _text47)
    if _n47:
        _java47.write_text(_new47)
        print("v1.0.47 SWEEP: %s app_source reads -> literal default x%d" % (_java47, _n47))
_app_source_reads47 = []
for _java47 in pathlib.Path("app/src/main/java").rglob("*.java"):
    for _line47 in _java47.read_text().splitlines():
        if "R.string.app_source" not in _line47:
            continue
        _stripped47 = _line47.strip()
        if _stripped47.startswith("//") or _stripped47.startswith("*"):
            continue
        _app_source_reads47.append("%s: %s" % (_java47, _stripped47))
        print("v1.0.47 REMAINING app_source read: %s: %s" % (_java47, _stripped47))
assert not _app_source_reads47, "v1.0.47: code still reads app_source: " + "; ".join(_app_source_reads47)

p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = read(p)
for _needle47 in [
    "public static final String HMTV_DEFAULT_API_URL",
    "public static ConfigUrlDecision normalizeConfigUrl",
    "public static ConfigUrlDecision applyManualConfigUrl",
    "public static ConfigUrlDecision restoreDefaultConfigUrl",
    "normalizeEnabledConfigUrlsForLoad();",
    "config-url-invalid-manual",
    'configUrl = "http://" + fetchUrl;',
]:
    assert _needle47 in t, "v1.0.47: ApiConfig missing " + _needle47
assert 'configUrl = "http://" + configUrl;' not in t, "v1.0.47: fetchConfig normalization bug still present"
print("v1.0.47 patch OK")

# ================= HMTV v1.0.53-next (2026-12-19, 待构建) =================
# 1) 遥控焦点修复 A+（Gemini+ChatGPT 评审收敛裁决）：
#    - 不劫持 navHome 按右；刷新按钮入口：navHome 上键 / 分组卡第一行上键
#      （正在播放条可见先到它、它上键到刷新；不可见直达）/ tvName 下键。
#    - 按钮稳定资源 ID（res/values/ids.xml）+ 焦点高亮态 + 放大 1.05；
#      出口 上 tvName / 左 navHome / 右 tvWifi / 下 动态目标（正在播放条或
#      原分组卡或第一张卡，无则 NO_ID），重建/显隐时刷新绑定不悬挂旧 ID。
#    - 正在播放条一并可聚焦+高亮；刷新防连点内存锁（不禁用按钮）；
#      刷新完成仅在焦点真丢失时恢复，不抢用户已移走的焦点。
# 2) App 更新改走 Cloudflare R2（dl.jpower.cc.cd/latest.json），砍迅雷按钮：
#    - 版本比较只用整数：manifest versionCode（=构建 run 号）与当前
#      versionName "1.0.<run>" 末段整数比。注意 Android versionCode 是
#      时间戳分钟数（buildVersionCode），与 run 号不在一个量级，绝不能
#      直接比，否则永远查不到更新；也不能改 versionCode 为 run 号，
#      已装版 versionCode 更大，覆盖安装会被系统拒绝降级。
#    - ABI 按 SUPPORTED_ABIS 精确匹配，缺兼容包静默不弹窗，绝不跨 ABI 回退。
#    - 下载 .part + 流式 size/SHA256 校验，过了原子重命名才安装；
#      manifest/APK URL 只认 https://dl.jpower.cc.cd/ 前缀。
#    - 弹窗两按钮「稍后再说/立即更新」，默认焦点稍后再说，返回=关闭；
#      静默检查在直播页不强弹，回首页 onResume 再弹；下载可取消。
#    - 发布注意（流程，非补丁）：本版 GitHub Release 资产命名保持
#      arm64/armv7 关键字不变，v1.0.52 旧解析靠名字选包过渡；
#      R2 只留最新版，先传新包验可达、切 latest.json，再删老包。
# 明确不做：不改台单/配置/播放逻辑；Github.java 文件保留只删引用。

def _rep53(t, old, new, label):
    assert t.count(old) == 1, "v1.0.53-next anchor not found or not unique: " + label
    return t.replace(old, new, 1)

# ---------- 1. res/values/ids.xml：刷新按钮/正在播放条稳定 ID ----------
_p53 = pathlib.Path("app/src/main/res/values/ids.xml")
if _p53.exists():
    _t53 = _p53.read_text()
    for _id53 in ["hmtv_home_refresh_btn", "hmtv_home_now_playing"]:
        if _id53 not in _t53:
            _t53 = _t53.replace("</resources>",
                '    <item type="id" name="' + _id53 + '" />\n</resources>', 1)
    _p53.write_text(_t53)
else:
    _p53.write_text('<?xml version="1.0" encoding="utf-8"?>\n<resources>\n'
        '    <item type="id" name="hmtv_home_refresh_btn" />\n'
        '    <item type="id" name="hmtv_home_now_playing" />\n</resources>\n')
print("ids.xml: hmtv_home_refresh_btn + hmtv_home_now_playing (v1.0.53-next)")

# ---------- 2. HomeActivity：刷新按钮字段 + 焦点/防连点辅助方法 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = read(p)
t = _rep53(t,
    "    private android.widget.TextView homeTopSyncView = null;",
    "\n".join([
    "    private android.widget.TextView homeTopSyncView = null;",
    "    // HMTV v1.0.53-next: 刷新按钮实例（焦点链/防连点/焦点恢复用）+ 内存防连点锁",
    "    // + 从哪张分组卡上到刷新的锚点 ID（按下优先回原卡）。",
    "    private android.widget.Button homeRefreshBtnView = null;",
    "    private boolean homeRefreshBusy = false;",
    "    private int homeFocusReturnCardId = android.view.View.NO_ID;",
    "    public int getHomeRefreshButtonId() { return R.id.hmtv_home_refresh_btn; }",
    "    public void noteHomeFocusReturnCardId(int id) { homeFocusReturnCardId = id; }",
    "    public int getHomeFocusReturnCardId() { return homeFocusReturnCardId; }",
    "    // 按钮下键动态目标：UserFragment 在分组卡重建/正在播放条显隐时刷新绑定，",
    "    // 目标不存在传 NO_ID，绝不悬挂已 detach 的旧 ID。",
    "    public void setHomeRefreshNextFocusDownId(int id) {",
    "        try { if (homeRefreshBtnView != null) homeRefreshBtnView.setNextFocusDownId(id); } catch (Throwable ignored) {}",
    "    }",
    "    // 防连点：内存锁 + 文案/半透明，不 setEnabled(false)（禁用会丢焦点）、不 GONE。",
    "    void setHomeRefreshBusy(boolean busy) {",
    "        homeRefreshBusy = busy;",
    "        try {",
    "            if (homeRefreshBtnView != null) {",
    "                homeRefreshBtnView.setText(busy ? \"刷新中…\" : \"手动刷新源\");",
    "                homeRefreshBtnView.setAlpha(busy ? 0.6f : 1.0f);",
    "            }",
    "        } catch (Throwable ignored) {}",
    "    }",
    "    // 刷新完成焦点恢复：仅当窗口有焦点、按钮可见、当前焦点 null 或已",
    "    // detach/不可见时才拉回按钮；用户已移走（焦点在别的可见视图）不抢；",
    "    // 有弹窗时活动窗口无焦点（hasWindowFocus=false），自然不抢。",
    "    void restoreHomeRefreshFocusIfLost() {",
    "        try {",
    "            if (homeRefreshBtnView == null || !hasWindowFocus()) return;",
    "            if (homeRefreshBtnView.getVisibility() != android.view.View.VISIBLE) return;",
    "            if (!homeRefreshBtnView.isAttachedToWindow()) return;",
    "            android.view.View cur = getCurrentFocus();",
    "            if (cur != null && cur.isAttachedToWindow() && cur.isShown()) return;",
    "            homeRefreshBtnView.requestFocus();",
    "        } catch (Throwable ignored) {}",
    "    }",
    ]),
    "HomeActivity homeTopSyncView field")
write(p, t)
print("HomeActivity: refresh focus fields + helpers (v1.0.53-next)")

# ---------- 3. HomeActivity：刷新按钮 ID/焦点高亮/放大/焦点链 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = read(p)
t = _rep53(t, "\n".join([
    "        android.graphics.drawable.GradientDrawable homeRefreshBg = new android.graphics.drawable.GradientDrawable();",
    "        homeRefreshBg.setColor(getResources().getColor(R.color.color_theme));",
    "        homeRefreshBg.setCornerRadius(AutoSizeUtils.dp2px(this.mContext, 24.0f));",
    "        homeRefreshBtn.setBackground(homeRefreshBg);",
]), "\n".join([
    "        // HMTV v1.0.53-next: 稳定 ID + 焦点高亮态（白 3dp 描边+提亮，pressed 再深）。",
    "        homeRefreshBtn.setId(R.id.hmtv_home_refresh_btn);",
    "        homeRefreshBtn.setTag(\"home_refresh_btn\");",
    "        homeRefreshBtnView = homeRefreshBtn;",
    "        android.graphics.drawable.GradientDrawable homeRefreshBg = new android.graphics.drawable.GradientDrawable();",
    "        homeRefreshBg.setColor(getResources().getColor(R.color.color_theme));",
    "        homeRefreshBg.setCornerRadius(AutoSizeUtils.dp2px(this.mContext, 24.0f));",
    "        android.graphics.drawable.GradientDrawable homeRefreshBgFocused = new android.graphics.drawable.GradientDrawable();",
    "        homeRefreshBgFocused.setColor(0xFFE5484D);",
    "        homeRefreshBgFocused.setCornerRadius(AutoSizeUtils.dp2px(this.mContext, 24.0f));",
    "        homeRefreshBgFocused.setStroke(AutoSizeUtils.dp2px(this.mContext, 3.0f), 0xFFFFFFFF);",
    "        android.graphics.drawable.GradientDrawable homeRefreshBgPressed = new android.graphics.drawable.GradientDrawable();",
    "        homeRefreshBgPressed.setColor(0xFFB02A30);",
    "        homeRefreshBgPressed.setCornerRadius(AutoSizeUtils.dp2px(this.mContext, 24.0f));",
    "        homeRefreshBgPressed.setStroke(AutoSizeUtils.dp2px(this.mContext, 3.0f), 0xFFFFFFFF);",
    "        android.graphics.drawable.StateListDrawable homeRefreshBgStates = new android.graphics.drawable.StateListDrawable();",
    "        homeRefreshBgStates.addState(new int[]{android.R.attr.state_pressed}, homeRefreshBgPressed);",
    "        homeRefreshBgStates.addState(new int[]{android.R.attr.state_focused}, homeRefreshBgFocused);",
    "        homeRefreshBgStates.addState(new int[]{}, homeRefreshBg);",
    "        homeRefreshBtn.setBackground(homeRefreshBgStates);",
    "        homeRefreshBtn.setOnFocusChangeListener(new android.view.View.OnFocusChangeListener() {",
    "            @Override",
    "            public void onFocusChange(android.view.View v, boolean hasFocus) {",
    "                float s = hasFocus ? 1.05f : 1.0f;",
    "                v.animate().scaleX(s).scaleY(s).setDuration(120).start();",
    "            }",
    "        });",
]), "HomeActivity refresh button background")
t = _rep53(t,
    "        homeRefreshBtn.setFocusable(true);",
    "\n".join([
    "        homeRefreshBtn.setFocusable(true);",
    "        homeRefreshBtn.setFocusableInTouchMode(false);",
    "        // HMTV v1.0.53-next 焦点链：入口 navHome 上键 / tvName 下键 / tvWifi 下键 /",
    "        // 分组卡第一行上键（UserFragment 绑）；出口 上 tvName / 左 navHome /",
    "        // 右 tvWifi（不自环）/ 下 动态目标（UserFragment 刷新绑定）。",
    "        // 不劫持 navHome 按右，侧栏进内容区保持原路径。",
    "        try {",
    "            homeRefreshBtn.setNextFocusUpId(R.id.tvName);",
    "            homeRefreshBtn.setNextFocusLeftId(R.id.navHome);",
    "            homeRefreshBtn.setNextFocusRightId(R.id.tvWifi);",
    "            homeRefreshBtn.setNextFocusDownId(android.view.View.NO_ID);",
    "            android.view.View homeNavHome = findViewById(R.id.navHome);",
    "            if (homeNavHome != null) homeNavHome.setNextFocusUpId(R.id.hmtv_home_refresh_btn);",
    "            android.view.View homeTvName = findViewById(R.id.tvName);",
    "            if (homeTvName != null) homeTvName.setNextFocusDownId(R.id.hmtv_home_refresh_btn);",
    "            android.view.View homeTvWifi = findViewById(R.id.tvWifi);",
    "            if (homeTvWifi != null) homeTvWifi.setNextFocusDownId(R.id.hmtv_home_refresh_btn);",
    "        } catch (Throwable ignored) {}",
    "        // 放大/描边不被祖先裁剪：挂载后沿父链关 clipChildren/clipToPadding。",
    "        homeRefreshBtn.post(new Runnable() {",
    "            @Override",
    "            public void run() {",
    "                try {",
    "                    android.view.ViewParent homeParent = homeRefreshBtn.getParent();",
    "                    while (homeParent instanceof android.view.ViewGroup) {",
    "                        ((android.view.ViewGroup) homeParent).setClipChildren(false);",
    "                        ((android.view.ViewGroup) homeParent).setClipToPadding(false);",
    "                        homeParent = homeParent.getParent();",
    "                    }",
    "                } catch (Throwable ignored) {}",
    "            }",
    "        });",
    ]),
    "HomeActivity refresh button focusable")
write(p, t)
print("HomeActivity: refresh button id/highlight/focus chain (v1.0.53-next)")

# ---------- 4. HomeActivity：顶栏容器不裁剪 + 刷新防连点 + 完成恢复焦点 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = read(p)
t = _rep53(t,
    "                homeTopBar.setGravity(android.view.Gravity.CENTER_VERTICAL);",
    "\n".join([
    "                homeTopBar.setGravity(android.view.Gravity.CENTER_VERTICAL);",
    "                homeTopBar.setClipChildren(false);",
    "                homeTopBar.setClipToPadding(false);",
    ]),
    "HomeActivity homeTopBar gravity")
t = _rep53(t, "\n".join([
    "                    long homeRefreshNow = android.os.SystemClock.uptimeMillis();",
    "                    if (homeRefreshNow - homeRefreshLastTapMs < 1000) return;",
    "                    homeRefreshLastTapMs = homeRefreshNow;",
    "                    homeManualRefresh = true;",
]), "\n".join([
    "                    if (homeRefreshBusy) return;",
    "                    long homeRefreshNow = android.os.SystemClock.uptimeMillis();",
    "                    if (homeRefreshNow - homeRefreshLastTapMs < 1000) return;",
    "                    homeRefreshLastTapMs = homeRefreshNow;",
    "                    homeManualRefresh = true;",
    "                    setHomeRefreshBusy(true);",
    "                    // 安全阀：完成分支万一没走到，30 秒自动解锁，不把按钮锁死。",
    "                    // 不看 homeManualRefresh：配置回调没回来时它一直 true，",
    "                    // 带上它安全阀永远不触发、按钮锁死。",
    "                    if (homeRefreshBtnView != null) homeRefreshBtnView.postDelayed(new Runnable() {",
    "                        @Override",
    "                        public void run() { if (homeRefreshBusy) setHomeRefreshBusy(false); }",
    "                    }, 30000);",
]), "HomeActivity refresh click debounce")
t = _rep53(t, "\n".join([
    "                } catch (Throwable th) {",
    "                    homeManualRefresh = false;",
    "                    useCacheConfig = true;",
    "                    try { android.widget.Toast.makeText(HomeActivity.this, \"刷新失败，请稍后重试\", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}",
]), "\n".join([
    "                } catch (Throwable th) {",
    "                    homeManualRefresh = false;",
    "                    useCacheConfig = true;",
    "                    setHomeRefreshBusy(false);",
    "                    try { android.widget.Toast.makeText(HomeActivity.this, \"刷新失败，请稍后重试\", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}",
]), "HomeActivity refresh click catch")
# 刷新完成是异步的：点按后配置回调只启动延时复核 homeRefreshCheckRunnable，
# 真正落定在复核的三个终局分支（配置失败/已刷新/频道加载失败），
# 解锁+焦点恢复挂这三处。注意既有段早已删掉同步的 homeRefreshOk 三元
# Toast，锚它必挂（构建 #53 教训：锚点要对既有段最终产出文本）。
t = _rep53(t, "\n".join([
    "                        }",
    "                    } catch (Throwable ignored) {}",
    "                    try { android.widget.Toast.makeText(HomeActivity.this, \"刷新失败，请稍后重试\", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}",
    "                    return;",
]), "\n".join([
    "                        }",
    "                    } catch (Throwable ignored) {}",
    "                    try { android.widget.Toast.makeText(HomeActivity.this, \"刷新失败，请稍后重试\", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}",
    "                    setHomeRefreshBusy(false);",
    "                    restoreHomeRefreshFocusIfLost();",
    "                    return;",
]), "HomeActivity refresh check config-failed branch")
t = _rep53(t, "\n".join([
    "                    try { android.widget.Toast.makeText(HomeActivity.this, \"已刷新\", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}",
    "                    try { updateHomeTopSyncView(); } catch (Throwable ignored) {}",
    "                    return;",
]), "\n".join([
    "                    try { android.widget.Toast.makeText(HomeActivity.this, \"已刷新\", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}",
    "                    try { updateHomeTopSyncView(); } catch (Throwable ignored) {}",
    "                    setHomeRefreshBusy(false);",
    "                    restoreHomeRefreshFocusIfLost();",
    "                    return;",
]), "HomeActivity refresh check success branch")
t = _rep53(t, "\n".join([
    "                try { android.widget.Toast.makeText(HomeActivity.this, \"频道加载失败，请重试\", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}",
    "            } catch (Throwable ignored) {}",
]), "\n".join([
    "                try { android.widget.Toast.makeText(HomeActivity.this, \"频道加载失败，请重试\", android.widget.Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) {}",
    "                setHomeRefreshBusy(false);",
    "                restoreHomeRefreshFocusIfLost();",
    "            } catch (Throwable ignored) {}",
]), "HomeActivity refresh check fallthrough branch")
write(p, t)
print("HomeActivity: topbar clip + refresh busy lock + focus restore (v1.0.53-next)")

# ---------- 5. HomeActivity.onResume：回首页弹挂起的更新提示 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = read(p)
t = _rep53(t, "\n".join([
    "    protected void onResume() {",
    "        super.onResume();",
    "",
    "        // takagen99 : Switch to show / hide source title",
]), "\n".join([
    "    protected void onResume() {",
    "        super.onResume();",
    "        // HMTV v1.0.53-next: 静默更新检查在直播页查到新版不强弹，回首页再弹。",
    "        try { com.github.tvbox.osc.Updater.showPendingIfAny(this); } catch (Throwable ignored) {}",
    "",
    "        // takagen99 : Switch to show / hide source title",
]), "HomeActivity onResume")
write(p, t)
print("HomeActivity: pending update dialog on resume (v1.0.53-next)")

# ---------- 6. UserFragment：焦点重绑中心方法 + 正在播放条高亮 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = read(p)
t = _rep53(t,
    "    private android.widget.TextView homeNowPlayingView = null;",
    "\n".join([
    "    private android.widget.TextView homeNowPlayingView = null;",
    "    private boolean homeNowFocusStyled = false;",
    "    // HMTV v1.0.53-next: 首页焦点链重绑（分组卡第一行上键 / 正在播放条上下键 /",
    "    // 刷新按钮下键动态目标）。分组卡重建、正在播放条显隐、转屏列数变化时调用；",
    "    // 每次先清全部卡片旧 nextFocusUpId 再按实际列数重绑，不悬挂已 detach 的 ID。",
    "    private void homeFocusRebind() {",
    "        try {",
    "            android.app.Activity act = getActivity();",
    "            com.github.tvbox.osc.ui.activity.HomeActivity homeAct =",
    "                    (act instanceof com.github.tvbox.osc.ui.activity.HomeActivity)",
    "                            ? (com.github.tvbox.osc.ui.activity.HomeActivity) act : null;",
    "            boolean nowVisible = homeNowPlayingView != null",
    "                    && homeNowPlayingView.getVisibility() == android.view.View.VISIBLE;",
    "            if (homeNowPlayingView != null) {",
    "                homeNowPlayingView.setId(R.id.hmtv_home_now_playing);",
    "                homeNowPlayingView.setFocusable(true);",
    "                homeNowPlayingView.setFocusableInTouchMode(false);",
    "                if (!homeNowFocusStyled) {",
    "                    homeNowFocusStyled = true;",
    "                    android.graphics.drawable.GradientDrawable nowBg = new android.graphics.drawable.GradientDrawable();",
    "                    nowBg.setColor(0xFF1D1D21);",
    "                    nowBg.setStroke(homeDp(1), 0xFF2B2B31);",
    "                    nowBg.setCornerRadius(homeDp(8));",
    "                    android.graphics.drawable.GradientDrawable nowBgFocused = new android.graphics.drawable.GradientDrawable();",
    "                    nowBgFocused.setColor(0xFF2A2A30);",
    "                    nowBgFocused.setStroke(homeDp(3), 0xFFFFFFFF);",
    "                    nowBgFocused.setCornerRadius(homeDp(8));",
    "                    android.graphics.drawable.StateListDrawable nowBgStates = new android.graphics.drawable.StateListDrawable();",
    "                    nowBgStates.addState(new int[]{android.R.attr.state_focused}, nowBgFocused);",
    "                    nowBgStates.addState(new int[]{}, nowBg);",
    "                    homeNowPlayingView.setBackground(nowBgStates);",
    "                }",
    "                homeNowPlayingView.setNextFocusUpId(R.id.hmtv_home_refresh_btn);",
    "            }",
    "            int cols = homeGroupGridColumns();",
    "            int firstCardId = android.view.View.NO_ID;",
    "            if (homeTabScroll != null) {",
    "                for (int i = 0; i < homeTabScroll.getChildCount(); i++) {",
    "                    android.view.View card = homeTabScroll.getChildAt(i);",
    "                    if (card.getId() == android.view.View.NO_ID) card.setId(android.view.View.generateViewId());",
    "                    if (i == 0) firstCardId = card.getId();",
    "                    card.setNextFocusUpId(android.view.View.NO_ID);",
    "                    if (i < cols) {",
    "                        card.setNextFocusUpId(nowVisible ? R.id.hmtv_home_now_playing : R.id.hmtv_home_refresh_btn);",
    "                    }",
    "                }",
    "            }",
    "            // 下行目标：优先回原卡（锚点仍在且可见），失效用第一张卡；都无 NO_ID。",
    "            int downCardId = firstCardId;",
    "            if (homeAct != null) {",
    "                int returnId = homeAct.getHomeFocusReturnCardId();",
    "                if (returnId != android.view.View.NO_ID) {",
    "                    android.view.View returnCard = homeAct.findViewById(returnId);",
    "                    if (returnCard != null && returnCard.isAttachedToWindow() && returnCard.isShown()) {",
    "                        downCardId = returnId;",
    "                    }",
    "                }",
    "            }",
    "            if (homeNowPlayingView != null) homeNowPlayingView.setNextFocusDownId(downCardId);",
    "            if (homeAct != null) {",
    "                homeAct.setHomeRefreshNextFocusDownId(nowVisible ? R.id.hmtv_home_now_playing : downCardId);",
    "            }",
    "        } catch (Throwable ignored) {}",
    "    }",
    ]),
    "UserFragment homeNowPlayingView field")
write(p, t)
print("UserFragment: homeFocusRebind + now-playing highlight (v1.0.53-next)")

# ---------- 7. UserFragment：卡片 ID/焦点锚点 + 重建/显隐/转屏时重绑 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
t = read(p)
t = _rep53(t, "\n".join([
    "            card.setFocusableInTouchMode(false);",
    "            card.setTag(name);",
]), "\n".join([
    "            card.setFocusableInTouchMode(false);",
    "            card.setTag(name);",
    "            card.setId(android.view.View.generateViewId());",
    "            // 焦点锚点：记住最后聚焦的卡，从它上到刷新后按下优先回原卡。",
    "            card.setOnFocusChangeListener(new android.view.View.OnFocusChangeListener() {",
    "                @Override",
    "                public void onFocusChange(android.view.View v, boolean hasFocus) {",
    "                    if (!hasFocus) return;",
    "                    try {",
    "                        android.app.Activity act = getActivity();",
    "                        if (act instanceof com.github.tvbox.osc.ui.activity.HomeActivity) {",
    "                            ((com.github.tvbox.osc.ui.activity.HomeActivity) act).noteHomeFocusReturnCardId(v.getId());",
    "                            homeFocusRebind();",
    "                        }",
    "                    } catch (Throwable ignored) {}",
    "                }",
    "            });",
]), "UserFragment group card creation")
t = _rep53(t, "\n".join([
    "            homeTabScroll.addView(card, lp);",
    "        }",
    "    }",
]), "\n".join([
    "            homeTabScroll.addView(card, lp);",
    "        }",
    "        homeFocusRebind();",
    "    }",
]), "UserFragment buildHomeGroupTabs end")
t = _rep53(t, "\n".join([
    "        if (homeNowChannelName == null || homeNowChannelName.isEmpty()) {",
    "            homeNowPlayingView.setVisibility(android.view.View.GONE);",
    "            return;",
    "        }",
]), "\n".join([
    "        if (homeNowChannelName == null || homeNowChannelName.isEmpty()) {",
    "            homeNowPlayingView.setVisibility(android.view.View.GONE);",
    "            homeFocusRebind();",
    "            return;",
    "        }",
]), "UserFragment updateHomeNowPlayingView gone")
t = _rep53(t, "\n".join([
    "        homeNowPlayingView.setText(homeNowSb);",
    "        homeNowPlayingView.setVisibility(android.view.View.VISIBLE);",
]), "\n".join([
    "        homeNowPlayingView.setText(homeNowSb);",
    "        homeNowPlayingView.setVisibility(android.view.View.VISIBLE);",
    "        homeFocusRebind();",
]), "UserFragment updateHomeNowPlayingView visible")
t = _rep53(t, "\n".join([
    "            if (homeNowPlayingView != null) homeNowPlayingView.setVisibility(android.view.View.GONE);",
    "            if (homeGroupTitleView != null) homeGroupTitleView.setVisibility(android.view.View.GONE);",
]), "\n".join([
    "            if (homeNowPlayingView != null) homeNowPlayingView.setVisibility(android.view.View.GONE);",
    "            homeFocusRebind();",
    "            if (homeGroupTitleView != null) homeGroupTitleView.setVisibility(android.view.View.GONE);",
]), "UserFragment empty branch now-playing gone")
# 转屏：onConfigurationChanged 清空重建卡片后重绑（buildHomeGroupTabs 末尾
# 已有重绑，这里再补一次，防签名去重提前返回时链失效）。锚实际产出形状：
# setColumnCount 在 try 里、后面跟 buildHomeGroupTabs/updateHomeTabHighlight。
t = _rep53(t, "\n".join([
    "            try { buildHomeGroupTabs(); } catch (Throwable ignored) {}",
    "            try { updateHomeTabHighlight(); } catch (Throwable ignored) {}",
    "        }",
    "    }",
]), "\n".join([
    "            try { buildHomeGroupTabs(); } catch (Throwable ignored) {}",
    "            try { updateHomeTabHighlight(); } catch (Throwable ignored) {}",
    "            homeFocusRebind();",
    "        }",
    "    }",
]), "UserFragment onConfigurationChanged columns")
write(p, t)
print("UserFragment: card ids/anchor + rebind hooks (v1.0.53-next)")

# ---------- 8. Updater：改查 Cloudflare R2 latest.json（整文件重写） ----------
# 整文件重写前先断言上游形态（GitHub 检查 + 迅雷调用都在），形态不对就构建失败，
# 不静默写坏。Github.java 文件保留，本文件不再引用它。
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/Updater.java")
t = read(p)
assert "Github.getLatestReleaseApi()" in t, "v1.0.53-next: Updater upstream shape changed (Github check)"
assert "setXunleiUrl" in t, "v1.0.53-next: Updater upstream shape changed (xunlei)"
write(p, r'''package com.github.tvbox.osc;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.AsyncTask;

import com.github.tvbox.osc.BuildConfig;
import com.github.tvbox.osc.ui.activity.HomeActivity;
import com.github.tvbox.osc.ui.dialog.UpdateDialog;
import com.github.tvbox.osc.util.ToastHelper;
import com.github.tvbox.osc.util.urlhttp.OkHttpUtil;
import com.lzy.okgo.OkGo;
import com.lzy.okgo.callback.FileCallback;
import com.lzy.okgo.model.Progress;
import com.lzy.okgo.model.Response;

import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.security.MessageDigest;

/**
 * 更新检测和下载管理器（HMTV v1.0.53-next 起走自己的 Cloudflare R2）。
 * 检查 https://dl.jpower.cc.cd/latest.json，下载同域名 APK，
 * size+SHA256 校验通过才拉起安装。不再走 GitHub，不再有迅雷入口。
 */
public class Updater {

    private static final String MANIFEST_URL = "https://dl.jpower.cc.cd/latest.json";
    private static final String ALLOWED_PREFIX = "https://dl.jpower.cc.cd/";

    private UpdateDialog updateDialog;
    private Activity activity;
    private boolean checking = false;
    private boolean silent = false;
    private boolean downloading = false;
    private boolean downloadCancelled = false;
    private File partFile = null;

    // 静默检查在非首页（如直播页）查到新版时挂起，回首页 onResume 再弹。
    private static UpdateInfo pendingInfo = null;

    public static void showPendingIfAny(Activity activity) {
        if (pendingInfo == null || activity == null) return;
        if (!(activity instanceof HomeActivity)) return;
        UpdateInfo info = pendingInfo;
        pendingInfo = null;
        Updater updater = new Updater();
        updater.activity = activity;
        updater.silent = true;
        updater.showUpdateDialog(info);
    }

    public void check(Activity activity) {
        check(activity, false);
    }

    public void check(Activity activity, boolean silent) {
        if (checking) {
            if (!silent) ToastHelper.show("正在检查更新...");
            return;
        }
        this.activity = activity;
        this.silent = silent;
        checking = true;
        if (!silent) ToastHelper.show("正在检查更新...");
        new CheckUpdateTask().execute();
    }

    private class CheckUpdateTask extends AsyncTask<Void, Void, UpdateInfo> {

        @Override
        protected UpdateInfo doInBackground(Void... voids) {
            try {
                String url = MANIFEST_URL + "?t=" + System.currentTimeMillis();
                String jsonContent = OkHttpUtil.string(url, "update", null);
                if (jsonContent == null || jsonContent.isEmpty()) return null;
                JSONObject json = new JSONObject(jsonContent);
                UpdateInfo info = new UpdateInfo();
                info.name = json.optString("version", "");
                info.code = json.optInt("versionCode", 0);
                info.desc = json.optString("notes", "");
                // ABI 精确匹配：按 SUPPORTED_ABIS 顺序找第一个有包的，
                // 缺兼容包标记不兼容，绝不跨 ABI 回退（装不上还误导）。
                JSONObject files = json.optJSONObject("files");
                info.apkUrl = "";
                info.size = 0;
                info.sha256 = "";
                info.compatible = false;
                if (files != null) {
                    String[] abis = android.os.Build.SUPPORTED_ABIS;
                    if (abis != null) {
                        for (String abi : abis) {
                            String key = null;
                            if ("arm64-v8a".equals(abi)) key = "arm64";
                            else if ("armeabi-v7a".equals(abi) || "armeabi".equals(abi)) key = "armv7";
                            if (key == null) continue;
                            JSONObject f = files.optJSONObject(key);
                            if (f == null) continue;
                            String fileUrl = f.optString("url", "");
                            if (!fileUrl.startsWith(ALLOWED_PREFIX)) continue;
                            info.apkUrl = fileUrl;
                            info.size = f.optLong("size", 0);
                            info.sha256 = f.optString("sha256", "");
                            info.compatible = true;
                            break;
                        }
                    }
                }
                return info;
            } catch (Throwable th) {
                th.printStackTrace();
                return null;
            }
        }

        @Override
        protected void onPostExecute(UpdateInfo updateInfo) {
            checking = false;
            if (updateInfo == null || updateInfo.code <= 0) {
                if (!silent) ToastHelper.show("检查更新失败");
                return;
            }
            // 只用整数比：manifest versionCode = 构建 run 号，当前 run 号取
            // versionName "1.0.<run>" 末段。Android versionCode 是时间戳
            // 分钟数，与 run 号不在一个量级，不能直接比。
            if (updateInfo.code > currentRunCode()) {
                if (!updateInfo.compatible) {
                    if (!silent) ToastHelper.show("暂无兼容当前设备的安装包");
                    return;
                }
                if (silent && !(activity instanceof HomeActivity)) {
                    pendingInfo = updateInfo;
                    return;
                }
                showUpdateDialog(updateInfo);
            } else {
                if (!silent) ToastHelper.show("已是最新版本");
            }
        }
    }

    private static int currentRunCode() {
        try {
            String name = BuildConfig.VERSION_NAME;
            if (name == null) return 0;
            String[] parts = name.split("[^0-9]+");
            for (int i = parts.length - 1; i >= 0; i--) {
                if (!parts[i].isEmpty()) return Integer.parseInt(parts[i]);
            }
        } catch (Throwable ignored) {
        }
        return 0;
    }

    private void showUpdateDialog(final UpdateInfo info) {
        if (updateDialog != null && updateDialog.isShowing()) {
            updateDialog.dismiss();
        }
        updateDialog = new UpdateDialog(activity);
        updateDialog.setVersion(info.name);
        updateDialog.setDescription(info.desc);
        updateDialog.setOnConfirmListener(new UpdateDialog.OnConfirmListener() {
            @Override
            public void onConfirm() {
                downloadApk(info);
            }
        });
        updateDialog.setOnCancelDownloadListener(new UpdateDialog.OnCancelDownloadListener() {
            @Override
            public void onCancelDownload() {
                cancelDownload();
            }
        });
        updateDialog.show();
    }

    private void cancelDownload() {
        downloadCancelled = true;
        downloading = false;
        try { OkGo.getInstance().cancelTag("update"); } catch (Throwable ignored) {}
        deletePart();
        if (updateDialog != null) {
            updateDialog.setDownloading(false);
            updateDialog.dismiss();
        }
    }

    private void deletePart() {
        try { if (partFile != null && partFile.exists()) partFile.delete(); } catch (Throwable ignored) {}
    }

    private void downloadApk(final UpdateInfo info) {
        if (downloading) return;
        if (info.apkUrl == null || !info.apkUrl.startsWith(ALLOWED_PREFIX)) {
            ToastHelper.show("下载地址不合法");
            return;
        }
        downloading = true;
        downloadCancelled = false;
        if (updateDialog != null) updateDialog.setDownloading(true);

        File downloadDir = new File(activity.getExternalFilesDir(null), "download");
        if (!downloadDir.exists()) downloadDir.mkdirs();
        final File apkFile = new File(downloadDir, "TVBox_update.apk");
        partFile = new File(downloadDir, "TVBox_update.apk.part");
        deletePart();

        OkGo.<File>get(info.apkUrl)
                .tag("update")
                .execute(new FileCallback(partFile.getParent(), partFile.getName()) {
                    @Override
                    public void onSuccess(Response<File> response) {
                        if (downloadCancelled) { deletePart(); return; }
                        // 后台流式校验 size+SHA256，过了原子重命名才安装。
                        new Thread(new Runnable() {
                            @Override
                            public void run() {
                                boolean ok = verifyPart(info);
                                if (ok) {
                                    try {
                                        if (apkFile.exists()) apkFile.delete();
                                        ok = partFile.renameTo(apkFile);
                                    } catch (Throwable th) {
                                        ok = false;
                                    }
                                }
                                final boolean verified = ok;
                                if (activity == null) return;
                                activity.runOnUiThread(new Runnable() {
                                    @Override
                                    public void run() {
                                        downloading = false;
                                        if (downloadCancelled) { deletePart(); return; }
                                        if (verified) {
                                            if (updateDialog != null) updateDialog.dismiss();
                                            installApk(apkFile);
                                        } else {
                                            deletePart();
                                            if (updateDialog != null) updateDialog.setDownloading(false);
                                            ToastHelper.show("下载校验失败，请重试");
                                        }
                                    }
                                });
                            }
                        }).start();
                    }

                    @Override
                    public void onError(Response<File> response) {
                        downloading = false;
                        deletePart();
                        if (downloadCancelled) return;
                        if (updateDialog != null) updateDialog.setDownloading(false);
                        String msg = response.getException() == null ? "" : response.getException().getMessage();
                        ToastHelper.show("下载失败: " + msg);
                    }

                    @Override
                    public void downloadProgress(Progress progress) {
                        if (updateDialog != null) {
                            int percent = (int) (progress.fraction * 100);
                            updateDialog.setProgress(percent);
                        }
                    }
                });
    }

    private boolean verifyPart(UpdateInfo info) {
        try {
            if (partFile == null || !partFile.exists()) return false;
            if (info.size > 0 && partFile.length() != info.size) return false;
            if (info.sha256 == null || info.sha256.isEmpty()) return false;
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            FileInputStream in = new FileInputStream(partFile);
            byte[] buf = new byte[65536];
            int n;
            while ((n = in.read(buf)) > 0) digest.update(buf, 0, n);
            in.close();
            StringBuilder sb = new StringBuilder();
            for (byte b : digest.digest()) sb.append(String.format("%02x", b & 0xff));
            return sb.toString().equalsIgnoreCase(info.sha256.trim());
        } catch (Throwable th) {
            th.printStackTrace();
            return false;
        }
    }

    private void installApk(File apkFile) {
        try {
            Intent intent = new Intent(Intent.ACTION_VIEW);
            intent.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            Uri apkUri;
            if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.N) {
                apkUri = androidx.core.content.FileProvider.getUriForFile(
                    activity,
                    activity.getPackageName() + ".fileprovider",
                    apkFile
                );
            } else {
                apkUri = Uri.fromFile(apkFile);
            }
            intent.setDataAndType(apkUri, "application/vnd.android.package-archive");
            activity.startActivity(intent);
        } catch (Exception e) {
            e.printStackTrace();
            ToastHelper.show("安装失败: " + e.getMessage());
        }
    }

    private static class UpdateInfo {
        String name;
        String desc;
        int code;
        String apkUrl;
        long size;
        String sha256;
        boolean compatible;
    }
}
''')
print("Updater: Cloudflare R2 manifest + sha256 verify + cancel (v1.0.53-next)")

# ---------- 9. UpdateDialog：砍迅雷、两按钮、默认焦点稍后再说（整文件重写） ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/dialog/UpdateDialog.java")
t = read(p)
assert "xunleiButton" in t and "setXunleiUrl" in t, "v1.0.53-next: UpdateDialog upstream shape changed"
write(p, r'''package com.github.tvbox.osc.ui.dialog;

import android.app.Activity;
import android.view.View;
import android.widget.Button;
import android.widget.ProgressBar;
import android.widget.TextView;

import androidx.annotation.NonNull;

import com.github.tvbox.osc.R;

import org.jetbrains.annotations.NotNull;

/**
 * 更新对话框（HMTV v1.0.53-next：砍迅雷按钮，只剩稍后再说/立即更新；
 * 默认焦点稍后再说防误触，返回键关闭，下载中返回/取消真取消下载）。
 */
public class UpdateDialog extends BaseDialog {

    private TextView versionText;
    private TextView descText;
    private ProgressBar progressBar;
    private TextView progressText;
    private Button confirmButton;
    private Button cancelButton;

    private boolean downloading = false;
    private OnConfirmListener onConfirmListener;
    private OnCancelDownloadListener onCancelDownloadListener;

    public UpdateDialog(@NonNull @NotNull Activity activity) {
        super(activity);
        setContentView(R.layout.dialog_update);
        initViews();
    }

    private void initViews() {
        versionText = findViewById(R.id.update_version);
        descText = findViewById(R.id.update_desc);
        progressBar = findViewById(R.id.update_progress);
        progressText = findViewById(R.id.update_progress_text);
        confirmButton = findViewById(R.id.update_confirm);
        cancelButton = findViewById(R.id.update_cancel);

        // 说明文字不抢焦点，遥控焦点只在两个按钮间走。
        descText.setFocusable(false);
        descText.setFocusableInTouchMode(false);

        progressBar.setVisibility(View.GONE);
        progressText.setVisibility(View.GONE);

        confirmButton.setText("立即更新");
        cancelButton.setText("稍后再说");

        confirmButton.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                if (downloading) return;
                if (onConfirmListener != null) onConfirmListener.onConfirm();
            }
        });

        cancelButton.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                if (downloading) {
                    if (onCancelDownloadListener != null) onCancelDownloadListener.onCancelDownload();
                    else dismiss();
                } else {
                    dismiss();
                }
            }
        });
    }

    @Override
    public void show() {
        super.show();
        // 默认焦点稍后再说：直播中弹窗盖上来时误触确认不会直接开始下载。
        if (cancelButton != null) {
            cancelButton.post(new Runnable() {
                @Override
                public void run() {
                    try { cancelButton.requestFocus(); } catch (Throwable ignored) {}
                }
            });
        }
    }

    @Override
    public void onBackPressed() {
        if (downloading) {
            if (onCancelDownloadListener != null) onCancelDownloadListener.onCancelDownload();
            else dismiss();
        } else {
            dismiss();
        }
    }

    public void setVersion(String version) {
        if (versionText != null) {
            versionText.setText("新版本: " + version);
        }
    }

    public void setDescription(String description) {
        if (descText != null) {
            if (description != null && !description.isEmpty()) {
                descText.setText("更新内容：\n" + description);
            } else {
                descText.setText("更新内容：\n暂无更新说明");
            }
        }
    }

    public void setOnConfirmListener(OnConfirmListener listener) {
        this.onConfirmListener = listener;
    }

    public void setOnCancelDownloadListener(OnCancelDownloadListener listener) {
        this.onCancelDownloadListener = listener;
    }

    public void setDownloading(boolean downloading) {
        this.downloading = downloading;
        if (confirmButton != null) {
            confirmButton.setEnabled(!downloading);
            confirmButton.setText(downloading ? "下载中..." : "立即更新");
        }
        if (progressBar != null) {
            progressBar.setVisibility(downloading ? View.VISIBLE : View.GONE);
        }
        if (progressText != null) {
            progressText.setVisibility(downloading ? View.VISIBLE : View.GONE);
        }
        if (cancelButton != null) {
            // 下载中取消按钮保持可用（真取消），文案切换提示。
            cancelButton.setEnabled(true);
            cancelButton.setText(downloading ? "取消下载" : "稍后再说");
        }
    }

    public void setProgress(int progress) {
        if (progressBar != null) {
            progressBar.setProgress(progress);
        }
        if (progressText != null) {
            progressText.setText("下载进度: " + progress + "%");
        }
    }

    public interface OnConfirmListener {
        void onConfirm();
    }

    public interface OnCancelDownloadListener {
        void onCancelDownload();
    }
}
''')
print("UpdateDialog: no xunlei, two buttons, default focus later (v1.0.53-next)")

# ---------- 10. dialog_update.xml：删迅雷按钮节点 + 文案 ----------
p = pathlib.Path("app/src/main/res/layout/dialog_update.xml")
t = read(p)
assert "update_xunlei" in t, "v1.0.53-next: dialog_update.xml upstream shape changed"
t = re.sub(r"\s*<Button\s+android:id=\"@\+id/update_xunlei\"[^>]*/>", "", t, count=1)
assert "update_xunlei" not in t, "v1.0.53-next: xunlei button node still in dialog_update.xml"
t = t.replace('android:text="GitHub下载"', 'android:text="立即更新"')
t = t.replace('android:text="取消"', 'android:text="稍后再说"')
t = t.replace('android:focusable="true"', 'android:focusable="false"')
write(p, t)
print("dialog_update.xml: xunlei node removed (v1.0.53-next)")

# ---------- 11. 收尾断言 ----------
_p53 = pathlib.Path("app/src/main/java/com/github/tvbox/osc/Updater.java")
_t53 = _p53.read_text()
for _needle53 in ["https://dl.jpower.cc.cd/latest.json", "showPendingIfAny",
                  "verifyPart", "cancelTag(\"update\")", "SUPPORTED_ABIS"]:
    assert _needle53 in _t53, "v1.0.53-next: Updater missing " + _needle53
for _bad53 in ["Github", "xunlei", "Xunlei", "pan.xunlei.com", "api.github.com"]:
    assert _bad53 not in _t53, "v1.0.53-next: Updater still references " + _bad53
_p53 = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/dialog/UpdateDialog.java")
_t53 = _p53.read_text()
for _bad53 in ["xunlei", "Xunlei", "GitHub"]:
    assert _bad53 not in _t53, "v1.0.53-next: UpdateDialog still references " + _bad53
_p53 = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
_t53 = _p53.read_text()
for _needle53 in ["R.id.hmtv_home_refresh_btn", "setNextFocusUpId(R.id.hmtv_home_refresh_btn)",
                  "restoreHomeRefreshFocusIfLost", "Updater.showPendingIfAny"]:
    assert _needle53 in _t53, "v1.0.53-next: HomeActivity missing " + _needle53
_p53 = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/fragment/UserFragment.java")
_t53 = _p53.read_text()
for _needle53 in ["homeFocusRebind", "R.id.hmtv_home_now_playing", "noteHomeFocusReturnCardId"]:
    assert _needle53 in _t53, "v1.0.53-next: UserFragment missing " + _needle53
print("v1.0.53-next patch OK")

# ================= HMTV v1.0.56-next (2026-12-19, 待构建) =================
# 背景：用户手机 5G 直连 cfg/dl.jpower.cc.cd 连接重置，App 无备用通道；
# 手动粘贴备用地址走不通（粘贴不进、按钮点击被键盘吃）。修三件：
# 1) 配置主备自动切换：CONFIG_MIRRORS = [cfg 主, fastly jsDelivr 备]，
#    备配置在仓库 output/tvbox-config.json（lives 已指 fastly 台单）。
#    网络错误/非200/解析失败都切下一条；手动改过的地址不覆盖，
#    手动地址失败也依次试内置主备（存的地址不动，缓存仍按原地址键）；
#    全部失败才退磁盘缓存保旧台单，不清空（既有规矩）。
#    注：v1.0.25r 曾因 jsDelivr 旧配置移除镜像；这次备配置/台单已同步
#    仓库 output/ 并验证为新版，且只作 cfg 失败时的备用。
# 2) 更新检查备用：latest.json 主 dl、备 fastly jsDelivr 仓库 output/；
#    APK 下载白名单放宽 dl + GitHub Release 两前缀（jsDelivr 单文件
#    20MB 上限装不了 47MB APK，下载备用走 GitHub）；清单 files 可带
#    fallbackUrl（兼容 backupUrl）备用下载地址，主失败/校验失败试备，
#    无备用字段的现清单照常可用。
# 3) 配置对话框：按钮 focusableInTouchMode=true 触摸一次触发；打开不
#    自动拉键盘（初始焦点保存按钮，遥控方向键可进输入框）；布局包
#    ScrollView 防键盘遮挡；保存点击即时反馈（文字变保存中+禁用防连点，
#    不合法恢复）。
# 锚点全部对 v1.0.53-next 段产出的最终文本（2026-12-19 干净克隆实跑核对）。

def _rep56(t, old, new, label):
    assert t.count(old) == 1, "v1.0.56-next anchor not found or not unique: " + label
    return t.replace(old, new, 1)

# ---------- 1. ApiConfig：配置主备自动切换 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = read(p)
# 1a. 镜像表加 fastly 备用（仓库 output/，与台单同步维护）
t = _rep56(t,
    '            {HMTV_DEFAULT_API_URL, "https://cfg.jpower.cc.cd/", "Cloudflare"},\n    };',
    '            {HMTV_DEFAULT_API_URL, "https://cfg.jpower.cc.cd/", "Cloudflare"},\n'
    '            {"https://fastly.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/output/tvbox-config.json", "https://fastly.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/output/", "fastly"},\n'
    '    };',
    "ApiConfig CONFIG_MIRRORS add fastly")
# 1b. resolveMirrorUrl：按下标取镜像（手动地址 fallback 时下标>=0 也走镜像）
t = _rep56(t,
    """    private String resolveMirrorUrl(String apiUrl) {
        if (isOurConfigUrl(apiUrl) && configMirrorIndex < CONFIG_MIRRORS.length) {
            return CONFIG_MIRRORS[configMirrorIndex][0];
        }
        return apiUrl;
    }""",
    """    private String resolveMirrorUrl(String apiUrl) {
        // HMTV v1.0.56: 下标 -1 = 正在试用户手动地址本身；>=0 = 试内置镜像。
        if (configMirrorIndex >= 0 && configMirrorIndex < CONFIG_MIRRORS.length) {
            return CONFIG_MIRRORS[configMirrorIndex][0];
        }
        return apiUrl;
    }""",
    "ApiConfig resolveMirrorUrl")
# 1c. resolveMirrorLivesPrefix：下标 -1 防越界
t = _rep56(t,
    """    private String resolveMirrorLivesPrefix() {
        if (configMirrorIndex < CONFIG_MIRRORS.length) {
            return CONFIG_MIRRORS[configMirrorIndex][1];
        }
        return LIVES_PREFIX;
    }""",
    """    private String resolveMirrorLivesPrefix() {
        if (configMirrorIndex >= 0 && configMirrorIndex < CONFIG_MIRRORS.length) {
            return CONFIG_MIRRORS[configMirrorIndex][1];
        }
        return LIVES_PREFIX;
    }""",
    "ApiConfig resolveMirrorLivesPrefix")
# 1d. loadConfig 分发：内置地址从其下标起试，手动地址下标 -1 先试本身
t = _rep56(t,
    """        configMirrorIndex = 0;
        if (isOurConfigUrl(apiUrl)) {
            for (int i = 0; i < CONFIG_MIRRORS.length; i++) {
                if (apiUrl.trim().equals(CONFIG_MIRRORS[i][0])) { configMirrorIndex = i; break; }
            }
        }
        fetchConfig(apiUrl, useCache, callback);""",
    """        // HMTV v1.0.56: 内置地址从其镜像下标起试、失败往后切；手动地址
        // 下标 -1 先试本身，失败再依次试内置主备，存的地址不改动。
        configMirrorIndex = -1;
        if (isOurConfigUrl(apiUrl)) {
            for (int i = 0; i < CONFIG_MIRRORS.length; i++) {
                if (apiUrl.trim().equals(CONFIG_MIRRORS[i][0])) { configMirrorIndex = i; break; }
            }
        }
        fetchConfig(apiUrl, useCache, callback);""",
    "ApiConfig loadConfig mirror dispatch")
# 1e. 缓存首读：首试（手动 -1 或主镜像 0）才读缓存，切备用时不读
t = _rep56(t,
    "        if (useCache && configMirrorIndex == 0 && cache.exists()) {",
    "        if (useCache && configMirrorIndex <= 0 && cache.exists()) {",
    "ApiConfig fetchConfig cache first-try")
# 1f. 解析失败（非200 错页/坏 JSON）先切下一条镜像，再退缓存保旧台单
t = _rep56(t,
    """                        } catch (Throwable th) {
                            th.printStackTrace();
                            // HMTV v1.0.32: 新配置解析失败时退回磁盘缓存，保住旧台单。""",
    """                        } catch (Throwable th) {
                            th.printStackTrace();
                            // HMTV v1.0.56: 解析失败先切下一条内置镜像再说。
                            if (configMirrorIndex + 1 < CONFIG_MIRRORS.length) {
                                configMirrorIndex++;
                                fetchConfig(apiUrl, useCache, callback);
                                return;
                            }
                            // HMTV v1.0.32: 新配置解析失败时退回磁盘缓存，保住旧台单。""",
    "ApiConfig fetchConfig parse-fail mirror retry")
# 1g. 网络错误：手动地址也切内置主备（去掉 isOurConfigUrl 门）
t = _rep56(t,
    """                        if (isOurConfigUrl(apiUrl) && configMirrorIndex + 1 < CONFIG_MIRRORS.length) {
                            configMirrorIndex++;
                            fetchConfig(apiUrl, useCache, callback);
                            return;
                        }""",
    """                        // HMTV v1.0.56: 网络失败切下一条内置镜像（手动地址亦然）。
                        if (configMirrorIndex + 1 < CONFIG_MIRRORS.length) {
                            configMirrorIndex++;
                            fetchConfig(apiUrl, useCache, callback);
                            return;
                        }""",
    "ApiConfig fetchConfig error mirror retry")
# 1h. convertResponse 前缀替换：走镜像时都替换（手动 fallback 亦然）
t = _rep56(t,
    """                        if (isOurConfigUrl(apiUrl)) {
                            result = result.replace(LIVES_PREFIX, resolveMirrorLivesPrefix());
                        }""",
    """                        if (configMirrorIndex >= 0) {
                            result = result.replace(LIVES_PREFIX, resolveMirrorLivesPrefix());
                        }""",
    "ApiConfig convertResponse lives prefix")
write(p, t)
print("ApiConfig: config primary/backup auto-switch (v1.0.56-next)")

# ---------- 2. Updater：清单备用 + 下载备用 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/Updater.java")
t = read(p)
# 2a. 清单主备 + 下载白名单两前缀
t = _rep56(t,
    """    private static final String MANIFEST_URL = "https://dl.jpower.cc.cd/latest.json";
    private static final String ALLOWED_PREFIX = "https://dl.jpower.cc.cd/";""",
    """    // HMTV v1.0.56: 清单主备（dl 不通时查仓库 output/ 的 fastly 镜像）；
    // APK 下载白名单 dl + GitHub Release（jsDelivr 装不了 47MB APK）。
    private static final String[] MANIFEST_URLS = {
            "https://dl.jpower.cc.cd/latest.json",
            "https://fastly.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/output/latest.json"
    };
    private static final String[] ALLOWED_PREFIXES = {
            "https://dl.jpower.cc.cd/",
            "https://github.com/Jwtpower/tvbox-hk-mo/releases/"
    };

    private static boolean isAllowedDownloadUrl(String url) {
        if (url == null) return false;
        for (String prefix : ALLOWED_PREFIXES) {
            if (url.startsWith(prefix)) return true;
        }
        return false;
    }""",
    "Updater manifest urls + allowed prefixes")
# 2b. 检查：依次试主备清单，任一解析出 versionCode>0 即用
t = _rep56(t,
    """            try {
                String url = MANIFEST_URL + "?t=" + System.currentTimeMillis();
                String jsonContent = OkHttpUtil.string(url, "update", null);
                if (jsonContent == null || jsonContent.isEmpty()) return null;
                JSONObject json = new JSONObject(jsonContent);""",
    """            for (String manifestUrl : MANIFEST_URLS) {
              try {
                String url = manifestUrl + "?t=" + System.currentTimeMillis();
                String jsonContent = OkHttpUtil.string(url, "update", null);
                if (jsonContent == null || jsonContent.isEmpty()) continue;
                JSONObject json = new JSONObject(jsonContent);
                if (json.optInt("versionCode", 0) <= 0) continue;""",
    "Updater check manifest loop head")
t = _rep56(t,
    """                return info;
            } catch (Throwable th) {
                th.printStackTrace();
                return null;
            }""",
    """                return info;
              } catch (Throwable th) {
                th.printStackTrace();
                // 主清单失败试备用清单，全失败才返回 null。
              }
            }
            return null;""",
    "Updater check manifest loop tail")
# 2c. files 解析：主 url + fallbackUrl/backupUrl 备用（白名单校验两者）
t = _rep56(t,
    """                            String fileUrl = f.optString("url", "");
                            if (!fileUrl.startsWith(ALLOWED_PREFIX)) continue;
                            info.apkUrl = fileUrl;""",
    """                            String fileUrl = f.optString("url", "");
                            if (!isAllowedDownloadUrl(fileUrl)) continue;
                            info.apkUrl = fileUrl;
                            String fallbackUrl = f.optString("fallbackUrl", "");
                            if (fallbackUrl.isEmpty()) fallbackUrl = f.optString("backupUrl", "");
                            info.apkFallbackUrl = isAllowedDownloadUrl(fallbackUrl) ? fallbackUrl : "";""",
    "Updater files fallback url")
t = _rep56(t,
    """                info.apkUrl = "";
                info.size = 0;""",
    """                info.apkUrl = "";
                info.apkFallbackUrl = "";
                info.size = 0;""",
    "Updater info fallback init")
# 2d. 下载：主失败/校验失败试备用地址（同一 size/SHA256 校验）
t = _rep56(t,
    """    private void downloadApk(final UpdateInfo info) {
        if (downloading) return;
        if (info.apkUrl == null || !info.apkUrl.startsWith(ALLOWED_PREFIX)) {
            ToastHelper.show("下载地址不合法");
            return;
        }
        downloading = true;
        downloadCancelled = false;
        if (updateDialog != null) updateDialog.setDownloading(true);""",
    """    private void downloadApk(final UpdateInfo info) {
        downloadApk(info, info == null ? null : info.apkUrl, false);
    }

    private void downloadApk(final UpdateInfo info, final String downloadUrl, final boolean triedFallback) {
        if (downloading) return;
        if (!isAllowedDownloadUrl(downloadUrl)) {
            ToastHelper.show("下载地址不合法");
            return;
        }
        downloading = true;
        downloadCancelled = false;
        if (updateDialog != null) updateDialog.setDownloading(true);""",
    "Updater downloadApk fallback signature")
t = _rep56(t,
    "        OkGo.<File>get(info.apkUrl)",
    "        OkGo.<File>get(downloadUrl)",
    "Updater download url param")
t = _rep56(t,
    """                                        } else {
                                            deletePart();
                                            if (updateDialog != null) updateDialog.setDownloading(false);
                                            ToastHelper.show("下载校验失败，请重试");
                                        }""",
    """                                        } else {
                                            deletePart();
                                            // HMTV v1.0.56: 主地址校验失败试备用地址。
                                            if (!triedFallback && isAllowedDownloadUrl(info.apkFallbackUrl)) {
                                                downloadApk(info, info.apkFallbackUrl, true);
                                                return;
                                            }
                                            if (updateDialog != null) updateDialog.setDownloading(false);
                                            ToastHelper.show("下载校验失败，请重试");
                                        }""",
    "Updater verify-fail fallback retry")
t = _rep56(t,
    """                    public void onError(Response<File> response) {
                        downloading = false;
                        deletePart();
                        if (downloadCancelled) return;
                        if (updateDialog != null) updateDialog.setDownloading(false);""",
    """                    public void onError(Response<File> response) {
                        downloading = false;
                        deletePart();
                        if (downloadCancelled) return;
                        // HMTV v1.0.56: 主地址下载失败试备用地址。
                        if (!triedFallback && isAllowedDownloadUrl(info.apkFallbackUrl)) {
                            downloadApk(info, info.apkFallbackUrl, true);
                            return;
                        }
                        if (updateDialog != null) updateDialog.setDownloading(false);""",
    "Updater download-error fallback retry")
t = _rep56(t,
    """        String apkUrl;
        long size;""",
    """        String apkUrl;
        String apkFallbackUrl;
        long size;""",
    "Updater UpdateInfo fallback field")
write(p, t)
print("Updater: manifest backup + download fallback (v1.0.56-next)")

# ---------- 3. SettingActivity：配置对话框触摸/键盘/滚动/反馈 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
t = read(p)
# 3a. 按钮触摸一次触发（不再只移焦点）
t = _rep56(t,
    "        button.setFocusableInTouchMode(false);",
    "        button.setFocusableInTouchMode(true); // HMTV v1.0.56: 触摸一次触发，不被键盘/焦点吃掉",
    "SettingActivity config button touch focus")
# 3b. 输入框长按粘贴菜单明确打开
t = _rep56(t,
    """            input.setFocusable(true);
            input.setFocusableInTouchMode(true);""",
    """            input.setFocusable(true);
            input.setFocusableInTouchMode(true);
            input.setLongClickable(true); // HMTV v1.0.56: 长按粘贴菜单可用""",
    "SettingActivity config input long-click paste")
# 3c. 保存点击即时反馈 + 防连点，不合法恢复
t = _rep56(t,
    """                public void onClick(android.view.View v) {
                    try {
                        String raw = input.getText() == null ? "" : input.getText().toString();""",
    """                public void onClick(android.view.View v) {
                    // HMTV v1.0.56: 点击即时反馈，防连点。
                    saveBtn.setText("保存中…");
                    saveBtn.setEnabled(false);
                    try {
                        String raw = input.getText() == null ? "" : input.getText().toString();""",
    "SettingActivity save click feedback")
t = _rep56(t,
    """                            input.requestFocus();
                            input.selectAll();
                            return;""",
    """                            saveBtn.setText("保存并重新拉取");
                            saveBtn.setEnabled(true);
                            input.requestFocus();
                            input.selectAll();
                            return;""",
    "SettingActivity save invalid restore")
t = _rep56(t,
    """                    } catch (Throwable th) {
                        com.github.tvbox.osc.api.ApiConfig.noteConfigDiag("manual-config-save-failed");""",
    """                    } catch (Throwable th) {
                        saveBtn.setText("保存并重新拉取");
                        saveBtn.setEnabled(true);
                        com.github.tvbox.osc.api.ApiConfig.noteConfigDiag("manual-config-save-failed");""",
    "SettingActivity save exception restore")
# 3d. 布局包 ScrollView 防键盘遮挡
t = _rep56(t,
    """            android.app.AlertDialog dialog = new android.app.AlertDialog.Builder(SettingActivity.this)
                    .setTitle("配置管理")
                    .setView(box)""",
    """            // HMTV v1.0.56: ScrollView 包裹，键盘弹起时按钮可滚动到达。
            android.widget.ScrollView scroll = new android.widget.ScrollView(SettingActivity.this);
            scroll.addView(box);
            android.app.AlertDialog dialog = new android.app.AlertDialog.Builder(SettingActivity.this)
                    .setTitle("配置管理")
                    .setView(scroll)""",
    "SettingActivity config dialog ScrollView")
# 3e. 打开不自动拉键盘：初始焦点保存按钮，遥控上键进输入框
t = _rep56(t,
    """            dialog.show();
            input.post(new Runnable() {
                @Override
                public void run() {
                    try {
                        input.requestFocus();
                        input.setSelection(input.getText() == null ? 0 : input.getText().length());
                    } catch (Throwable ignored) {}
                }
            });""",
    """            dialog.show();
            // HMTV v1.0.56: 不自动聚焦输入框（不拉键盘盖按钮）；初始焦点
            // 保存按钮，遥控上键进输入框，触摸点输入框再出键盘。
            saveBtn.post(new Runnable() {
                @Override
                public void run() {
                    try { saveBtn.requestFocus(); } catch (Throwable ignored) {}
                }
            });""",
    "SettingActivity config dialog no auto keyboard")
write(p, t)
print("SettingActivity: config dialog touch/keyboard/scroll/feedback (v1.0.56-next)")

# ---------- 4. 收尾断言 ----------
_p56 = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
_t56 = _p56.read_text()
for _needle56 in ["fastly.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/output/tvbox-config.json",
                  "configMirrorIndex = -1", "configMirrorIndex <= 0"]:
    assert _needle56 in _t56, "v1.0.56-next: ApiConfig missing " + _needle56
assert "isOurConfigUrl(apiUrl) && configMirrorIndex + 1" not in _t56, \
    "v1.0.56-next: manual-address mirror gate still present"
_p56 = pathlib.Path("app/src/main/java/com/github/tvbox/osc/Updater.java")
_t56 = _p56.read_text()
for _needle56 in ["fastly.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/output/latest.json",
                  "github.com/Jwtpower/tvbox-hk-mo/releases/",
                  "isAllowedDownloadUrl", "apkFallbackUrl", "MANIFEST_URLS"]:
    assert _needle56 in _t56, "v1.0.56-next: Updater missing " + _needle56
assert "ALLOWED_PREFIX" not in _t56.replace("ALLOWED_PREFIXES", ""), \
    "v1.0.56-next: Updater old ALLOWED_PREFIX still present"
assert "MANIFEST_URL +" not in _t56, "v1.0.56-next: Updater old MANIFEST_URL still present"
_p56 = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
_t56 = _p56.read_text()
for _needle56 in ["button.setFocusableInTouchMode(true)", "ScrollView", "保存中…"]:
    assert _needle56 in _t56, "v1.0.56-next: SettingActivity missing " + _needle56
print("v1.0.56-next patch OK")

# ============================================================
# v1.0.57-next: 设置页遥控焦点链全修复（2026-12-20 用户电视录屏：
# 遥控方向键不能移动到每一个选项，焦点卡在诊断信息）。
# 根因：6 行里只有配置管理、诊断信息两行 focusable，中间 4 行
# （同步状态/自动更新/频道总数/版本）addSettingRow 建行时从没设
# focusable，也没有 ID 和 nextFocus 链，方向键在两行之间跳/卡。
# 修法：addSettingRow 全行可聚焦+焦点高亮+确认 Toast；initView
# 捕获 6 行引用，赋 generateViewId 并接上下全链（首行上=自身、
# 末行下=自身、左右=自身防逃逸）。
# ============================================================
def _rep57(t, old, new, label):
    assert t.count(old) == 1, "v1.0.57-next anchor not found or not unique: " + label
    return t.replace(old, new, 1)

p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
t = read(p)
# 1. addSettingRow 建行即全行可聚焦+高亮+确认反馈（诊断行随后覆盖监听）。
t = _rep57(t,
    """        android.graphics.drawable.GradientDrawable bg = new android.graphics.drawable.GradientDrawable();
        bg.setColor(0xFF1D1D21);
        bg.setCornerRadius(dp(14));
        row.setBackground(bg);""",
    """        // HMTV v1.0.57: 设置页每一行都可遥控聚焦，焦点红描边高亮；
        // 此前只有配置管理/诊断行可聚焦，中间 4 行方向键到不了。
        row.setBackground(makeSettingFocusBackground());
        row.setFocusable(true);
        row.setClickable(true);
        row.setFocusableInTouchMode(false);
        row.setDescendantFocusability(android.view.ViewGroup.FOCUS_BLOCK_DESCENDANTS);
        row.setContentDescription(name);
        final String rowName57 = name;
        final String rowValue57 = value;
        row.setOnClickListener(new android.view.View.OnClickListener() {
            @Override
            public void onClick(android.view.View v) {
                try {
                    android.widget.Toast.makeText(SettingActivity.this,
                            rowName57 + "：" + rowValue57,
                            android.widget.Toast.LENGTH_SHORT).show();
                } catch (Throwable ignored) {}
            }
        });""",
    "SettingActivity addSettingRow focusable all rows")
# 2. initView 捕获中间 4 行引用，供接焦点链。
t = _rep57(t,
    """        addSettingRow(root, "同步状态", "打开应用时优先读本地缓存，后台静默更新", getSyncText());
        addSettingRow(root, "自动更新", "后台每小时检查一次新配置", "已开启");
        addSettingRow(root, "频道总数", "香港 · 澳门 · 台湾 · 国内", getTotalText());
        addSettingRow(root, "版本", "纯直播版", getVersionText());""",
    """        android.widget.LinearLayout syncRow57 = addSettingRow(root, "同步状态", "打开应用时优先读本地缓存，后台静默更新", getSyncText());
        android.widget.LinearLayout updateRow57 = addSettingRow(root, "自动更新", "后台每小时检查一次新配置", "已开启");
        android.widget.LinearLayout totalRow57 = addSettingRow(root, "频道总数", "香港 · 澳门 · 台湾 · 国内", getTotalText());
        android.widget.LinearLayout versionRow57 = addSettingRow(root, "版本", "纯直播版", getVersionText());""",
    "SettingActivity capture middle rows")
# 3. 诊断行块之后接 6 行上下全链。锚点为 v1.0.47 诊断行监听收尾，
# 其后紧跟 scroll.addView(root);（initView 收尾）。
t = _rep57(t,
    """        scroll.addView(root);
        content.addView(scroll);""",
    """        // HMTV v1.0.57: 6 行遥控焦点全链。每行稳定 ID，上下逐行相接，
        // 首行上键/末行下键停在自身，左右停在自身防焦点逃逸丢失。
        try {
            android.view.View[] settingRows57 = new android.view.View[]{
                    configSourceRow, syncRow57, updateRow57,
                    totalRow57, versionRow57, diagRow};
            for (int i = 0; i < settingRows57.length; i++) {
                if (settingRows57[i].getId() == android.view.View.NO_ID) {
                    settingRows57[i].setId(android.view.View.generateViewId());
                }
            }
            for (int i = 0; i < settingRows57.length; i++) {
                android.view.View row57 = settingRows57[i];
                row57.setNextFocusUpId(settingRows57[Math.max(0, i - 1)].getId());
                row57.setNextFocusDownId(settingRows57[Math.min(settingRows57.length - 1, i + 1)].getId());
                row57.setNextFocusLeftId(row57.getId());
                row57.setNextFocusRightId(row57.getId());
            }
        } catch (Throwable ignored) {}
        scroll.addView(root);
        content.addView(scroll);""",
    "SettingActivity focus chain all rows")
write(p, t)
print("SettingActivity: all rows focusable + focus chain (v1.0.57-next)")

# 收尾断言：焦点链标记齐全，中间行引用齐全。
_p57 = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
_t57 = _p57.read_text()
for _needle57 in ["settingRows57", "setNextFocusUpId", "setNextFocusDownId",
                  "syncRow57", "updateRow57", "totalRow57", "versionRow57",
                  "rowName57"]:
    assert _needle57 in _t57, "v1.0.57-next: SettingActivity missing " + _needle57
print("v1.0.57-next patch OK")

# ================= HMTV v1.0.58-next (2026-12-21, 待构建) =================
# 背景：备用链走 jsDelivr @main，fastly/gcore 节点 purge 后仍回旧台单
# （20261226 vs 主链 20261229），备用等于摆设。用户批准改走自有 R2：
# dl.jpower.cc.cd 已放 hk-mo-tw.m3u + tvbox-config.json（lives 指 R2
# 台单，no-store，回读 version/条数/MD5 与主链一致）。
# 改动：CONFIG_MIRRORS = [cfg 主, dl R2 备, fastly jsDelivr 第三备]；
# isHmtvPlaylistUrl 认 dl 台单（版本戳校验覆盖 R2 备用）；
# 更新清单主地址本就是 dl/latest.json，fastly 仅作最后兜底保留。
# 每日部署流程：台单部署同时传 R2 一份（hk-mo-tw.m3u + 配置），
# 否则 R2 备用会变旧——见 hidden_files 日志 2026-12-21。

def _rep58(t, old, new, label):
    assert t.count(old) == 1, "v1.0.58-next anchor not found or not unique: " + label
    return t.replace(old, new, 1)

p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
t = read(p)
t = _rep58(t,
    '            {HMTV_DEFAULT_API_URL, "https://cfg.jpower.cc.cd/", "Cloudflare"},\n'
    '            {"https://fastly.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/output/tvbox-config.json", "https://fastly.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/output/", "fastly"},\n'
    '    };',
    '            {HMTV_DEFAULT_API_URL, "https://cfg.jpower.cc.cd/", "Cloudflare"},\n'
    '            {"https://dl.jpower.cc.cd/tvbox-config.json", "https://dl.jpower.cc.cd/", "R2"},\n'
    '            {"https://fastly.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/output/tvbox-config.json", "https://fastly.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/output/", "fastly"},\n'
    '    };',
    "ApiConfig CONFIG_MIRRORS R2 backup")
t = _rep58(t,
    '        if (u.contains("cfg.jpower.cc.cd/")) return true;',
    '        if (u.contains("cfg.jpower.cc.cd/")) return true;\n'
    '        if (u.contains("dl.jpower.cc.cd/")) return true;',
    "ApiConfig isHmtvPlaylistUrl dl")
write(p, t)
print("ApiConfig: R2 backup mirror (v1.0.58-next)")

_p58 = pathlib.Path("app/src/main/java/com/github/tvbox/osc/api/ApiConfig.java")
_t58 = _p58.read_text()
for _needle58 in ["https://dl.jpower.cc.cd/tvbox-config.json",
                  'u.contains("dl.jpower.cc.cd/")']:
    assert _needle58 in _t58, "v1.0.58-next: ApiConfig missing " + _needle58
# 顺序断言：cfg 主 < dl 备 < fastly 第三备
_i_cfg = _t58.index("HMTV_DEFAULT_API_URL, \"https://cfg.jpower.cc.cd/\"")
_i_dl = _t58.index("https://dl.jpower.cc.cd/tvbox-config.json")
_i_fastly = _t58.index("fastly.jsdelivr.net/gh/Jwtpower/tvbox-hk-mo@main/output/tvbox-config.json")
assert _i_cfg < _i_dl < _i_fastly, "v1.0.58-next: mirror order wrong"
print("v1.0.58-next patch OK")

# ================= HMTV v1.0.59-next (2026-12-21, 待构建) =================
# 背景：Kobiton 自动更新实测不一致——首台退出直播回主页即弹 1.0.58，
# 换两台数分钟不弹。根因：静默检查只在 App.onCreate 后延迟 2 秒跑
# 一次（autoCheckUpdate），当时 top Activity 为空直接 return、网络
# 未就绪检查失败静默吞掉，都永不重试；查到时若在直播页只挂起
# pendingInfo，回首页 onResume 才弹（首台正是这条路）。无节流、
# 无「稍后再说」记忆、设置页版本行点按只有 Toast 不能手动查。
# 修法：①App 启动检查 top 为空有限重试；②回首页 onResume 先弹挂起、
# 无挂起则节流静默检查（5 分钟，失败 1 分钟后可重试）；③检查中
# 全局单例防重复；④稍后再说/返回关闭记版本+时间，6 小时内静默
# 不再弹（手动检查不受限）；⑤设置页版本行点按立即手动检查并反馈。

def _rep59(t, old, new, label):
    assert t.count(old) == 1, "v1.0.59-next anchor not found or not unique: " + label
    return t.replace(old, new, 1)

# ---------- 1. Updater：全局检查锁 + 节流 + 稍后再说记忆 + 回首页检查 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/Updater.java")
t = read(p)
t = _rep59(t, """    private UpdateDialog updateDialog;
    private Activity activity;
    private boolean checking = false;""",
"""    private UpdateDialog updateDialog;
    private Activity activity;
    // HMTV v1.0.59: 检查锁全局单例（此前每实例一份，重复检查防不住）；
    // 静默检查节流时间戳 + 稍后再说记忆（SharedPreferences 持久化）。
    private static boolean checkingAny = false;
    private static long lastSilentCheckMs = 0;
    private static final long SILENT_THROTTLE_MS = 5 * 60 * 1000L;
    private static final long LATER_SUPPRESS_MS = 6 * 60 * 60 * 1000L;""",
    "Updater checking fields")
t = _rep59(t, """    public static void showPendingIfAny(Activity activity) {
        if (pendingInfo == null || activity == null) return;
        if (!(activity instanceof HomeActivity)) return;
        UpdateInfo info = pendingInfo;
        pendingInfo = null;
        Updater updater = new Updater();
        updater.activity = activity;
        updater.silent = true;
        updater.showUpdateDialog(info);
    }""",
"""    public static void showPendingIfAny(Activity activity) {
        if (pendingInfo == null || activity == null) return;
        if (!(activity instanceof HomeActivity)) return;
        UpdateInfo info = pendingInfo;
        pendingInfo = null;
        if (isLaterSuppressed(activity, info.code)) return;
        Updater updater = new Updater();
        updater.activity = activity;
        updater.silent = true;
        updater.showUpdateDialog(info);
    }

    // HMTV v1.0.59: 回首页检查入口。先弹挂起的；无挂起且距上次静默
    // 检查超过节流间隔才再查。启动那次 2 秒检查若因 top 为空/网络
    // 未就绪失败，回首页这里兜底，不再出现「数分钟不弹」。
    public static void checkOnHome(Activity activity) {
        if (activity == null || !(activity instanceof HomeActivity)) return;
        if (pendingInfo != null) {
            showPendingIfAny(activity);
            return;
        }
        long now = System.currentTimeMillis();
        if (checkingAny) return;
        if (now - lastSilentCheckMs < SILENT_THROTTLE_MS) return;
        new Updater().check(activity, true);
    }

    private static android.content.SharedPreferences updatePrefs(Activity activity) {
        return activity.getSharedPreferences("hmtv_update", android.content.Context.MODE_PRIVATE);
    }

    private static boolean isLaterSuppressed(Activity activity, int code) {
        try {
            android.content.SharedPreferences sp = updatePrefs(activity);
            if (sp.getInt("later_code", 0) != code) return false;
            long at = sp.getLong("later_at", 0);
            return System.currentTimeMillis() - at < LATER_SUPPRESS_MS;
        } catch (Throwable ignored) {
            return false;
        }
    }

    private void rememberLater(int code) {
        try {
            updatePrefs(activity).edit()
                    .putInt("later_code", code)
                    .putLong("later_at", System.currentTimeMillis())
                    .apply();
        } catch (Throwable ignored) {}
    }""",
    "Updater showPending + checkOnHome")
t = _rep59(t, """    public void check(Activity activity, boolean silent) {
        if (checking) {
            if (!silent) ToastHelper.show("正在检查更新...");
            return;
        }
        this.activity = activity;
        this.silent = silent;
        checking = true;""",
"""    public void check(Activity activity, boolean silent) {
        if (checkingAny) {
            if (!silent) ToastHelper.show("正在检查更新...");
            return;
        }
        this.activity = activity;
        this.silent = silent;
        checkingAny = true;
        if (silent) lastSilentCheckMs = System.currentTimeMillis();""",
    "Updater check guard")
t = _rep59(t, """        protected void onPostExecute(UpdateInfo updateInfo) {
            checking = false;
            if (updateInfo == null || updateInfo.code <= 0) {
                if (!silent) ToastHelper.show("检查更新失败");
                return;
            }""",
"""        protected void onPostExecute(UpdateInfo updateInfo) {
            checkingAny = false;
            if (updateInfo == null || updateInfo.code <= 0) {
                // 静默失败不锁死节流：回拨时间戳，1 分钟后回首页可重试。
                if (silent) lastSilentCheckMs = System.currentTimeMillis() - SILENT_THROTTLE_MS + 60 * 1000L;
                if (!silent) ToastHelper.show("检查更新失败");
                return;
            }""",
    "Updater onPostExecute failure")
t = _rep59(t, """                if (silent && !(activity instanceof HomeActivity)) {
                    pendingInfo = updateInfo;
                    return;
                }
                showUpdateDialog(updateInfo);""",
"""                if (silent && isLaterSuppressed(activity, updateInfo.code)) {
                    return;
                }
                if (silent && !(activity instanceof HomeActivity)) {
                    pendingInfo = updateInfo;
                    return;
                }
                showUpdateDialog(updateInfo);""",
    "Updater later suppress")
t = _rep59(t, """        updateDialog.setOnCancelDownloadListener(new UpdateDialog.OnCancelDownloadListener() {
            @Override
            public void onCancelDownload() {
                cancelDownload();
            }
        });""",
"""        updateDialog.setOnCancelDownloadListener(new UpdateDialog.OnCancelDownloadListener() {
            @Override
            public void onCancelDownload() {
                cancelDownload();
            }
        });
        updateDialog.setOnLaterListener(new UpdateDialog.OnLaterListener() {
            @Override
            public void onLater() {
                rememberLater(info.code);
            }
        });""",
    "Updater later listener")
write(p, t)
print("Updater: home check + throttle + later memory (v1.0.59-next)")

# ---------- 2. UpdateDialog：稍后再说回调 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/dialog/UpdateDialog.java")
t = read(p)
t = _rep59(t, "    private OnCancelDownloadListener onCancelDownloadListener;",
"""    private OnCancelDownloadListener onCancelDownloadListener;
    private OnLaterListener onLaterListener;""",
    "UpdateDialog later field")
t = _rep59(t, """                } else {
                    dismiss();
                }
            }
        });
    }""",
"""                } else {
                    if (onLaterListener != null) onLaterListener.onLater();
                    dismiss();
                }
            }
        });
    }""",
    "UpdateDialog cancel later")
t = _rep59(t, """        } else {
            dismiss();
        }
    }

    public void setVersion(String version) {""",
"""        } else {
            if (onLaterListener != null) onLaterListener.onLater();
            dismiss();
        }
    }

    public void setVersion(String version) {""",
    "UpdateDialog back later")
t = _rep59(t, """    public interface OnCancelDownloadListener {
        void onCancelDownload();
    }""",
"""    public interface OnCancelDownloadListener {
        void onCancelDownload();
    }

    public interface OnLaterListener {
        void onLater();
    }

    public void setOnLaterListener(OnLaterListener listener) {
        this.onLaterListener = listener;
    }""",
    "UpdateDialog later interface")
write(p, t)
print("UpdateDialog: later callback (v1.0.59-next)")

# ---------- 3. HomeActivity.onResume：回首页检查 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java")
t = read(p)
t = _rep59(t,
    "        try { com.github.tvbox.osc.Updater.showPendingIfAny(this); } catch (Throwable ignored) {}",
    "        try { com.github.tvbox.osc.Updater.checkOnHome(this); } catch (Throwable ignored) {}",
    "HomeActivity onResume checkOnHome")
write(p, t)
print("HomeActivity: checkOnHome on resume (v1.0.59-next)")

# ---------- 4. App 启动检查：top 为空有限重试 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/base/App.java")
t = read(p)
t = _rep59(t, "    private final Handler handler;",
"""    private final Handler handler;
    private int autoCheckRetries = 0;""",
    "App autoCheckRetries field")
t = _rep59(t, """            Activity top = AppManager.getInstance().currentActivity();
            if (top == null) return;
            new Updater().check(top, true);""",
"""            Activity top = AppManager.getInstance().currentActivity();
            if (top == null) {
                // HMTV v1.0.59: 启动 2 秒时 top 可能还没就绪，此前直接
                // return 且永不重试，是「不弹」主因之一。有限重试兜底，
                // 回首页 checkOnHome 再兜一层。
                if (autoCheckRetries < 5) {
                    autoCheckRetries++;
                    handler.postDelayed(this::autoCheckUpdate, 2000);
                }
                return;
            }
            new Updater().check(top, true);""",
    "App autoCheckUpdate retry")
write(p, t)
print("App: autoCheckUpdate retry (v1.0.59-next)")

# ---------- 5. SettingActivity 版本行：点按立即手动检查 ----------
p = pathlib.Path("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java")
t = read(p)
t = _rep59(t,
    '        android.widget.LinearLayout versionRow57 = addSettingRow(root, "版本", "纯直播版", getVersionText());',
    '        android.widget.LinearLayout versionRow57 = addSettingRow(root, "版本", "纯直播版", getVersionText());\n'
    '        // HMTV v1.0.59: 版本行点按立即手动检查更新并反馈（此前只有 Toast）。\n'
    '        versionRow57.setOnClickListener(new android.view.View.OnClickListener() {\n'
    '            @Override\n'
    '            public void onClick(android.view.View v) {\n'
    '                try { new com.github.tvbox.osc.Updater().check(SettingActivity.this, false); }\n'
    '                catch (Throwable ignored) {}\n'
    '            }\n'
    '        });',
    "SettingActivity version row manual check")
write(p, t)
print("SettingActivity: version row manual update check (v1.0.59-next)")

# 收尾断言
for _path59, _needles59 in [
    ("app/src/main/java/com/github/tvbox/osc/Updater.java",
     ["checkOnHome", "SILENT_THROTTLE_MS", "isLaterSuppressed", "rememberLater", "checkingAny"]),
    ("app/src/main/java/com/github/tvbox/osc/ui/dialog/UpdateDialog.java",
     ["OnLaterListener", "setOnLaterListener"]),
    ("app/src/main/java/com/github/tvbox/osc/ui/activity/HomeActivity.java",
     ["Updater.checkOnHome"]),
    ("app/src/main/java/com/github/tvbox/osc/base/App.java",
     ["autoCheckRetries"]),
    ("app/src/main/java/com/github/tvbox/osc/ui/activity/SettingActivity.java",
     ["Updater().check(SettingActivity.this, false)"]),
]:
    _t59 = pathlib.Path(_path59).read_text()
    for _needle59 in _needles59:
        assert _needle59 in _t59, "v1.0.59-next: " + _path59 + " missing " + _needle59
print("v1.0.59-next patch OK")
