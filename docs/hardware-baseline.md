# TB371FC 硬件基线（真机实测）

设备序列号：`HA1YGQ92`。所有条目来自 `fastboot getvar all` 与 ZUI 用户版 `adb shell` 只读命令，
未刷写、未改动任何分区。

## 身份与系统

| 项目 | 实测值 |
| --- | --- |
| `ro.product.model` | `TB371FC` |
| `ro.product.board` / `fastboot product` | `spinel` |
| `ro.build.display.id` | `TB371FC_CN_OPEN_USER_Q00028.1_U_ZUI_16.0.474_ST_241129` |
| `fastboot unlocked` / `secure` | `yes` / `yes` |
| `fastboot kernel` / `variant` | `uefi` / `SM8 UFS` |
| `fastboot hw-revision` | `20001` |
| `fastboot version-bootloader` / `version-baseband` | 空（联想未填充） |
| `fastboot serialno` | `HA1YGQ92` |

## 内存

`MemTotal: 7891120 kB` ≈ **7.52 GiB** → 8 GiB 内存 SKU（Linux 扣除保留区后的可见值）。
物理 DRAM bank、保留区与 UEFI 可用窗口仍需从 stock DTB / UEFI 内存映射确认，
因此 `board.toml` 的 `[payload.adt] owned_memory_size` 暂留 `0`。

## 分区与 UFS LUN 映射

`fastboot`：A/B 双槽，`slot-count:2`，`current-slot:b`，`slot-unbootable:a:yes`，
`slot-retry-count:a:6`、`b:6`，`has-slot:system:no`，`max-download-size:805306368`（768 MiB），
`parallel-download-flash:yes`，`erase-block-size` / `logical-block-size` = `0x1000`。

| LUN | 块设备 | 分区（按分区号） |
| --- | --- | --- |
| 0 | `sda` | 1 `ssd`, 2 `persist`, 3 `misc`, 4 `keystore`, 5 `frp`, 6 `super`, 7 `recovery_a`, 8 `recovery_b`, 9 `vbmeta_system_a`, 10 `vbmeta_system_b`, 11 `metadata`, 12 `vm-system_a`, 13 `vm-system_b`, 14 `rawdump`, 15 `userdata` |
| 1 | `sdb` | 1 `xbl_a`, 2 `xbl_config_a` |
| 2 | `sdc` | 1 `xbl_b`, 2 `xbl_config_b` |
| 3 | `sdd` | 1 `ALIGN_TO_128K_1`, 2 `cdt`, 3 `ddr`, 4 `mdmddr` |
| 4 | `sde` | 1 `aop_a`, 2 `tz_a`, 3 `hyp_a`, 4 `modem_a`, 5 `bluetooth_a`, 6 `mdtpsecapp_a`, 7 `mdtp_a`, 8 `abl_a`, 9 `dsp_a`, 10 `keymaster_a`, 11 `boot_a`, 12 `cmnlib_a`, 13 `cmnlib64_a`, 14 `devcfg_a`, 15 `qupfw_a`, 16 `vbmeta_a`, 17 `dtbo_a`, 18 `uefisecapp_a`, 19 `multiimgoem_a`, 20 `multiimgqti_a`, 21 `vm-linux_a`, 22 `featenabler_a`, 23 `imagefv_a`, 24 `aop_b`, 25 `tz_b`, 26 `hyp_b`, 27 `modem_b`, 28 `bluetooth_b`, 29 `mdtpsecapp_b`, 30 `mdtp_b`, 31 `abl_b`, 32 `dsp_b`, 33 `keymaster_b`, 34 `boot_b`, 35 `cmnlib_b`, 36 `cmnlib64_b`, 37 `devcfg_b`, 38 `qupfw_b`, 39 `vbmeta_b`, 40 `dtbo_b`, 41 `uefisecapp_b`, 42 `multiimgoem_b`, 43 `multiimgqti_b`, 44 `vm-linux_b`, 45 `featenabler_b`, 46 `imagefv_b`, 47 `devinfo`, 48 `dip`, 49 `apdp`, 50 `msadp`, 51 `limits`, 52 `limits-cdsp`, 53 `logfs`, 54 `logdump`, 55 `storsec`, 56 `uefivarstore`, 57 `secdata`, 58 `vm-keystore`, 59 `vm-data` |
| 5 | `sdf` | 1 `ALIGN_TO_128K_2`, 2 `modemst1`, 3 `modemst2`, 4 `fsg`, 5 `fsc`, 6 `mdm1m9kefs3`, 7 `mdm1m9kefs1`, 8 `mdm1m9kefs2`, 9 `mdm1m9kefsc` |

