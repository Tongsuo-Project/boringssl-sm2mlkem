# Chromium 浏览器厂商集成手册（CTO / 网络栈负责人）

**交付定位：可独立审查的 BoringSSL 优化候选版本及 Chromium TCP TLS 适配草案，不是已完成生产发布的 Chromium 分支。** 本手册区分已交付代码、可执行的构建步骤和厂商必须补齐的发布门槛。不要把 BoringSSL 的互操作通过视为 Chromium 浏览器端到端通过。

## 1. 架构和版本决策

本扩展注册 TLS Supported Group `curveSM2MLKEM768`（4590 / 0x11EE），采用 Draft-04 的 SM2 ECDHE || ML-KEM-768 编码与共享秘密顺序；仅针对 TLS 1.3 over TCP。证书校验、域名认证、Cipher Suite 与上游保持独立；不引入 SM2 签名、国密证书、SM3/SM4、TLCP 或新的 ML-KEM。默认组配置不新增 4590。QUIC/DTLS 不属于交付范围。

| 目标 | 实际 BoringSSL 基线 | 可交付内容 |
|---|---|---|
| 独立优化 BoringSSL main | `f24cd3cd5e22fcfda0080cfe2da127db5b26e8d3` | 完整六阶段 Patch；最终参考 Commit `7e8fa45e6008cb8e8ab4cad47e53a09c546755af` |
| Chromium 159.0.8154.112 | `7968531b8f882e3ab4c38fac8d8674231f40442e` | 两阶段通用 Montgomery 曲线/TLS Patch；仅四文件、**未完整 Chromium 编译**的 TCP TLS 适配草案；**尚未移植本次原生优化** |
| Chromium 131 | `cd95210465496ac2337b313cf49f607762abe286` | 历史通用曲线/TLS 兼容基线，不建议生产部署 |
| Chromium 140 | `0a0009998fa180695f3e2071805dc03c9a5f3124` | 曲线部分，非完整 TLS 交付 |

原生优化采用基于实际进程 CPU 特征的 x86-64 ADX/BMI2 或普通汇编路径，以及 AArch64 原生路径；不需要在服务器识别客户端是 Windows/Linux/macOS。所有 CPU 路径使用相同协议和数学结果，不通过网络协商汇编算法。其他架构、禁用汇编及小体积构建使用原有通用方案；各平台实际编译及 ABI 验证状态以本包测试报告为准。

## 2. 从 Chromium DEPS 确定真实基线

在厂商已同步的 Chromium 源码树中（下文 `src` 为 Chromium Git 根目录）：

```sh
cd /path/to/chromium/src
git describe --tags --always
git rev-parse HEAD
git show HEAD:DEPS | grep -n 'boringssl_revision'
git -C third_party/boringssl/src rev-parse HEAD
git -C third_party/boringssl/src status --short
```

必须确认最后的 Commit 与 DEPS 中 `boringssl_revision` 完全一致。对 Chromium 159.0.8154.112，原始 DEPS 映射为上述 7968531…；原始读取证据在 `base-extension/logs/chromium-deps-evidence.log`。如果实际版本不在 manifest 中，停止自动应用，先移植、编译和回归。禁止通过替换 Chromium 159 依赖为最新 BoringSSL main 来假设 ABI 兼容。

## 3. Patch 应用与构建

建议所有操作在消息中指定的精确 Commit 的干净、可丢弃测试分支进行；`PKG` 为本交付包的绝对目录。保留厂商原有 DEPS、工具链与更新机制；先完成 `gclient sync`，再应用 Patch，避免后续同步覆盖本地改动。

### A. 独立优化 BoringSSL（main 精确基线）

```sh
export PKG=/absolute/path/to/sm2-native-optimized
git clone https://github.com/google/boringssl.git boringssl-sm2
cd boringssl-sm2
git checkout -b vendor/sm2-main f24cd3cd5e22fcfda0080cfe2da127db5b26e8d3
test -z "$(git status --porcelain)"
git am "$PKG"/patches/main-complete/*.patch
# 检查最终源树（重新 git am 的 Commit ID 可能因提交人、时间而改变）
test "$(git rev-parse HEAD^{tree})" = 0e850e49f59f4d04ab0345b56d859f2bca9d1f81
python3 crypto/fipsmodule/ec/generate_sm2_base_table.py --check
go run ./util/pregenerate -clang= -check
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build --parallel
ctest --test-dir build --output-on-failure
```

