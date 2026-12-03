# TVBox 港澳台直播 - 只做直播，不做点播

## 文件
- `output/hk-mo.m3u` - 港澳 18 个台，2026-12-03 curl 实测 44/72 通过后筛选，每台最多 2 源
- `output/tw.m3u` - 台湾：1 条实测 HD（TVBS-Asia 1080p）+ 63 条 billy21 pili 直连（我这边测不到，需真机测）+ 注释里的 YouTube 桥说明
- `output/hk-mo-tw.m3u` - 上面两个合并
- `tvbox-config.json` - TVBoxOS 配置：sites 为空，只有 lives 三条，分别指向上面的 m3u
- `scripts/build_hkmo.py` - 港澳重建脚本；台湾部分见下
- `.github/workflows/update.yml` - 每天 02:00 / 14:00 UTC 自动重跑、提交

## TVBoxOS 里改哪里
`app/src/main/java/com/github/tvbox/osc/ui/activity/ConfigManageActivity.java`
`BUILTIN_CONFIGS` 三行改成你自己的配置地址，点“使用内置配置地址”一键导入。
构建：`./gradlew :app:assembleArm64GenericNormalDebug`，产物在 `app/build/outputs/apk/arm64GenericNormal/debug/`

## 台湾为什么难
台湾新闻台官方直播基本在 YouTube（TVBS、三立、东森、台视、民视、镜新闻），TVBox 不能直接播 youtube.com/watch。
直连 HLS 只有两家大户：pili-live-hdl.qhmywl.com（billy21）和 seb.sason.top（Jack4223/iptv-org）。
我这边 66 条台湾核心源 curl 测完只有 1 条通过（TVBS-Asia 1080p），其余 65 条基本都是 pili/seb 返回 empty reply —— 是这台虚拟机的出口代理问题还是源本身挂了，我分不出来，所以没敢直接判死刑，留在 tw.m3u 里让你在电视/盒子上实测。

## 台湾真正靠谱的解法：YouTube 桥（qist/livetv）
在有 Docker 的电脑/服务器上跑一行，生成一个 m3u 给 TVBox：
```
docker run -d --name youtube --restart=always -p9000:9000 -v /mnt/data/livetv:/root/data ghcr.io/qist/livetv:latest
```
打开 http://服务器IP:9000，加频道（YouTube 视频 ID，ChiSheng9 里实测过的）：
TVBS新闻 m_dhMSvUCIc / 三立新闻 yeYC0mbSIOo / 东森新闻 V1p33hqPrUk / 台视新闻 _jGfRvkO_F8 / 民视新闻 ylYJSBUgaMA / 镜新闻 HdRIIJpMzZI
加完用 `http://服务器IP:9000/lives.m3u` 当 TVBox 的第三条 lives。YouTube 的 m3u8 链接几小时过期，livetv 会自动刷新，所以不要把 googlevideo 链接硬抄进 m3u。

## 自动更新怎么保证
1. 播放层：每台 2 源，TVBox 主源播不了会自动切备用源。
2. 仓库层：Actions 每天跑两次，重拉上游、重测、死的丢掉、新的补上，提交回 output/，TVBox 下次打开拉到的就是新文件，不用重新打包 APK。
3. APP 层：TVBoxOS 每次启动调 GitHub Releases API 检查新版，有新 Release 才弹更新。

## 诚实说明（2026-12-03 实测）
- 港澳：72 条 curl 测，44 通过，28 失败。失败里包括 RTHK32/33/34/35 官方 akamaized（403）、HOY 官方 hoy.tv（疑似地域限制）、TDM live3（我这边 0 字节），但这些台都有 jdshipin / 163189 / i-cable 的备用源通过，所以台还在。
- 有线新闻、無綫新闻、明珠、港台31/32 等几条“res=none”的，是 media playlist 没带分辨率，ffprobe 抽查过其中 5 条是 720p/1080p，其余没逐条 ffprobe，标为“播放列表通、分辨率未逐条证实”。
- 台湾：除 TVBS-Asia 外没有第二条在我这边证实 HD 的直连源。不要把 tw.m3u 当成“已验证 HD 清单”用，先在真机上测 pili 那 63 条。
