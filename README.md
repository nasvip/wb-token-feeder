<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/assets/hero-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset=".github/assets/hero-light.svg" />
  <img src=".github/assets/hero-light.svg" alt="wb-token-feeder — Headless Docker X-Device-Token Sidecar for WorkBuddy2API-Hub" width="760" />
</picture>

<p><strong>为 <a href="https://github.com/niyouqianma/workbuddy2api-hub">workbuddy2api-hub</a> 打造的 Linux Docker 无头 <code>X-Device-Token</code> 自动签发与内网推送 Sidecar</strong><br />
解决国内版（CN）WorkBuddy 账号连续请求约 20 次后触发 <code>HTTP 401</code> / <code>12153 invalid_grant: refresh token revoked</code> 频繁掉线的问题。</p>

<p>
  <a href="https://nasvip.github.io/wb-token-feeder"><img src="https://img.shields.io/badge/Docs-在线交互式教程-0ea5e9?style=flat-square" alt="Online Tutorial" /></a>
  <a href="https://github.com/nasvip/wb-token-feeder/releases"><img src="https://img.shields.io/github/v/release/nasvip/wb-token-feeder?style=flat-square&color=2563eb&label=Release" alt="Release" /></a>
  <a href="https://github.com/nasvip/wb-token-feeder/actions/workflows/docker-publish.yml"><img src="https://img.shields.io/github/actions/workflow/status/nasvip/wb-token-feeder/docker-publish.yml?style=flat-square&label=Docker%20Build" alt="Docker Build" /></a>
  <a href="https://github.com/nasvip/wb-token-feeder/stargazers"><img src="https://img.shields.io/github/stars/nasvip/wb-token-feeder?style=flat-square&color=f59e0b&label=Stars" alt="GitHub Stars" /></a>
  <a href="./LICENSE"><img src="https://img.shields.io/badge/License-MIT-0f766e?style=flat-square" alt="License: MIT" /></a>
  <a href="https://github.com/niyouqianma/workbuddy2api-hub"><img src="https://img.shields.io/badge/Requires-workbuddy2api--hub%20%3E%3Dv2.9.1-059669?style=flat-square" alt="Requires workbuddy2api-hub >= v2.9.1" /></a>
</p>

<p>
  <img src="https://img.shields.io/badge/Linux-x86__64%20Docker-1d4ed8?style=flat-square" alt="Linux x86_64 Docker" />
  <img src="https://img.shields.io/badge/1Panel-Friendly-0284c7?style=flat-square" alt="1Panel Friendly" />
  <img src="https://img.shields.io/badge/WorkBuddy%20CN-X--Device--Token-10b981?style=flat-square" alt="WorkBuddy CN X-Device-Token" />
  <a href="./Agent.md"><img src="https://img.shields.io/badge/AI%20Deploy-Agent.md-7c3aed?style=flat-square" alt="AI Auto-Deploy via Agent.md" /></a>
</p>

<p>
  <a href="https://nasvip.github.io/wb-token-feeder"><strong>📖 在线交互式教程</strong></a> ·
  <a href="#前置条件必读">前置条件</a> ·
  <a href="#给新手直接交给-ai-助手自动配置推荐">AI 一键部署</a> ·
  <a href="#快速开始手动部署">手动快速开始</a> ·
  <a href="#环境变量说明">环境变量</a> ·
  <a href="#常见问题与注意事项">常见问题</a> ·
  <a href="./Agent.md">Agent.md</a>
</p>

</div>

---

