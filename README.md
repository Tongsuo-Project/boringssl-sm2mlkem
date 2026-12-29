# BoringSSL SM2–ML-KEM-768：浏览器厂商集成交付包

**版本：工程验收候选（2026-12-29），非生产批准。** 目标是让已支持 X25519MLKEM768 的基于 Chromium 的产品支持 TLS 1.3 group 4590（curveSM2MLKEM768）。本仓库包含可独立重建并构建 BoringSSL main 优化源码的六个可逐一审查的 Git patch、旧版本兼容补丁、浏览器 TCP socket 适配草案、独立测试和测量数据。默认不启用 4590，不改变证书校验、TLS 1.2、现有混合组或 ML-KEM 算法，不依赖 OpenSSL/铜锁运行时。

## 一页决策：你现在能用哪一份？

| 浏览器/BoringSSL 基线（先以 DEPS 验证实际 Commit） | 功能 | 本包原生优化 |
|---|---|---|
| BoringSSL main `f24cd3cd5e22fcfda0080cfe2da127db5b26e8d3` | 原生 SM2 ECDHE + TLS 1.3 4590 | 六个完整 patch；x86-64 真机虚拟化环境、ARM64 QEMU 正确性 |
| 已应用上一版 main Phase 1/2 | 同上 | 四个增量 patch（识别 exact tree，允许 git am Commit hash 不同） |
| Chromium 159 Stable `7968531b8f882e3ab4c38fac8d8674231f40442e` | 旧版通用曲线 + 4590 | **尚未移植这次原生优化**；浏览器 socket 草案未编译 |
| Chromium 131 `cd95210465496ac2337b313cf49f607762abe286` | 旧版通用曲线 + 4590 | **尚未移植这次原生优化**；历史兼容，不建议生产 |
| Chromium 140 `0a0009998fa180695f3e2071805dc03c9a5f3124` | 仅曲线阶段 | 不可作为完整 4590 部署 |
| 其他 fork/commit | 需 port + code review + 测试 | 脚本拒绝猜测或强行应用 |

**不要将最新 main 直接覆盖浏览器 vendored BoringSSL。** main 优化版与 Stable 通用版是不同基线。先从 Chromium 对应 release 的 DEPS 及本地 BoringSSL checkout 确认实际 commit；本包浏览器适配草案只针对 Chromium 159.0.8154.112 的对应源文件。详见 [浏览器技术负责人操作指南](docs/BROWSER-INTEGRATION-ZH.md)。

## 1. 从源码到 patch

在 Chromium checkout 根目录执行 `git rev-parse HEAD`、`git grep -n boringssl_revision -- DEPS`，并核对 `git -C third_party/boringssl/src rev-parse HEAD`。厂商 fork 以实际 checkout 的 commit 和 tree 为准；不能只看 Chromium 主版本号。确认工作区干净并切出 vendor 专用分支。

### 对 exact main 基线或已应用原 Phase1/2 main 的厂商

先单独验证 BoringSSL，示例路径（将 PACKAGE 替换为本仓库 checkout 的绝对路径）：

```sh
PACKAGE=/path/to/sm2-native-optimized
SRC=/path/to/boringssl
git -C "$SRC" status --short
git -C "$SRC" rev-parse HEAD
python3 "$PACKAGE/scripts/apply_patch.py" "$SRC" --dry-run
python3 "$PACKAGE/scripts/apply_patch.py" "$SRC"
git -C "$SRC" log -6 --oneline
git -C "$SRC" rev-parse 'HEAD^{tree}'
# 预期 tree：0e850e49f59f4d04ab0345b56d859f2bca9d1f81
```

脚本选择全量或增量 patch，在临时 Git index 中预检查完整序列、验证最终 tree、防止重复应用及未知基线、执行 Git am 并检查结果。已在 clean main checkout 完成全量实际 apply 和 dry-run；增量四补丁已实际 Git am 检查。Commit ID 可能因本地 committer 元数据改变，tree 必须一致。

若厂商实际为受支持的 Stable 或 131，**仅显式**允许首次交付的通用实现：
```sh
python3 "$PACKAGE/scripts/apply_patch.py" "$SRC" --portable --dry-run
python3 "$PACKAGE/scripts/apply_patch.py" "$SRC" --portable
```
若未知 commit 或厂商有本地修改，应由维护人员在隔离分支完成接口级移植，核对 EC、ML-KEM、TLS 与生成文件差异。禁止在生产 checkout 使用模糊套用。回退使用 vendor 分支/固定原 commit，不破坏其他补丁。

