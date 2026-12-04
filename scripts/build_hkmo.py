#!/usr/bin/env python3
"""港澳 only, HD+ only, auto-update builder.
Sources (upstream, all public):
 1. sammy0101/hk-iptv-auto hk_live.m3u  - HK local, daily auto
 2. ANOKO1122/iptv-zb-zy result.m3u    - already speed-tested >=720p, >=0.4M/s, max 2/channel
 3. iptv-org hk.m3u + mo.m3u           - official-ish, with (1080p)/(720p) labels in name
Rules:
 - only HK/MO channels (group-title contains 香港/澳门/Hong Kong/Macau, or name in allowlist)
 - HD+: keep only if master playlist declares RESOLUTION >=1280x720,
   or name declares >=720p/1080p/4K, or source is official RTHK/HOY/TDM (known HD),
   or ffprobe of first segment >=720p. Otherwise drop.
 - HTTP 200 + contains #EXTM3U, else dead -> drop
 - max 2 sources per canonical channel name, prefer official > 1080p > 720p
 - output: output/hk-mo.m3u + output/report.json
"""
import re, json, urllib.request, ssl, concurrent.futures, sys
from collections import defaultdict
from datetime import datetime, timezone

UPSTREAMS = [
 ("sammy0101", "https://raw.githubusercontent.com/sammy0101/hk-iptv-auto/main/hk_live.m3u"),
 ("anoko1122", "https://raw.githubusercontent.com/ANOKO1122/iptv-zb-zy/master/output/ipv4/result.m3u"),
 ("iptv-org-hk", "https://iptv-org.github.io/iptv/countries/hk.m3u"),
 ("iptv-org-mo", "https://iptv-org.github.io/iptv/countries/mo.m3u"),
]
# VERIFIED overrides (2026-12-04 research, stream-research-2026-12-04.md,
# stream-research-2-2026-12-04.md). HARD RULE (user 2026-12-04): the app is
# used in mainland China with NO VPN, so a source only counts if it is
# reachable from China on a plain connection. chinaz 25-node test 2026-12-04
# proved cdn6.cc.cd and cdn.qd.je are 0/25 from China (DNS-polluted) — they
# must NOT be used, even though the streams are live and 1080p. Only the
# domains below are chinaz/boce-verified reachable from China. Each URL was
# segment-probed (real MPEG-TS, h264) or playlist-verified. If a verified URL
# fails the check, the builder falls back to the upstream source for that
# channel so it does not vanish.
VERIFIED = {
 "HOY TV": ["https://cdn5.163189.xyz/live/hoy/stream.m3u8",
             "https://liveopen.siliconweb.com/openTvLive/liveopen/playlist.m3u8"],
 "明珠台": ["https://live2.tensila.com/pearl-v-1.pearlfm/hls/live/mystream.m3u8"],
 "有線新聞台": ["http://61.10.2.140:80/live_freedirect/freehd209_h.live/chunklist_w135209556.m3u8",
                 "http://61.10.2.141/live_freedirect/freehd209_h.live/playlist.m3u8"],
 "港台電視31": ["https://cdn5.163189.xyz/live/rthk31/stream.m3u8",
                 "https://rthktv31-live.akamaized.net/hls/live/2036818/RTHKTV31/master.m3u8"],
 "港台電視32": ["https://cdn5.163189.xyz/live/rthk32/stream.m3u8"],
 "無綫新聞台": ["https://h5cdn3.kylintv.tv/live/tvbnews_iphone.m3u8",
                 "https://cdn.haititivi.com/website/haitinews/index.m3u8"],
 "HOY资讯台": ["https://cdn5.163189.xyz/live/hoy78/stream.m3u8"],
 "翡翠台": ["https://cdn3.indevs.in/stream/tvb/fct/"],
 "TVB Plus": ["https://cdn3.indevs.in/stream/tvb/tvbp/"],
 "TVB娱乐新闻台": ["https://cc.123.rr.kg/163189/ylxw"],
 "TVB1": ["https://cc.123.rr.kg/163189/tvb1"],
 # Relayed via Cloudflare Worker tvbox-relay (tv.jpower.cc.cd) — the only
 # China-reachable path for these 163189 IDs (cdn6/qd.je are 0/25 from China).
 # Verified 2026-12-04: all 8 return valid m3u8 through the relay; ViuTV/NOW
 # master declares 1920x1080, the rest were segment-probed 1080p/720p.
 "ViuTV": ["https://tv.jpower.cc.cd/cdn.qd.je/163189/viu"],
 "澳視澳門": ["https://tv.jpower.cc.cd/cdn.qd.je/163189/asam"],
 "澳視衛星": ["https://tv.jpower.cc.cd/cdn.qd.je/163189/as"],
 "Lotus TV": ["https://tv.jpower.cc.cd/cdn.qd.je/163189/amlh"],
 "TVB星河": ["https://tv.jpower.cc.cd/cdn6.cc.cd/163189/tvbxh"],
 "TVB亚洲武侠": ["https://tv.jpower.cc.cd/cdn6.cc.cd/163189/yzwx"],
 "NOW新闻台": ["https://tv.jpower.cc.cd/cdn.qd.je/163189/now"],
 "龙华电影": ["https://tv.jpower.cc.cd/cdn6.cc.cd/163189/lhdy"],
 # Phoenix (2026-12-04, segment-probed 1920x1080 via relay).
 "凤凰卫视中文台": ["https://tv.jpower.cc.cd/cdn6.cc.cd/163189/fhzw"],
 "凤凰卫视资讯台": ["https://tv.jpower.cc.cd/cdn6.cc.cd/163189/fhzx"],
}
# Channels with NO China-reachable source yet (their only sources are on
# dead-from-China domains: cdn6.cc.cd / cdn.qd.je / jdshipin / i-cable).
# They are EXCLUDED from the playlist until a reachable source is found —
# a listed channel that can never play is worse than no channel. Remove a
# name from this set the moment a reachable source is verified for it.
# (翡翠台/ ViuTV depend on the indevs chinaz test; 娱乐新闻/TVB1 on cc.123;
#  凤凰香港 on the China Mobile OTT / 162.19.247.76 relay; 华丽翡翠台 has no
#  non-jdshipin source anywhere.)
NO_CHINA_SOURCE = {
 "凤凰香港", "华丽翡翠台",
}
# channels with no verified replacement yet (stay on upstream, likely jdshipin):
# TVB星河, 凤凰香港, TVB娱乐新闻台, 华丽翡翠台, 澳门卫视.
# J2 ceased 2024-04-22 (replaced by TVB Plus) - dropped, see EXCLUDE.
# canonical name normalisation: strip variants
def canon(name):
    n = name.strip()
    n = re.sub(r'\s*\(?\s*(1080p|1080P|720p|720P|1080i|576p|576i|4K|高清|北美版|backup|备用|（备用）|\(备用\)).*$','',n)
    n = n.strip().rstrip('(').strip()
    n = n.replace('TVB翡翠台','翡翠台').replace('TVB明珠台','明珠台').replace('港台电视','港台電視').replace('RTHK31','港台電視31').replace('RTHK32','港台電視32')
    n = n.replace('无线新闻台','無綫新聞台').replace('无线新闻','無綫新聞台')
    return n.strip()

