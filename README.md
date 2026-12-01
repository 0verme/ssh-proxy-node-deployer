# SSH Proxy Node Deployer

让 AI Agent 通过 SSH，谨慎检查并部署自用 sing-box 节点。

An Agent Skill for inspecting and deploying a personal sing-box node over SSH.

[中文快速开始](#中文快速开始) · [English Quick Start](#english-quick-start) · [高级功能](#高级功能--advanced-features) · [安全与文档](#安全与文档--security-and-documentation)

![Deployment workflow: inspect, plan, deploy, and deliver private client files](assets/deployment-workflow.svg)

这是一个 **Agent Skill**，不是传统一键安装脚本。仅用于你拥有或获授权管理的 Linux 服务器；[SKILL.md](SKILL.md) 是权威执行规范。

## 中文快速开始

### 1. 安装或仅用于当前任务

从仓库选择一个完整提交（40 位 SHA），在本机新目录检出整包并验证。同一任务中的入口、引用、脚本和导入模块都来自该提交。[固定版本操作步骤](references/distribution.md)

| 用法 | 在 Agent 中要求的操作 |
| --- | --- |
| 持久安装 | 验证整包后放入平台支持的 Skill 目录，刷新发现并核对实际入口与提交。 |
| 临时执行 | 使用独立检出目录的绝对路径加载 SKILL.md，按需读取同版本引用。任务结束即可停用。 |
| 更新 | 在另一个目录验证新提交，保留旧版本和本地修改。待使用中的会话结束，再整目录切换并复验。 |
| 只读聊天 | 从同一提交读取入口和引用，解释流程；未执行的检查标记 NOT RUN。无安全 SSH、凭据输入或私有输出能力时，说明受限步骤。 |

可直接发送：“请从 https://github.com/0verme/ssh-proxy-node-deployer 解析并记录完整提交，按该提交的 references/distribution.md 验证整包，仅在本任务加载；告诉我版本和可以实际执行哪些步骤。”

### 2. 选择模式并发送提示词

替换占位符；`CLIENT` 可填写 Shadowrocket、Clash Verge / Mihomo、sing-box、v2rayN 等。其他必要信息由 Agent 交互收集。**不要在聊天中输入密码、私钥或其他敏感凭据。**

**新手模式：**

```text
使用 ssh-proxy-node-deployer Skill，以新手模式部署我有权管理的服务器：
SERVER_IP=<服务器 IP>
SSH_USER=<初始 SSH 用户>
SSH_PORT=<SSH 端口，如 22>
CLIENT=<客户端名称>
先按照 SKILL.md 完成只读检查、展示计划和必要确认；保留现有 SSH 访问和服务，不得跳过安全检查。
```

**高手模式：** `SSH_HOST` 是现有 SSH Config 的 Host 别名；不需要高级功能时保留 `none`。

```text
使用 ssh-proxy-node-deployer Skill，以高手模式部署我有权管理的服务器：
SSH_HOST=<现有 SSH Host 别名>
OPTIONAL_FEATURES=none
先按照 SKILL.md 完成只读检查、展示计划和必要确认；保留现有 SSH 访问和服务，不得跳过安全检查。
```

高手模式会在需要时询问客户端及所选功能的其他参数。只读评估时，可明确要求“仅检查并报告，不安装或修改配置”。

### 3. 在 Muse 中使用

项目保留了此前 Muse 会话的截图。本轮离线验证覆盖本地文件布局；Muse 的 V2 原生发现、持久安装和端到端部署尚未验证。让 Muse 先报告固定提交、能否取得全部依赖，以及实际执行命令的位置。云端通常无法直接使用你设备上的 SSH 别名和密钥；出站 SSH 权限层也可能代答 TCP 探测。通过可信设备验证路径，只通过安全、无记录渠道输入凭据，确认私有交付位置。若只能阅读，按只读聊天使用。

## English Quick Start

This is an **Agent Skill**, not a one-click installer. Use it only on Linux servers you own or are authorized to administer. [SKILL.md](SKILL.md) is the authoritative execution contract.

### 1. Install or use for this task only

Select a full commit (40-character SHA), check out the entire repository in a new local directory and verify it. Keep the entry point, references, scripts and sibling imports on that commit throughout the session. [Pinned checkout and verification commands](references/distribution.md)

| Use | What to ask the agent to do |
| --- | --- |
| Persistent install | Place the verified folder in a supported skill root, refresh discovery and verify the resolved path and commit. |
| One-off execution | Load SKILL.md from the absolute path of a separate pinned checkout and resolve references there. |
| Update | Verify a second checkout, preserve the old version and local edits, switch entire directories between sessions and verify again. |
| Read-only chat | Read at one immutable commit, explain the workflow and label unperformed checks NOT RUN. Identify steps blocked by missing SSH, secure entry or private output. |

Example prompt: “Resolve and record a full commit from https://github.com/0verme/ssh-proxy-node-deployer. Follow references/distribution.md at that commit to verify the complete checkout for this task. Report the version and which steps you can execute.”

### 2. Choose a mode and send a prompt

Replace the placeholders. `CLIENT` can be Shadowrocket, Clash Verge / Mihomo, sing-box, v2rayN, or another client. The agent collects other required details interactively. **Do not put passwords, private keys, or other secrets in chat.**

**Beginner mode:**

```text
Use the ssh-proxy-node-deployer Skill in Beginner mode on a server I am authorized to administer:
SERVER_IP=<server IP>
SSH_USER=<initial SSH user>
SSH_PORT=<SSH port, e.g. 22>
CLIENT=<client name>
Follow SKILL.md for read-only checks, the plan, and required confirmations; preserve existing SSH access and services and do not skip safety checks.
```

**Expert mode:** `SSH_HOST` is an existing SSH Config Host alias; keep `none` for defaults.

```text
Use the ssh-proxy-node-deployer Skill in Expert mode on a server I am authorized to administer:
SSH_HOST=<existing SSH Host alias>
OPTIONAL_FEATURES=none
Follow SKILL.md for read-only checks, the plan, and required confirmations; preserve existing SSH access and services and do not skip safety checks.
```

The agent asks for the client and any other details required by your selections. For an assessment only, request read-only checks and no installation or configuration changes.

### 3. Using it with Muse

The project includes screenshots from earlier Muse sessions. Offline V2 checks cover the local package layout. Native Muse discovery, persistent installation and end-to-end deployment on V2 are unverified. Ask Muse to report the selected commit, access to all dependencies and the actual execution device. Cloud sessions may lack your device's SSH aliases and keys. A platform permission layer can answer a connectivity probe. Verify the direct path, secure non-recording credential channel and private output location. Use the reading workflow when only document access is available.

## 默认行为 / Defaults

- 新安装使用 **VLESS + REALITY + Vision** (`443/TCP`) 和 **Hysteria2** (`443/UDP`)。任一端口冲突或无法确认可用时停止，不自动换端口；443 不保证连接成功或免于识别、封锁。
- 新手模式仅在初始 SSH 用户为 `root` 时安全创建或复用 `vps`；否则复用初始非 root 用户。高手模式可按计划和单独确认安全初始化自定义管理员，并验证 SSH 和 sudo。
- 默认保留 root SSH、现有 SSH 登录方式和已有服务；已有节点不自动迁移。操作前只读检查、展示计划并取得必要确认。
- Hysteria2 不默认关闭 TLS 证书验证。自签证书须安全验证服务器身份；客户端无法可靠验证时，不交付该客户端的 HY2 配置。
- 融合怪和管理面板默认不启用。客户端配置和二维码包含私密凭据，须保存在仓库外的私有位置。

- New installations use **VLESS + REALITY + Vision** (`443/TCP`) and **Hysteria2** (`443/UDP`). A conflict or uncertain availability stops deployment without automatically changing ports; 443 does not guarantee connectivity or prevent identification or blocking.
- Beginner mode safely creates or reuses `vps` only when the initial SSH user is `root`; otherwise it reuses the initial non-root user. Expert mode can safely initialize a custom administrator after a plan and separate confirmation, with SSH and sudo verification.
- Existing root SSH access, SSH login methods, and services are preserved by default. Existing nodes are not automatically migrated. Read-only checks, a plan, and required confirmations precede changes.
- Hysteria2 does not disable TLS certificate verification by default. Self-signed identities must be verified securely; withhold a client's HY2 profile if it cannot verify the identity reliably.
- Fusion Monster and management panels are off by default. Client profiles and QR codes are private credentials; keep them in a private location outside the repository.

## 高级功能 / Advanced features

仅高手模式明确选择以下功能；`OPTIONAL_FEATURES=none` 保留默认值。选择功能后，Agent 会收集所需参数并按 Skill 验证、确认。Expert mode requires explicit selection; the agent collects the remaining parameters and follows the Skill's checks and confirmations.

| 功能 / Feature | 作用 / Purpose |
| --- | --- |
| `ports-high` | 新安装改用 REALITY `46690/TCP` + Hysteria2 `46691/UDP`；冲突时停止。Explicit high-port profile for new installations; stop on conflict. |
| `domain-endpoint` | 使用你控制的域名作为获授权的客户端连接地址。Use your domain for authorized client connection addresses. |
| `reality-nearby-target` | 被动发现并由用户选择握手目标。Passively discover candidates and let the user choose a handshake target. |
| `reality-custom-target` | 使用用户指定并经验证、确认的握手目标。Use a user-specified, verified and confirmed handshake target. |

`reality-nearby-target` 与 `reality-custom-target` 互斥；`domain-endpoint` 不会自动启用任一目标功能，可与其中一个及 `ports-high` 组合。`ports-443` 是新安装默认端口的兼容别名，与 `ports-high` 同选时须明确择一；它不授权迁移。仅提供域名或目标参数不等于选择相应功能。同 ASN 或同网段不代表确定的安全等级。

The two REALITY target features are mutually exclusive; `domain-endpoint` enables neither and can be combined with either and `ports-high`. `ports-443` is a new-installation default alias, conflicts with `ports-high`, and does not authorize migration. A domain or target parameter alone does not select a feature. A shared ASN or subnet is not a security guarantee.

其他可选功能包括测速、额外协议、防火墙、SSH 加固、网络调优、面板和私有订阅；完整代码、组合限制和执行规则见 [Optional features](references/optional-features.md) 与 [Expert domain and REALITY target contract](references/expert-domain-reality.md)。

Other options include benchmarks, extra protocols, firewall and SSH changes, tuning, panels, and private subscriptions. See [Optional features](references/optional-features.md) and the [domain and REALITY contract](references/expert-domain-reality.md) for all IDs and constraints.

## 真实使用截图 / Real session screenshots

以下是真实会话截图，展示会话步骤及 Agent 当时报告的结果；本次 README 修改没有独立重跑 VPS、客户端或网络测试。The images show actual sessions and the agent's reports; VPS, client and network results were not independently rerun for this README update.

![在当前任务读取 Skill / Reading the Skill for the current task](assets/screenshots/01-skill-read-in-current-task.png)

1. 当前任务读取 Skill；截图显示未安装到后续会话。The Skill was read for this task, not installed for later sessions.

![高手模式部署会话 / Expert deployment session](assets/screenshots/02-expert-mode-vps-deployment.png)

2. 会话报告部署及 Mihomo IPv4/IPv6 连通和本地配置检查成功；Shadowrocket 链接尚未在 iOS 导入验证。The session reports deployment and Mihomo IPv4/IPv6 and local profile checks; the Shadowrocket link was not imported on iOS.

![融合怪评测报告 / Fusion Monster benchmark report](assets/screenshots/03-fusion-monster-benchmark.png)

3. 会话报告融合怪完整评测，运行约 8 分 7 秒。The session reports a full Fusion Monster benchmark of about 8 minutes 7 seconds.

## 脚本与验证 / Helpers and verification

在已授权的 Linux 主机上，`audit.sh` 收集只读证据，`verify.sh` 按选定的 TCP/UDP 端口检查运行中的服务、配置和监听归属。必需证据为 `FAIL` 或 `UNKNOWN` 时停止验收；`SKIP` 会说明原因。服务端通过后，仍需单独验证客户端握手和隧道。

On the authorized Linux host, `audit.sh` collects read-only evidence. `verify.sh` checks the running service, configuration and listener owners for the selected TCP/UDP ports. A mandatory `FAIL` or `UNKNOWN` blocks acceptance. Each `SKIP` gives a reason. Client handshake and tunnel verification remain separate.

在本机通过安全渠道准备私有 JSON 请求，再运行 `python3 -IB scripts/gen_client.py --input PATH --out-dir NEW_DIR --private-location-verified`。两处路径须在仓库和 Web 服务目录外。只生成所选格式；证书信任或客户端版本证据不足时，保留可交付的 REALITY 文件，并报告暂缓交付的 HY2 格式。退出码 3 表示有暂缓项。具体字段、受支持版本和离线测试入口见[脚本说明](references/helper-usage.md)与[测试工作流](.github/workflows/tests.yml)。

On the local device, prepare a private JSON request through a secure channel, then run `python3 -IB scripts/gen_client.py --input PATH --out-dir NEW_DIR --private-location-verified`. Both paths must be outside repositories and served roots. Only selected formats are generated. Missing certificate or client-version evidence withholds the affected HY2 output while preserving eligible REALITY artifacts. Exit 3 reports withheld items. [Helper interface and reviewed versions](references/helper-usage.md) · [Offline test workflow](.github/workflows/tests.yml)

## 安全与文档 / Security and documentation

- [SKILL.md](SKILL.md)：执行规范、账户初始化、SSH 检查、证书验证与可选功能。Execution contract, account initialization, SSH checks, certificate verification, and optional features.
- [references/](references/)：按需读取的权威细则——账户初始化、SSH 预检、可选功能、高手域名/REALITY 契约、排障索引与部署记录模板。Routed references read on demand: account initialization, SSH prechecks, optional features, the expert domain/REALITY contract, a troubleshooting index, and the deployment-record template.
- [scripts/](scripts/)：`audit.sh` / `verify.sh` 只读采集与验收脚本，`gen_client.py` 确定性生成客户端文件。Read-only audit/verify scripts plus a deterministic client-file generator.
- [行为评测 / Behavioral evals](evals/README.md)：`python3 -B evals/run.py simulate` 执行模拟轨迹；真实模型单独计分，未运行标记 NOT RUN。Simulated traces and actual model decisions have separate denominators.
- [私有记录 / Private history](references/deployment-record-template.md)：按已验证的主机身份查找，基于当前检查追加新修订。Lookup by verified host identity and append reviewed observations without overwriting history.
- [服务商证据 / Provider evidence](references/provider-evidence.md)：区分主机、控制面和客户端证据，注明现场观察的范围。Separate guest, control-plane and client evidence and qualify field observations.
- SKILL.md 已拆分为瘦核心 + references：满足“新手模式 + 全新服务器 + 全部默认 + 客户端已定”时走其中的 **Default fast lane**（合并问答与确认轮次，不删任何安全检查）。SKILL.md is now a slim core plus routed references; eligible default deployments follow its Default fast lane (fewer rounds, no safety check removed).
- [验收用例 / Acceptance scenarios](tests/)：离线契约及验收材料，不能替代真实部署验证。Offline contracts and acceptance material do not prove a real deployment.
- 分享日志前移除密码、私钥、UUID、订阅链接、真实 IP 等敏感信息；安全问题请通过 GitHub 私下联系维护者。Remove secrets and identifying server details before sharing logs; report security issues privately to the maintainer through GitHub.

## License

[MIT](LICENSE)
