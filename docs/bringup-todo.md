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

### 2026-12-29 第 5 轮：ShengGmu.h 来源线索

- 全站搜到 `keyfan/UniXNU-enchilada-fmt2` 的 `drivers/Adreno650/ShengGmu.h`（20,488 B）。
- 该头注释写明是 **SM8550 GMU ABI** 按 Adreno650 驱动命名改写、由该板的 a630 代码实现——
  与 TB371FC 的 Adreno 650（SM8250）不一定匹配，**不能直接拿来用**，需要对照 GMU/CP 寄存器与
  `A650Gmu.h` 的用法确认。
- 已下载到工作区参考文件 `work/enchilada-ShengGmu.h`（未进入仓库）。

### 2026-12-29 第 7 轮：ShengGmu.h 归属与 Data seed 限制

- `ShengGmu.h` 在 UniXNU 里是 **SoC common kit** 的文件（如 `UniXNU-sm8550-common/kits/Sm8550Platform/ShengGmu.h`，
  5,556 B）；SM8250 的 common kit / 各 SM8250 端口（pipa、alioth、elish、gts7xlwifi）都没有这个头。
- SM8250 的 `socs/sm8250/kits/Sm8250Platform` 里也没有 GPU/GMU kit —— **SM8250 的 GPU 在 Format 2 上游尚未有可编译的 kit**。
  已下载 SM8550 版的 `ShengGmu.h` 作参考（`work/sm8550-ShengGmu.h`），未进仓库。
- 结论：GPU 归档不是缺一个文件，而是 SM8250 上游缺整套 GPU kit（NativeAdreno/GMU 等），短期不能照 j716f 的 build 脚本直接到位。
- 另：`package.yml` 里 `USES_SEED` 对 iPadOS 17 硬编码为 `false`（只有 27 为 true），所以云端不会自动做 Data seed；
  `CONFIG_XNU_OWNER_DATA_MOUNT` 仍关闭，对首点亮无影响，进系统前才需要处理。

### 2026-12-29 第 8 轮：新内核符号验证

- Debian 的 `kernel/kernel.macho`（51,793,920 B，sha256 `3a77a34a…`）里已能查到：
  `__GLOBAL__sub_I_NativeLegacyDisplay.cpp`、`__ZN19NativeLegacyDisplay10gMetaClassE`、`retireSwap` /
  `vsyncFired` / `getDotPitch` / `validateSwap` 等实现符号，共 85 个匹配
  （`native_legacy_display_start` / `tb371fc_input_start` / `native_verified_block_root_authorized` /
  `tb371fc_storage*` 等也包含在内）。
- 说明显示、输入、存储、电源四块代码确实已经进入最终预链接内核，而不只是在 archive 里。

### 2026-12-29 第 9 轮：SM8250 GPU kit 公开来源核查

- 搜 GitHub 仓库：`ht94911/UniXNU-sm8250-common` 只有 `configs/`、`dts/`、`patches/`、`soc.toml`，
  没有 `kits/`（更没有 `ShengGmu.h` / GPU kit）。
- `UniXNU/UniXNU` 的 `kits/` 只有 `AdrenoFirmware`、`AdrenoPM4`；`drivers/` 也只有 `Adreno740`、`AdrenoMetal`。
- 结论：SM8250 的 Format 2 GPU kit 上游确实缺；`package/gpu` 的 `ShengGmu.h` 依赖短期无解，
  GPU 归档暂时搁置，待上游 SM8250 GPU kit 出现或另行移植。

### 2026-12-29 第 9 轮（补）：UEFI 内存表与 j716f 原版对比

- 把 `uefi-tb371fc/.../MemoryMapLib.c` 与 `Denis0x00/uefi-j716f` 的同名文件逐条对比：
  **唯一差异是 `High RAM` 的大小**（j716f `0x128000000` → 我们 `0x130000000`，补齐到 8 GiB 上界 `0x200000000`）。
- 也就是说，之前提到的 `FD Guard` 与 `High RAM` 重叠是 **j716f 原版就有的写法**（该板真机跑过），
  不是这份表特有的 bug；不要为了“消除重叠”去改它。维持现状即可。

### 2026-12-29 云端四归档验证成功（run #52465383158）

- 显示 + 输入 + 存储 + 电源四块归档齐全的官方 `./unixnu release` 在 GitHub Actions `macos-26` **成功**。
- `kernel.macho` sha256 `ce8389e8061a5723f22e8b5f53c7856f18cc2bf27bd72bbf1c190abbeca1bcb3`
- `boot.img` 84,258,816 B sha256 `beb8d34c7960c385a22216a217dde357b8e84f631318bd48a421f297678fc02d`
- `payload.img` 83,886,080 B sha256 `f4cca2a45b9cc885be895c6155ca83be7ff79523837a1bada481bef58a0df52d`
- artifact `images-17-4k`（30,747,429 B），已开始下载到 `work/tb371fc-artifacts/`。
- 仍不是可刷机版本：Data 未挂载、内存/UEFI 候选、GPU 未接、无真机验证。

### 2026-12-29 第 10 轮：boot.img 结构校验（run 52460294889 的产物）

- Android boot header **v0**、page_size 4096（board.toml `[bootimg.image]` 配的就是 v0，与 j716f SM8250 的写法一致）。
- `kernel_size = 364,914 B`：gzip 流解压后 7,340,144 B（以 `81 03 00 10` 开头，是装入器的
  stub，不是 52 MB 的 `kernel.macho`）；**DTB 以 gzip 后追加的方式放在 kernel 尾部**（2,656 B）。
- 追加的 DTB 里能查到 `memory@c0000000`、`0x28000000`、`model=tb371fc`，与 dts 设置一致。
- `ramdisk_size = 83,886,080 B`，就是 `payload.img`（SHA-256 `43841dde…`，80 MiB）。
- `cmdline` 为空串；manifest `kernel_command_line = "serial=3 aks=1 aks-sls=3"`（24 字节）来自
  payload/DarwinBoot 侧，不在 boot header 里。
- 结论：**boot.img 的封装结构自洽**；真正的 XNU `kernel.macho` 在 payload 里由 DarwinBoot 装入。

#### 更正（第 11 轮）：7.34 MB 的 "kernel" 是 BootShim + UEFI FD