为避免在 Git 历史中重复存放上游整棵源码，本公开仓库**不提交打包的 BoringSSL 源码归档**。完整 main 候选源码可以从固定上游 commit 及六个 patch 重建（含新增/修改后的实现、生成汇编、头文件、GN/CMake 列表、原始上游测试代码），并验证最终 Git tree：

```sh
git clone https://github.com/google/boringssl.git boringssl
git -C boringssl checkout --detach f24cd3cd5e22fcfda0080cfe2da127db5b26e8d3
python3 scripts/apply_patch.py boringssl --dry-run
python3 scripts/apply_patch.py boringssl
git -C boringssl rev-parse 'HEAD^{tree}'
# 0e850e49f59f4d04ab0345b56d859f2bca9d1f81
```

请从本仓库根目录运行上述命令（或在已获取相同 commit 的 BoringSSL checkout 上应用）。完整源码归档也可作为 GitHub Release 的单独附件分发（以实际发布的附件为准）。它不是 Chromium 全仓库。

## 2. 独立构建及复核

```sh
python3 "$SRC/crypto/fipsmodule/ec/generate_sm2_base_table.py" --check
(cd "$SRC" && go run ./util/pregenerate -clang= -check)
cmake -S "$SRC" -B /tmp/sm2-bssl-build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build /tmp/sm2-bssl-build --target crypto ssl
c++ -O3 -DBSSL -Wno-deprecated-declarations -I"$SRC/include" -I"$SRC" \
  "$PACKAGE/benchmarks/ecdh_compare.cc" /tmp/sm2-bssl-build/libcrypto.a -pthread -o /tmp/sm2-ecdh-bench
/tmp/sm2-ecdh-bench
```

在目标 x86-64/ARM64 Windows/Linux/macOS 各自构建，保留原有 GN/perlasm 工具链与 build flags；不在 TLS 中判断对端 OS。编译时决定目标机器架构/ABI，x86 运行时由本地 BoringSSL CPU capability 选择 BMI2+ADX 或普通汇编；ARM64 使用对应内核。没有外部库运行时依赖。生产发布需跑完整的 upstream tests、sanitizers、fuzz、ABI 与 side-channel review。QEMU 不是性能验收。

## 3. 接入 Chromium

首先确定浏览器本地 DEPS 所定版本已经具备 4590；**不直接把 BoringSSL main 性能结果套用到 Stable。** 在 exact Chromium 159 源码中，可参考 `base-extension/patches/chromium-159-browser/0001-draft-tcp-socket-opt-in.patch`，先运行 `git apply --check`。该适配草案未完成 full Chromium 编译，不能直接发布。

产品策略应由可信的浏览器/企业配置设置：

- Disabled（默认）：完全保留既有行为；feature gate 关闭。
- Compatible：明确 Supported Groups 顺序，允许 4590 和兼容组；默认只送一个大 hybrid share 并保留小 share，不默认同时送两个大混合 share。对端不支持 4590 可以按产品策略协商其他组。
- Required：仅 4590、TLS 1.3，强制新鲜完整交换、禁用 session reuse/PSK-only 与 0-RTT，握手结束检查真实 group 4590；任何失败必须阻断而非透明降级。连接池/HTTP2 coalescing、重定向/重试、代理、Alt-Svc/HTTP3/QUIC 路径均必须实现同一策略。原浏览器证书链、主机名、身份验证要求必须保留。

见 [详细集成说明](docs/BROWSER-INTEGRATION-ZH.md) 和 [原始 Chromium 草案设计](base-extension/docs/CHROMIUM-INTEGRATION.md)。厂商需在完整 Chromium checkout 上使用自己的 GN/Ninja 工具链实际编译并执行 browser/net 单元测试和真实 HTTPS over TCP 互操作；HTTP/3/QUIC 不在本次正式交付范围。

## 4. 实测结果与验收状态

最终候选 Git commit `7e8fa45e6008cb8e8ab4cad47e53a09c546755af`。Linux x86-64 Xeon Platinum 8573C 虚拟化环境，GCC 14.2 Release -O3 -DNDEBUG，CPU8 绑核，3 次重复每次每曲线 500 个 key generation / derive 样本，中位数：

