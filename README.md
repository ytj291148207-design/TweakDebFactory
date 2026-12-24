# Deb 工厂 · TweakDebFactory

丢一个源码 zip，云端吐两个越狱插件 deb：**rootless** + **roothide**（arm64 + arm64e，LLVM 24，arm64e PAC 正常）。

🌐 网站（立即可用）：**https://htmlpreview.github.io/?https://github.com/ytj291148207-design/TweakDebFactory/blob/main/docs/index.html**

🌐 网站（开启 GitHub Pages 后更顺眼）：https://ytj291148207-design.github.io/TweakDebFactory/
> 开启方法：仓库 Settings → Pages → Branch 选 `main`、目录选 `/docs` → Save。

产物下载页：https://github.com/ytj291148207-design/TweakDebFactory/releases/tag/factory-latest

索引 JSON：https://raw.githubusercontent.com/ytj291148207-design/TweakDebFactory/main/debs/index.json

## 怎么用

### 1. 网页丢 zip（推荐）

1. 打开网站，填一次 GitHub 令牌（fine-grained token，勾 **Contents: Read and write** + **Actions: Read and write**，仓库选 `TweakDebFactory`）。
2. 把源码 zip 拖进去（或填 zip 直链 / git 仓库地址）。
3. 等 10 分钟左右，页面直接给两个下载按钮，点一下用 Sileo / Filza 打开安装。

### 2. 直接把 zip 提交进 `drop/`

在 GitHub 网页上 Add file → Upload files，把 zip 放进 `drop/` 提交，Actions 自动跑完。产物会出现在 `factory-latest` 发布页和 `debs/index.json`。

### 3. 命令行 / 聊天

```bash
python3 debfactory.py build 源码.zip            # 上传 → 编译 → 下载 deb 到本地
python3 debfactory.py build /path/to/源码目录    # 自动打 zip
python3 debfactory.py build https://github.com/you/tweak
python3 debfactory.py serve                     # 本机网页版（默认 8787 端口）
```

需要环境变量 `GITHUB_TOKEN`（同上的 fine-grained token）。

## 对源码的要求

- Theos 工程：同时有 `control` 和 `Makefile`，zip 里随便套几层文件夹都能找到。
- 常规 tweak / prefs bundle / CC bundle / 普通 dylib 工程都可以。
- 依赖 `layout/DEBIAN/preinst` 等脚本的工程，打包前自动 `chmod 0755`。
- 版本号读 `control` 的 `Version`，改版本号只需要改 `control`。

## 产物命名

- `<Package>-<Version>-rootless.deb`
- `<Package>-<Version>-roothide.deb`（Version 会带 `+roothide.x` 或保持原样，以 Theos 输出为准）

同时保留 GitHub Actions artifact 一份（Artifacts 里，需要登录下载）。

## 工作原理

`build-deb.yml`：
1. 取源码（drop zip / zip URL / git clone）。
2. 安装 LLVM 24（clang-24 + lld-24，arm64e 会生成带 PAC 的 ObjC isa）、两份 Theos（官方版打 rootless，roothide 分支打 roothide）、iPhoneOS 16.5 SDK。
3. `make package FINALPACKAGE=1 THEOS_PACKAGE_SCHEME=rootless|roothide`，编译器/链接器走 `tools/` 里的 LLVM 24 包装脚本。
4. `gh release upload factory-latest` 覆盖上传同名产物 + 更新 `debs/index.json`。
5. 清理 `drop/` 里的 zip。

## 注意

- 仅适用于公开仓库（网站用 raw 链接读 `debs/index.json`）。
- GitHub Actions 免费额度：公开仓库不限时长（约 10~15 分钟/次）。
- 编译在云端，敏感源码请自行评估是否要公开。