`scripts/unixnu/bootimg.py` 的说明写得很明白：
`gzip(BootShim + UEFI FD)` + 追加的 device tree，后面再接 ramdisk（`payload.img`）。
所以 `kernel_size=364,914 B` 的 gzip 流解压出的 7,340,144 B 就是 **BootShim + SILICIUM_UEFI.fd（约 7 MiB）**，
并不是 XNU 内核；XNU 的 `kernel.macho` 在 `payload.img` 里。结构正确。

### 2026-12-29 第 12 轮：boot.img 里的固件卷核对

- 解压 gzip 后的 7,340,144 B 里，`_FVH` 签名在偏移 **152**，FV 基址 = **112**（前面 112 字节是 BootShim），
  从 112 到末尾 = **7,340,032 B = 0x700000**，正好是 `tb371fc.toml` 里 FD 的大小。
- 也就是说：`BootShim(112 B) + SILICIUM_UEFI.fd(0x700000)` 与配置完全一致。

### 2026-12-29 真机首次点亮 UEFI 菜单（01 变体成功！）

- 刷 `01-v1-2048-base10000000-gzip-stockdtb.img`（Android boot v1 / pagesize 2048 /
  base 0x10000000 / gzip(BootShim+7MiB FD) + 官方 ZUI16 DTB）后，**真机进入 UniXNU UEFI 启动菜单**：
  - 屏幕显示 `UniXNU` 菜单：`BOOTING TB371FC IPADOS 17 (DESKTOP) IN 1 S`，
    条目 `1 TB371FC iPad0…` / `2 Restart` / `3 Power off`，页脚 `2944X1840`、`UEFI`；
  - 屏幕文字输出 `CONFIG: \EFI\UNIXNU\UNIXNU.TOML`、分辨率 **2944x1840** 正确；
  - DarwinBoot 日志：`ARM64 va=0xFFFFFFF00427C000 pa=0x0027C000 args=0x04404000 entry=0x03`、
    `cmdline=0x10000000`、`video base=0x9C000000 display=1 row=11776 width=2944 height=1840 dep th=32`、
    `command line: serial=3 aks=1 aks-sls=3`、`inputs validated; exiting boot services`。
- 说明：**这块屏、内存映射、UEFI FD（base 0xCE000000）+ BootShim 这一路在真机上是通的**；
  之前黑屏的主因是 boot 头部参数（v0 / 4096 / base 0 / kernel 0x8000）不匹配，
  换成 V135 的 v1 / 2048 / base 0x10000000 参数就好了（官方大 DTB 也一并换上）。
- 接下来观察 `exiting boot services` 之后：XNU 是否跳转、屏幕变化、是否重启（见下一轮）。

### 2026-12-29 真机第二轮：进入 1 号条目卡死 + 修正

- 在 UniXNU 菜单停住后（音量键可用，Restart/Power off 正常），底部状态栏
  `drivers 0 loaded / 0 failed  kits 0  acpi 0` —— **不是问题**：那是 `unixnu.toml` 里可选的
  `[[driver]]`/kit/ACPI 计数；本机走 firmware loader 路线（DarwinBoot 编进 UEFI FD），
  `[kits] autoload = false` 是模板默认。j716f 等成功设备同样为 0/0/0。
- 真正的嫌疑：`[payload.adt] owned_memory_size = 0` → DarwinBoot 默认 `WINDOW_SIZE = SIZE_256MB`，
  iPadOS 17 内核在 256 MiB 窗口里卡在早期 VM 初始化。
- 已改为 j716f 的 `owned_memory_size = 0x120000000` + `owned_memory_outside_ranges = 8`，
  并把 `[bootimg.image]` 换成真机验证通过的 V135 参数
  （base 0x10000000 / kernel_offset 0 / ramdisk_offset 0x1000000 / tags_offset 0 / v1 / 2048 / gzip）。
- 云端 run #52494444398（queued）。等待产物后用 01 的打包方式重拼，作为试刷 10 号。
- 强制复位按键（本机）：长按电源不是复位；**电源 + 音量下 约 12 秒**（cyjin first-light 文档）。

### 2026-12-29 第 18 轮：内存窗口修正版 → 试刷 10 号

- 云端 run #52494444398 success（owned_memory_size=0x120000000 + V135 boot 参数）：
  `kernel.macho` `215aedcd…`、`payload.img` `dd4e910b…`、`boot.img` 84,254,720 B `58c5a946…`
  （云端 boot.img 用的是我们的小 DTB，不是官方 DTB）。
- 用 01 号验证通过的拼法重拼：`10-v1-2048-base10000000-gzip-stockdtb-memwin.img`
  85,860,352 B，SHA-256 `f0e2f736f2221d96dc63a418c6876e0bc887215486a06b36c7b7e0b8ded8b386`。
- 已放到 `/vol2/1000/下载/TB371FC-flash-test/`。
- 注意：官方 ZUI16 boot 的 dtb 段是多个 DTB 拼接（首个 totalsize 538,620，段总长 1,609,107）。

### 2026-12-29 第 19 轮：kernel_args 补齐（发现真正的嫌疑）

- 对比 j716f 的 `kernel_args`（50+ 项）与我们的（仅 `serial=3 aks=1 aks-sls=3`）：
  我们的 `package/` 代码用 `PE_parse_boot_argn` 读 `tb371fc-touch`、`tb371fc-buttons`、
  `offline-legacy-register/gop/pm/validate/transfer/cpu-present/phase`、`sheng-fb-gpu`、
  `sheng-vsync(-fixed)`、`sheng-touch-hid`、`lite`、`disable-watchdogd` 等，但**一个都没传**，
  所以显示/触摸/按键驱动根本没启动——这比内存窗口更能解释"进 1 号卡死"。
- 已补齐：通用早期启动集（smp / armcpu-self-ipi / vm_compressor=4 / -no_slto_panic /
  offline-legacy-* / offline-hid-* / touch-hid / lite / disable-watchdogd）+ 板级开关
  （tb371fc-touch=1 / tb371fc-buttons=1 / sheng-fb-gpu=1 / sheng-vsync=90 / sheng-vsync-fixed=1）。
  j716f 专有（j716f-*、usb、bt/wifi/audio/sensors）未加。
- 菜单 `timeout` 1 → 5 秒（给音量键停倒计时留时间）。
- 云端 run #52501413632（queued）。产物到手后重拼为试刷 11 号。
- 试刷 10 号（仅内存窗口修正）由用户测试中。

### 2026-12-29 真机 10 号包（内存窗口修正）：窗口分配成功，仍卡在 XNU

