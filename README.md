# DDNSTO OpenWrt Package

DDNSTO 远程访问 OpenWrt 软件包，支持新版本 OpenWrt (SNAPSHOT) 的 apk 包管理器，同时兼容旧版本的 opkg。

## 特性

- ✅ 支持 OpenWrt SNAPSHOT (apk 包格式)
- ✅ 支持 OpenWrt 24.10 / 22.03 (ipk 包格式)
- ✅ 多设备索引支持
- ✅ WebDAV 文件共享
- ✅ 网络连通性检测
- ✅ 现代化 React 管理界面
- ✅ LuCI 检查更新和二进制自更新

## 支持的架构

- aarch64_generic
- arm_cortex-a9
- x86_64
- mipsel_24kc

## 安装

### OpenWrt SNAPSHOT (apk)

```bash
# 添加软件源（如果需要）
echo "https://your-repo-url/packages.tar.gz" >> /etc/apk/repositories

# 安装
apk add ddnsto luci-app-ddnsto
```

### OpenWrt 24.10 / 22.03 (opkg/ipk)

```bash
# 添加软件源（如果需要）
echo "src/gz ddnsto https://your-repo-url/packages" >> /etc/opkg/customfeeds.conf
opkg update

# 安装
opkg install ddnsto luci-app-ddnsto
```

## 配置

安装完成后，访问 LuCI 界面：

```
服务 -> DDNSTO 远程控制
```

### 基本配置