关键大小（`fastboot partition-size`）：

- `boot_a` / `boot_b` = `0x6000000` = 100663296 B（96 MiB）
- `dtbo_a` / `dtbo_b` = `0x1800000` = 25165824 B（24 MiB）
- `recovery_a` / `recovery_b` = `0x6400000` = 100 MiB
- `super` = `0x300000000` = 12 GiB
- `userdata` = `0x1A1DDD3000` = 112170184704 B ≈ 104.47 GiB（128 GB SKU）

**无 `vendor_boot` 分区**：启动镜像目标为 `boot_a` / `boot_b`（对应 `sde11` / `sde34`）。

## ZUI 15.0.154 官方线刷包解包分析

来源：`/vol2/1000/下载/TB371FC_CN_OPEN_USER_Q00028.1_T_ZUI_15.0.154_DEV_230507.7z`（6,214,265,530 B），
解出的关键文件已复制到 `firmware-stock/`，解析脚本为 `scripts/parse_dtb.py`。

### UFS LUN 0 GPT（`gpt_main0.bin`，4096 字节扇区）

| 分区 | first LBA | 扇区数 | 字节 |
| --- | --- | --- | --- |
| `ssd` | 6 | 2 | 8 KiB |
| `persist` | 8 | 8192 | 32 MiB |
| `misc` | 8200 | 256 | 1 MiB |
| `keystore` | 8456 | 128 | 512 KiB |
| `frp` | 8584 | 128 | 512 KiB |
| `super` | 8712 | 3145728 | 12 GiB（与 fastboot 一致） |
| `recovery_a` | 3154440 | 25600 | 100 MiB（与 fastboot 一致） |
| `recovery_b` | 3180040 | 25600 | 100 MiB |
| `vbmeta_system_a/b` | 3205640 / 3205656 | 16 | 64 KiB |
| `metadata` | 3205672 | 4096 | 16 MiB |
| `vm-system_a/b` | 3209768 / 3242536 | 32768 | 128 MiB |
| `rawdump` | 3275304 | 32768 | 128 MiB |
| **`userdata`** | **3308072** | **27385299** | **112170184704 B ≈ 104.47 GiB**，`last_lba = 30693370` |

`userdata` 的 `last_lba` 由 fastboot 实测分区大小推算，并与同品牌 j716f 基线（30693370）交叉吻合；
`super`、`recovery_a` 的大小与 fastboot 实测逐字节一致，证明 GPT 布局可直接沿用。

`rawprogram0.xml` / `rawprogram4.xml` 确认 `physical_partition_number=0` 为 LUN 0（`sda`）、
`4` 为 LUN 4（`sde`），与 `/dev/block/by-name` 的映射一致；`boot_a` 起始扇区 130566、`dtbo_a` 155466。

### 设备树（`dtb.img` + `dtbo.img`）

- `dtb.img` 含 3 个 kona SoC 基础 DTB（v2.1 / v2 / v1），`boot.img`（Android boot header v2）内嵌同一组 DTB；
  `/memory reg` 为 `<0 0 0 0>` 占位，由 ABL 在运行时按 DDR/CDT 填充。
- `dtbo.img` 含 14 个 DTBO（kona HDK/MTP/CDP/QRD 等），均包含 `spinel` 板级片段；联想板级配置即在这些 overlay 中。
- 关键保留区：`boot_log_region@0` = `0xb0000000` / 512 KiB（`no-map`，与 j716f 一致），
  `cont_splash_region@9c000000` = 35 MiB，`hyp_region@80000000` = 6 MiB，以及 pil_* / adsp / cdsp / smem 区。
- **无线**：`qcom,cnss-qca6390@b0000000`（QCA6390 Wi-Fi 6 + BT 5.2），与 j716f 相同。
- **显示**：`qcom,mdss_dsi_panel_spinel_boe_nt36532_dsc_3k_video` 与
  `qcom,mdss_dsi_panel_spinel_tianma_nt36532_dsc_3k_video`（京东方 / 天马 NT36532 3K DSC 视频模式，24 bpp；
  DTBO timing 报 `width=0x5c0(1472)`、`height=0x730(1840)`、h-front=201、h-back=60、h-pulse=12、
  v-front=26、v-back=182、v-pulse=2）。
- **触摸**：`/fragment@70/__overlay__/novatek@0`，`compatible = "novatek,NVT-ts-spi"`，`status = "ok"`
  （GENI SPI 总线，与旧仓库 `Tb371fcTouch` 一致）。