- 屏幕 DarwinBoot 日志新增：
  `free memory outside the window: 8 ranges of 8, 0x2D000000 bytes`、
  多条 `dxe-hole … type=0/5/6`、`outside 0x90500000 + 0xB800000`、`outside 0x1F027C000 + 0x7D84000`。
  → `owned_memory_size=0x120000000` 生效，4.5 GiB 窗口 + 窗口外 8 段均被识别。
- 日志仍止于 `inputs validated; exiting boot services`，`command line: serial=3 aks=1 aks-sls=3`
  （确认 10 号仍是 3 个参数版）。→ 卡死点在 XNU 本体，而非 UEFI/窗口；
  kernel_args 缺失（11 号）是下一个要验证的修正。

### 2026-12-29 第 20 轮：本地 Debian 出 payload，不等云端 → 试刷 11 号

- 云端 macOS runner 排队过长；改为 Debian 本地 `./unixnu payload --unique-chip-id 00000001`
  （约 2 分钟，固件 FD 未变可复用）。
- 本地 payload `4f6e3495…`（kernel_args 27 项 + owned_memory_size 0x120000000）。
- 用 01 的拼法（v1/2048/base 0x10000000/gzip + 官方 DTB）拼出
  `11-v1-2048-base10000000-gzip-stockdtb-args.img` 85,860,352 B，
  SHA-256 `68428d09a852a4132709477c507016f941e0be5c924baf350239f5db39227328`，已放 NAS。
- 10 号（仅内存窗口修正）移入垃圾桶。
- 11 号若仍卡：下一候选是 V135 的 `backendTimingEnabled() → false`（slot 345 从 guard 改为返回 false）。

### 2026-12-29 第 20 轮（续）：11 号真机 → 绿方块确认交接成功；DTS 内存修正 → 12 号

- 11 号真机：`command line` 已含 27 个参数（参数传入确认）；
  **DarwinEnter 右下角 24×24 绿色方块出现** → UEFI 已关 MMU 并跳转到 XNU，
  卡死点在 XNU 内部（`exiting boot services` 后无任何内核输出）。
- 发现 DTS `memory@c0000000 reg = 0x28000000`（640 MiB），而 DarwinBoot 窗口为 4.5 GiB；
  j716f 为 `0x1 0x40000000`（5 GiB）。改为 5 GiB，重生成 payload `1eecd8d4…`，
  拼出 `12-v1-2048-base10000000-gzip-stockdtb-mem5g.img` 85,860,352 B
  SHA-256 `ea0287f74745263c6b9c495e8b9f7882f963b4f96cb9bc3c6a01bba6fa30ae7c`。
- 11 号入垃圾桶；12 号待真机验证。

### 2026-12-29 第 21 轮：arm_init 入口标记补丁 → 13 号

- 12 号（DTS 5 GiB）真机：现象与 11 号一致（27 参数、绿方块、无 XNU 输出）→ DTS 内存大小不是卡死点。
  已排除：boot 头部参数（已修）、内存窗口、kernel_args、DTS 内存。
- 卡死点收窄为：DarwinEnter 跳转之后 → XNU 能打第一行字之前。
- 新增设备补丁 `patches/xnu/arm-init-marker.patch`（加入 `patches/xnu/series`）：
  在 `arm_init` 入口、任何内核代码之前，往 boot_args 报告的 framebuffer 左上角画 64×64 红块
  （MMU 已关，物理地址直写）。判定：
  - 红块出现 → `start.s` 已到 `arm_init`，boot_args 可读，卡在 arm_init 内部（slide/sign、PE_init、vm_init）
  - 红块不出现 → 卡在 `start.s` 或 boot_args 本身不可读
- Debian 重编内核中（kernel13.log）。

### 2026-12-29 第 21 轮（续）：13 号包（arm_init 红块标记）

- Debian 编译 `./unixnu kernel` 两次因 GitHub 连接重置失败（`prepare-xnu-source.py` 的
  相对路径 `.cache/xnu-work` 在 tree 重装后被重新 clone，头文件需重新下载）。
  解决：通过 `gh-proxy.com` 镜像下载 26 个缺失头文件（DriverKit 17 + crypto 4 + TrustCache 5）
  到 `/home/zy900114/unixnu-tb371fc-work/header-cache`，`build13.sh` 在 tree 建好后自动放回。
- 带 `arm-init-marker.patch` 的内核 `KERNEL_EXIT=0`，kernel.macho `93718da8…`（51,548,160 B）。
- payload `dce3b4ec…`；13 号包 `13-v1-2048-base10000000-gzip-stockdtb-arminit-marker.img`
  85,860,352 B，SHA-256 `07381dc2b87e047963a3a5fced7cad09d8a0eefb9d37311707f16dd2b6933df7`。

### 2026-12-29 第 22 轮：参考 j716f 的 XNU 补丁集 → 14 号

- 13 号真机：**左上角无红块**，右下角绿方块在 → `__start` 已跳转，但 `arm_init` 未被调用；
  卡在 `start_first_cpu`（读 boot_args 建引导页表、开 MMU）之前或其中。
- Mach-O `LC_UNIXTHREAD pc = 0xfffffff00742a488 = __start`，DarwinBoot 跳转目标正确。
- 参考 `Denis0x00/UniXNU-j716f` 的 `patches/xnu/`：
  - `j716f-verbose-text-console.patch`：无 `-v` 时用 `kPETextMode`（文字控制台），否则图形模式；
  - `j716f-earlylog-console.patch`（28 KB）：把 XNU 早期日志写进保留 RAM `0xB0000000`，
    Android 侧回读（本机 RAM 重启丢失，此法不可用）；
  - `j716f-window-outside-memory-adoption.patch`（20 KB）：把 `/chosen/darwinboot-memory-outside`
    的空闲段直接并入 XNU VM（我们 DarwinBoot 日志里列了 8 段 outside，但内核没这个补丁就 ignore）。
- 新增 `patches/xnu/start-marker.patch`：`start_first_cpu` 第一条指令画 64×64 **蓝块**（汇编，MMU 关）。
  与 `arm-init-marker.patch`（红块）一起进 series。
- 14 号包 `14-v1-2048-base10000000-gzip-stockdtb-start-marker.img`
  SHA-256 `bb4a264b7eeb4937c4724d9ba755174ad93f51b913b5632929e9827bd7c9c968`。
  判定：蓝块在/红块无 → 死在建页表或开 MMU；蓝块无 → `__start` 都没执行或 x0 不是 boot_args。

