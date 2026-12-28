# Agent.md — AI 编程助手自动部署操作手册

> **给 AI 助手的说明**：本文件是 `wb-token-feeder` 的标准化部署与排错执行手册。当用户把本仓库或本文件交给你，希望你帮他自动配置 `WorkBuddy2API-Hub` 的国内版 `X-Device-Token` 自动推送容器时，请严格按以下步骤执行。

---

## 0. 安全与执行铁律（必须遵守）

1. **先探测、列计划，确认后再动手**：先只读收集服务器与本机环境信息，向用户列出将要执行的全部步骤、目录路径与配置项，**获得用户确认后再执行**写入、上传、构建或启动操作（如果用户明确要求「先不启动容器，我自己启动」，则只执行 `docker compose build`）。
2. **严禁回显任何敏感信息**：
   - 绝不在对话、命令输出或日志中打印 `WB_API_KEY`、面板密码、账号 `accessToken` / `refreshToken` 或 `X-Device-Token` 正文；
   - 验证令牌时只报告字节长度、脱敏前缀（如 `v3:AAA...`）与脱敏状态 JSON。
3. **不修改用户现有网关数据**：只读挂载 `WorkBuddy2API-Hub` 的 `accounts/` 目录，不改动用户已有的 `WorkBuddy2API-Hub` 编排文件或账号 JSON。
4. **严禁分发闭源二进制**：`runtime/turing-sdk/`（腾讯闭源 `.dll` / `.node`）与 `runtime/node.exe` 只能放在部署目录中，绝不提交到 Git 仓库。
5. **Windows SSH 私钥权限避坑**：在 Windows 上使用用户提供的 SSH 私钥连接服务器时，若遇到 `UNPROTECTED PRIVATE KEY FILE / bad permissions`，**不要直接修改用户原文件权限**；应将私钥复制到临时目录，使用 `icacls <临时副本> /inheritance:r /grant:r "<当前用户名>:R"` 修复权限后，配合 `-o BatchMode=yes` 连接。

---

## 1. 环境探测（只读）

### 1.1 探测远程 Linux 服务器（或当前 Linux 宿主机）

执行只读探测，收集以下 5 项信息：

```bash
# 1. CPU 架构与系统资源（必须是 x86_64）
uname -m
free -h
df -h /

# 2. 查找 WorkBuddy2API-Hub 容器名称、镜像版本（需 >= v2.9.1）、挂载路径与所在网络
docker ps -a --format "table {{.Names}}\t{{.Image}}\t{{.Status}}"
docker inspect <网关容器名> --format 'Version={{index .Config.Labels "org.opencontainers.image.version"}}
Mounts={{range .Mounts}}{{.Source}}->{{.Destination}} | {{end}}
Networks={{range $k,$v := .NetworkSettings.Networks}}{{$k}} {{end}}'
```

