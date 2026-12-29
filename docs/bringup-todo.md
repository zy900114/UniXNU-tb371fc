# TB371FC 板级移植待办（12 个桥接存根 → 真实实现）

当前 `kernel.macho` 用 `package/board/Tb371fcBoardStubs.c` 提供的 12 个空存根链接成功。
本文件记录每个存根的**真实提供者**、对应源码位置与前置条件，作为下一步板级 archive 的工作清单。
在全部替换前，该内核**不可启动**。

## 前置：必须用本机 kernelcache 重新生成 ABI

`docs/porting-plan.md` 记录：j716f 的 5 项 ABI 审计在本仓库 kernelcache（`iPad_Pro_HFR_17.7.11_21H461_Restore.ipsw`）
上**全部不匹配**。因此：

- `OriginalLegacyFramebufferABI.h`（`package/display/NativeLegacyDisplay.cpp` include）
- `OriginalHidDeviceABI.h`、USB XDCI/XHCI ABI 头（j716f 版本不可用）

都要从本机 `ipsw-inputs/kernelcache.decompressed` 重新审计生成。已导出的
`ipsw-inputs/prelink-kexts.json`（223 个 kext，含 `IOMobileGraphicsFamily`、`IOHIDFamily`、
`AppleUSBXDCI` 的 load / kmod 地址）是审计输入；按 j716f `build-j716f-display-keystore.py`
的 `audit_kernelcache()` / `write_abi_header()` 同类流程重新生成；PAC 半字交换规律见
`docs/porting-plan.md` §3。

## 存根清单

| # | 符号 | 当前值 | 真实提供者（参考 j716f） | 本仓库源码 | 前置/备注 |
| --- | --- | --- | --- | --- | --- |
| 1 | `arm64_platform_idle_enter_hook` | 空 | XNU 平台休眠补丁（j716f `patches/xnu/j716f-platform-sleep.patch`） | `package/power/`、`socs/sm8250` 修补 | 需接 platform-sleep 补丁序列与 `package/power/Tb371fcPlatformPower.cpp` |
| 2 | `arm64_platform_idle_resume_hook` | 空 | 同上 | 同上 | 同上 |
| 3 | `arm64_platform_sleep_hook` | 空 | 同上 | 同上 | 同上 |
| 4 | `sheng_system_sleeping` | `0` | `socs/sm8250` / 平台电源补丁 | `package/power/` | 与 1–3 同批 |
| 5 | `sheng_sched_has_active_gpu_render` | `0` | 平台补丁（GPU 活跃判定） | `package/power/`、`package/gpu/` | 同上 |
| 6 | `native_legacy_panel_off` | 空 | `GopFramebuffer` / `Legacy display`（`build-j716f-display-keystore.py`） | `package/display/` | 需 `OriginalLegacyFramebufferABI.h`；打开 `CONFIG_XNU_NATIVE_LEGACY_DISPLAY` |
| 7 | `native_external_display_active` | `0` | 同上 | `package/display/` | 同上；ArmCpu `psciIdleEnter` 引用 |
| 8 | `native_ram_block_gpu_addon` | 空 | `RamBlock`（`build-j716f-storage-active.py`） | `package/storage/` | 需 storage archive 与 GPU addon 接通 |
| 9 | `native_ram_block_volume_seed` | 空 | 同上 | `package/storage/` | 需 Data seed（macOS 生成） |
| 10 | `native_verified_block_root_authorized` | `0` | 同上 | `package/storage/`、`kits/VerifiedRoot` | root 校验链 |
| 11 | `native_verified_block_manifest_sha384` | 空 | 同上 | `package/storage/` | root manifest |
| 12 | `native_verified_block_volume_device` | 空 | 同上 | `package/storage/` | root volume device |

## 建议顺序

1. **显示 archive**：重新审计 `IOMobileFramebufferLegacy` ABI → 生成
   `OriginalLegacyFramebufferABI.h` → 编译 `package/display` 为
   `build/native-legacy-display/libNativeLegacyDisplay.late.a` → 打开
   `CONFIG_XNU_NATIVE_LEGACY_DISPLAY` 并改写 `board.toml` 的 `embedded_components` /
   `archives`（去掉 GopFramebuffer 的存根归属）。
2. **存储 archive**：写 `build-tb371fc-storage-active.py`（参照 j716f），替换 #8–#12 与
   `RamBlock` 存根；只有在 macOS 生成 Data seed 后，才打开 `CONFIG_XNU_OWNER_DATA_MOUNT`。