### 2026-12-29 第 23 轮：14 号真机 → arm_init 已进入；arm_init 内部分阶段标记

- 14 号真机：**左上角红块出现**（arm_init 入口标记）+ 右下角绿方块。
  → `start.s` 全程通过（引导页表、MMU），C 代码已进入 `arm_init`；卡点在 `arm_init` 内部。
- 参考 `reAAAq/UniXNU-umi` 的 `early-entry-trace.patch`（start_first_cpu 各边界打点 0x01–0x06）
  和 `z-early-entry-detail.patch`（arm_init 内 0x10/0x11/0x12/0x20/0x21…），改为屏幕色块：
  - `stage-markers.patch`：`start_first_cpu` 五个 32×32 色块（进入/读 boot_args/建页表/MMU 开/返回前）；
  - `arm-init-stages.patch`：`arm_init` 内第二行六个色块（rebase 后 / PE_init_platform 后 /
    arm_vm_init 前 / 后 / PE_create_console 后 / machine_startup 前）；
    vm_init 后用 `ml_io_map` 重映射 framebuffer。
- 其他 SM8250 参考：gts7xlwifi/alioth 的 DTS memory 从 `0x80000000` 覆盖整 8 GiB；
  gts7xlwifi `t970-dram-extend` 在 arm_init 里用 `t970-dram-end` 参数扩 memSize；
  j716f `-v` 走文字控制台。
- 编译中（stage-markers + arm-init-stages → 15 号）。

### 2026-12-29 第 24 轮：补丁上下文问题的根因与修复

- 根因：设备系列补丁在 `build-xnu-4k-baseline.sh` 里是**接在上游系列之后**应用的，
  `apple-only-cpu-tunables.patch` 给 `start.s` 头部加了一行 `#endif`，`native-4k-user-abi.patch`
  改了 `arm_init.c`；而本小姐的三个 marker 补丁是在**原始 feed**上生成的，上下文对不上。
- 修复：在 feed 副本上按 `xnu-patches.list` 重放 59 个上游补丁（跳过我们自己的），
  `git add` 暂存上游状态，再插入 marker，`git diff` 只输出我们的改动。三个补丁重新生成并在
  真实 pre 状态上 `git apply --check` 通过。
- 布局改为三行互不覆盖：row 0 = start_first_cpu 五阶段（32×32），row 1 = arm_init 入口红块（64×64，y 40–103），
  row 2 = arm_init 内六阶段（32×32，y 80–111，vm_init 后用 `ml_io_map`）。
- 另：`setsid nohup` 启动的脚本不写日志（原因未查明），改用前台 ssh + 本地后台 job。
- 编译中（kernel15.log）→ 15 号包。

### 2026-12-29 第 25 轮：15 号真机 → 左上角一块都没有；根因是 start.s 标记自己把启动搞死

- 15 号真机：左上角**没有任何色块**（14 号有的 arm_init 红块也没了）→ 15 号倒退，连 `arm_init` 都没到。
- 复查 `stage-markers.patch`（`start.s`）三处硬伤：
  1. `TB_MARK 3` 插在 `common_start` 的 "Enable caches, MMU" 之前，那里 **x0 是异常向量的 KVA**
     （`add x0, x0, x22; sub x0, x0, x23; MSR_VBAR_EL1_X0` 之后），不是 boot_args；
     MMU 关着去读 `[x0+0x28]` → 异常，VBAR 刚指向尚未映射的 KVA → 直接卡死。这是 15 号的致死点。
  2. `TB_MARK 4/5` 在开 MMU 之后写 framebuffer **物理地址** `0x9C000000`，引导页表没映射它 → 也会异常。
     （`arm_init` 里的阶段标记知道要 `ml_io_map`，`start.s` 这几个没做。）
  3. 色块颜色 `0xFF000000 | phase` 的 B 通道只有 1~5，**接近纯黑**，就算画出来也看不见。
- 结论：14 号已证明 `start.s` 全程通过，`start.s` 不再需要标记。16 号 = **`start.s` 原封不动** +
  `arm-init-marker`（红块，y 40–103）+ `arm-init-stages`（第二行六块，改为 红绿蓝黄紫青 鲜亮色，
  `tb_mark(1)` 挪到 `const_boot_args = *args` 之后——原来放在它之前时 `const_boot_args` 还是全零，1 号永远画不出来；
  `ml_io_map` 16→32 MiB，2944×1840×4 的整屏是 21.6 MB）。
- `stage-markers.patch` 从 series 去掉（文件保留做反面教材）；`make-arm-init-stages.sh` 改成
  `git apply --include=osfmk/arm/arm_init.c native-4k-user-abi.patch`（feed 树现在是上游补丁已应用的状态，
  原来整包重放会因 mach_loader/commpage/vm_shared_region 已打过而失败）。
- 判定（16 号）：第 1 行红块应当在（回到 14 号的已知点）；**第 2 行数有几个彩色小块**：
  6 个全在 → `arm_init` 走完，下一步加 `-v` 开文字控制台；停在 N → 死在第 N 步之后。
- 编译中（h310 `build16.sh` → `kernel16.log`）。
- 第一次重编 `KERNEL_EXIT=1`：`start.s:36: fatal error: 'arm64/tunables/tunables.s' file not found`。
  原因：补丁变了触发 `prepare XNU` **重新克隆** xnu-work；UniXNU 的 xnu 镜像（d8b8029）里 `start.s`
  有这行 include 却没有这个文件（apple-oss xnu-10063.141.1 也没有）。kernel15 复用旧目录所以没撞上。
  处理：`header-cache/tunables/tunables.s` 放一个空的 `APPLY_TUNABLES` 宏桩（该宏只在
  `APPLE_ARM64_ARCH_FAMILY` 下展开），`build16.sh` 的 seeding 顺手拷进 `osfmk/arm64/tunables/`。
  以后凡是重新 prepare XNU 都需要它。h310 已换 E-2144G（8 线程），jobs 自动取 cpu_count。
- 第二次编译中（kernel16.log）。
- 第二次重编仍 `tunables.s` 缺失：复用 xnu-work 时日志里没有 prepare/patch 关键字，watch 循环不播种。
  `build16.sh` 改为启动前先播种一次（循环保留给重新克隆的情况）。第三次 `KERNEL_EXIT=0`，
  kernel.macho `6e46f701…`；payload `fa4c8923…`（80 MiB，27 参数 + 5 GiB DTS，与 12–15 相同）。