> [!IMPORTANT]
> **前置项目要求**：本项目是 [**niyouqianma/workbuddy2api-hub**](https://github.com/niyouqianma/workbuddy2api-hub) 的配套辅助容器（Sidecar），**不能单独替代网关使用**。
> 请**务必先部署好 `workbuddy2api-hub`（版本 `>= v2.9.1`）并确认其正常运行**，再部署本项目并按步骤重登受影响的国内版账号，才能彻底解决 `workbuddy` 账号反复触发 `401` / `12153` 掉线的问题。

> [!NOTE]
> **合规与安全声明**
> - 本仓库**不包含、不内置、不分发**任何腾讯闭源 `turing-sdk`（`.dll` / `.node`）或 `node.exe` 二进制文件，也不伪造任何假令牌。
> - 用户需自行从本机已合法安装的官方国内版 WorkBuddy 桌面客户端提取 `native/turing-sdk` 目录放入 `./runtime/turing-sdk/`。
> - 运行日志仅打印令牌字节长度、耗时与截断后的 UID，**绝不输出令牌正文或 API Key**。

---

## 工作原理

```text
[本机官方 WorkBuddy CN 5.13.2]
        │ (一次性上传 native/turing-sdk 到服务器 ./runtime/turing-sdk/)
        ▼
┌────────────────────────────────────────────────────────┐
│  wb-token-feeder (独立 Docker 容器, debian + wine64)   │
│  每 180s 调用 node.exe + generate.cjs 签发真实 v3:...   │
└─────────────────────────┬──────────────────────────────┘
                          │ Docker 内网直推 (无需暴露公网端口)
                          │ PUT /settings/device-token (+ /accounts/<uid>)
                          ▼
┌────────────────────────────────────────────────────────┐
│  WorkBuddy2API-Hub (v2.9.1+, 正常运行的前置网关容器)    │
│  5 秒热读 .wb-device-tokens.state → 账号 7×24 稳定在线  │
└────────────────────────────────────────────────────────┘
```

---

## 核心特性

- **宿主机零污染**：`wine64` 与依赖全部封装在独立 Docker 容器中，宿主机不装多余软件包，1Panel 面板可直接管理启停、重建与查看日志。
- **真正 7×24 全自动**：无需本地 Windows 电脑常开挂定时任务；平时休眠几乎 0 CPU 占用，每 3 分钟唤醒约 **0.6–1.1 秒**完成签发与推送。
- **内网直推零暴露**：与 `WorkBuddy2API-Hub` 加入同一 Docker 网络（如 `1panel-network`），直接推送 `http://WorkBuddy2API-Hub:8788`，不暴露任何公网端口。
- **自动发现账号与 API Key**：只读挂载网关 `accounts/` 目录，自动识别全部国内版 `workbuddy` 账号（`domain=www.codebuddy.cn` 且 `product=workbuddy`），新增账号自动覆盖，不误伤 `vscode` 账号。
- **一鱼两吃（可选）**：支持配置 `TOKEN_FILE_OUT` 同步原子写入宿主机文件，可同时给 `Magpie`（`WORKBUDDY_DEVICE_TOKEN_FILE`）等其他容器复用。
- **内置避坑与健康检查**：
  - 自动配置 Debian `wine64` 路径（`/usr/lib/wine`）与 `NODE_SKIP_PLATFORM_CHECK=1`；
  - `wine64` 输出重定向至普通文件（非管道），避免 `wineserver` 继承 FD 导致进程卡死；
  - 内置 Docker `HEALTHCHECK`，超过 10 分钟未成功推送自动标为 `unhealthy`。

---

## 前置条件（必读）

部署本项目前，请先确认满足以下 4 项条件：

| 条件 | 要求 | 说明 |
| :--- | :--- | :--- |
| **1. 前置网关已就绪** | 已部署 [workbuddy2api-hub](https://github.com/niyouqianma/workbuddy2api-hub) `>= v2.9.1` 且正常运行 | 建议升级到最新 `v2.9.3+`（已原生支持 `X-Device-Token` 与 VSCode 头互斥） |
| **2. 服务器架构** | Linux `x86_64`（`amd64`）+ Docker / Docker Compose | 不支持 ARM64 服务器（`wine64` + Win64 DLL 需 x86_64） |
| **3. 本机客户端** | 任意一台 Windows 电脑已安装**官方国内版 WorkBuddy 桌面端**（如 `5.13.2`） | 只需提取一次 `native/turing-sdk` 目录（约 2 MB）上传至服务器，之后本机可关机 |
| **4. 账号类型** | 国内版（`www.codebuddy.cn`）`workbuddy` 账号 | 国际版（Intl）与 `vscode` 账号不需要配置此项 |

---

## 给新手：直接交给 AI 助手自动配置（推荐）

如果你不熟悉 Linux / Docker 操作，本仓库专门准备了给 AI 阅读的执行手册 **[Agent.md](./Agent.md)**。

确保你已经先部署并运行好 `workbuddy2api-hub` 后，把下面这段话发给你的 AI 编程助手（Antigravity / Claude Code / Codex / Cursor 等），替换尖括号里的内容即可：

```text
请先阅读 https://github.com/nasvip/wb-token-feeder/blob/main/Agent.md，然后按手册要求帮我配置 wb-token-feeder：
- 我已经部署并正常运行了 workbuddy2api-hub
- 我的 Linux 服务器 IP：<你的服务器IP>，用户：root（SSH 密钥/连接方式：<你的密钥路径>）
- 我本机 Windows 已安装的官方国内版 WorkBuddy 路径：<例如 D:\Agent\WorkBuddy>
请先只读探测环境并列出你要执行的全部步骤，等我确认后再动手。
```

---

## 快速开始（手动部署）

### 1. 克隆项目

以 1Panel Compose 目录为例（普通 Docker 环境可放到任意目录）：

```bash
cd /opt/1panel/docker/compose
git clone https://github.com/nasvip/wb-token-feeder.git
cd wb-token-feeder
```

### 2. 下载运行时依赖（`node.exe` 与 `generate.cjs`）

```bash
# 国内服务器（推荐，使用 npmmirror 加速下载 node.exe）
bash scripts/setup-runtime.sh --china

# 海外服务器
bash scripts/setup-runtime.sh
```

### 3. 上传本机官方 WorkBuddy 的 `turing-sdk`

从你本机已安装的**官方国内版 WorkBuddy 桌面端（如 `5.13.2`）**目录中找到：

```text
<WorkBuddy安装目录>\versions\5.13.2\resources\app.asar.unpacked\native\turing-sdk\
```

将该目录下的全部文件上传至服务器的 `./runtime/turing-sdk/`，确认目录结构完整：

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
            └── turing-sdk-variant.json   # 必须为 {"variant":"domestic"}
```

### 4. 配置 `.env`

```bash
cp .env.example .env
chmod 600 .env
```

编辑 `.env`，重点核对以下几项：
- `APT_MIRROR`：国内服务器建议设为 `mirrors.tencent.com` 或 `mirrors.tuna.tsinghua.edu.cn`；
- `DOCKER_NETWORK`：改为 `WorkBuddy2API-Hub` 所在的 Docker 网络名（1Panel 默认 `1panel-network`）；
- `WB_ACCOUNTS_DIR`：改为 `WorkBuddy2API-Hub` 宿主机的 `accounts` 目录绝对路径；
- `GATEWAY_URL`：同网络下直接填 `http://<网关容器名>:8788`（区分大小写，如 `http://WorkBuddy2API-Hub:8788`）；
- `WB_API_KEY`：留空即可（自动读取 `accounts/settings.json` 首个已启用的 API Key），也可手动填写。

### 5. 拉取预编译镜像并启动

本项目已通过 GitHub Actions 自动编译发布 `ghcr.io/nasvip/wb-token-feeder:latest`（国内服务器可在 `.env` 中将 `WB_FEEDER_IMAGE` 改为 `ghcr.1ms.run/nasvip/wb-token-feeder:latest` 或 `ghcr.nju.edu.cn/nasvip/wb-token-feeder:latest`），**无需本地编译**：

```bash
docker compose pull
docker compose up -d
docker logs -f wb-token-feeder
```

看到如下日志即代表推送成功：

```text
[2026-12-28 10:55:26] OK: pushed X-Device-Token len=966B gen=1116ms ttl=600s targets=[global, 1343a2ef, ...]
```

### 6. 重登受影响的国内版账号（最关键一步）

按照 `workbuddy2api-hub` 官方文档说明：**已因缺失 `X-Device-Token` 而触发 `12153` 吊销的旧会话，不会在补上令牌后自动复活**。

1. 打开 `WorkBuddy2API-Hub` 面板 **「设置 → 网络 → 设备 Token」**（或调用 `GET /settings/device-token`），确认状态为 `loaded: true`、`ready: true`；
2. 对之前掉线的国内版 `workbuddy` 账号**重新扫码执行一次 OAuth 登录**，新会话会自动写入并持续携带真实 `X-Device-Token`，彻底告别 `401 / 12153` 掉线。

---

## 环境变量说明

| 变量名 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `APT_MIRROR` | `deb.debian.org` | 镜像构建时的 Debian APT 源（国内推荐 `mirrors.tencent.com`） |
| `DOCKER_NETWORK` | `1panel-network` | 加入的外部 Docker 网络名（需与网关一致） |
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

## 常见问题与注意事项

1. **为什么配完后旧账号还是 401？**
   已经触发 `12153` 吊销的旧会话必须**重新扫码 OAuth 登录一次**才会绑定新令牌。
2. **同一国内版账号切勿多端同时登录**
   国内版 WorkBuddy 的 refresh token 为一次性（single-use），同一个账号切勿同时登录在 `WorkBuddy2API-Hub`、官方桌面端 `WorkBuddy.exe` 或 `Magpie` 中，否则并发刷新会立刻互踢触发 `12153`。
3. **`vscode` 类型账号需要重登吗？**
   不需要。本项目默认只针对国内版 `workbuddy` 账号；`workbuddy2api-hub >= v2.9.3` 也已原生处理 `X-Device-Token` 与 `vscode` 头互斥。
4. **以后还需要再从 Windows 电脑上传文件吗？**
   不需要，上传一次即可长期 7×24 自动运行。仅当未来腾讯官方大改底层 SDK 协议导致旧版 `5.13.2` 失效时，才需要从新版客户端重新拷贝一次 `native/turing-sdk` 覆盖。

---

## 相关项目与致谢

- 前置项目：[niyouqianma/workbuddy2api-hub](https://github.com/niyouqianma/workbuddy2api-hub)（网关本体、`docs/DEVICE-TOKEN.md` 与 `scripts/device-token/generate.cjs`）

## License

[MIT](./LICENSE)
