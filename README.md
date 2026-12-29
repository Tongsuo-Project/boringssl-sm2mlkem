# SM2-MLKEM768 for BoringSSL

Enable SM2-MLKEM768 hybrid post-quantum key exchange in Chromium-based browsers.

为 Chromium 系浏览器增加 TLS 1.3 **curveSM2MLKEM768（IANA Group 4590）** 混合密钥协商，结合 SM2 ECDHE 与 ML-KEM-768。

- **一键接入**：自动识别 Chromium Stable、131 及固定 BoringSSL main 基线，安装对应原生优化补丁。
- **保持现有生态**：复用现有 ML-KEM、证书、TLS 密码套件和身份认证；无需 Tongsuo 或 OpenSSL 运行时依赖。
- **高性能**：使用 x86-64 / ARM64 原生 SM2 优化，现代 x86-64 上的 ECDHE 性能接近 BoringSSL P-256。
- **互操作与灰度**：支持与 Tongsuo、OpenSSL 协商组 4590；默认关闭，按需启用。

[浏览器集成指南](docs/BROWSER-INTEGRATION-ZH.md) · [性能与测试报告](docs/VERSION-PORTS.md) · [协议规范](https://datatracker.ietf.org/doc/html/draft-yang-tls-hybrid-sm2-mlkem-04)

## 快速接入

已有 Chromium 源码的工程师在完成源码同步后执行：

```bash
git clone https://github.com/Tongsuo-Project/boringssl-sm2mlkem.git
python3 boringssl-sm2mlkem/scripts/apply_patch.py /path/to/chromium/src
```

也可传入独立 BoringSSL 源码目录。支持 Chromium **159.0.8154.112、131.0.6778.85** 对应的精确 DEPS 基线及固定 main，自动匹配 Commit、检查补丁并应用；加 `--dry-run` 可仅检查。

浏览器网络栈启用方式见 [集成指南](docs/BROWSER-INTEGRATION-ZH.md) 及 [Chromium 159 适配草案](base-extension/patches/chromium-159-browser/)。已有通用版安装可直接增量升级。

## 性能

Chromium Stable 对应 BoringSSL 优化版，x86-64 ADX/BMI2 环境：

| TLS 1.3 KeyShare | Client Generate | Server Encap | Client Decap |
|---|---:|---:|---:|
| X25519MLKEM768 | 47.69 μs | 83.71 μs | 60.22 μs |
| curveSM2MLKEM768 | 39.16 μs | 97.56 μs | 80.54 μs |

| BoringSSL 基线 | SM2 密钥生成较 P-256 增加 | SM2 ECDHE 较 P-256 增加 |
|---|---:|---:|
| main | 14.8% | 11.5% |
| Chromium Stable | 14.94% | 11.84% |
| Chromium 131 | 15.13–15.27% | 10.68–10.69% |

以上为算法微基准；131 密钥生成尚略超 15% 目标。原始数据、旧 CPU 路径、ARM64 验证及发布状态见[多版本报告](docs/VERSION-PORTS.md)。

## 验证与文档

三个基线采用同一套 SM2 原生算术和协议实现；各版本的实测证据见多版本报告。当前为工程评估版本，完整 Chromium 产品构建、ARM64 实机性能、各目标平台及独立安全验收待完成。

[版本与补丁清单](manifest.json) · [原生优化设计](docs/NATIVE-OPTIMIZATION-EN.md) · [安全审查](docs/SECURITY-OPTIMIZATION.md) · [源码来源与许可证](base-extension/docs/LICENSES.md)
