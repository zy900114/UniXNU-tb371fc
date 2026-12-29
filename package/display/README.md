# TB371FC 板级显示源码（`kits/tb371fc/display`）

从 `xiuyityer/UniXNU-tb371fc` 的 `package/Tb371fcDisplay` 迁移（BSD-2-Clause-Patent），
供 Format 2 的板级 GOP / 扫描输出使用。

## 文件与来源

| 文件 | 作用 |
| --- | --- |
| `NativeLegacyDisplay.cpp` | 旧式 LEGACY 显示后端主实现 |
| `NativeGOPPresenter.cpp` / `NativeGOPWire.h` | GOP 呈现与 GPU surface 交接 |
| `DisplaySupport.cpp` / `DisplayLifecycle.cpp` | 映射回调、扫描输出与生命周期 |
| `NativeLegacyRequest.h` / `TbGpuCacheExport.cpp` | 请求标志与 GPU 缓存导出 |

## 板级事实（stock DTBO1 + 旧仓库）

- 面板：NT36532 3K DSC 视频模式（BOE / 天马两版），24 bpp；
  DTBO timing 报 `width=0x5c0(1472)`、`height=0x730(1840)`、h-front 201 / h-back 60 / h-pulse 12、
  v-front 26 / v-back 182 / v-pulse 2；`cont_splash_region@9c000000` = 35 MiB。
- 实测 GOP 几何（物理 first-light 契约）：`2944x1840 BGRX32 @0x9C000000`，stride 11776（`uefi-tb371fc` 的 `tb371fc.dsc` 已同步），**启动时仍需核对**。

## 构建期依赖

`OriginalLegacyFramebufferABI.h` 不在仓库中，由面板/帧缓冲 ABI 审计在构建期生成
（与 j716f 的 `build-j716f-display-keystore.py::write_abi_header()` 同类机制）。

## 状态

源码已就位；尚未编译进内核 archive，需在 `docs/porting-plan.md` 的构建脚本与内存映射完成后接入。