1. **Token**: 从 [DDNSTO 官网](https://www.ddnsto.com) 获取
2. **设备索引**: 多设备时设置不同索引（0-99）
3. **启用日志**: 调试时开启

### WebDAV 文件共享

1. 启用 WebDAV
2. 设置端口（默认 3033）
3. 设置用户名和密码
4. 选择已检测到的挂载目录，或手动输入已有目录的绝对路径。

`block-mount` 是可选的磁盘发现工具，不再是 LuCI 包的强制依赖。没有 `/sbin/block` 时，
页面保留 Token、启停及配置功能，磁盘建议列表为空，已保存的共享路径不变。
此修改不为客户端增加 WebDAV 能力；是否支持共享仍由客户端版本决定。

### 软件更新

LuCI 软件更新入口默认关闭，以避免大量设备同时下载造成更新洪峰。当前请使用设备上的 CLI 手动触发更新：

```bash
/usr/sbin/ddnstod update check
/usr/sbin/ddnstod update --yes
```

如需临时恢复 LuCI 更新模块，可执行：

```bash
uci set ddnsto.@ddnsto[0].update_enabled='1'
uci commit ddnsto
rm -f /tmp/luci-indexcache
```

恢复前应确认更新源已具备 CDN、缓存和限流能力。关闭入口只影响 LuCI，不影响 CLI。

更新过程会下载并校验二进制，更新后由 `procd` 重启服务；启动检查失败时会尝试使用 `.bak` 恢复旧版本。设备原有的开机自启动设置不会被修改。

默认更新源为：

```text
https://fw.koolcenter.com/binary/ddnsto/AutoUpgrade/standard
```

测试 GitHub Release 时，可临时设置 UCI 覆盖：

```bash
uci set ddnsto.@ddnsto[0].update_github_repo='linkease/ddnsto-update-test'
uci set ddnsto.@ddnsto[0].update_github_branch='main'
uci commit ddnsto
```

测试完成后删除覆盖项即可恢复正式 fw 地址：

```bash
uci delete ddnsto.@ddnsto[0].update_github_repo
uci delete ddnsto.@ddnsto[0].update_github_branch
uci commit ddnsto
```

## 编译

### LuCI 安装钩子兼容（2026-12-14）

- LuCI 包修订为 4.2.8-r4，兼容 Kwrt 25.12-SNAPSHOT 先执行并删除 `uci-defaults`、再执行 `postinst-pkg` 的顺序。
- 包内显式定义安装钩子，加载 `50_luci-ddnsto` 前检查文件是否存在，避免初始化脚本已被清理时出现 `can't open`。保留旧版 OpenWrt 的初始化流程、离线安装延迟执行与缓存清理行为。
- 回归验证：`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v`，覆盖两种执行顺序、重复执行、离线安装及初始化失败保留脚本；不替代 SDK 构建及路由器真机验收。

### LuCI 界面同步（2026-12-14）

- LuCI 包修订为 4.2.8-r3；`index.js` 由兄弟仓库 `ddnsto-openwrt-web` 的 `a102064` 执行 `pnpm build` 生成，本次构建无额外 chunk。
- 更新扫码重配置、令牌独立保存、应用启停开关、操作提示与弹窗布局，并包含请求超时和旧配置响应覆盖问题的修复。
- 保留包内 Lua 控制器、入口模板、CSRF、诊断及更新开关逻辑；核心客户端版本不变。
- 本次仅同步包目录，未构建或发布 IPK/APK，尚未完成路由器真机验收。

### LuCI 可选磁盘发现（2026-12-10）

LuCI 包修订为 4.2.8-r2，移除强制 `block-mount`，缺少工具时不执行磁盘探测。
目录输入框源码在兄弟仓库 `ddnsto-openwrt-web`，由 `pnpm build` 生成并同步包内 `index.js`。
本次只更新源码与包目录，未构建或发布新的 IPK/APK；下载站已有包的依赖不会自动改变。

Lua 5.1 回归：

```sh
lua tests/optional_mounts.lua luci-app-ddnsto/luasrc/controller/ddnsto.lua
lua tests/config_response.lua luci-app-ddnsto/luasrc/controller/ddnsto.lua
lua tests/onboarding_response.lua luci-app-ddnsto/luasrc/controller/ddnsto.lua
lua tests/luci_routes.lua luci-app-ddnsto/luasrc/controller/ddnsto.lua
```

### 历史打包基线（2026-10-29）

- 核心 Standard 客户端：4.2.8，沿用远端提交 `fb34198` 的下载地址和 SHA-256。
- LuCI 包：4.2.8-r1；静态 `index.js` 由兄弟仓库 `ddnsto-openwrt-web` 的 `6f07ede` 执行 `pnpm build` 生成，包含最新设置页及官网/控制台跳转统计。
- 保留本仓库的 Lua 控制器、模板、CSRF、诊断及更新开关逻辑；Web 仓库的 Lua 副本并不包含这些完整功能，不能整目录覆盖。开发入口及 LuCI 更新入口继续默认关闭。
- `DDNSTO_TYPE=lite` 使用 Lite 二进制，当前下载地址为 `https://fw0.koolcenter.com/binary/ddnsto/linux-binary/ddnsto-lite-4.2.9.tar.gz`，解包目录为 `ddnsto-lite-4.2.9`。SHA-256 为 `25de0b221096a74db80c023c3a3be9168f27c49ad3822578486bddf1226e5a7e`，已通过实际下载核验；归档包含 x86_64、aarch64、arm、mipsel 四个打包目标所需二进制。
- 本次仅更新包目录，未生成或发布 IPK/APK，尚未完成路由器真机验收。

后续同步 Web 时，在兄弟仓库执行 `pnpm build`，将 `build/index.js` 同步至本仓库 `luci-app-ddnsto/root/www/luci-static/ddnsto/index.js`；若构建产生额外 chunk，须一并检查并同步。不要复制开发页面或直接覆盖 Lua 后端。

下载源映射回归检查：`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v`。测试使用 GNU make 展开真实包配置，检查 Lite→Lite 映射、摘要、架构和 Standard 源不变；不替代 SDK 构建。

### 本地编译

```bash
# 克隆 OpenWrt SDK
git clone https://github.com/openwrt/openwrt.git
cd openwrt

# 复制软件包到 feeds
cp -r /path/to/ddnsto-openwrt-package package/

# 更新 feeds
./scripts/feeds update -a
./scripts/feeds install -a

# 配置
make menuconfig
# 选择: Network -> Web Servers/Proxies -> ddnsto
# 选择: LuCI -> Applications -> luci-app-ddnsto

# 编译
make package/ddnsto/compile V=s
make package/luci-app-ddnsto/compile V=s
```

### GitHub Actions 自动构建

所有 workflow 固定使用 Ubuntu 24.04 runner，确保旧版 OpenWrt SDK 所需的 GNU `install` 可用；不要直接改回 `ubuntu-latest`，Ubuntu 26.04 的 uutils 实现无法通过 24.10.2 SDK 的检查。直接下载 SDK 的 workflow 使用包含主机版本、SDK 版本、架构和客户端类型的缓存 key；更换主机基线时须同时更新 key 与 restore-keys，避免复用旧主机工具。

本项目已配置 GitHub Actions，支持自动构建：

1. 推送 tag (`v*`) 触发构建
2. 或手动触发 workflow_dispatch

构建矩阵：
| SDK | 包格式 | 说明 |
|-----|--------|------|
| openwrt-24.10 | ipk | 稳定版，兼容 22.03/24.10 |
| SNAPSHOT | apk | 开发版，使用 apk 包管理器 |

```bash
# 创建并推送 tag
git tag v3.2.1
git push origin v3.2.1
```

## 目录结构

```
ddnsto-openwrt-package/
├── ddnsto/                          # 核心软件包
│   ├── Makefile                     # 构建脚本
│   └── files/
│       ├── ddnsto.init              # procd init 脚本
│       ├── ddnsto.config            # 默认配置
│       └── ddnsto.uci-default       # 首次安装配置
├── luci-app-ddnsto/                 # LuCI 界面
│   ├── Makefile                     # 构建脚本
│   ├── luasrc/
│   │   ├── controller/ddnsto.lua    # 控制器 + API
│   │   ├── model/cbi/ddnsto.lua     # CBI 表单（备选）
│   │   └── view/ddnsto/main.htm     # 主模板
│   ├── po/zh-cn/ddnsto.po           # 中文翻译
│   └── root/
│       ├── etc/uci-defaults/        # 初始化脚本
│       └── www/luci-static/ddnsto/  # React 前端资源
└── .github/workflows/
    └── release-build.yml            # CI/CD 配置
```

## API 接口

LuCI 控制器提供以下 RESTful API：

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/config` | GET/POST | 读取/更新配置 |
| `/api/status` | GET | 获取运行状态 |
| `/api/service` | POST | 服务控制（start/stop/restart） |
| `/api/logs` | GET | 获取日志 |
| `/api/connectivity` | GET | 网络连通性检测 |
| `/api/update/check` | GET | 检查二进制更新 |
| `/api/update/apply` | POST | 下载、校验、替换并重启服务 |

## 迁移说明

本项目从原版 ddnsto 迁移，主要改进：

1. **支持 apk 包格式**: 适配 OpenWrt SNAPSHOT 新包管理器
2. **统一构建**: 使用 GitHub Actions 自动构建多版本
3. **优化 init 脚本**: 使用 procd 进程管理，支持 limits 设置
4. **保留功能**: 完整保留 WebDAV、文件共享等高级功能

## 许可证

- ddnsto: 专有软件（二进制分发）
- luci-app-ddnsto: Apache License 2.0

## 致谢

- 原作者：jjm2473 <jjm2473@gmail.com>
- 改进维护：基于 ddnstox 构建框架适配

## 问题反馈

如有问题，请提交 Issue 或联系维护者。

### 扫码绑定重启与恢复（2026-12-31）

`onboarding/start` 保存 UCI 后安排约 3 秒延迟重启，先返回
`{ "ok": true, "restart_pending": true }`。扫码向导和重新配置弹窗只提交一次，
随后在 60 秒内等待连接恢复，核对保存的 Token、运行状态及设备 ID。
网络错误或 502/503/504 可重试读取；登录失效、配置保存失败及账号不匹配直接提示。
请求响应丢失不等于保存失败，不自动重放写请求。换账号后原域名可能无法恢复，
此时需要从路由器局域网地址确认配置。前端不再将 HTML 错误页直接解析为 JSON。

验收应覆盖局域网和 DDNSTO 域名访问，以及同账号和换账号绑定。
包目录和自动化测试通过不代表完成 IPK/APK 构建、真机扫码验收或公网发布。

### 扫码页握手失败（2026-12-31）

重新扫码配置仅使用 `/bind/services/` 的扫码协议，握手 12 秒超时后显示
“扫码页面连接超时，请检查网络后关闭并重新打开”，卸载扫码 iframe 并忽略迟到消息，
不再自动回退 `/bind/#/auth` 或接收旧扫码授权消息。关闭重开会创建新的请求。
扫码后的域名配置步骤仍使用现有域名接口。云端扫码页无需父域名白名单，
但仍核对精确 origin、父窗口、requestId 和 operationId，不能改为通配消息接收。


## APK CI：固定发行版 SDK

APK 工作流参考 [linkease/openwrt-app-actions](https://github.com/linkease/openwrt-app-actions/blob/e0b2704c1b6f3c049f18815374f44ac9efc2f752/.github/workflows/main.yml)，使用固定 OpenWrt 25.12.2 SDK，在 Ubuntu 24.04 runner 直接编译，不再调用滚动 SNAPSHOT 容器的 setup.sh。IPK 仍使用原 21.02 SDK action。

四架构锁文件为 `.github/sdk/apk-25.12.2.json`，包含完整 SDK URL、文件名和 SHA256。x86_64 对应 x86/64，aarch64_generic 对应 armsr/armv8，arm_cortex-a9 对应 bcm53xx/generic，mipsel_24kc 对应 ramips/mt7620；没有照搬参考的 Cortex-A7 替代现有 A9。

四份发行版 sha256sums 在 2026-12-31 已用 OpenWrt Build System 公钥验签确认。公钥来自 openwrt/docker 提交 `7827b9846346442ba9289cf0d3392d68fefa7606`，主指纹 `8A8BC12F46B836C0F9CDB36F1D537747742E911`。每次构建仍校验发行版清单签名和 SDK 哈希，缓存恢复也检查固定哈希；损坏缓存会丢弃并重新下载。

缓存仅保存 SDK 压缩包、依赖源码下载和 ccache，不复用修改过的 staging_dir、包产物或 feeds 工作树，避免 standard/lite 产物混用。feeds 只保留 SDK 自带 base、LuCI 与本仓库，安装 ddnsto/luci-app-ddnsto 及其依赖；保留 zh-cn 翻译别名。编译前确认 SDK 架构及 APK 格式。

下载与编译单独显示，失败后以单线程 V=s 重试并上传 build-logs、SDK logs 和配置；无 ddnsto 或 luci-app-ddnsto APK 时直接失败。SDK 的选择、下载验签及构建分别在 `.github/scripts/apk_sdk.py`、`prepare-apk-sdk.sh`、`build-apk.sh`。任务总限时 60 分钟，固定 SDK 使用 aria2 的 8 连接分段下载和断点续传，整个 SDK 下载最多 20 分钟；保持 GPG 与 SHA256 双重校验。

旧 `.github/scripts/setup-sdk.sh` 和对应测试保留作历史排障参考，已不被工作流使用。旧运行 `52896409027` 在滚动 SDK 下载阶段长时间无输出后被取消；`52905466563` 显示 CDN 下载清单三次中途断开；新方案消除对滚动 SNAPSHOT 清单和启动时 SDK 解析的依赖。

本地检查：`python3 -m unittest discover -s tests -v`、两个新 Shell 脚本的 `bash -n`、`actionlint .github/workflows/release-build.yml`。自动测试与工作流语法检查不等于 APK 真机安装通过；APK 包对具体 25.12/SNAPSHOT 固件的运行兼容性仍需实机验收。


### SDK 下载加速与共享缓存

`prepare-apk-sdk` 任务按架构运行一次，不带 standard/lite 维度。缓存未命中时用 aria2 8 连接下载固定文件，下载和签名校验通过后立即通过 `actions/cache/save` 保存 SDK 与签名清单；不等待包编译成功。缓存键包含 SDK SHA256 和公钥文件哈希。

后续 standard/lite 构建任务仅恢复同一份缓存，使用 `prepare-apk-sdk.sh unpack` 离线复验、解包，不再各自访问 OpenWrt 下载 SDK 或签名清单。缓存缺失、哈希错误或签名无效会明确失败，不把未验证文件用于构建。`download` 模式只准备并验证缓存，不解包。

2026-12-31 [Actions 验证运行 52918848879](https://github.com/linkease/ddnsto-openwrt-package/actions/runs/52918848879)通过：x86_64 standard/lite 均完成编译并上传 APK。首次 SDK 下载约 4 分 40 秒，平均约 0.9 MiB/s，签名和哈希校验通过后立即保存缓存；两个构建任务恢复约 271 MiB 缓存仅需数秒。网络吞吐会波动，不保证固定倍数。

27 项测试及工作流静态检查通过，其中新测试覆盖下载/解包分离、离线缓存复用、缓存缺失、文件损坏和签名失败。本轮实际构建只验证 x86_64 的两种客户端类型，未执行其余架构构建或路由器真机安装验收。
