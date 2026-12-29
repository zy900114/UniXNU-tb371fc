# TB371FC → UniXNU Format 2 移植迁移方案

本文把 `xiuyityer/UniXNU-tb371fc`（旧式实验仓库）与 `Denis0x00/UniXNU-j716f`
（同品牌、同 SM8250、同 iPadOS 17.7.11 的 Format 2 参考实现）对到本仓库的组件体系上。

## 1. TB371FC 已确认的板级硬件参数

### 触摸：Novatek NVT-ts-spi（GENI SPI）

来源：stock DTBO1 `/fragment@70/__overlay__/novatek@0`（`compatible = "novatek,NVT-ts-spi"`）
与旧仓库 `package/Tb371fcTouch/Tb371fcTouchBoard.h` 逐项吻合：

| 项目 | 值 |
| --- | --- |
| SPI 控制器 | SE14 / QUP wrapper 2（`SE_BASE = 0x00880000`, `SE_SIZE = 0x4000`；`QUP_BASE = 0x008c0000`, `QUP_SIZE = 0x2000`） |
| SMMU | stream ID `0x63`，SMMU base `0x15000000` |
| GCC | wrapper-2 S0 vote `0x52010`，`S0_CBCR 0x1e00c`，`CORE_CBCR 0x23270`，SPI 上限 9.6 MHz |
| TLMM / GPIO | base `0x0f000000`；GPIO 40–43 为 QUP14 SPI（6 mA，bias disabled）；RESET=56（低有效）；IRQ=68（上升沿）；PANEL_ID=82；tile north `0x900000` / south `0x500000` |
| 固件 | `novatek_ts_fw_boe.bin` / `novatek_ts_tm_fw.bin` 等（各 245,760 B，见 `proprietary-files.txt`） |

### 按键：PM8150 / PM8150B SPMI PON

来源：旧仓库 `package/Tb371fcButtons/Tb371fcButtonsCore.h` 与 stock DTBO1：

| 项目 | 值 |
| --- | --- |
| 电源键 / 音量下 | PM8150 PON PPID `0x008`，`RT_STS = 0x10` |
| 音量上 | PM8150 GPIO PPID `0x0c5`（低有效） |
| HID Consumer report2 | `power = 2`, `volume_up = 4`, `volume_down = 8`（本机不生成 Home 位） |
| 去抖 | 3 × 10 ms 采样，超过 DTS 的 15 ms 要求 |

### 显示、GPU、电源与无线

- 面板：NT36532 3K DSC 视频模式（BOE / 天马两版），24 bpp；DTBO timing 报
  `width=0x5c0(1472)`、`height=0x730(1840)`、h-front 201 / h-back 60 / h-pulse 12、
  v-front 26 / v-back 182 / v-pulse 2；`cont_splash_region@9c000000` = 35 MiB。
- GPU：`qcom,kgsl-3d0@3d00000`（Adreno 650，SPI 300，chipid `0x06050002`）+
  `qcom,gmu@3d6a000`（size `0x30000`）+ RSCC `0x3de0000` + GPUCC `0x3d90000` +
  kgsl-smmu `0x3da0000`；GPU 电源/时钟寄存器见旧仓库 `GpuPowerBoard.h`（与 pipa 同 SM8250）。
- 电池/充电：`qcom,pm8150b@2/qcom,qpnp-smb5`（`device_type = "battery"`），
  `chgr@1000`、`batif@1200`、`usb@1300`、`typec@1500`、`usb-pdphy@1700`；`qcom,fg-gen4` 在 DTBO 中 disabled。
- 无线：QCA6390 Wi-Fi + BT；音频：WCD938x / Bolero / WSA + TFA98xx 功放。
- 指纹：Goodix，`compatible = "goodix,fingerprint"`，IRQ `0x17`。

## 2. 旧仓库 package → Format 2 组件映射

| 旧仓库 `package/` | 目标 Format 2 归属 | 复用策略 |
| --- | --- | --- |
| `Tb371fcTouch` + `NovatekProtocol` + `QcomGeniSpi` | `ShengNovatekTouch` / `QcomGeniSpi` 或板级 `package/input` | **核心可复用**：已验证的 NVT-ts-spi 协议与 GENI SPI 实现，按新组件 ABI 适配 |
| `Tb371fcButtons` + `ShengHidInput` | `ShengHidInput` / `AppleKeyStoreState` 配套板级输入 | **核心可复用**：PM8150 PON/GPIO 解码与去抖逻辑 |
| `Tb371fcDisplay` | `GopFramebuffer` + 板级 `package/display` | **部分复用**：LEGACY GOP 呈现、扫描输出与回调框架；面板/背光几何需按 NT36532 复核 |
| `Tb371fcGpu` | `AdrenoFirmware` / `AdrenoPM4` / `ArmSmmu4K` + 板级 GPU 电源 | **部分复用**：A650 GMU/CP/ZAP 与 GpuPowerBoard 寄存器；配合已提取的 `a650_*` 固件 |
| `PlatformPower` + `RootLog` + `UfsProducerGate` | 板级 `package/storage` 与 `power` | **需重写/裁剪**：ApplePMGR 相关探针属于旧式 ABI  workaround |
| `Tb371fcEmbeddedFat` + `Tb371fcFastbootReturn` | UEFI 层（`uefi-tb371fc`） | 由 `UniXNURamDiskDxe` / `DarwinBoot` / `Tb371fcIoConsoleBdsDxe` 取代 |
| `scripts/build_v135.py` 等 | 不使用 | 旧式私有输入包构建，与 Format 2 不兼容 |