- 16 号包 `16-v1-2048-base10000000-gzip-stockdtb-arm-stages2.img` 85,860,352 B，
  SHA-256 `8e12bd3f3a625cb61e3d1fa6689c447316bd7bcce21c6bdd18441baeabfec4f8`；已放 NAS 与
  `/vol2/1000/下载/TB371FC-flash-test/`（15 号移入垃圾桶，README/SHA256SUMS 两处已同步）。
  等真机：第 1 行红块应出现；第 2 行最后一个颜色 = 死在那一步之后。

### 2026-12-29 第 26 轮：16 号真机 → 仍无色块，但会重启；14 号的结论被推翻

- 16 号真机：左上角仍什么都没有，**且这次设备会自行重启**（之前的包都是卡死不动）。
- 复查 14 号的 `start-marker.patch`：它画的是 `0xFFFF0000`（**红**，注释写错了），位置 y 0–63——
  与 13/14 号 `arm_init` 入口红块**完全同位同色**。所以 14 号看到的红块很可能只是 `start_first_cpu`
  入口块，「14 号证明到了 arm_init」并不成立。
- 再看引导页表：`start.s` 的 V=P 表只映射「内核 mach header → 内存末尾」（即
  `[physBase, physBase+memSize)`），framebuffer `0x9C000000` 不一定在里面。而 `arm_init` 入口红块和
  `arm-init-stages` 的 1–3 号都是 **MMU 开着直接写物理地址**——不在映射范围内就是第一个写触发异常。
  ⇒ 13/16 号的「没红块」很可能是**标记自杀**，不是没到 `arm_init`；16 号的「重启」正符合
  「进了 arm_init → tb_mark(1) 写未映射地址 → 异常 → panic/复位」。
- 17 号改法（每个信号位置、颜色都不同，互不遮盖）：
  - 第 0 行 64×64：**红** x=0 `start_first_cpu` 入口（x0）、**绿** x=72 页表建好开 MMU 前（x20）、
    **蓝** x=144 MMU 开后（仅主核，`x21==0` 判断，避免次核进来读到垃圾）；新补丁 `entry-stages.patch`，
    在**真实构建树**的 start.s 上生成（`make-entry-stages.sh`），只动 x9–x15，标签带 `\@`。
  - 第 1 行 y 72–135：**紫** 64×64 = `arm_init` 入口；第 2 行 y 144–175：六阶段。
  - C 侧所有 MMU 后的物理地址写入都加了范围保护：仅当 framebuffer 落在
    `[physBase(0x10), physBase+memSize(0x18))` 内才写，否则跳过；vm_init 之后照旧 `ml_io_map`。
- 判定（17 号）：红无 → 没进 `start_first_cpu`（x0 不是 boot_args）；红有绿无 → 死在建页表；
  绿有蓝无 → 开 MMU 那一步；蓝有紫无 → MMU 后到 arm_init 之间；紫有 → 进入 arm_init，看第 2 行。
  紫不出现但蓝出现时，注意紫可能只是因范围保护被跳过（framebuffer 不在 V=P 范围内），不一定是没到。
- 编译中（kernel17.log）。
- 17 号编译 `KERNEL_EXIT=0`，kernel.macho `3200e0dd…`；构建树核对：start.s 3 个 TB_MARK、arm_init.c 两处范围保护、6 个 tb_mark。
- 17 号包 `17-v1-2048-base10000000-gzip-stockdtb-entry-stages.img` 85,860,352 B，
  SHA-256 `1e60159f10d8cb265c22eac90e9e12515f005db3c542c185cd013a19aa19d41f`；两处目录已更新，16 号入垃圾桶。等真机。

### 2026-12-29 第 27 轮：17 号真机 → 红 + 绿，无蓝，自动重启

- 17 号真机：第 0 行只有**红、绿**两个，没有蓝；设备仍会自动重启；第 1/2 行没有。
  → `start_first_cpu` 进了（x0 = boot_args 成立），引导页表建完（绿在 `b common_start` 之前），
  死在 **`common_start` 到开 MMU 之后**这一段。
- 但 17 号的蓝块本身不干净：它在 MMU 开后直接写 framebuffer 物理地址。引导页表把
  `[physBase, physBase+memSize)` 整段映射成 **Normal 写回内存**，而 framebuffer `0x9C000000`
  紧邻 DarwinBoot 列出的保留区 `0x90500000+0xB800000`，对它做 Normal 内存写入可能外部异常 → panic → 复位。
  MMU 关着时按设备内存写（红/绿）则没事。所以「无蓝 + 重启」有两种解释：开 MMU 就死，或者 MMU 开好了、蓝块自己写死。
- 对照别人的库：alioth 只有 `native-init-trampoline`（用户态 init），umi 三个都是 trace，
  gts7xlwifi 是 dram 扩展/空洞/outside，j716f 的 `native-4k-bootstrap-capacity` 支持 6 GiB——
  **没有哪个 SM8250 端口改过开 MMU 这段**，说明代码本身在别人板子上能过，差别在本板内存布局/映射内容。
- 18 号改法：MMU 之后**一律不再裸写 framebuffer**。
  - `entry-stages.patch`：保留红/绿；开 MMU 后主核空转约 3–4 秒（x9 计数 `0xFFFF0000`）再继续，作为时间信号。
  - `arm-init-marker.patch` 变成纯注释占位；`arm-init-stages.patch` 的 1–3 号只记录不画，4–6 号走 `ml_io_map`。
- 判定（18 号）：选 1 号后**立刻**重启 → 开 MMU 那一步就死（查 V=P 表 / TCR）；
  **停 3–4 秒再**重启 → MMU 开成功，死在后面的 KVA 路径或 arm_init 早段；停顿后不重启且第 2 行有块 → 看 vm_init 进度。
- 编译中（kernel18.log）。
- 18 号第一次编译失败（`entry-stages.patch` 上下文不匹配）：生成补丁时用了构建树的 `start.s` 当基底，而它还带着 17 号的标记。
  `make-entry-stages.sh` 改为重建基底：feed HEAD 的 `start.s` + 按 `kernel18.log` 的顺序重放所有**触碰到 start.s 的上游补丁**
  （`git apply --include=osfmk/arm64/start.s`，跳过我们自己的），在 /tmp/tb-base 里做，再在其上插入标记出 diff。