3. **电源/休眠**：接 platform-sleep 补丁序列与 `package/power`，替换 #1–#5。
4. **输入**：`package/input`（Novatek SPI 触摸、PM8150 按键）随板级 archive 一起编译。
5. **GPU**：`package/gpu`（Adreno 650/ArmSmmu4K 等）在显示与存储之后接入。

完成任意一步，都需要重新执行官方 `./unixnu kernel` 并在 GitHub Actions 上验证，再拿新
`boot.img` 过真机（先 `fastboot boot`，不写分区）。

## 进展（2026-12-29）

- 新增 `scripts/tb371fc-legacy-abi.py`：直接从本机 `ipsw-inputs/kernelcache.decompressed`
  按**模式**定位 vtable（不依赖 j716f 硬编码地址）。
- 审计结果（`build/native-legacy-display/OriginalLegacyFramebufferABI.json`）：
  - `IOMobileFramebufferLegacy` vtable VA `0xfffffff006f38570`（`__PLK_DATA_CONST`）
  - 358 槽全部指向 `__TEXT_EXEC`/`__PLK_TEXT_EXEC`，vtable 后 24 字节为 0
  - 纯虚槽 `[211, 213, 245, 246, 306, 307, 337, 338, 345]` 共用同一目标
  - slot 249 `getDisplayDimensions` 读取 `+5808`/`+5812` —— 与 21H461 布局一致
  - 已生成 `build/native-legacy-display/OriginalLegacyFramebufferABI.h`
- **仍未做**：用它编译 `package/display` 成 `libNativeLegacyDisplay.late.a`、替换存根、打开
  `CONFIG_XNU_NATIVE_LEGACY_DISPLAY`。该头文件只是 ABI 审计产物，不代表显示已能工作。

### 2026-12-29 显示源码编译探针

在 Debian 上用 `IOPlatformExpert.cpo.json` 的编译记录直接编译 `package/display` 五个源文件：

- `NativeLegacyDisplay.cpp` ✅（槽位 345 在 TB 源码里叫 `backendTimingEnabled()`，已按此改 ABI 头，不再用 `opaque345`）
- `DisplayLifecycle.cpp` ✅
- `DisplaySupport.cpp` ✅
- `NativeGOPPresenter.cpp` ✅
- `TbGpuCacheExport.cpp` ✅

尚未解决：显示对象**没有**定义 `native_legacy_panel_off` / `native_external_display_active`（全树 grep 无定义），
它们目前仍由 `Tb371fcBoardStubs.c` 的存根提供；下一步要么在板级源码补实现，要么找到真正提供者。
也还没有把它们打成 `libNativeLegacyDisplay.late.a`、没有替换 `GopFramebuffer` 的 embedded 归档归属。

### 2026-12-29 显示归档已编成，内核链接需要 original-bindings

- 新增 `package/display/Tb371fcLegacyHooks.cpp`（display 侧不再用存根提供
  `native_legacy_panel_off` / `native_external_display_active`；另补 `tb371fc_console_handoff`、
  weak `tb371fc_input_start`）。
- 新增 `scripts/build-tb371fc-display.py`：从内核编译记录编译 `package/display` 6 个源文件，
  打 `build/native-legacy-display/libNativeLegacyDisplay.late.a` + `build-report.json`；
  同时用 `scripts/tb371fc-legacy-abi.py` 从 kernelcache 生成 `OriginalLegacyFramebufferABI.h`。
- `board.toml`：`embedded_components.GopFramebuffer = "build-tb371fc-display.py"`；
  `configs/tb371fc_defconfig`：`CONFIG_XNU_NATIVE_LEGACY_DISPLAY=y`；`Tb371fcBoardStubs.c` 删掉两个显示符号。
- Debian 实测：archive 构建成功（6 对象，949,976 B），`./unixnu kernel` 跑到 XNU 链接时失败：
  184 个未定义符号全部是 `IOMobileFramebufferLegacy` 原始类符号
  （172 个 `opaqueN` vtable 槽 + `gMetaClass`、构造/析构、`__ZTV`、init/probe/setProperties/
  systemWillShutdown/getWorkLoop/completeCurrentSwap/getDisplayDimensions/applyStateRequest 等 12 个）。
- 解法（照 j716f）：从本机 kernelcache 的 vtable 取槽地址，生成 `original-bindings.S`
  （`.globl name; .set name, VA`），汇编后一起链接。**尚未实现这一步**；还需处理
  `__GLOBAL__sub_I_NativeLegacyDisplay.cpp` 是局部符号的问题（编译后把 nlist 的 N_EXT 置位即可）。

