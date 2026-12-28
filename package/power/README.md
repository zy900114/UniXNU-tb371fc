# TB371FC 板级电源与日志源码（`kits/tb371fc/power`）

从 `xiuyityer/UniXNU-tb371fc` 的 `package/{PlatformPower,RootLog,UfsProducerGate}` 迁移
（BSD-2-Clause-Patent），共 9 个文件。

## 内容

- `PlatformPower/Tb371fcPlatformPower.cpp`：ApplePMGR 探针与平台电源观测；
- `RootLog/`：早期日志环形缓冲与写入门控；
- `UfsProducerGate/`：UFS 生产者发布门控。

## 外部与构建期依赖

- `OriginalPMGRABI.h`、`NativeTarget32.h`、`ReservedLogTarget.h`、`GuardedPMGRSlots.inc`：
  属于旧式 XNU ABI 适配头，需按 Format 2 的 iOS 17 ABI 重新生成或裁剪；
- `../UfsHandoff/AdmissionGate.h`：来自存储交接层，需与 `kits/tb371fc/storage` 对齐。

> 注意：`Tb371fcPlatformPower.cpp` 中含 ApplePMGR 私有布局探测（`sizeof == 0x4b8a8` 等），
> 属于旧式 workaround，接入 Format 2 前需逐项复核，不能直接启用。

## 状态

源码已归档，尚未编入内核 archive。