- **指纹**：`/fragment@73/__overlay__/goodix_fp`，`compatible = "goodix,fingerprint"`，IRQ `0x17`。
- **电池与充电**：`qcom,pm8150b@2/qcom,qpnp-smb5`（`device_type = "battery"`, `status = "ok"`）；
  SPMI arg 2 上有 `qcom,chgr@1000`、`qcom,batif@1200`、`qcom,usb@1300`、`qcom,typec@1500`、
  `qcom,usb-pdphy@1700`；`qpnp,fg`（`qcom,fg-gen4`）在 DTBO 中 `status = "disabled"`。
- **音频**：WCD938x / Bolero / WSA macro（与 SM8250 参考设计一致）。
- **GPU**：`qcom,kgsl-3d0@3d00000`（Adreno 650）+ `qcom,gmu@3d6a000`。

## iPadOS 17.7.11 (21H461) IPSW 输入分析

来源：`/vol2/1000/下载/iPad_Pro_HFR_17.7.11_21H461_Restore.ipsw`（6,835,124,840 B），
与 UniXNU `ipados-17.7.11-21H461` profile 的官方 CDN 链接一致；Apple CDN 给出的
SHA-256 为 `c84ad24b6981a859eec499b1802be9ac593acfd3dc0a185a76d06e4d767a1451`。

由于 Apple CDN 支持 HTTP Range，本仓库用 `scripts/ipsw_range.py` 按需从远端 ZIP64 提取了
关键小文件到 `ipsw-inputs/`（未搬运 6.8 GB 整包）：

- `BuildManifest.plist`（749,588 B）：8 个 BuildIdentity，覆盖 `iPad7,1`~`iPad7,4`
  （`j120ap` / `j121ap` / `j207ap` / `j208ap`），**`ApChipID = 0x8011`**（已写入 `board.toml`），
  `ApBoardID` 为 `0x0C` / `0x0E` / `0x04` / `0x06`，`ApSecurityDomain = 0x01`。
- `SystemVersion.plist`：`ProductVersion = 17.7.11`，`ProductBuildVersion = 21H461`。
- `Restore.plist`：`SystemRestoreImageFileSystems = {'044-76040-038.dmg': 'APFS'}`。
- `kernelcache.release.ipad7`（16,238,580 B，SHA-256 `13b97fa2...`）。
- 三个 trustcache：`044-76040-038.dmg.trustcache`（59,519 B，SHA-256
  `4563bdbf6ed8f72237d45dbba3ccde432634338f95c10d79d5d4631678a97c7c`）、
  `044-75209-038.dmg.trustcache`、`044-75545-038.dmg.trustcache`。
  注意：与 j716f 记录的 `trust_cache_sha256 = 7416ca4f...` 不同，不可直接照抄 j716f 的该字段。

仍需从 Cryptex1,SystemOS（`044-76040-038.dmg`）与 Data ramdisk 中提取的内容：
root volume UUID、Data seed、平台 trust cache，这些由 UniXNU 的 `./unixnu ipsw fetch` 处理，
部分步骤需要 macOS 的 `hdiutil` / APFS 工具。

## vendor.img 固件提取

`vendor.img`（755 MiB，Android sparse v1.0，18 chunks）用 `scripts/sparse2raw.py` 转为
756.8 MiB 的 raw ext4 后用 `debugfs` 提取；13 个关键固件落在 `firmware-stock/extracted/`，
SHA-256 已写入 `proprietary-files.txt`：

- **Adreno 650 GPU**：`a650_gmu.bin`（41,548 B）、`a650_sqe.fw`（31,632 B）、
  `a650_zap.{b00,b01,b02,elf,mdt}`（与旧仓库 `Adreno650` / `A650Gmu` 驱动直接相关）。
- **Novatek 触摸**：`novatek_ts_fw_boe.bin`、`novatek_ts_fw_boe_6.bin`、
  `novatek_ts_tm_fw.bin`、`novatek_ts_tm_fw_6.bin`（各 245,760 B，分别对应京东方 / 天马面板；
  另有 `novatek_ts_mp_*` 四份量产测试固件未提取）。
- **音频功放**：`tfa98xx_QS.cnt`、`tfa98xx_YC.cnt`（各 24,822 B）。
- `/vendor/build.prop` 再次确认 `ro.product.board=spinel`、`ro.product.vendor.model=TB371FC`、
  `ro.product.vendor.name=TB371FC_PRC`。

WLAN 主固件不在 `/vendor/firmware/wlan/qca_cld/qca6390`（只有两个几十字节的配置/地址文件），
大概率位于 `NON-HLOS.bin` / `firmware_mnt`，尚未提取。