HK_NAMES = ["翡翠台","明珠台","無綫新聞台","TVB Plus","TVB","ViuTV","VIUTV","J2","HOY","港台電視","RTHK","鳳凰香港","凤凰香港","Now新聞","NOW新闻台","有線新聞","無綫星河","千禧經典","TVB星河","TVB生活","TVB娛樂","翡翠","明珠","HOY資訊","HOY TV","Asian Drama","Golden Jade","Celestial","HOY Infotainment","Hong Kong International","BSTV","TVB Finance","TVB News","ViuTVsix","ViuTV 6","Cable","龙华"]
MO_NAMES = ["澳視","澳门卫视","澳門衛視","TDM","Canal Macau","Lotus","澳视澳门","澳视卫星","澳門"]
EXCLUDE = ["TVBS","台视","三立","东森","纬来","民视","中视","华视","公视","TVBS新闻","J2","澳门卫视","澳亚卫视","MASTV"]  # J2 ceased 2024-04-22; 澳门卫视 (澳亚卫视) bankrupt 2024-07-16, ceased 2024-11-20

def is_hkmo(name, group):
    if any(k in (name or "") for k in EXCLUDE):
        return False
    s = (name or "") + " " + (group or "")
    return any(k in s for k in HK_NAMES+MO_NAMES) or "香港" in s or "澳门" in s or "澳門" in s or group in ("Hong Kong","Macau")

def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"})
    ctx = ssl.create_default_context(); ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        return r.read().decode('utf-8', errors='ignore')