## 3. j716f 构建脚本分类

`Denis0x00/UniXNU-j716f/scripts/` 中的 5 个板级构建脚本分为两类：

- **OS ABI 通用部分（同 21H461 IPSW，可复用算法）**：
  `build-j716f-display-keystore.py` 中的 kernelcache 虚表槽位审计（如 `LEGACY_VTABLE_LEN=358`、
  `HID_VTABLE_LEN=207`、`XDCI_VTABLE_LEN=267`、`XHCI_VTABLE_LEN=299`）、ABI 头文件生成、
  `compile_late_init` 的 `__mod_init_func` 剥离，以及 `j716f-emit-prelink.py` 的 prelink 生成逻辑。
  这些值必须对本仓库 `ipsw-inputs/kernelcache.release.ipad7` 重新校验，不能无条件信任。
- **板级专用部分（必须重写）**：
  `build-j716f-storage-active.py` 的 `STORAGE_REL = 'kits/j716f/storage'`、
  `BRINGUP_EXPORTS` 中的 `_j716f_*` 符号、`libJ716fStorageBringup.a`，
  以及 `board.toml` 里 `os_overrides` 的 `embedded_components` 映射。
  需要先写出 TB371FC 自己的 `package/storage`、`display`、`input`、`power` 源码，再派生对应的构建脚本。

因此**本阶段不生成改名的空壳构建脚本**，避免制造「看起来能构建」的假象。

## 4. 待写文件与依赖顺序

1. **真机内存映射回填**（bring-up 时由 `uefi-tb371fc` 的 `Tb371fcEarlyHandoffLib` 输出）：
   `board.toml` `[payload.adt] owned_memory_size`、`dts/tb371fc.dts` memory 节点、
   `uefi-tb371fc` `MemoryMapLib.c` 与 `tb371fc.dsc`（framebuffer 几何与 FD 基址）。
2. **板级内核 archive 源码（已就位）**：`package/` 下 5 个 kit 共 118 个源码文件（另含 5 个 README）已迁移并校验：
   `input`（18，Novatek 触摸 + PM8150 按键 + 长按关机和弦）、`display`（8，NT36532 LEGACY GOP）、
   `gpu`（58，Adreno 650 + GMU + ArmSmmu4K）、`power`（9，PlatformPower / RootLog / UfsProducerGate）、
   `storage`（26，从 j716f 派生并板级改名）。
   其中 `input` / `display` / `gpu` 的 kit 内 `#include` 已闭环，`power` / `storage` 仍依赖 SoC 层、
   组件层与构建期生成的 ABI 头（详见各 kit 的 README）。
