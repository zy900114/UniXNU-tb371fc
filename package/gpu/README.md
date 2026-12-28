# TB371FC 板级 GPU 源码（`kits/tb371fc/gpu`）

从 `xiuyityer/UniXNU-tb371fc` 的 `package/Tb371fcGpu` 与
`drivers/{Adreno650,AdrenoPM4,AdrenoFirmware,ArmSmmu4K}` 迁移（BSD-2-Clause-Patent），
共 58 个文件，平级放置以匹配原有的 `"NativeAdreno*.h"` 包含方式。

## 主要内容

- `GpuProbe.cpp` / `GpuPowerBoard.h`：Adreno 650 电源/时钟 bring-up 与板级寄存器；
- `A650Gmu.h` + `NativeAdrenoGmu*` / `NativeAdrenoCpInit.*` / `NativeAdrenoRing.*`：
  GMU / CP / ring 初始化与运行时；
- `NativeAdrenoPublish.cpp`、`NativeAdrenoSubmit.*`、`NativeAdrenoVm.*`、`NativeAdrenoUserClient.*`：
  IOKit 发布、提交与用户客户端；
- `AdrenoPM4.h`、`AdrenoHfi.h`、`AdrenoHfiStartup.h`、`ArmSmmu4K*.h`：
  从旧仓库对应 `drivers/` 抽取的平级依赖头。

## 板级事实（stock DTB0 + 旧仓库 `GpuPowerBoard.h`）

- `qcom,kgsl-3d0@3d00000`（Adreno 650，SPI 300，chipid `0x06050002`），窗口 `0x40000`；
- `qcom,gmu@3d6a000`（`0x30000`）、RSCC `0x3de0000`、GPUCC `0x3d90000`（`0x9000`）、
  kgsl-smmu `0x3da0000`、GCC `0x100000`（GPU 分支 `0x71000`、GPLL0 vote `0x52000`）；
- 固件已提取并写入 `proprietary-files.txt`：`a650_gmu.bin`、`a650_sqe.fw`、
  `a650_zap.{b00,b01,b02,elf,mdt}`。

## 外部依赖

- `ShengGmu.h`：由 Format 2 组件层（`AdrenoFirmware` / `ArmSmmu4K`）提供，不属于设备 kit；
- 本 kit 内所有其他 `#include "..."` 均已闭环（已校验）。

## 状态

源码与固件均已就位；尚未编译进内核 archive，需在 `docs/porting-plan.md` 的构建脚本与 ABI 校验完成后接入。
