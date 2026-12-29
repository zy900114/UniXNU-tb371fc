# UniXNU-tb371fc（Format 2 骨架）

联想小新 Pad Pro 12.7 2023（TB371FC / SM8250 / 骁龙 870）的 UniXNU 官方格式 2 设备仓库骨架。
目标 OS profile：`ipados-17.7.11-21H461`。

> **状态：骨架，不可构建、不可刷机。** 所有 `REQUIRED_` 字段和硬件数值都还没有在真机上测量，
> 填补完成前 `./unixnu defconfig` / `fetch` / `build` 都不会产出可用镜像。

## 1. 真机体检结论（来自 `fastboot getvar all`）

| 项目 | 实测值 | 对移植的意义 |
| --- | --- | --- |
| `product` | `spinel` | 不是早期文档里的 `sphtinel`，以实测为准；`ro.product.board` 同为 `spinel` |
| `ro.build.display.id` | `TB371FC_CN_OPEN_USER_Q00028.1_U_ZUI_16.0.474_ST_241129` | ZUI 16.0.474（2024-11-29 构建），用于匹配官方线刷包 |
| `MemTotal` | `7891120 kB` ≈ 7.52 GiB | 8 GiB 内存 SKU；物理 bank 仍需从 stock DTB 确认 |
| `unlocked` | `yes` | Bootloader 已解锁 |
| `secure` | `yes` | ABL 仍报告 secure，注意 AVB / 签名策略 |
| `kernel` | `uefi` | ABL 为 UEFI 内核，支持 Mu-Silicium UEFI 路线 |
| `variant` | `SM8 UFS` | SM8250 + UFS 存储 |
| `slot-count` / `current-slot` | `2` / `b` | A/B 双槽；`slot-unbootable:a:yes`、`slot-retry-count:a/b:6` |
| `boot_a` / `boot_b` | `0x6000000` = 96 MiB | 启动镜像分区上限 `100663296` 字节 |
| `super` | `0x300000000` = 12 GiB | 动态分区；`has-slot:system:no` |
| `userdata` | `0x1A1DDD3000` ≈ 104.47 GiB | 对应 128 GB 版本 |
| `max-download-size` | `805306368` = 768 MiB | 单次 fastboot 下载上限 |
| `parallel-download-flash` | `yes` | 支持并行刷写 |
| 分区布局 | 标准高通 A/B + `uefivarstore`、`uefisecapp_a/b`、`imagefv_a/b`、`dtbo_a/b`、`vbmeta_a/b`、`recovery_a/b`、`xbl_a/b`、`abl_a/b` | **没有 `vendor_boot`**，启动镜像直接刷 `boot_a`/`boot_b` |
| UFS LUN 映射 | 6 个 LUN（`sda`~`sdf`）；`boot_a=sde11`、`boot_b=sde34`、`dtbo_a=sde17`、`dtbo_b=sde40`、`super=sda6`、`userdata=sda15` | 完整的分区号对照见 [hardware-baseline.md](docs/hardware-baseline.md) |
| `serialno` / `hw-revision` | `HA1YGQ92` / `20001` | 记录供设备识别 |
| `version-bootloader` / `version-baseband` | 空 | 联想未填充，需从系统侧确认固件版本 |

## 2. 参考来源

