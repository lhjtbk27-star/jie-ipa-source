#!/usr/bin/env python3
"""同步杰的 IPA 专属源：查各仓库最新 Release，生成 AltStore 格式 apps.json。

仅用 Python 标准库。下载地址只接受 github.com 的 Release 资产直链；
某个 App 拉取失败时保留旧 apps.json 里它的条目，绝不静默删 App。
"""
import io
import json
import os
import plistlib
import re
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "config.json"
OUTPUT = ROOT / "apps.json"
ICONS = ROOT / "icons"
UA = "jie-ipa-source-sync/1.0"


def http_get(url, accept="application/vnd.github+json"):
    headers = {"User-Agent": UA, "Accept": accept}
    token = os.environ.get("GITHUB_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read()


def pick_release(repo, asset_re):
    """优先正式版；正式版没有匹配 IPA 时才用 prerelease。返回 (release, asset, is_pre)。"""
    data = json.loads(http_get(f"https://api.github.com/repos/{repo}/releases?per_page=15"))
    releases = [r for r in data if not r.get("draft")]
    releases.sort(key=lambda r: r.get("published_at") or "", reverse=True)
    for allow_pre in (False, True):
        for rel in releases:
            if rel.get("prerelease") and not allow_pre:
                continue
            for asset in rel.get("assets", []):
                name = asset["name"]
                if name.lower().endswith(".tipa"):
                    continue
                if asset_re.search(name):
                    return rel, asset, bool(rel.get("prerelease"))
    raise RuntimeError(f"{repo} 最近 15 个 Release 里没有匹配 {asset_re.pattern} 的 .ipa 资产")


def inspect_ipa(url):
    """下载 IPA，读 Info.plist，提取最大 AppIcon。返回 (plist dict, icon bytes|None)。"""
    raw = http_get(url, accept="application/octet-stream")
    zf = zipfile.ZipFile(io.BytesIO(raw))
    names = zf.namelist()
    plists = [n for n in names if re.fullmatch(r"Payload/[^/]+\.app/Info\.plist", n)]
    if not plists:
        raise RuntimeError("IPA 里找不到 Payload/*.app/Info.plist")
    info = plistlib.loads(zf.read(plists[0]))
    app_dir = plists[0].rsplit("/", 1)[0] + "/"
    icons = []
    for n in names:
        if not n.startswith(app_dir):
            continue
        rest = n[len(app_dir):]
        if "/" in rest:
            continue
        low = rest.lower()
        if low.endswith(".png") and ("appicon" in low or low.startswith("icon")):
            icons.append((zf.getinfo(n).file_size, n))
    icon = zf.read(max(icons)[1]) if icons else None
    return info, icon


def build_entry(cfg, src, notes):
    repo = cfg["repo"]
    owner = repo.split("/")[0]
    asset_re = re.compile(cfg["assetRegex"])
    rel, asset, is_pre = pick_release(repo, asset_re)
    url = asset["browser_download_url"]
    if not re.fullmatch(r"https://github\.com/[^/]+/[^/]+/releases/download/.+", url):
        raise RuntimeError(f"下载地址不是 github.com Release 直链，拒绝收录：{url}")
    info, icon = inspect_ipa(url)
    bundle = info.get("CFBundleIdentifier")
    version = str(info.get("CFBundleShortVersionString") or "").strip()
    build = str(info.get("CFBundleVersion") or "").strip()
    min_os = str(info.get("MinimumOSVersion") or "").strip()
    if not bundle or not version:
        raise RuntimeError(f"IPA Info.plist 缺 bundleIdentifier 或版本号（bundle={bundle}, version={version}）")
    if is_pre:
        notes.append(f"{cfg['name']}：无正式版 IPA，使用 prerelease {rel['tag_name']}")
    ICONS.mkdir(exist_ok=True)
    if icon:
        (ICONS / f"{cfg['slug']}.png").write_bytes(icon)
        icon_url = f"{src['rawBase']}/icons/{cfg['slug']}.png"
    elif cfg.get("iconURL"):
        icon_url = cfg["iconURL"]
        notes.append(f"{cfg['name']}：IPA 内没提取到 AppIcon，用 config 的 iconURL")
    else:
        icon_url = f"https://github.com/{owner}.png?size=256"
        notes.append(f"{cfg['name']}：IPA 内没提取到 AppIcon，用仓库 owner 头像兜底")
    body = (rel.get("body") or "").strip()
    desc = body[:2000] if body else cfg["description"]
    date = rel.get("published_at") or ""
    version_obj = {
        "version": version,
        "buildVersion": build,
        "date": date,
        "localizedDescription": desc,
        "downloadURL": url,
        "size": asset["size"],
    }
    if min_os:
        version_obj["minOSVersion"] = min_os
    entry = {
        "name": cfg["name"],
        "bundleIdentifier": bundle,
        "developerName": owner,
        "subtitle": cfg["subtitle"],
        "localizedDescription": cfg["description"],
        "iconURL": icon_url,
        "tintColor": cfg.get("tintColor", src["tintColor"]),
        "category": cfg.get("category", "utilities"),
        "versions": [version_obj],
        # LCSign / 轻松签等工具读的旧字段，与 versions[0] 保持一致
        "version": version,
        "versionDate": date,
        "versionDescription": desc,
        "downloadURL": url,
        "size": asset["size"],
    }
    row = {
        "name": cfg["name"], "repo": repo, "tag": rel["tag_name"],
        "version": version, "build": build, "bundle": bundle,
        "size": asset["size"], "date": date, "url": url, "prerelease": is_pre,
    }
    return entry, row


def main():
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    src = config["source"]
    old = {}
    if OUTPUT.exists():
        try:
            for app in json.loads(OUTPUT.read_text(encoding="utf-8")).get("apps", []):
                old[app.get("name")] = app
        except Exception:
            old = {}
    apps, rows, errors, notes = [], [], [], []
    for cfg in config["apps"]:
        if not cfg.get("enabled", True):
            notes.append(f"{cfg['name']}：已排除（{cfg.get('excludeReason', 'config 里禁用')}）")
            continue
        try:
            entry, row = build_entry(cfg, src, notes)
            apps.append(entry)
            rows.append(row)
            print(f"OK   {row['name']} {row['version']} ({row['build']}) {row['bundle']} {row['size']}B {row['tag']}")
        except Exception as e:
            errors.append(f"{cfg['name']}（{cfg['repo']}）：{e}")
            if cfg["name"] in old:
                apps.append(old[cfg["name"]])
                print(f"KEEP {cfg['name']} 拉取失败，保留旧条目：{e}")
            else:
                print(f"FAIL {cfg['name']} 拉取失败且无旧条目：{e}")
    if not apps:
        print("全部失败，不覆盖现有 apps.json", file=sys.stderr)
        return 1
    # 输出前校验
    seen = set()
    for app in apps:
        for key in ("name", "bundleIdentifier", "iconURL", "versions", "downloadURL", "size"):
            if not app.get(key):
                print(f"校验失败：{app.get('name')} 缺 {key}", file=sys.stderr)
                return 1
        if app["bundleIdentifier"] in seen:
            print(f"校验失败：bundleIdentifier 重复 {app['bundleIdentifier']}", file=sys.stderr)
            return 1
        seen.add(app["bundleIdentifier"])
        if not app["downloadURL"].startswith("https://github.com/"):
            print(f"校验失败：{app['name']} 下载地址不在 github.com", file=sys.stderr)
            return 1
    out = {
        "name": src["name"],
        "identifier": src["identifier"],
        "subtitle": src["subtitle"],
        "description": src["description"],
        "iconURL": f"{src['rawBase']}/{src['iconPath']}",
        "sourceicon": f"{src['rawBase']}/{src['iconPath']}",
        "tintColor": src["tintColor"],
        "sourceURL": f"{src['rawBase']}/apps.json",
        "website": src["website"],
        "apps": apps,
        "news": [],
    }
    text = json.dumps(out, ensure_ascii=False, indent=2) + "\n"
    json.loads(text)  # 自检可解析
    OUTPUT.write_text(text, encoding="utf-8")
    print(f"\napps.json 已生成：{len(apps)} 个 App")
    for n in notes:
        print(f"NOTE {n}")
    for e in errors:
        print(f"ERROR {e}")
    # 核对表（Markdown）
    print("\n| App | 仓库 | Tag | 版本 (build) | Bundle ID | 体积 |")
    print("|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['name']} | {r['repo']} | {r['tag']} | {r['version']} ({r['build']}) | {r['bundle']} | {r['size']/1048576:.2f} MB |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