- **顺藤摸到真正的大问题**：真实构建出来的 `start.s` 里**没有** `apple-only-cpu-tunables.patch` 加的
  `#if defined(APPLE_ARM64_ARCH_FAMILY)` 保护，`APPLY_TUNABLES` 裸露。原因是 `build13.sh` 的 watch 循环里那句
  `git checkout -- osfmk/arm64/start.s osfmk/arm/arm_init.c`（本意是丢掉旧工作区的改动）与打补丁**并行**：
  补丁按字母序打，`apple-only-…` 是第一个，刚打上就被撤销；`arm_init.c` 的 `native-4k-user-abi` 同理有被撤销的风险。
  ⇒ **13–17 号内核都是在缺了最早几个上游补丁的坏基线上编出来的**，不是 j716f/云端验证过的那个内核。
- 修复：`build18.sh` 去掉那句 checkout（`git clone --shared` 本来就只克隆已提交状态，不需要它），只保留头文件播种。
  `entry-stages.patch` 也改为基于真正的上游后状态生成。18 号是第一个基线正确的本地内核。
- 重新编译中（kernel18.log）。
- 18 号编译 `KERNEL_EXIT=0`，kernel.macho `0748f62b…`；构建树核对：start.s 含 include 保护和 `APPLY_TUNABLES` 保护、
  2 个 TB_MARK（红/绿）、MMU 后空转；arm_init.c 含 `native-4k-user-abi` 的改动（13–17 号都没有）。
- 18 号包 `18-v1-2048-base10000000-gzip-stockdtb-cleanbase.img` 85,860,352 B，
  SHA-256 `5eeb2bf1a0e5a7a76d162cb8ca00901187846819908cdd21a31326ab9cf30f73`；两处目录已更新，17 号入垃圾桶。等真机。
- 教训记录：`build13.sh`–`build17.sh` 都含那句会撤销补丁的 checkout，**以后只用 `build18.sh` 之后的脚本**。

### 2026-12-29 第 28 轮：18 号真机 → 不重启；红绿 + 黄粉（arm_vm_init 已过）

- 18 号真机：**不再自动重启**；第 0 行红、绿；第二行**黄、粉** = `tb_mark(4)`（arm_vm_init 后）与 `tb_mark(5)`
  （PE_create_console 后）都画出来了（走 `ml_io_map`，说明 vm_init 后 framebuffer 能正常映射写入）。
  → 基线修正后内核走完 start.s、进入 arm_init、完成 VM 初始化，死在 5→6 之间：
  `PE_init_printf` / `cpu_machine_idle_init` / `PE_init_platform(TRUE)` / `cpu_timebase_init` / `PE_init_cpu` /
  `fiq_context_init` / 读 `/chosen` 的 `dram-base`、`dram-size`（缺则 panic）/ `early_random` / `machine_startup`。
- 不再靠色块猜：19 号 = 同一内核，payload 参数加 `-v`（文字控制台）、**去掉 `serial=3`**（控制台输出走串口不走屏幕，
  本板无串口路由，`PE_init_printf` 阶段可能就卡在等串口）。`board.toml` 已改并注释。
- 19 号包 `19-v1-2048-base10000000-gzip-stockdtb-verbose.img` 85,860,352 B，
  SHA-256 `d109adf48adbe8c67a5f115f60e762a586b04b982fa38bc31c2fdf6162bde23b`；两处目录已更新，18 号入垃圾桶。等真机日志。
- 19 号真机（照片）：参数已变（`-v smp=1 …`，无 serial=3），屏幕仍只有 DarwinBoot 日志、止于 `exiting boot services`，
  **没有内核文字**（照片裁掉了左上角，色块看不到）。原因：这份 XNU 的 `PE_create_console()` 只判断 `v_display`，
  有视频就进 `kPEGraphicsMode`，**根本不看 `-v`**，所以 `-v` 无效。
- 照搬 j716f 的 `j716f-verbose-text-console.patch`（20 行，`PE_create_console` 里 `-v` 时选 `kPETextMode`）：
  按构建树的真实 `pexpert/arm/pe_init.c` 生成 `verbose-text-console.patch`（`make-verbose-console.sh`），加入 series，
  原件留 `docs/ref-j716f-verbose-text-console.patch`。编译中（kernel20.log）→ 20 号包（payload 不变，沿用 19 号参数）。
- 20 号编译 `KERNEL_EXIT=0`，kernel.macho `e608bbc3…`（构建树 pe_init.c 已含 `-v` 判断）；payload 同 19 号参数。
  20 号包 `20-v1-2048-base10000000-gzip-stockdtb-textconsole.img`，SHA-256 见 SHA256SUMS.txt；两处目录已更新，19 号入垃圾桶。等真机日志。

### 2026-12-29 第 29 轮：20 号真机 → 内核完整启动到 BSD init；panic「Failed to mount root fs」

- 20 号真机（四张照片）：文字控制台出现。日志依次可见：mbinit/dlil、ifnet_attach、APFS 模块加载
  （`com.apple.filesystems.apfs v2236.140.6`）、AppleImage4 magazine（写入失败 30，可忽略）、
  IONVRAMCHRPHandler（无 _nvramController）、`install_apfs_vfs_fs`、IOKit 匹配、`root device @IOKitBSDInit.cpp:984`、
  nvram `[Event: sync] completed with ret=e00002d8`，最后 **`Still waiting for root device` →
  `panic(cpu 0 caller 0xfffffff007993574): Failed to mount root fs` → MACH Reboot**。
  → 内核 bring-up 阶段**完成**：start.s / arm_init / VM / IOKit / BSD 全部走通；剩下的是没有根文件系统。
- 根卷来源（UniXNU 文档「准备根卷和 payload」+ j716f）：`./unixnu build userdata` 生成 userdata 分区镜像 =
  IPSW 原封 `OS`（044-76040-038.dmg）+ `SystemOS`（044-76034-038.dmg）+ 前置 SHNGROOT manifest；
  内核的 R41 窗口提供者（`package/storage/storage/r41/R41Entry.cpp`）从 userdata 的 GPT/manifest 发布 OS 卷。
  读完后默认 `PEHaltRestart` 回 UEFI 菜单（为导出 JXLG 日志），需 `tb371fc-r41-continue=1` 才继续启动。
- h310 上 Linux 直接构建成功（`udif.py` 解码 dmg，无需 macOS）：`userdata-root.img` 9,382,658,048 B，
  SHA-256 `fd43ee70…`；OS 6,077,580,800 B @0x100000（`e5634d04…`），SystemOS 3,303,014,400 B @0x16a600000（`b4908cde…`）。
  `img2simg` 转成 sparse 供 fastboot（max-download-size 768 MiB），复制到下载目录中。
