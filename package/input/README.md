# TB371FC 板级输入源码（`kits/tb371fc/input`）

从 `xiuyityer/UniXNU-tb371fc` 迁移的触摸与按键板级实现（BSD-2-Clause-Patent），
按 UniXNU Format 2 的 `kits/<board>.kit` 布局组织，供 `board.toml` 的板级内核 archive 使用。

## 文件清单与来源

| 子目录 | 来源 | 作用 |
| --- | --- | --- |
| `Tb371fcTouch/` | `package/Tb371fcTouch` | Novatek NVT-ts-spi 触摸运行时、上报、发布与板级常量 |
| `NovatekProtocol/` | `package/NovatekProtocol` | NVT SPI 触摸协议 |
| `QcomGeniSpi/` | `package/QcomGeniSpi` | GENI SPI 传输层 |
| `Tb371fcButtons/` | `package/Tb371fcButtons` | PM8150/PM8150B SPMI PON 按键解码与去抖 |
| `ShengHidInput/` | `package/ShengHidInput` | 原生 HID 输入设备 |
| `Tb371fcInput/` | `package/Tb371fcInput` | 输入生命周期与启动入口 |

## 已确认的板级硬件映射（与 stock DTBO 交叉验证）

- 触摸：SPI SE14 / QUP wrapper 2，`SE=0x00880000`、`QUP=0x008c0000`，SMMU SID `0x63`，
  GCC wrapper-2 S0 vote `0x52010`，SPI 上限 9.6 MHz；TLMM `0x0f000000`，
  GPIO 40–43（QUP14 SPI，6 mA）、RESET=56（低有效）、IRQ=68（上升沿）、PANEL_ID=82。
- 按键：PM8150 PON PPID `0x008`（power / vol-down）、GPIO PPID `0x0c5`（vol-up 低有效）、
  `RT_STS=0x10`；HID Consumer report2 位 `power=2`、`volup=4`、`voldown=8`。
- 固件：`novatek_ts_fw_boe.bin` / `novatek_ts_tm_fw.bin`（京东方 / 天马，见 `proprietary-files.txt`）。

## 相对旧仓库的改动

- 从 `Denis0x00/UniXNU-j716f` 的 `package/input/J716fButtonsCore.h` 移植了
  **电源键长按关机和弦状态机**（`tb_buttons_power_hold_step`），适配同样运行
  iPadOS 17.7.11、`home-button-type=2` 的 TB371FC；保留原有 `tb_buttons_decode` / `tb_buttons_step` 兼容旧调用。

## 构建期依赖（尚未生成）

`NativeHidInput.cpp` 引用 `OriginalHidDeviceABI.h`，该文件**不在任何仓库中**，
由 `build-j716f-display-keystore.py::write_hid_abi_header()` 根据 21H461 kernelcache 的
`IOHIDDevice` vtable 审计在构建期生成（`HID_VTABLE_LEN=207`，槽位 171/173/180/181）。
TB371FC 使用同一 IPSW（`ipsw-inputs/kernelcache.release.ipad7`），迁移构建脚本时须对其重新校验槽位后生成该头文件。

## 与 j716f 的区别（不可照抄）

| 项目 | j716f | TB371FC |
| --- | --- | --- |
| 触摸 | Goodix GT7386 I2C（QUP1 SE5，SMMU SID 0x43） | Novatek NVT-ts-spi（QUP2 SE14，SMMU SID 0x63） |
| 面板 | 2560×1600 | NT36532 3K DSC（BOE / 天马） |
| 按键 | PM8150 PON + GPIO6（PPID 0x008 / 0x0c5） | 相同 PPID，但增加长按关机和弦状态机 |

## 状态

源码已就位并保留上游 BSD-2-Clause-Patent 许可；**尚未编译进任何内核 archive**，
需先完成 `docs/porting-plan.md` 第 1、3 步（内存映射与板级构建脚本）后再接入 `./unixnu kernel`。