### 2026-12-29 显示归档完整链接成功（Debian 实测）

- `original-bindings.S` 已生成：180 个 vtable 槽 + `__ZTV` + `gMetaClass` + `C2`/`D2`
  （后三者的地址来自 ADRP/ADD 引用与 prologue 扫描）；`__GLOBAL__sub_I_NativeLegacyDisplay.cpp`
  编译后把 nlist 的 N_EXT 置位，`DisplayLifecycle.cpp` 可以引用它。
- `native_legacy_vsync_notify` = `0xfffffff006796720`、`native_legacy_set_refresh_properties`
  = `0xfffffff00679ebb8`（两者的 prologue + 后续指令签名在本 kernelcache 中唯一匹配）。
- `Tb371fcLegacyHooks.cpp` 补了：`native_legacy_display_probe` / `native_legacy_display_late_probe`、
  `native_gpu_probe`（空实现）、以及 `native_legacy_surface_*` 七个 IOSurface 字段读取函数
  （偏移 48/88/96/104/128/144/152，与 21H461 的 IOSurface 布局一致）。
- `./unixnu kernel` 在 Debian 实测 **`KERNEL_EXIT=0`**；kernel.macho sha256
  `cc7666cc4e698b3a3f3290499c559a1c58db797d385184ff4cfbf0dd3ad76740`。
- 这仍然是**构建成功**，不是显示可用：显示/设备树/内存映射都还没在真机验证。

### 2026-12-29 输入归档接入（Debian 实测）

- 新增 `scripts/tb371fc-hid-abi.py`：用构造函数的字节签名定位 `IOHIDDevice`，从本机 kernelcache
  得到 vtable `0xfffffff006d045c0`（207 槽、纯虚槽 [180]、边界 24 字节为 0），生成
  `build/tb371fc-input/OriginalHidDeviceABI.h`。
- 新增 `scripts/build-tb371fc-input.py`：编译 `package/input` 8 个源文件（.c 用 C 记录、
  .cpp 用 C++ 记录），生成 `original-bindings.S`（IOHIDDevice vtable 槽 + `__ZTV` + C2/D2/gMetaClass），
  打 `build/tb371fc-input/libTb371fcInput.late.a`。
  - 构造 `C2=0xfffffff005ad94f8`、`D2=0xfffffff005ad9518`、`gMetaClass=0xfffffff007ae6fa0`
  - `__GLOBAL__sub_I_NativeHidInput.cpp` 同样做 N_EXT 全局化
  - 天马触摸固件经 `.incbin` 嵌入（本地 245,760 B；CI 无固件时为 0 字节 stub，运行时长度检查会拒绝）
- `board.toml` archives 增加 `build-tb371fc-input.py`；`tb371fc_defconfig` 的
  `CONFIG_XNU_EXTRA_LD_ARCHIVES` 追加 `-force_load .../libTb371fcInput.late.a`。
- Debian 实测 `./unixnu kernel` **`KERNEL_EXIT=0`**；kernel.macho sha256
  `d8a94a339514575734021f43dfd62cbbf87b74e0a204a5404dc0ba3a45c3e0f3`。
- 仍有 5 个电源/存储桥接存根未替换；真机未验证。

### 2026-12-29 存储归档接入（Debian 实测）

- 从 j716f 的 `build-j716f-storage-active.py` 派生 `scripts/build-tb371fc-storage-active.py`
  （j716f→tb371fc / J716f→Tb371fc 改名，STORAGE_REL 指向嵌套的 `kits/tb371fc/storage/storage`）。
- 脚本编 11 个对象（5 个 SoC 平台源 + 4 个存储源 + patched IOBlockStorageDevice / R41 根窗口 /
  NativeRamBlock 的 late-init 变体），产物 `build/tb371fc-storage-active/libTb371fcStorageBringup.a`，
  导出 `_native_verified_block_*`、`_native_ram_block_*` 等，均通过“唯一导出”检查。
- 新增 `Tb371fcStorageGlue.c`：`tb371fc_rtc_on_store_ready`（空实现，包/电源层暂无 RTC 源）与
  `native_ufs_store_readv`（返回 -1，让 NativeRamBlock 走自己的回退读循环；弱引用在本内核静态链接下仍需定义）。
- `board.toml`：`archives` 的 `component:RamBlock` 换成 storage 脚本，`embedded_components.RamBlock` 指向它；
  defconfig 中 `CONFIG_XNU_EXTRA_LD_ARCHIVES` 追加 `-force_load libTb371fcStorageBringup.a`。
  删掉了 `Tb371fcBoardStubs.c` 的 5 个存储/verified-root 存根。