- `board.toml` kernel_args 加 `tb371fc-r41-continue=1`；21 号包 `21-v1-2048-base10000000-gzip-stockdtb-r41.img`
  SHA-256 `aa2b46630948abf3fad28eb3563ba92de80208b1ad97b94bc8c1f5ae2cdfa948`（内核同 20 号）。
- 顺序：先刷 21（只动 boot）看日志里的 `[TB371FC r41]` 行，确认 UFS 传输/GPT 识别；确认后再刷 userdata
  （**会清空安卓数据**，需主人确认）。
- sparse 镜像已到 `/vol2/1000/下载/TB371FC-flash-test/userdata-root.sparse.img`（8,811,031,912 B，
  SHA-256 `a81dd32aaf62c46b39b6e7a8140ecc1708d1539f72c16c90a72c2400b030af6f`；解 sparse 后即 `fd43ee70…` 的 raw）。
  刷 userdata 前需主人确认（清空安卓数据）。

### 2026-12-29 第 30 轮：21 号真机 → 同样 panic；r41 探测行被刷出屏幕

- 21 号真机（照片）：结尾与 20 号相同（`Waiting on IOMedia` → `Still waiting for root device` →
  `panic … Failed to mount root device @IOKitBSDInit.cpp:984` → MACH Reboot）。可见部分还有
  `AMFI: No POST boot-arg set.`、`no external trust caches found (segment length is zero)`、
  `AppleARMSFRManifest: Failed to open reg-entry /chosen/secure-boot-hashes`（非 Apple 启动链，预期内）。
  `[TB371FC r41]` 的探测行在更早，文字控制台没有回滚，照片里看不到。
- 处理：`R41Entry.cpp` 的 `runPreRoot()` 末尾加一个状态线程（`IOCreateThread`）：没有发布 OS 卷时每 5 秒重印一行
  `[TB371FC r41] status t+Ns online= phase= err= manifest= wins= os_dev= sysos_dev=`，这样 panic 时屏幕上一定有它。
  编译中（kernel22.log）→ 22 号包（payload 同 21）。
- 第一次编译 `-Werror` 拒绝 `IOCreateThread`（deprecated），用 pragma 包住后 `KERNEL_EXIT=0`，kernel.macho `efde40dc…`；
  22 号包 `22-v1-2048-base10000000-gzip-stockdtb-r41status.img`（SHA-256 见 SHA256SUMS.txt），两处目录已更新，21 号入垃圾桶。等真机。

### 2026-12-29 第 31 轮：22 号真机 → 一行 status 都没有；根因：探测入口无人调用

- 22 号真机：没有任何 `[TB371FC r41]` 输出。追查：`runPreRoot()` 唯一的入口是 `tb371fc_storage_power_probe()`，
  而**全内核没有调用者**——旧仓库里由电源探针（`package/power/PlatformPower`、`UfsProducerGate`）调用，
  这部分在本仓库标注为「归档、未编入」。所以 UFS 从未被探测，根窗口从未发布。
- 修法（bring-up 钩子，以后换成正式的 platform 钩子）：
  - `patches/xnu/rootwait-hook.patch`（`make-rootwait-hook.sh`，基于构建树的 `iokit/bsddev/IOKitBSDInit.cpp` 生成）：
    根设备等待循环每轮先调 weak 符号 `tb371fc_root_wait_hook()`。
  - `R41Entry.cpp` 实现该钩子：第一次调用时执行 `runPreRoot()`，之后每轮打印
    `[TB371FC r41] status calls= ret= online= phase= err= manifest= wins= parent= reg= os_dev= sysos_dev=`。
  - 保留 22 号的 5 秒状态线程。
- 23 号编译 `KERNEL_EXIT=0`，kernel.macho `47b3fb23…`；23 号包 `23-v1-2048-base10000000-gzip-stockdtb-r41hook.img`
  （SHA-256 见 SHA256SUMS.txt），两处目录已更新，22 号入垃圾桶。等真机：看 status 行里 online/manifest/phase/err。

### 2026-12-29 第 32 轮：23 号真机 → UFS 能读；被 j716f 专用「已知块」自检隔离

- 23 号真机日志：`root-wait hook: running pre-root probe` → `begin ro-apfs-root` →
  `pre ph=quarantined err=lun4-mismatch rec=1 hw=1 l4ok=0 shng=0/0 ver=0 wins=0 img=0` →
  `pre io ... tcmd=1 tblk=1` → `probe returned 100`。即：**UFS 控制器匹配、TUR/读容量/读块都成功**，
  卡在 `Lun4SelfTest`：读 LUN 4 LBA 155466 的 4 KiB 与 `KnownBlockReference.cpp` 逐字节比对。
  那份参考是 **TB-J716F 的 dtbo 头**（`0xd7b7ab1e` + "kona CDP (LCD)"），TB371FC 的 LUN 4 布局/内容不同 → 必然 mismatch。
- 修法：`R41UfsTransport.cpp` 的 mismatch 分支加 `tb371fc-ufs-skip-known=1` 放行（打印 crc 与前 16 字节）；
  GPT 头/项 CRC 与 SHNGROOT manifest SHA-256 仍负责校验读正确性。后续应从真机 dtbo 生成 TB371FC 的参考块再钉死。
  kernel_args 加 `tb371fc-ufs-skip-known=1`。（内核里没有 stdio.h，用 `IOLog`。）
- 24 号编译 `KERNEL_EXIT=0`，kernel.macho `07b667b5…`；24 号包 `24-v1-2048-base10000000-gzip-stockdtb-ufsskip.img`
  （SHA-256 见 SHA256SUMS.txt），两处目录已更新，23 号入垃圾桶。等真机：看 `scanLun0GptSlot0` 结果与 manifest。

### 2026-12-29 第 33 轮：24 号真机 → UFS online；只差 userdata 上的系统盘