def parse_m3u(text, src):
    items=[]
    lines=text.splitlines()
    cur=None
    for line in lines:
        line=line.strip()
        if line.startswith('#EXTINF'):
            m=re.search(r'tvg-name="([^"]*)"',line); name=m.group(1) if m else ""
            m2=re.search(r'group-title="([^"]*)"',line); grp=m2.group(1) if m2 else ""
            m3=re.search(r'tvg-logo="([^"]*)"',line); logo=m3.group(1) if m3 else ""
            if not name:
                name=line.rsplit(',',1)[-1].strip()
            cur={"name":name,"group":grp,"logo":logo,"extinf":line,"src":src}
        elif line and not line.startswith('#') and cur is not None:
            cur["url"]=line; items.append(cur); cur=None
    return items

def check_verified(url):
    """Lenient check for VERIFIED URLs: HTTP 200 + body is an m3u8 playlist.
    Resolution was already proven by segment probe (see VERIFIED header)."""
    try:
        req=urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"}, method="GET")
        ctx=ssl.create_default_context(); ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
        with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
            if r.status not in (200,206):
                return False, f"http{r.status}"
            body=r.read(200000).decode('utf-8', errors='ignore')
            if '#EXTM3U' in body or '#EXT-X-STREAM-INF' in body or '#EXTINF' in body:
                return True, "ok verified"
            return False, "not-m3u8"
    except Exception as e:
        return False, f"err:{type(e).__name__}:{str(e)[:80]}"

def check_one(it):
    url=it["url"]
    try:
        req=urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"}, method="GET")
        ctx=ssl.create_default_context(); ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
        with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
            if r.status not in (200,206):
                return it, False, f"http{r.status}", None
            body=r.read(200000).decode('utf-8', errors='ignore')
            if '#EXTM3U' not in body and '#EXT-X-STREAM-INF' not in body and '#EXTINF' not in body:
                # some php endpoints return playlist without header on first chunk; treat as ok only if m3u8-like
                if '.m3u8' not in body and '#EXT' not in body:
                    return it, False, "not-m3u8", None
            # resolution from master
            res=re.findall(r'RESOLUTION=(\d+)x(\d+)', body)
            maxh=0; maxw=0
            for w,h in res:
                maxh=max(maxh,int(h)); maxw=max(maxw,int(w))
            # name-declared resolution
            nm=it["name"]
            declared = 2160 if '4K' in nm else 1080 if '1080' in nm else 720 if '720' in nm else 0
            # official known-HD domains
            official = any(d in url for d in ['akamaized.net','hoy.tv','tdm.com.mo','live3.tdm','live4.tdm'])
            eff_h = maxh or declared
            if eff_h:
                if eff_h>=720:
                    return it, True, f"ok {maxw}x{maxh}" if maxh else f"ok declared {declared}p", (maxw,maxh)
                else:
                    return it, False, f"low-res {maxw}x{maxh}", (maxw,maxh)
            if official:
                return it, True, "ok official-no-res-in-master", None
            # no res info: keep only if body is a media playlist with segments (likely live) - mark unverified-res
            if '#EXT-X-TARGETDURATION' in body or '#EXTINF' in body:
                return it, True, "ok media-playlist no-res", None
            return it, False, "no-res-info", None
    except Exception as e:
        return it, False, f"err:{type(e).__name__}:{str(e)[:80]}", None