只有已经应用原始两阶段 Patch 且源树为 `ca94ffd427c7ecb30481c691e0cf964acf3965a2` 的主线工程，才使用 `git am "$PKG"/patches/000*.patch` 增量四阶段序列；不可和完整六阶段重复应用。先在临时工作树检查每一阶段（例如 `git apply --check /path/to/next.patch`），然后用 `git am` 保留提交边界。失败时 `git am --abort`，不要跳过失败或强行三方合并。

### B. Chromium 159 精确基线（先只采用通用版本）

```sh
export PKG=/absolute/path/to/sm2-native-optimized
cd /path/to/chromium/src
test "$(git rev-parse HEAD)" = "$(git rev-parse '159.0.8154.112^{commit}')"
test "$(git -C third_party/boringssl/src rev-parse HEAD)" = 7968531b8f882e3ab4c38fac8d8674231f40442e
test -z "$(git -C third_party/boringssl/src status --porcelain)"
python3 "$PKG/base-extension/scripts/apply_patch.py" third_party/boringssl/src --dry-run
python3 "$PKG/base-extension/scripts/apply_patch.py" third_party/boringssl/src
git switch -c vendor/sm2-159
git apply --check "$PKG/base-extension/patches/chromium-159-browser/0001-draft-tcp-socket-opt-in.patch"
git am "$PKG/base-extension/patches/chromium-159-browser/0001-draft-tcp-socket-opt-in.patch"
```

上述 Chromium Patch 仅供厂商移植参考，尚未执行完整浏览器编译。使用 depot_tools 与该 Chromium tag 匹配的工具链。在厂商已有 GN 参数基础上，Linux x64 可先验证如下配置；ARM64、Windows x64/ARM64、macOS x64/ARM64 应各自使用正确的宿主与 SDK，设置适用的 `target_cpu="arm64"` 或 `"x64"`，不要将一个平台产物用于另一个平台。

```sh
gn gen out/SM2Review --args='is_debug=false is_component_build=false target_cpu="x64"'
autoninja -C out/SM2Review chrome net_unittests browser_tests
out/SM2Review/net_unittests
# 按厂商现有 browser_tests 分片及 TLS/HTTP/2/代理集成测试运行
```

新增原生汇编优化的 Chromium 移植需要以 DEPS 锁定版本为底座，逐文件适配并重新生成 BoringSSL/GN 源列表，包含 Linux、Apple、Windows 对应汇编输出、prefix symbol 与 ABI 元数据；完成全平台编译和测试后才能选择该优化版本。不能将 main 的四阶段性能 Patch 直接套到稳定版。无汇编/小体积变体需单独构建、测试；不要通过人为定义 ADX 等宏强制执行 CPU 不支持的指令。

## 4. 连接策略与 Feature Flag

草案新增 `net::features::kEnableSM2MLKEM`，默认为 Disabled。启用 Feature 后，**仍须由可信浏览器策略**对每个新连接设置 `net::SSLConfig::sm2_mlkem_mode`；单纯命令行开启 Feature 不会主动把所有站点切到 4590。受控实验通常可使用 `--enable-features=EnableSM2MLKEM` 或 `--disable-features=EnableSM2MLKEM`（以本地 Chromium Feature 注册名称为准）。

| 模式 | 支持组与初始 KeyShare | 完成连接规则 |
|---|---|---|
| Disabled | 上游组列表、初始 KeyShare 和会话行为不变 | 不新增 4590；与未修改浏览器做对照 |
| Compatible | 显式允许 4590，保留现有兼容组；可通过 `sm2_mlkem_groups` / `sm2_mlkem_key_shares` 调整排序及首发子集 | 允许非 4590 连接；必须区分实际协商组、回退和 HRR |
| Required | 仅组 4590，TLS 1.3，禁用缓存/恢复、0-RTT | Feature 未启用时直接失败；完成握手后验证 TLS 1.3、实际组 4590、无 session reuse/early data；任何不满足均失败 |

Compatible 草案默认发送 4590 及 X25519（存在时），只发送一个大混合 KeyShare；支持其他 PQC 组的对端可使用 HRR。支持组列表应由浏览器/厂商可信政策决定，首发 KeyShare 必须是配置组的合法有序子集，并校验重复和无效组。不要在缺乏产品需求时同时发送两个大混合 KeyShare，也不要把排序优先误当成 Required。

可以通过 BoringSSL `SSL_CTX_set1_group_ids` / `SSL_set1_group_ids` 配置数值组，完成握手后用 `SSL_get_group_id(ssl) == SSL_GROUP_CURVESM2_MLKEM768` 核验实际结果。组历史记录不是新密钥协商的证明。草案 opt-in 模式保守禁用 session cache 和 early data，Required 因此要求**新的完整握手**；未来 PSK+DHE 和 PSK-only 的政策必须分别实现及测试。