| 操作 | 原通用 SM2 | P-256 | 最终 SM2 | 差距 |
|---|---:|---:|---:|---:|
| Generate | 126.44 μs | 8.18 μs | 9.39 μs | +14.8% |
| ECDH derive | 134.81 μs | 48.62 μs | 54.23 μs | +11.5% |

两项均达到此次现代 x86 CPU 15% 目标，keygen 余量很小。屏蔽 ADX/BMI2/AVX2 后，P-256 8.49/43.72 μs、SM2 10.33/57.01 μs，尚未达标。**实际 ARM64 性能未测**；不能宣称双架构均达标。KeyShare 每组 1000 次原始数据与独立 benchmark：`logs/window-keyshare.csv`；详细过程与安全限制参见 `docs/NATIVE-OPTIMIZATION-EN.md` 和 `tests/independent/REVIEW.md`。

最终 x86 默认、x86 feature-mask、ARM64 QEMU 各 10,005 组 ECDHE 与独立 OpenSSL 按字节一致（每配置 38 个前导零 secret）；各 82,344 个独立 EC field/point 边界比较，另各 1,378 个 signed-radix64 标量边界，均通过。同组 4590 的 10 次 RSA/ECDSA 双向 TLS 1.3 普通 TCP 互操作通过。ARM64 Linux cross-build 完成，实际原生汇编指令交叉生成/模拟验证；未在真实 ARM64、Windows、macOS 原生浏览器环境运行。详见日志与安全审查。

## 5. 上线前 Checklist

- [ ] 自己的浏览器 DEPS 与 vendor branch 精确审查；如果是 Stable，需要完成原生优化移植。
- [ ] 所有目标 OS 和 CPU 的 clean full Chromium/BoringSSL builds、回归、ASan/UBSan/TSan、扩大 fuzz、实际 ABI/unwind 验证。
- [ ] x86-64 和 ARM64 实机性能均达到所需目标；同时比对不支持 CPU 加速的情形。真实弱网、ClientHello 大小、吞吐、HRR、并发。
- [ ] 完成机器码层恒定时间、秘密清理、异常点、高风险问题与独立安全审查。不得声称原 FIPS 验证覆盖修改版本。
- [ ] 审计 Required 的池、重试、代理、HTTP/2、QUIC 应用层隔离；明确 0-RTT、恢复和 rollout/rollback。
- [ ] 保持 Disabled 上游的测试和身份认证语义，先封闭试点后受控灰度。

## 6. 包结构

- 完整 main 源码：由本 README 所列固定 BoringSSL 上游 commit 及 `patches/main-complete/` 重建；不将上游源码归档及构建产物提交入 Git。
- `patches/main-complete/`：从固定原始 main 的 6 个独立补丁；`patches/*.patch`：从原 Phase1/Phase2 后的 4 个性能增量补丁。**两套二选一，勿全部应用。**
- `manifest.json`、`scripts/apply_patch.py`：精确版本/最终 Git tree 验证和 dry-run。
- `base-extension/`：原交付完整项目，多版本通用补丁、浏览器适配草案、规范调查、历史回归和许可证资料。
- `tests/`、`benchmarks/`、`logs/`：新增原生后端的独立测试、复现脚本、测量数据、脱敏命令输出、Git apply 检查。
- `docs/`：厂商接入、安全/优化说明；`SHA256SUMS`：包内文件哈希。

许可证与 provenance：SM2 专用 Montgomery/点运算移植自 GMSM MIT，ARM64 域加减适配 OpenSSL Apache-2.0，BoringSSL 原有 perlasm/选择器与生成方式保留。详见原始源文件许可头、`tests/arm64/SM2-ARM64-PORT.md`、`tests/x86/README.md` 及 `base-extension/docs/`。没有引入 OpenSSL、Tongsuo 或 GMSM 运行时依赖。规范依据 Draft-04 及 RFC 8998；发布使用前复核最新 IETF/IANA 文档与本地策略要求。

公开发布说明：本仓库保留上游及移植代码原有许可声明；新编写的辅助脚本、测试和文档尚未指定独立许可，后续由项目维护者明确。详见 [上游许可证与来源](base-extension/docs/LICENSES.md)。公开的本地互操作日志已脱敏 TLS 测试会话值及临时构建目录，测量数据、算法结果和测试状态保留；`SHA256SUMS` 对应公开版文件。