## 物理 TB371FC 实机契约（来自 cyjin-yl/UniXNU-tb371fc ROUTE_A first light）

同机型另一维护者的 [ROUTE_A_TB371FC_FIRST_LIGHT.md](https://github.com/cyjin-yl/UniXNU-tb371fc/blob/main/docs/ROUTE_A_TB371FC_FIRST_LIGHT.md)
记录了物理平板上的真实启动契约（2026-12-22，QEMU 校验通过、待实机跑）：

- **Framebuffer（实测）**：ABL 遗留帧缓冲 `0x9c000000`，**2944×1840，stride 11776（= 2944×4，BGRX32）**。
  这修正了本仓库先前按 NT36532 DTBO timing 推算的 2880×1800 候选值，`uefi-tb371fc` 已同步更新。
- **安全 XNU RAM 窗口**：`0xc0000000`–`0xe8000000`（640 MiB），止于保留区 `0xea000000`；
  RAM log 地址 `0x1f9000000`（256 KiB），印证 8 GiB DRAM 上界 `0x200000000`。
- **启动环境**：EL1 进入（非 QEMU 默认 EL2）；GICv3 `DS=0`，Group 0 属 EL3，XNU 必须使用 **Group 1 IRQ**；
  APSS watchdog `0x17c10000` 由 bootloader 预置约 35 s，需尽早续喂；该机重启后 RAM 内容丢失，不能依赖 ramoops。
- **首次点亮路径**：`tb-bootmenu`（位于 `recovery_a`）通过 SD 卡 kexec 启动任何 Android boot 镜像，
  **不刷写平板自身分区**，与「不 root、不刷分区」策略一致。

> 该仓库走 macOS 27 / XNU 12377 + Sosetta 转译路线，其启动镜像私有（含 corecrypto），
> 公开仓库只有源码、校验和与实机契约；与咱们的 iPadOS 17 Format 2 路线不同，但硬件契约通用。

## 旧仓库板级参数交叉验证

`xiuyityer/UniXNU-tb371fc` 的板级头文件与 stock DTBO 逐项吻合，可作为 Format 2 板级驱动的输入：

- `Tb371fcTouch/Tb371fcTouchBoard.h`：SPI SE14 / QUP wrapper 2（`SE=0x00880000`、`QUP=0x008c0000`），
  SMMU SID `0x63`，GCC wrapper-2 S0 vote `0x52010`，SPI 上限 9.6 MHz；
  TLMM `0x0f000000`，GPIO 40–43（QUP14 SPI，6 mA）、RESET=56（低有效）、IRQ=68（上升沿）、PANEL_ID=82。
- `Tb371fcButtons/Tb371fcButtonsCore.h`：PM8150 PON PPID `0x008`（power / vol-down）、
  GPIO PPID `0x0c5`（vol-up 低有效）、`RT_STS=0x10`；HID Consumer report2 位 `power=2`、`volup=4`、`voldown=8`；3×10 ms 去抖。
- `Tb371fcGpu/GpuPowerBoard.h`（与 pipa 同 SM8250）：`kgsl-3d0@3d00000`（SPI 300，chipid `0x06050002`）、
  `gmu@3d6a000`（`0x30000`）、RSCC `0x3de0000`、GPUCC `0x3d90000`、kgsl-smmu `0x3da0000`、GCC `0x100000`。

完整组件映射与迁移顺序见 [porting-plan.md](porting-plan.md)。

## 尚未获取（需要进一步采集）

- 真机运行时内存 bank 与 UEFI/ABL 保留区：stock DTB 的 `/memory` 是占位，ZUI 用户版 shell 对
  `/sys/firmware/fdt` 与 `/proc/device-tree/*` 均为 EACCES，**不通过 root 原系统获取**。
  改为在自家 UEFI 的早期交接阶段（参照 `uefi-j716f` 的 `J716fEarlyHandoffLib`）记录 ABL 传入的
  FDT 与内存描述符，bring-up 时一次读出；在那之前，`owned_memory_size` 暂留 `0`，
  `uefi-tb371fc` 的 `High RAM` 以 j716f 基线 + 8 GiB SKU 推算作为候选。
- WLAN / 蓝牙主固件（大概率在 `NON-HLOS.bin` / `firmware_mnt`）与 DSP 固件的 SHA-256。
- iPadOS 17.7.11 (21H461) IPSW 的 root volume UUID 与 Data seed（`chip_id = 8011` 已确定）。
- 归一化运行时 DTB0 + DTBO1 的路径与 SHA-256（详见 `proprietary-files.txt`）。
