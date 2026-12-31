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


## APK CI 的 SDK 下载诊断

`release-build.yml` 的 APK 任务使用 OpenWrt SNAPSHOT SDK；镜像启动后才下载完整 SDK。日志中的 `Good signature` 表示校验清单的签名通过，不表示 SDK 已下载或开始编译。2026-12-31 的任务在此后约 40 分钟无输出并被取消，同次 IPK 成功；下载 CDN 的独立探测也出现明显低速，但旧日志不足以确定当时具体网络故障。

APK 任务现在固定使用已核对的 SDK action 提交 `e5a7a785f68f186280df480e9a53fef1c6d8a6ac`，仅用 `.github/scripts/setup-sdk.sh` 替换 Docker 镜像中的 `/builder/setup.sh`。后续 feeds 和编译流程保持上游实现；IPK action 不变。临时 action checkout 在 `.github/actions/apk-sdk`，不提交其源码。

- 输出下载 URL、尝试次数、进度及阶段名称。
- 每次校验清单下载总限时 120 秒，SDK 总限时 600 秒，网络等待限时 30 秒；每个源的每个文件最多 3 次尝试，间隔 5 秒，同一源断线后使用 wget --continue 续传。
- 默认依次尝试 downloads.openwrt.org、mirrors.ustc.edu.cn/openwrt 以及镜像原 FILE_HOST（去重）。切换源时清理临时文件，重新获取并验签清单与签名，下载并校验对应 SDK；不跨源拼接字节。可用 SDK_DOWNLOAD_HOSTS 显式设置测试源列表。
- APK job 上限 60 分钟；网络长期不可用时明确失败，不无限等待。
- 必须通过 OpenWrt 原有公钥的 GPG 验签，从已验签清单匹配唯一 SDK 文件，下载后 SHA256 校验通过才解包。不通过设置信任级别、跳过验签或跳过哈希来消除警告。

本地验证：`python3 -m unittest discover -s tests -v` 和 `bash -n .github/scripts/setup-sdk.sh`。下载回归用模拟网络/GPG响应与真实 SHA256、tar、timeout 验证正常解包、部分下载重试、挂起超时、重试耗尽、无匹配/多匹配、签名失败及文件损坏。模拟测试不等于真实 SDK APK 编译通过；工作流发布后需运行 x86_64 standard/lite APK 任务，检查产物，再扩大架构矩阵。

2026-12-31 后续运行 `52905466563` 明确记录 CDN 三次中途关闭连接（24%、86%、5%），而非编译错误。补充同源续传和整套签名快照切换源，回归覆盖断线续传及主源不可用后的备用源下载；18 项本地测试通过。实际 Actions 结果仍以对应运行记录为准。中科大镜像使用说明：https://mirrors.ustc.edu.cn/help/openwrt.html 。