## 5. 浏览器范围强制策略：上线前必须补齐

1. **可信策略来源**：将企业/产品 policy 在选择连接前传递到 Network Service，并进入相关 socket factory。不要接受网页、服务器指令或错误处理修改 Required。重定向按目标策略重新选择连接。
2. **池化隔离**：按策略、认证域和 fresh-4590 证明分隔 TCP/HTTP/2 连接池，会话复用与 H2 coalescing 必须遵守 Required；不得用历史非 4590 连接完成 Required 请求。明确 policy 更新时如何清理或排空既有连接。
3. **重试及代理**：连接失败、HRR、ECH fallback、CONNECT、HTTPS proxy、网络切换、备用地址/传输及代理自动重试不得悄悄降级 Required；需要时返回可观测硬错误。逐层定义客户端到代理、代理到目标的策略与认证要求。
4. **QUIC/HTTP/3**：目前不能声称支持。Required 流量须在路由决策前禁用 QUIC/H3 与 Alt-Svc 旁路，并验证 HTTP/2/1.1 over TCP 仍满足要求；Compatible 需要明确是否允许 H3 未应用该 PQC 策略。处理已有 H3 会话、Alt-Svc 缓存和连接竞速。
5. **PSK、0-RTT**：分清 full handshake、PSK+DHE（须有新 4590 交换）、PSK-only；不得用历史 Negotiated Group 代替 fresh exchange。检查缓存分区、票据接收和实际恢复条件。当前 Required 草案拒绝任何 session reuse，保持 0-RTT 关闭。
6. **认证不变**：保留现有证书链、信任根、域名、有效期、撤销和其他产品安全策略；不提供“PQC 例外”。错误证书不得因为正确组而通过。单独审核 FIPS 边界；未经独立确认不宣称原有验证仍覆盖改造模块。

TCP socket 草案仅覆盖新连接的局部策略。以上 HTTP 请求层、Network Service 等工作并未包含在四文件补丁中，不能将其当成已实现的浏览器级 Required。

## 6. 验收与灰度

厂商 CI 至少执行：
- 各目标平台完整 Release、Debug、禁用汇编版本；正常的现有 Chromium/BoringSSL 单元与浏览器回归；新增 EC 边界、10,000+ 独立 ECDHE 差分、非法点/长度输入、ASan/UBSan/TSan/fuzz、ABI/机器码 constant-time 与秘密清理检查。
- Disabled 与上游比较组列表、正常 TLS 行为、性能和认证；Compatible 对支持/不支持 4590 的服务端做双向互操作，以及 HRR、TLS 1.2 排除、切换策略；Required 对支持组做成功及认证负例，对不支持组、配置关闭、会话恢复、旧池化连接、H2 coalescing、自动重试与 H3 旁路做失败断言。
- Chromium ↔ 独立 Tongsuo/OpenSSL 参考服务端的真实 HTTPS 认证请求，检查实际协商 4590，而非仅 200 状态码或握手成功；至少 RSA/ECDSA 证书与 TLS 1.3 各 Cipher Suite。测试参考程序不引入浏览器运行时依赖。
- 真实 x86-64/ARM64 同硬件、同编译器和编译选项的基准，分别测生成、派生、客户端/服务端 KeyShare、端到端 TLS、并发吞吐、HRR、报文大小、内存及网络延迟/丢包。15% 差距目标为发布验收项，不能以虚拟机或 QEMU 时间替代物理平台实测。
- 预先配置回滚：Disabled 为默认；先实验环境、再可信域名白名单 Compatible，满足门槛且完成策略层互操作/负例后才启用 Required。无敏感秘密的聚合统计应区分新握手/恢复、实际组、HRR、错误原因、P95/P99、回退及重试。异常立即停止放量、还原 policy 并排空相关连接；Required 用户的降级须由可信管理策略明确授权，而不是自动静默回退。

发布阻塞条件：未知基线、任何未完成的 Required 旁路测试、缺失实机平台/侧信道审核、未解决的高风险安全问题、未满足既定性能预算，均不能标为生产就绪。

原始协议、通用移植及草案的详细版本和日志见 `base-extension/README.md`、`base-extension/manifest.json`、`base-extension/docs/CHROMIUM-INTEGRATION.md`、`base-extension/SECURITY.md`。本次原生优化的代码和证据见包根 README、`patches/`、`tests/`、`logs/`、`benchmarks/`；以实际测试结果和记录为准。
