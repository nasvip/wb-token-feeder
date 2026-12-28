# wb-token-feeder

面向 Linux Docker / 1Panel 部署场景的 **`WorkBuddy2API-Hub` `X-Device-Token` 自动签发与内网推送 Sidecar 容器**。

用于解决国内版（CN）WorkBuddy 账号在无头 Linux 服务器 Docker 部署下，因缺少真实 `X-Device-Token` 导致「连续请求约 20 次后返回 `401`，续期触发 `12153 invalid_grant: refresh token revoked` 掉线」的问题。

> **合规与安全说明**
> - 本仓库**不包含、不内置、不分发**任何腾讯闭源 `turing-sdk`（`.dll` / `.node`）或 `node.exe` 二进制文件，也不伪造任何假令牌。
> - 用户需自行从本机已合法安装的官方国内版 WorkBuddy 桌面客户端提取 `native/turing-sdk` 目录放入 `./runtime/turing-sdk/`。
> - 日志仅输出令牌字节长度、耗时与截断后的 UID，**绝不打印令牌正文或 API Key**。

---

## 核心特性

- **宿主机零污染**：`wine64` 与运行环境完全封装在独立 Docker 容器中，不污染宿主机系统包，1Panel 面板可直接管理启停与日志。
- **7×24 全自动**：无需本地 Windows 电脑开机挂定时任务；容器平时休眠（几乎 0 CPU），每 3 分钟唤醒签发一次（实测耗时 ~0.6–1.1 秒），自动内网推送至 `WorkBuddy2API-Hub`。
- **内网直推更安全**：与 `WorkBuddy2API-Hub` 共用同一 Docker 网络（如 `1panel-network`），直接推送 `http://WorkBuddy2API-Hub:8788`，无需暴露公网端口。
- **自动发现账号与 API Key**：只读挂载网关 `accounts/` 目录，自动识别所有国内版 `workbuddy` 账号（`domain=www.codebuddy.cn` 且 `product=workbuddy`），无需手动维护 UID 列表，也不误伤 `vscode` 账号。
- **一鱼两吃（可选）**：支持配置 `TOKEN_FILE_OUT` 同步原子写入宿主机文件，可同时给 `Magpie`（`WORKBUDDY_DEVICE_TOKEN_FILE`）等其他容器复用。
- **内置避坑与健康检查**：
  - 自动配置 Debian `wine64` 路径（`/usr/lib/wine`）与 `NODE_SKIP_PLATFORM_CHECK=1`；
  - `wine64` 输出重定向至文件而非管道，避免 `wineserver` 继承管道 FD 导致卡死；
  - 自带 Docker `HEALTHCHECK`，超过 10 分钟未成功推送自动标为 `unhealthy`。

---

## 给新手：直接交给 AI 助手自动配置（推荐）

如果你不熟悉 Linux / Docker 操作，本仓库专门准备了给 AI 阅读的执行手册 **[Agent.md](./Agent.md)**。把下面这段话发给你的 AI 编程助手（Antigravity / Claude Code / Codex / Cursor 等），把里面的服务器信息和本机 WorkBuddy 路径替换成你自己的即可：

```text
请先阅读 https://github.com/nasvip/wb-token-feeder/blob/main/Agent.md，然后按手册要求帮我配置 wb-token-feeder：
- 我的 Linux 服务器 IP：<你的服务器IP>，用户：root（SSH 密钥/连接方式：<你的密钥路径>）
- 我本机 Windows 已安装的官方国内版 WorkBuddy 路径：<例如 D:\Agent\WorkBuddy>
请先只读探测环境并列出你要执行的全部步骤，等我确认后再动手。
```

---

## 快速开始（手动部署，Linux x86_64 + Docker / 1Panel）

### 1. 克隆项目

以 1Panel Compose 目录为例（普通 Docker 环境可放到任意目录）：

```bash
cd /opt/1panel/docker/compose
git clone https://github.com/nasvip/wb-token-feeder.git
cd wb-token-feeder
```

### 2. 下载运行依赖（`node.exe` 与 `generate.cjs`）

```bash
# 海外服务器
bash scripts/setup-runtime.sh

# 国内服务器（使用 npmmirror 加速下载 node.exe）
bash scripts/setup-runtime.sh --china
```

### 3. 上传你本机官方 WorkBuddy 的 `turing-sdk`

从你本机已安装的**官方国内版 WorkBuddy 桌面端（如 `5.13.2`）**目录中找到：

```text
<WorkBuddy安装目录>\versions\5.13.2\resources\app.asar.unpacked\native\turing-sdk\
```

将该目录下的全部文件（`index.cjs`、`package.json`、`build/Release/TuringShieldSDK.dll`、`turing_sdk.node`、`turing-sdk-variant.json`）上传至服务器的：