3. **构建脚本与 ABI 重新审计**：以 j716f 的 5 个脚本为模板，替换板级路径、符号与常量。
   **重要实测结论（2026-12-28）**：把 `ipsw-inputs/kernelcache.release.ipad7`（IM4P + LZFSE，
   解压后 46,415,900 B 的 arm64 Mach-O）用 `scripts/abi_audit.py` 跑 j716f 的 5 项 ABI 审计，
   **全部不匹配**（`IOAcceleratorES C2` 32 字节哈希、`IOMobileFramebufferLegacy` 构造链、
   `IOHIDDevice` / `AppleUSBXDCI` / `AppleUSBXHCI` vtable 边界）。虽然同为 `21H461`，
   但 j716f 使用的 kernelcache 变体与本仓库 `iPad_Pro_HFR_17.7.11_21H461_Restore.ipsw`
   （`iPad7,1`）的链接布局不同，**其所有硬编码 VA / vtable 槽位 / 指令哈希均不可照抄**，
   必须针对本 kernelcache 重新审计后生成 `OriginalHidDeviceABI.h`、
   `OriginalLegacyFramebufferABI.h` 及 USB ABI 头。

  作为重新审计的第一步，`scripts/abi_audit.py` 已从 `__PRELINK_INFO` 提取出本 kernelcache 的
   223 个预链接 kext 清单（`ipsw-inputs/prelink-kexts.json`），关键条目如下：

   | kext | `_PrelinkExecutableLoadAddr` | `_PrelinkKmodInfo` |
   | --- | --- | --- |
   | `IOHIDFamily` | `0xfffffff0052db6c0` / `0xfffffff0052e6840` | `0xfffffff007ae5d80` |
   | `AppleUSBXDCI` | `0xfffffff00556bfc0` | `0xfffffff007b28cc0` |
   | `IOMobileGraphicsFamily` | `0xfffffff0055f5140` | `0xfffffff007b2e5c0` |

   下一步据此结合 `__PLK_TEXT_EXEC` / `__PLK_DATA_CONST` 扫描定位各类的 vtable 与纯虚槽位。

   **2026-12-28 深入审计进展**：本 kernelcache 的 `__DATA_CONST` / `__PLK_DATA_CONST` 中，
   vtable 函数指针以 arm64e PAC 形式存储，需交换 32 位半字还原真实内核 VA
   （例：`0x0774b810fffffff0` → `0xfffffff00774b810`）。按此规律在内核 `__DATA_CONST`
   中精确找到 **3 个长度 207 的 vtable 候选**（与 j716f 的 `HID_VTABLE_LEN=207` 一致）：

   | 候选 vtable VA | slot 0 | slot 171 / 173 | slot 180（纯虚） |
   | --- | --- | --- | --- |
   | `0xfffffff0071694a8` | `0xfffffff00780b060` | `0xfffffff00780b7b8` / `0xfffffff00780b9f4` | `0xfffffff00780bce8`（仅出现 1 次） |
   | `0xfffffff00716b1a0` | `0xfffffff00780e8ec` | 同上 | `0xfffffff00780bce8`（仅出现 1 次） |
   | `0xfffffff007169e98` | `0xfffffff00774b56c` | `0xfffffff00780bcd8` / `0xfffffff00780ce64` | `0xfffffff00780bd7c`（仅出现 1 次） |

   三者均满足 `EXPECTED_HID_PURE_SLOTS=[180]` 的「纯虚槽目标仅出现一次」特征；
   前两者共享 171/173/180/181 实现，为同一继承族。`IOHIDDevice` 类名字符串位于
   `__PRELINK_TEXT` 的 `0xfffffff0052e7e82`，但 IOHIDFamily 的 `__PLK_TEXT_EXEC` 中未找到
   直接 `ADRP/ADD` 引用，需通过 `OSMetaClass` 间接结构完成最终类名绑定后再生成 ABI 头。
4. **IPSW / Data seed 输入**：`./unixnu ipsw fetch` 在 macOS runner 上提取 root volume UUID
   （`04769D26-2CA0-4825-B443-E2E5F88300F2` 已来自 OS profile）、trust cache 与 Data seed。
   **注意**：`configs/tb371fc_defconfig` 的 `CONFIG_XNU_OWNER_DATA_VOLUME_UUID` 目前仍是
   `REQUIRED_DATA_VOLUME_UUID` 占位符，必须等 Data seed 生成后回填其真实 APFS Data 卷 UUID，
   否则内核虽能编译，但 Data 卷挂载不会匹配。
5. **UEFI 构建**：补齐 Mu-Silicium 公共层，编译 `SILICIUM_UEFI.fd`，
   核对 `board.toml` `[firmware]` 的 `config` / `dsc` / `fd` / `packages`。
6. **按官方顺序构建**：`./unixnu fetch` → `kernel` → `build package` → `firmware` → `payload` → `bootimg`。
7. **真机首次点亮（不写分区优先）**：`board.toml` 已配 `boot_menu_theme = "oc-like"`，
   `uefi-tb371fc` 带有 `Tb371fcIoConsoleBdsDxe` + `UniXNU` 启动应用，将来可提供双系统选择界面。
   但启动菜单只在「启动前」选择，无法挽救启动中挂死；因此首次点亮按**零分区写入**顺序进行：
   - 首选 `fastboot boot boot.img`（不写任何分区，重启即回 ZUI）；
   - 若 ABL 拒绝 `fastboot boot`，采用 `cyjin-yl` 已在本机型验证的 `tb-bootmenu` + SD 卡
     kexec 路线（镜像放 SD 卡，平板分区不动）；
   - 只有系统稳定点亮后，才考虑把菜单固化进 `recovery_a` 做正式双系统。
   全程保留 ZUI 16.0.474 官方线刷包与 9008 救砖手段兜底；内核在 11 个板级桥接符号未替换前
   仅供获取早期日志，不得当作可用系统。

> 风险提示：在步骤 1–6 完成前，任何产物都不可刷入真机。
