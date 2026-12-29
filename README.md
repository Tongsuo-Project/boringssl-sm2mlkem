# SM2-MLKEM768 for BoringSSL

为 Chromium 系浏览器增加 TLS 1.3 混合密钥协商 **curveSM2MLKEM768（IANA Group 4590）**，将 SM2 ECDHE 与 ML-KEM-768 组合，实现国密与抗量子密钥协商。

本项目提供 BoringSSL 补丁、x86-64 / ARM64 原生 SM2 优化，以及 Chromium HTTPS 接入补丁草案。复用 BoringSSL 的 ML-KEM 实现，沿用现有 RSA/ECDSA 证书和 TLS 1.3 密码套件，无需引入 Tongsuo 或 OpenSSL 运行时依赖。默认关闭，按需启用。

## 快速接入

**第一步：选择与浏览器匹配的 BoringSSL 补丁。**

| 目标基线 | 补丁 | 应用方式 |
|---|---|---|
| Chromium 159.0.8154.112 / 131 | [通用 SM2 + TLS 1.3](base-extension/patches/) | `--portable` |
| BoringSSL main（`f24cd3cd`） | [原生优化版](patches/main-complete/) | 默认 |

具体支持的 commit 见 [版本矩阵](base-extension/manifest.json) 和 [优化版 manifest](manifest.json)。

**第二步：应用 BoringSSL 补丁。** 以下以 Chromium checkout 为例，先完成源码同步：

```bash
git clone https://github.com/Tongsuo-Project/boringssl-sm2mlkem.git
cd boringssl-sm2mlkem

BSSL=/path/to/chromium/src/third_party/boringssl/src
git -C "$BSSL" rev-parse HEAD
python3 scripts/apply_patch.py "$BSSL" --portable --dry-run
python3 scripts/apply_patch.py "$BSSL" --portable
```

脚本自动核对实际 commit 并应用匹配的补丁。使用独立 BoringSSL main 优化版时，检出 manifest 指定的上游 commit，去掉 `--portable` 即可。

**第三步：接入 Chromium。** 参考 [Chromium 159 网络栈补丁](base-extension/patches/chromium-159-browser/) 与 [浏览器集成指南](docs/BROWSER-INTEGRATION-ZH.md)，完成 feature flag、组配置、编译和 HTTPS 互操作测试。草案提供三种连接策略：

- **Disabled（默认）**：保持上游行为。
- **Compatible**：支持 4590，同时保留兼容组。
- **Required**：新建 TCP TLS 连接必须协商 4590，并执行新的完整握手。

## 性能

原生优化版在支持 ADX/BMI2 的 x86-64 环境下，SM2 ECDHE 性能已接近 BoringSSL 内置 P-256：

| 操作 | P-256 | SM2 | 耗时增加 |
|---|---:|---:|---:|
| 密钥生成 | 8.18 μs | 9.39 μs | 14.8% |
| ECDHE 共享秘密计算 | 48.62 μs | 54.23 μs | 11.5% |

测试环境、原始数据和复现方式见 [性能报告](docs/NATIVE-OPTIMIZATION-EN.md)。

## 验证与文档

已通过 x86-64 / ARM64（QEMU）各 10,005 组独立 ECDHE 差分测试，以及使用 Tongsuo 和 OpenSSL 的 TLS 1.3 group 4590 互操作测试。当前为工程评估版本，ARM64 实机性能、历史版本原生优化移植、完整 Chromium 构建与浏览器级策略验收待完成。

- [浏览器集成指南](docs/BROWSER-INTEGRATION-ZH.md) · [版本支持矩阵](base-extension/SUPPORT.md)
- [原生优化与性能](docs/NATIVE-OPTIMIZATION-EN.md) · [测试报告](tests/independent/REVIEW.md) · [安全审查](docs/SECURITY-OPTIMIZATION.md)
- [协议规范（Draft-04）](https://datatracker.ietf.org/doc/html/draft-yang-tls-hybrid-sm2-mlkem-04) · [源码来源与许可证](base-extension/docs/LICENSES.md)
