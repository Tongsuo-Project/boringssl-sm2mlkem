# SM2-MLKEM768 for BoringSSL

Enable SM2-MLKEM768 hybrid post-quantum key exchange in Chromium-based browsers.

为 Chromium 系浏览器增加 TLS 1.3 **curveSM2MLKEM768（IANA Group 4590）** 混合密钥协商，结合 SM2 ECDHE 与 ML-KEM-768。

- **最小化集成**：沿用 BoringSSL 和现有 ML-KEM 实现，无需引入 Tongsuo 或 OpenSSL 运行时依赖。
- **保持现有生态**：继续使用现有 RSA/ECDSA 证书、TLS 1.3 密码套件和身份认证体系。
- **高性能**：实测 ADX/BMI2 x86-64 优化版 SM2 ECDHE 耗时与 BoringSSL P-256 相差 15% 以内。
- **互操作与灰度**：已通过 Tongsuo、OpenSSL 的 TLS 1.3 group 4590 互操作验证；默认关闭，按需启用。

[浏览器集成指南](docs/BROWSER-INTEGRATION-ZH.md) · [性能报告](docs/NATIVE-OPTIMIZATION-EN.md) · [协议规范](https://datatracker.ietf.org/doc/html/draft-yang-tls-hybrid-sm2-mlkem-04)

## 性能

在支持 ADX/BMI2 的 x86-64 环境下，BoringSSL main 原生优化版的混合 KeyShare 耗时如下（中位数，μs）：

| TLS 1.3 Supported Group | Client Generate | Server Encap | Client Decap |
|---|---:|---:|---:|
| X25519MLKEM768 | 44.69 | 81.72 | 58.79 |
| curveSM2MLKEM768 | 37.85 | 96.14 | 79.93 |

SM2 密钥生成 9.39 μs（P-256：8.18 μs）；ECDHE 共享秘密计算 54.23 μs（P-256：48.62 μs）。差距分别为 14.8% 和 11.5%。详见[基准数据及复现方法](docs/NATIVE-OPTIMIZATION-EN.md)。

## 快速接入

| 源码基线 | BoringSSL 补丁 | 应用选项 |
|---|---|---|
| Chromium 159.0.8154.112 / 131 对应版本 | [通用实现](base-extension/patches/) | `--portable` |
| BoringSSL main（`f24cd3cd`） | [x86-64 / ARM64 原生优化版](patches/main-complete/) | 默认 |

已有 Chromium checkout 的工程师可在同步源码后执行：

```bash
git clone https://github.com/Tongsuo-Project/boringssl-sm2mlkem.git
cd boringssl-sm2mlkem
BSSL=/path/to/chromium/src/third_party/boringssl/src
python3 scripts/apply_patch.py "$BSSL" --portable --dry-run
python3 scripts/apply_patch.py "$BSSL" --portable
```

脚本匹配实际 BoringSSL commit。原生优化版使用 [manifest](manifest.json) 指定的上游 commit，去掉 `--portable`。随后参考 [Chromium 159 HTTPS 网络栈适配补丁草案](base-extension/patches/chromium-159-browser/) 和 [集成指南](docs/BROWSER-INTEGRATION-ZH.md) 配置连接策略、构建和验证。

## 验证与文档

BoringSSL 优化版已通过 x86-64 与 ARM64（QEMU）各 10,005 组独立 ECDHE 差分测试。当前为工程评估版本，待完成完整 Chromium 构建、浏览器级策略验收、Stable 原生优化移植及 ARM64 实机性能验证。

[版本支持矩阵](base-extension/SUPPORT.md) · [独立测试报告](tests/independent/REVIEW.md) · [安全审查](docs/SECURITY-OPTIMIZATION.md) · [源码来源与许可证](base-extension/docs/LICENSES.md)
