# 杰的 IPA 专属源

把杰常用、来源为 GitHub 的 IPA 聚合成一个 AltStore 格式软件源，在 LCSign 里添加一次，以后打开软件源就能看到哪个 App 有新版，点一下下载、用自己的证书签名覆盖更新，不用再逐个去 GitHub 主页下包。

## 源地址

主地址（优先用这个，直连 GitHub）：

```
https://raw.githubusercontent.com/lhjtbk27-star/jie-ipa-source/main/apps.json
```

备选镜像（直连刷不出来时再用）：

```
https://gh-proxy.com/https://raw.githubusercontent.com/lhjtbk27-star/jie-ipa-source/main/apps.json
```

镜像是第三方代理，理论上能看到并篡改源文件内容，只作备选；能直连就不要用镜像。无论走哪条，IPA 本体都从各项目官方 GitHub Release 下载。

## 在 LCSign 里添加

1. 打开 LCSign →「软件源」→ 右上角「+」。
2. 粘贴上面的主地址，确认添加。
3. 添加后源里应显示 13 个应用。以后有新版，软件源列表和应用详情里会显示更新，点更新后用平时那张证书签名安装即可。
4. 签名时保持原 Bundle ID，不要改名改包名；GestaltX、Erosion-CN、Samae、微信玻璃开关、RedGlass 这类要保留 App Groups 设置，这样才是覆盖更新、数据不丢。
5. 爱啪思道作者特别提醒：签名时不要修改 Bundle ID。

源只提供下载地址和版本信息，**签名仍然用杰自己的证书，在 LCSign 本地完成**，证书文件不需要给任何人、不会上传到这个仓库。本仓库是公开的，所以这份 App 清单也是公开的，里面没有个人信息和证书。

## 收录清单（2027-01-01 首次同步核对）

| App | 仓库 | 最新版本 | Bundle ID |
|---|---|---|---|
| GestaltX | huami1314/GestaltX | 1.2.4 | com.huami.gestultx |
| Facet | huami1314/Facet | 0.4.12 | com.huami.facet |
| Erosion-CN | Kianuni/Erosion-CN | 1.0.19 | com.jbdotparty.Erosion |
| 微信实验室 | huami1314/WCLab | 2.0.6 | com.huami.wclab |
| 微信玻璃开关 | PIE-xu/WCDuoGlass | 1.0.2 | com.example.wcduoglass |
| 液态玻璃助手 | zhosix/LiquidGlassHelper | 1.0.6 | com.zhosix.glass |
| 直板也要玻璃 | VincentGan260/GlassForSlabs | 2.3 | com.vct.glassforslabs |
| RedGlass | anothermio-pixel/RedGlassSwitch-build-116 | 1.16（Release v1.1.4） | dev.redglass.switch |
| Samae | Mikasa-san/Samae | 3.9.3 | com.hitori.samae |
| 爱啪思道 | Lakr233/Asspp | 4.2.0（Release 4.2.2，仓库已归档） | wiki.qaq.Asspp |
| iPadn | mengangs/ipadn | 2.3.5（公开版最新，新版走爱发电） | app.local.iPadn |
| 大玻璃 | lhjtbk27-star/glasslight | 0.5.0 | com.glasslight.app |
| Iris | lhjtbk27-star/iris | 0.1.0 | com.iris.app |

版本、Bundle ID、体积都由同步脚本下载官方 IPA 后读包内 Info.plist 得到，不是抄 Release 标题。Facet、微信实验室只收 .ipa，不收巨魔 .tipa；iPadn 收完整包，不收 lite 包。Erosion-CN 本来就有官方源，聚合源里也收了，验证聚合源好用之后可以删掉官方源、只留这一条。

两个已知的小毛病（是上游包的问题，不是源的问题）：爱啪思道 Release 写 4.2.2、包内版本却是 4.2.0；Iris 包内版本一直是 0.1.0。这两个 LCSign 可能不提示更新，需要时在源里手动点安装覆盖。

## 没收录的和原因

- 玻璃助手（ssdsl0126/GlassAssistant）：仓库没有 GitHub Release，README 明说不提供 IPA 下载，没法自动同步。作者以后发 Release 了再加。
- 轻松签、LCSign：签名工具本身不进源。LCSign 有应用内更新，点它自己的更新即可。
- SideInstaller：作者明确警告只能从官网安装、不要从任何软件源安装，所以不收。
- hotd0g（lostfnm/hotd0g）：没有 Release，是漏洞演示工程，不收。

## 自动同步怎么跑

GitHub Actions 每 6 小时（UTC 0:17 / 6:17 / 12:17 / 18:17）跑一次 `sync.py`，也可以在仓库 Actions 页手动 Run workflow。脚本逐个仓库查最新正式版 Release（没有正式版 IPA 时才用 prerelease），下载 IPA 读真实版本和 Bundle ID、提取图标，生成 `apps.json`，有变化才提交。某个仓库临时拉取失败时，保留它在源里的旧条目，不会把 App 弄丢。

## 怎么加新 App

在 `config.json` 的 `apps` 里加一条：`slug`（英文短名）、`name`（中文名）、`repo`（owner/repo）、`subtitle`、`description`、`tintColor`、`assetRegex`（匹配 Release 里 .ipa 资产名的正则，只匹配要装的那个包，排除 .tipa 和源码包）。提交后等下一次同步，或手动 Run workflow。加之前先确认仓库是作者官方仓库、Release 里有 .ipa。