- 官方模板：[UniXNU/UniXNU `examples/device`](https://github.com/UniXNU/UniXNU/tree/main/examples/device)
- 官方迁移指南：<https://unixnu.com/zh/porting/migration>
- **最佳板级参考**：[Denis0x00/UniXNU-j716f](https://github.com/Denis0x00/UniXNU-j716f) + [Denis0x00/uefi-j716f](https://github.com/Denis0x00/uefi-j716f)
  —— 同为联想小新 Pad（TB-J716F）、同为 SM8250、同为 iPadOS 17.7.11 (21H461)，且已有 14 个适配区的实测记录。
- 旧式实验仓库：[xiuyityer/UniXNU-tb371fc](https://github.com/xiuyityer/UniXNU-tb371fc)
  —— 可复用其 Adreno650 / Touch / Buttons / Display 源码思路，但它是构建输入私有、不可独立构建的旧格式。

**注意：j716f 与 tb371fc 是两块不同的板子。** 屏幕、触摸、按键、内存映射、DTB/DTBO 都不同，
绝不能把 j716f 的镜像或硬件数值直接套到 TB371FC 上。

## 3. 官方构建链当前进度（GitHub Actions `macos-26` 全流程通过）

已跑通官方 `./unixnu release` 全部步骤（GitHub Actions run #52444987416，`os=17` / 4k / native）：

| 步骤 | 结果 |
| --- | --- |
| `kernel` | ✅ `kernel.macho` 52,031,488 B，SHA-256 `3e44a1668808e6fd08cfad991dd3eacb4dc844f1940d114dfa057851dde11438` |
| `package` | ✅ EDK2 `UniXNUPkg` 编译完成 |
| `payload` | ✅ `payload.img` 83,886,080 B，SHA-256 `1d028022f80c39f52b9717002313f1b3f2508647301384299de9e0012c773e51` |
| `firmware` | ✅ `SILICIUM_UEFI.fd`（Mu-Silicium/Mu basecore 全量构建） |
| `bootimg` | ✅ **`boot.img` 84,258,816 B**，SHA-256 `93f8c51a9daeb4c96c01060c2fbed8e2dbe05c186efa5db816f53720276b2a9e` |

Debian 13 本地也用官方 Linux XNU 工具链（`/opt/unixnu-linux`）验证过 `kernel`、`build package`、`payload` 三步。

**注意：这个 `boot.img` 还不能刷机/开机。** 当前 `configs/tb371fc_defconfig` 临时关闭了
`CONFIG_XNU_NATIVE_LEGACY_DISPLAY` 和 `CONFIG_XNU_OWNER_DATA_MOUNT`（均需板级 archive /
macOS Data seed），并由 `package/board/Tb371fcBoardStubs.c` +
`scripts/build-tb371fc-board-active.py` 提供 12 个链接桥接符号；内存窗口与 UEFI FD 基址仍是候选值。

## 4. 当前已确认的硬件基线

完整记录见 [hardware-baseline.md](docs/hardware-baseline.md) 与 [porting.toml](porting.toml)：

- **设备**：`TB371FC` / `spinel` / SM8250 / 8 GiB / 128 GB（ZUI 16.0.474_ST_241129，线刷包 ZUI 15.0.154_DEV_230507，两者 LUN 0 GPT 关键分区一致）。
- **分区**：`userdata` `first_lba=3308072`、`last_lba=30693370`、`lba_bytes=4096` 已写入 `board.toml`；`boot_a/b` 96 MiB；无 `vendor_boot`。
- **硬件**：QCA6390 Wi-Fi/BT、NT36532 3K DSC 面板（BOE/天马）、Novatek NVT-ts-spi 触摸、Goodix 指纹、PM8150B/SMB5 电池充电、Adreno 650 + GMU、WCD938x/Bolero/WSA 音频。
- **固件**：Adreno 650 GPU、Novatek（BOE/TM 两版）、TFA98xx 功放共 13 个固件已提取并写入 `proprietary-files.txt`（含 SHA-256）。
- **IPSW**：官方 CDN 直链与 SHA-256 已写入 `board.toml`；`chip_id = "8011"`、`kernelcache.release.ipad7` 与三个 trustcache 已按需提取到 `ipsw-inputs/`。
- **UEFI**：[uefi-tb371fc](../uefi-tb371fc) 的 `tb371fcPkg` 骨架已从 `uefi-j716f` 派生（66 个文件，引用校验 0 缺失）。

仍缺的输入（详见 [hardware-baseline.md](docs/hardware-baseline.md) 与 [porting-plan.md](docs/porting-plan.md)）：

1. **板级显示与存储 archive**：替换 `Tb371fcBoardStubs.c` 的 12 个临时桥接符号，重新打开 `CONFIG_XNU_NATIVE_LEGACY_DISPLAY` 与 `CONFIG_XNU_OWNER_DATA_MOUNT`；
2. **macOS Data seed**：由 macOS runner 生成，并回填 `CONFIG_XNU_OWNER_DATA_VOLUME_UUID`；
3. 真机运行时内存 bank 与 UEFI/ABL 保留区 → 回填 `owned_memory_size`、`dts/tb371fc.dts` 与 `uefi-tb371fc` 的 `MemoryMapLib.c`；
4. WLAN / 蓝牙主固件与归一化 DTB0+DTBO1 的 SHA-256。

详细的旧仓库组件映射、真实寄存器/GPIO 参数与文件级迁移顺序见 [porting-plan.md](docs/porting-plan.md)。

## 5. 官方构建顺序（GitHub Actions 已全部跑通）

```sh
# 在 UniXNU 主仓库目录下，DEVICE_DIR 指向本仓库
./unixnu defconfig tb371fc_defconfig -D ../UniXNU-tb371fc
./unixnu fetch -D ../UniXNU-tb371fc
./unixnu status --json -D ../UniXNU-tb371fc > out/migration-tb371fc/after.json
./unixnu tree -D ../UniXNU-tb371fc

./unixnu ipsw fetch -D ../UniXNU-tb371fc
./unixnu kernel -D ../UniXNU-tb371fc            # ✅ 产出 kernel.macho
./unixnu build package -D ../UniXNU-tb371fc     # ✅ 产出 UniXNUPkg
./unixnu payload --unique-chip-id 00000001 -D ../UniXNU-tb371fc  # ✅ 产出 payload.img
./unixnu firmware -D ../UniXNU-tb371fc --uefi ../uefi-tb371fc    # ✅ 产出 SILICIUM_UEFI.fd
./unixnu bootimg --unique-chip-id 00000001 -D ../UniXNU-tb371fc  # ✅ 产出 boot.img
```

## 6. 风险提示

- 国行 TB371FC 解锁后基本无法回锁；解锁已清空数据，后续刷写仍可能变砖。
- 先备好 ZUI 官方线刷包与 9008 救砖方案再动分区。
- `fastboot boot boot.img` 可能被 ABL 拒绝，届时需 `fastboot flash boot_a`（或 `boot_b`），
  且 `slot-unbootable:a:yes` 时可能需要 `fastboot set_active b` 救援。