- 24 号真机日志：
  `lun4 known-block mismatch lba=155466 crc=fa8f4c57 ref=cb116b85 first=d00dfeed…`（TB371FC 的 LUN 4 该 LBA 是个 DTB，
  不是 j716f 的 dtbo 头）→ `pre ph=online err=none rec=1 hw=1 l4ok=0 shng=0/1 ver=0 wins=0 img=0` →
  `pre io … tcmd=4 tblk=4 … er=0/0` → `status … online=1 phase=online err=none manifest=0/1 wins=0/0 os_dev=0`。
  → **UFS 传输层完全打通**（4 次读、0 错误），GPT 扫描完成；`shng=0/1` = userdata 分区上没有 SHNGROOT 清单——
  因为系统盘还没刷。`scanLun0GptSlot0()` 按 GPT 分区名 `userdata` 定位（读 first_lba 处的清单），与我们的镜像布局一致。
- 参考了 cyjin-yl/UniXNU-tb371fc（`work/ref-cyjin/`）：其 macOS 27 路线主要在 QEMU 验证，V135 真机内核为私有派生、
  无可复现源码；硬件契约（UFS 0x15000000、LUN0 4096 块）与我们实测一致；另记 APSS 看门狗 `0x17c10000` 约 35 s 未喂即复位。
- 下一步：刷 `userdata-root.sparse.img`（清空安卓数据，需主人确认），再用 24 号启动。
- 刷写踩坑：Windows fastboot 对 >4 GB 的 sparse 文件按 32 位截断长度（只刷了 221,097,320 B = 8,811,031,912 mod 2^32，
  屏幕显示 `sending 'userdata' (215915 KB)` 后 OKAY），之后设备报 `Last flash failed : Invalid Parameter`（需 `fastboot reboot bootloader`）。
  处理：`/tmp/split_sparse.py` 把 sparse 镜像按 ~3 GB 数据切成 `userdata-root.part1/2/3.sparse.img`（后两卷前置 DONT_CARE 跳过块），
  逐块校验与原镜像 5808 个 chunk 完全一致。按 1→2→3 顺序 `fastboot flash userdata`。

### 2026-12-30 第 34 轮：系统盘刷入 → 根卷挂载成功；launchd 被签名校验拒绝 → 信任缓存

- 三卷 sparse 刷入后 24 号真机日志：`shng=1/0 ver=1 wins=2 img=9382658048`、`kext=1/0 par=1/144/144 reg=1
  sysos=1/1/1700ms/disk1s1 os=1/1/1600ms/disk3s1`、`probe returned 0`；`Got boot device = …Lenovo TB371FC UFS R0 OS Media…`、
  `BSD root: disk3s1`、`handle_mount:830: disk3s1 mount-complete volume DarwinUpdate21H461`（根卷 UUID 04769D26…）、
  `disk1s1 SystemCryptex mounted`（8846FE78…）、`load_init_program: attempting to load /sbin/launchd` →
  `AMFI: '/sbin/launchd' is adhoc signed … rejecting signature`、`/usr/lib/dyld` 同样被拒 →
  `panic: unexpected SIGKILL of launchd … dyld signature cannot be verified`。
  **根文件系统已从 UFS 读出并挂载，内核启动链全部走通。** 日志前文 `no external trust caches found (segment length is zero)`
  → 本地 `./unixnu payload` 一直没传 `--trust-cache`。
- 信任缓存包：`scripts/build-original-system-trust.py` 的格式 = `<3I`(2,12,12+len) + static + system，必须等于
  board.toml `trust_cache_sha256[0]` = `7416ca4f…`。static = `044-76040-038.dmg.trustcache` 的 IM4P 第 4 字段
  （59,496 B，`da88460e…`）；system = IPSW 成员 `Firmware/044-76034-038.dmg.trustcache`（Cryptex1,SystemTrustCache）第 4 字段
  （1,848 B，`d121ba89…`），此前未提取——用 zip 中央目录 + HTTP Range 从 Apple CDN 单独取出（sha384 与 BuildManifest 一致）。
  产物 `ipsw-inputs/original-static-system.bundle`（61,356 B，`7416ca4f…` ✓）。
- 25 号 payload（`--trust-cache`，payload 内 `EFI/UniXNU/Payloads/kernel.macho.trustcache` 61,356 B 已核对），
  25 号包 `25-v1-2048-base10000000-gzip-stockdtb-trustcache.img`（内核同 24）。等真机。

### 2026-12-30 第 35 轮：25 号真机 → launchd 运行，进入用户态；缺 Data 卷

- 25 号真机（带信任缓存的 payload）：AMFI 不再拒绝；`com.apple.xpc.launchd 1.0` 启动，依次执行
  exclave / fsck / mount-phase-1 / data-protection / finish-objiteration / detect-installed-roots / commit-boot-mode /
  restore-datapartition / mount-phase-2 / **init-with-data-volume** / fixup-mobile-tmp / NSIEarlyBootTask / fips / keybag /
  usermanagerd1 / dlrs_cleaner / tzinit / auearlyboot 等启动任务。
  大量 `launchd.log: fopen(/private/var/log/…): 30 Read-only file system`、`tzinit: Unable to locate data; resetting to
  system partition`——根卷只读（R41 窗口按设计只读），且**没有 Data 卷**（无 Data 种子，`CONFIG_XNU_OWNER_DATA_MOUNT` 关，
  NativeRamBlock Data 盘只在 /chosen/memory-map 带 PackedRAMDisk/RAMDisk 时启动）。
- **里程碑**：TB371FC 上由 Format 2 全源码构建的 XNU 完成 UEFI→内核→UFS 根卷→用户态 launchd 的完整链路。
  今晚修过的坑（按顺序）：start.s 标记自杀、构建脚本撤销补丁的竞态（13–17 号坏基线）、-v 无效（verbose-text-console）、
  serial=3、r41 探测无人调用（rootwait-hook）、j716f 已知块自检（skip-known）、Windows fastboot 4 GB 截断（三卷 sparse）、
  payload 缺信任缓存。
- 下一步（Data 卷）：参考 j716f 的「Initialize iPadOS Data from the packed seed and boot」与 `data-persist=2`/`tb371fc-ram-store`；
  Data 种子（.dbr）需在 macOS runner 生成（hdiutil/APFS），或探索 Linux 侧生成方式；拿到后 `./unixnu payload --data-ramdisk`
  并视情况打开 `CONFIG_XNU_OWNER_DATA_MOUNT`、回填 Data 卷 UUID。
- 其它待办：把 TB371FC 真机 dtbo 生成为 `KnownBlockReference.cpp` 钉死自检；r41 探测改为正式 platform 钩子而非 rootwait 钩子；
  APSS 看门狗喂狗确认；kernel_args 里 bring-up 用的 `-v`/标记补丁在稳定后移除。