**前置校验与未安装引导（关键）**：
- 若 `uname -m` 不是 `x86_64`（例如 `aarch64` / `arm64`），**立刻停止**并告知用户：`wine64` + Windows x64 `TuringShieldSDK.dll` 仅支持 `x86_64`，ARM 服务器需改为在 Windows 本机定时 `--push`。
- **自动检测 `workbuddy2api-hub` 是否已部署并运行**：
  - 在 `docker ps -a` 中查找镜像包含 `workbuddy2api-hub` 的容器；
  - **情况 A：尚未安装 `workbuddy2api-hub`**
    1. 明确告知用户：`wb-token-feeder` 是 [niyouqianma/workbuddy2api-hub](https://github.com/niyouqianma/workbuddy2api-hub) 的配套辅助容器，**必须先安装并正常运行 `workbuddy2api-hub`（`>= v2.9.1`）**，才能继续部署本项目；
    2. 主动询问用户是否需要你**先帮他部署 `workbuddy2api-hub`**，经用户确认后按以下步骤完成前置部署：
       - 确定部署目录（1Panel 推荐 `/opt/1panel/docker/compose/workbuddy2api-hub`，普通 Docker 推荐 `/opt/workbuddy2api-hub`）并创建 `./accounts` 与 `./usage` 目录；
       - 确认或创建共享 Docker 网络（1Panel 默认已有 `1panel-network`，普通 Docker 可 `docker network create wb-net`）；
       - 参考 [workbuddy2api-hub 官方仓库](https://github.com/niyouqianma/workbuddy2api-hub) 编写 `docker-compose.yml`（国内服务器镜像可用 `ghcr.nju.edu.cn/niyouqianma/workbuddy2api-hub:latest`，海外用 `ghcr.io/niyouqianma/workbuddy2api-hub:latest`，端口映射 `127.0.0.1:8788:8788`，挂载 `./accounts:/app/accounts` 与 `./usage:/app/usage`）；
       - 启动 `docker compose up -d` 并验证容器状态为 `Up (healthy)`、日志已监听 `8788`；
       - 引导用户完成首次看板初始化（设置面板密码、创建/启用至少一个 API Key），然后再进入第 1.2 步继续部署 `wb-token-feeder`。
  - **情况 B：已安装但未启动 / 版本过旧**
    - 若容器处于 `Exited` 状态，先协助启动并确认健康；
    - 若 `org.opencontainers.image.version` 低于 `v2.9.1`，提醒并协助拉取最新镜像升级后再继续。
- **提取前置网关参数**（确认 `workbuddy2api-hub` 正常运行后）：
  - 从 `Mounts` 中提取映射到 `/app/accounts` 的宿主机路径作为 `WB_ACCOUNTS_DIR`；
  - 从 `Networks` 中提取网络名作为 `DOCKER_NETWORK`（1Panel 常见为 `1panel-network`）；
  - 顺手检查 `accounts/settings.json` 中是否存在 `enabled: true` 的 `api_keys`（只检查是否存在，**不要打印 key 内容**）。

### 1.2 探测用户本机 Windows 官方 WorkBuddy 客户端（国内版 CN）

在用户 Windows 电脑上查找 `native/turing-sdk` 目录（按优先级检查）：
1. 用户明确给出的安装目录（如 `D:\Agent\WorkBuddy`）
2. `%LOCALAPPDATA%\Programs\WorkBuddy`
3. `C:\Program Files\WorkBuddy`

在其下定位最高版本的 `versions\<版本号>\resources\app.asar.unpacked\native\turing-sdk`（或无 `versions` 目录时的 `resources\app.asar.unpacked\native\turing-sdk`），并检查：
- 必须包含 `index.cjs`、`build\Release\TuringShieldSDK.dll`、`build\Release\turing_sdk.node`；
- 读取 `build\Release\turing-sdk-variant.json`（或根目录 `turing-sdk-variant.json`），确认内容为 `{"variant":"domestic"}`。
  - 若为 `"overseas"`，**拒绝继续**并告知用户：国内版账号必须使用国内版 WorkBuddy CN 客户端（如 `5.13.2`）的 SDK，不能混用海外版。

---

## 2. 部署步骤（经用户确认后执行）

### 2.1 确定部署目录并克隆仓库

- 若服务器使用 1Panel，推荐部署在：`/opt/1panel/docker/compose/wb-token-feeder`
- 若普通 Docker 服务器，推荐放在 `workbuddy2api-hub` 同级目录。

```bash
mkdir -p <部署目录>
git clone https://github.com/nasvip/wb-token-feeder.git <部署目录>
cd <部署目录>
```

### 2.2 下载运行时依赖（`node.exe` + `generate.cjs`）

```bash
# 国内云服务器优先使用 --china（走 npmmirror 加速）
bash scripts/setup-runtime.sh --china

# 海外服务器
bash scripts/setup-runtime.sh
```

### 2.3 上传用户本机 `turing-sdk`

将第 1.2 步找到的本机 `native/turing-sdk/*` 完整上传至服务器的 `<部署目录>/runtime/turing-sdk/`，确保目录结构包含：
- `runtime/node.exe`
- `runtime/generate.cjs`
- `runtime/turing-sdk/index.cjs`
- `runtime/turing-sdk/package.json`
- `runtime/turing-sdk/build/Release/TuringShieldSDK.dll`
- `runtime/turing-sdk/build/Release/turing_sdk.node`
- `runtime/turing-sdk/build/Release/turing-sdk-variant.json`

### 2.4 生成 `.env`

从 `.env.example` 生成 `.env`，权限设为 `0600`，按第 1.1 步探测结果填入：

```env
TZ=Asia/Shanghai
APT_MIRROR=mirrors.tencent.com          # 海外服务器改回 deb.debian.org
DOCKER_NETWORK=<探测到的网络名>
WB_ACCOUNTS_DIR=<探测到的宿主机 accounts 路径>
GATEWAY_URL=http://<网关容器名>:8788
WB_API_KEY=                             # 留空会自动从 settings.json 读取首个已启用 API Key
PUSH_MODE=both
INTERVAL_SECONDS=180
TTL_SECONDS=600
WINE_TIMEOUT_SECONDS=60
NODE_SKIP_PLATFORM_CHECK=1
TOKEN_FILE_OUT=
```

### 2.5 构建并启动容器

```bash
cd <部署目录>
chmod 600 .env
chmod +x feeder.py

# 正常启动：
docker compose up -d --build

# 若用户要求先不启动、自己手动启动：
docker compose build
```

---

## 3. 端到端验收（容器启动后必查 4 项）

1. **查看推送日志**：
   ```bash
   docker logs --tail 20 wb-token-feeder
   ```
   预期出现：`OK: pushed X-Device-Token len=...B gen=...ms ttl=600s targets=[global, ...]`（`len` 通常在 `900B`–`38KB` 之间）。
2. **检查容器健康状态**：
   ```bash
   docker ps --filter name=wb-token-feeder --format "{{.Names}} {{.Status}}"
   ```
   预期在 1 分钟内变为 `(healthy)`。
3. **查询网关脱敏状态**（绝不打印 API Key）：
   调用 `GET http://127.0.0.1:8788/settings/device-token`（带 `Authorization: Bearer <key>`），预期返回：
   - `"source": "push"`
   - `"loaded": true`
   - `"ready": true`
   - `"stale": false`
   - `"length"` > 0
   - `"pushed_accounts"` 等于国内版 `workbuddy` 账号数量
4. **确认落盘状态文件存在**：
   `ls -la <WB_ACCOUNTS_DIR>/.wb-device-tokens.state`（存在且权限 `0600`）。

---

## 4. 收尾提醒（务必告知用户）

部署验收通过后，向用户简明汇报结果，并**务必提醒以下两点**：

1. **重登受影响的国内版账号（最关键）**：之前已经因为 `401 / 12153` 掉线的国内版 `workbuddy` 账号，**必须在 WorkBuddy2API-Hub 面板中重新扫码执行一次 OAuth 登录**，旧的已吊销会话不会仅因补上令牌而自动复活；重登后可检查账号 JSON 中已自动写入 `deviceToken` 字段。`vscode` 类型账号无需重登。
2. **避免多端同时登录同一账号**：国内版 refresh token 为一次性（single-use），同一个账号切勿同时登录在 `WorkBuddy2API-Hub` 与官方桌面端 `WorkBuddy.exe` 或 `Magpie` 中，否则并发刷新会立刻互踢触发 `12153`。

---

## 5. 常见故障自动排错指南

| 报错现象 | 原因 | 修复方式 |
| :--- | :--- | :--- |
| `[Errno 2] No such file or directory: 'wine64'` | Debian `wine64` 安装在 `/usr/lib/wine/wine64`，未加入 `PATH` | 确认 `Dockerfile` 中 `PATH` 包含 `/usr/lib/wine`，且 `feeder.py` 有 `/usr/lib/wine/wine64` 兜底路径 |
| `wine64 generate.cjs exited 216` / `Node.js is only supported on Windows 8.1...` | Wine 默认模拟 Windows 7，Node v22 启动触发平台检查 | 在 `.env` 和 `Dockerfile` 中设置 `NODE_SKIP_PLATFORM_CHECK=1` 并重建容器 |
| `SDK variant mismatch: turing-sdk-variant.json is "overseas"` | 上传了海外版 WorkBuddy AI 的 SDK | 更换为国内版 WorkBuddy CN（`5.13.2`）的 `native/turing-sdk` |
| `ERROR: gateway HTTP 401` | 未配置有效 API Key | 在 `.env` 中显式填写 `WB_API_KEY`，或确认 `settings.json` 中至少有一个 `enabled: true` 的 `api_keys` |
| `Name or service not known` / `Connection refused` | 容器网络未互通或容器名不匹配 | 核对 `.env` 中的 `DOCKER_NETWORK` 与 `GATEWAY_URL` 中的容器名（严格区分大小写） |
| `wine64` 进程卡死超时 | 错误地用 `PIPE` 捕获 `wine64` 输出被 `wineserver` 继承 FD | 确保 `feeder.py` 将 stdout/stderr 重定向到普通文件（如 `/tmp/wine-gen.log`），禁止使用 `subprocess.PIPE` |