```text
./runtime/turing-sdk/
```

确认目录结构如下：

```text
runtime/
├── node.exe
├── generate.cjs
└── turing-sdk/
    ├── index.cjs
    ├── package.json
    └── build/
        └── Release/
            ├── TuringShieldSDK.dll
            ├── turing_sdk.node
            └── turing-sdk-variant.json   # 应为 {"variant":"domestic"}
```

### 4. 配置 `.env`

```bash
cp .env.example .env
chmod 600 .env
```

按你的实际路径编辑 `.env`：

- `APT_MIRROR`：国内服务器建议改为 `mirrors.tencent.com` 或 `mirrors.tuna.tsinghua.edu.cn`（构建速度快很多）。
- `DOCKER_NETWORK`：改为 `WorkBuddy2API-Hub` 所在的 Docker 网络名（1Panel 默认 `1panel-network`）。
- `WB_ACCOUNTS_DIR`：改为 `WorkBuddy2API-Hub` 宿主机的 `accounts` 目录绝对路径。
- `GATEWAY_URL`：同网络下直接填 `http://<网关容器名>:8788`（例如 `http://WorkBuddy2API-Hub:8788`）。
- `WB_API_KEY`：留空即可（会自动读取 `accounts/settings.json` 中首个已启用的 API Key），也可手动填写。

### 5. 构建并启动

```bash
docker compose up -d --build
docker logs -f wb-token-feeder
```

看到类似以下日志即表示推送成功：

```text
[2026-12-28 10:55:26] OK: pushed X-Device-Token len=966B gen=1116ms ttl=600s targets=[global, 1343a2ef, ...]
```

---

## 关键一步：重登受影响的国内版账号

按照 `WorkBuddy2API-Hub` 官方文档说明：**已因缺失 `X-Device-Token` 而触发 `12153` 吊销的旧会话，不会在补上令牌后自动复活**。

1. 打开 `WorkBuddy2API-Hub` 面板 **「设置 → 网络 → 设备 Token」**（或调用 `GET /settings/device-token`），确认状态显示 `loaded: true`、`ready: true`。
2. 对已掉线的国内版 `workbuddy` 账号**重新扫码执行一次 OAuth 登录**，新会话会自动绑定 `X-Device-Token` 并持续稳定在线。

---

## 环境变量说明

| 变量名 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `APT_MIRROR` | `deb.debian.org` | 镜像构建时的 Debian APT 源（国内推荐 `mirrors.tencent.com`） |
| `DOCKER_NETWORK` | `1panel-network` | 加入的外部 Docker 网络名 |
| `WB_ACCOUNTS_DIR` | `../workbuddy2api-hub/accounts` | 网关 `accounts` 目录宿主机路径（只读挂载） |
| `GATEWAY_URL` | `http://WorkBuddy2API-Hub:8788` | 网关内网地址 |
| `WB_API_KEY` | *(空，自动读取)* | 网关管理 API Key |
| `PUSH_MODE` | `both` | `both`（全局+按号）/ `global`（仅全局）/ `per_account`（仅按号）/ `file_only`（仅写文件） |
| `INTERVAL_SECONDS` | `180` | 刷新周期（秒） |
| `TTL_SECONDS` | `600` | 推送令牌过期时间（秒） |
| `WINE_TIMEOUT_SECONDS` | `60` | 单次 `wine64` 执行超时（秒） |
| `NODE_SKIP_PLATFORM_CHECK` | `1` | 允许 Node v22 在 Wine 默认模拟环境下运行 |
| `TOKEN_FILE_OUT` | *(空)* | 可选，额外原子写入令牌的文件路径（如 `/token-out/device-token.txt`） |

---

## 使用注意事项

1. **同一国内版账号切勿多端同时登录**：国内版 WorkBuddy 的 refresh token 为一次性（single-use），同时在 `WorkBuddy2API-Hub`、官方桌面端 `WorkBuddy.exe` 或 `Magpie` 登录同一个账号会导致并发刷新互踢，立即触发 `12153`。
2. **仅适用于 `x86_64`（amd64）Linux 服务器**：`wine64` + Windows x64 `node.exe` + `TuringShieldSDK.dll` 依赖 x86_64 架构。
3. **仅适用于国内版 `workbuddy`（渠道号 `109144`）**：请确保 `turing-sdk-variant.json` 为 `{"variant":"domestic"}`，不要与海外版或 VSCode 插件版 SDK 混用。

---

## 致谢

- [niyouqianma/workbuddy2api-hub](https://github.com/niyouqianma/workbuddy2api-hub) — 网关本体、`docs/DEVICE-TOKEN.md` 与 `scripts/device-token/generate.cjs`

## License

[MIT](./LICENSE)