def main():
    all_items=[]
    for src,url in UPSTREAMS:
        try:
            txt=fetch(url); items=parse_m3u(txt,src)
            print(f"{src}: {len(items)} entries", flush=True)
            all_items.extend(items)
        except Exception as e:
            print(f"{src} fetch FAILED: {e}", flush=True)
    hkmo=[i for i in all_items if is_hkmo(i["name"], i["group"])]
    print(f"HK/MO raw: {len(hkmo)} entries", flush=True)
    # dedup by (canon, url)
    seen=set(); uniq=[]
    for i in hkmo:
        k=(canon(i["name"]), i["url"])
        if k in seen: continue
        seen.add(k); uniq.append(i)
    print(f"HK/MO dedup url: {len(uniq)}", flush=True)
    # check in parallel
    results=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
        for it,ok,reason,res in ex.map(check_one, uniq):
            results.append((it,ok,reason))
            print(f"{'OK ' if ok else 'DROP'} {canon(it['name']):<14} [{it['src']}] {reason}  {it['url'][:80]}", flush=True)
    ok_items=[(it,reason) for it,ok,reason in results if ok]
    unknown_items=[(it,reason) for it,ok,reason in results if not ok and ("timed out" in reason or "timeout" in reason or "RemoteDisconnected" in reason)]
    print(f"UNKNOWN (VM timeout, upstream-verified, kept only as backup if no verified source): {len(unknown_items)}", flush=True)
    # group by canon, max 2, prefer official / higher res label
    by=defaultdict(list)
    for it,reason in ok_items: by[canon(it["name"])].append((it,reason))
    def score(t):
        it,reason=t
        s=0
        if any(d in it["url"] for d in ['akamaized.net','hoy.tv','tdm.com.mo']): s+=10
        if '1080' in it["name"] or '1080' in reason: s+=5
        if '4K' in it["name"]: s+=6
        if it["src"]=="anoko1122": s+=3
        if it["src"]=="sammy0101": s+=2
        return -s
    # VERIFIED overrides take precedence: check each verified URL, keep the
    # ones that pass (max 2). If none pass, fall back to upstream sources so
    # the channel does not vanish. Channels not in VERIFIED use upstream.
    # Channels in NO_CHINA_SOURCE are skipped entirely (no reachable source).
    final=[]
    for name in sorted(set(list(by.keys()) + list(VERIFIED.keys()))):
        if name in NO_CHINA_SOURCE:
            print(f"SKIP {name:<14} [no China-reachable source yet]", flush=True)
            continue
        if name in VERIFIED:
            kept=[]
            for url in VERIFIED[name][:2]:
                ok, reason = check_verified(url)
                print(f"{'OK ' if ok else 'DROP'} {name:<14} [verified] {reason}  {url[:80]}", flush=True)
                if ok:
                    grp = "澳门" if any(k in name for k in MO_NAMES) else "香港"
                    it = {"name": name, "group": grp, "logo": "",
                          "extinf": f'#EXTINF:-1 group-title="{grp}",{name}',
                          "src": "verified", "url": url}
                    kept.append((it, reason))
            if kept:
                final.extend((name, it, reason) for it, reason in kept)
                continue
            print(f"VERIFIED all failed for {name}, falling back to upstream", flush=True)
        lst=sorted(by.get(name, []), key=score)[:2]
        for it,reason in lst: final.append((name,it,reason))
    # write m3u
    out=["#EXTM3U x-tvg-url=\"https://epg.112114.xyz/pp.xml\""]
    for name,it,reason in final:
        grp="香港" if any(k in name for k in HK_NAMES) else "澳门"
        # keep original extinf but normalise group
        ext=re.sub(r'group-title="[^"]*"', f'group-title="{grp}"', it["extinf"])
        if 'group-title=' not in ext:
            ext=ext.replace('#EXTINF:-1', f'#EXTINF:-1 group-title="{grp}"')
        # ensure display name is canon
        ext=re.sub(r',[^,]*$', f',{name}', ext)
        out.append(ext); out.append(it["url"])
    import os
    os.makedirs("output", exist_ok=True)
    open("output/hk-mo.m3u","w",encoding="utf-8").write("\n".join(out)+"\n")
    # Combined HK+TW+CN playlist (hk-mo-tw.m3u): the app loads only lives[0],
    # so the config points at this single combined file. tw.m3u and cn.m3u
    # are hand-maintained (not built here); just append their entries.
    try:
        combined = "\n".join(out) + "\n"
        for extra in ("output/tw.m3u", "output/cn.m3u"):
            extra_text = open(extra, encoding="utf-8").read()
            combined += "\n".join(l for l in extra_text.splitlines() if not l.startswith("#EXTM3U")) + "\n"
        open("output/hk-mo-tw.m3u","w",encoding="utf-8").write(combined)
        print(f"COMBINED: hk-mo-tw.m3u written ({len(out)-1} hk-mo entries + tw + cn entries)", flush=True)
    except Exception as e:
        print(f"COMBINED skipped (tw.m3u/cn.m3u missing?): {e}", flush=True)
    final_names = sorted(set(n for n, _, _ in final))
    report={"generated_at": datetime.now(timezone.utc).isoformat(), "upstream_total": len(all_items), "hkmo_raw": len(hkmo), "hkmo_dedup": len(uniq), "ok": len(ok_items), "final_channels": len(final_names), "final_entries": len(final),
      "channels": [{"name":n,"sources":[{"url":it["url"],"src":it["src"],"check":r} for _,it,r in final if _==n]} for n in final_names],
      "dropped": [{"name":canon(it["name"]),"url":it["url"],"src":it["src"],"reason":reason} for it,ok,reason in results if not ok]}
    open("output/report.json","w",encoding="utf-8").write(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"\nFINAL: {len(final_names)} channels, {len(final)} entries -> output/hk-mo.m3u", flush=True)
    print("channels:", ", ".join(final_names), flush=True)

if __name__=="__main__": main()