- Debian `./unixnu kernel` **`KERNEL_EXIT=0`**；kernel.macho sha256
  `d42a465b0bbf68190cb378174b683aeba8fd046dd68c85a0e94a6086fd59f4d5`。
- 仍剩 5 个电源/休眠存根；`tb371fc_rtc_on_store_ready` 是空钩子；真机未验证。

### 2026-12-29 电源钩子修正 + 桥接存根清空（Debian 实测）

- 发现此前 `Tb371fcBoardStubs.c` 里的 `arm64_platform_sleep_hook` /
  `arm64_platform_idle_enter_hook` / `arm64_platform_idle_resume_hook` 被定义成**函数**，
  而 ArmCpu 声明的是**函数指针变量**（weak_import），`sheng_system_sleeping` 应是
  `volatile uint32_t` 变量、`sheng_sched_has_active_gpu_render` 才是函数。类型不对在真机上会出事。
- `arm64_platform_sleep_hook` 原来在 storage 的 `r41/R41Entry.cpp` 已有 weak 变量定义，不再重复；
  其余 4 个新文件 `package/power/Tb371fcPowerHooks.c` 按 ArmCpu 的正确类型定义为变量/函数，
  由 `scripts/build-tb371fc-power.py` 编成 `build/tb371fc-power/libTb371fcPower.a`。
- `native_legacy_panel_off` 按 ArmCpu 的 `volatile uint32_t` 用法改成变量（display hooks）。
- `Tb371fcBoardStubs.c` 里的 5 个电源存根删除后**已无任何桥接符号**（文件仅保留为 AppleKeyStoreState 的
  embedded-provider 入口）。board.toml 增加 `build-tb371fc-power.py`；defconfig 追加 power 归档的 force_load。
- Debian `./unixnu kernel` **`KERNEL_EXIT=0`**；kernel.macho sha256
  `3a77a34a298f898b90b687b9b3e052f07e0ef789a24f68df81d99e16384f0d03`。
- 代码层面板级归档已接齐；**仍未真机验证**（内存映射/UEFI/Data seed 仍是候选值）。

### 2026-12-29 第 3 轮：UEFI 内存映射与 first-light 契约对照（仅分析，未改 UEFI）

- cyjin first-light 契约（`/tmp/cy_first_light.md`）：XNU RAM 窗口 `0xc0000000`–`0xe8000000`（640 MiB），
  止于 `0xea000000` 以下；RAM log 在 `0x1f9000000` 256 KiB（Linux `persistent_ram` 格式，重启会丢失）。
- 我们 `dts/tb371fc.dts` 的 memory 节点已是 `0xc0000000` / `0x28000000`（640 MiB），与契约一致；
  `uefi-tb371fc` 的 `MemoryMapLib.c` 仍是 j716f 派生的候选表，**存在重叠**：
  - `DXE Heap` `0xC0000000` + `0x0E000000`（到 `0xCE000000`）
  - `UEFI FD` `0xCE000000` + `0x700000`、`FD Guard` `0xCE700000` + `0x1900000`（到 `0xE0000000`）
  - `High RAM` `0xD0000000` + `0x130000000` —— **从 `0xD0000000` 起与 `FD Guard` 重叠到 `0xE0000000`**
- 未改动 UEFI 内存表：需要真机或与 first-light 方式一致的测量值才能定稿；下一步是先消除这块重叠、
  并把 `0xea000000` 以上的保留区 / `0x1f9000000` RAM log 明确标注（候选值，标注来源）。

### 2026-12-29 第 4 轮：GPU 归档摸底

- `package/gpu`（59 文件）的 README 说明 `ShengGmu.h` 应由 Format 2 组件层提供；
  但当前构建树（`kits/AdrenoFirmware`、`kits/AdrenoPM4`、`kits/ArmSmmu4K`）里**没有 `ShengGmu.h`**，
  j716f 仓库里也没有这个名字的文件。
- 引用链：`NativeAdrenoGmuConfig.h` → `ShengGmu.h`、`NativeAdrenoGmuPlatform.h` → `ShengGmu.h`、
  `A650Gmu.h` → `ShengGmu.h`。
- 结论：GPU 归档还缺这个头（或它在新版 UniXNU 里的替代物），这轮未开始编译 GPU；
  下一步先去 UniXNU 主仓/其他 SM8250 端口找 `ShengGmu.h` 的真实来源。
