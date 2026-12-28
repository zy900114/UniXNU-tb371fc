# TB371FC 板级存储源码（`kits/tb371fc/storage`）

派生自 `Denis0x00/UniXNU-j716f` 的 `package/storage/`（同品牌、同 SM8250、同 iPadOS 17.7.11，
BSD-2-Clause-Patent），板级标识已替换为 `tb371fc` / `Tb371fc` / `TB371FC`，共 26 个文件。

## 内容

- `Tb371fcStorageBringup.*` / `Tb371fcStorageKernel.cpp` / `Tb371fcStoragePower.*`：UFS 存储启动与电源；
- `include/{ReadCommandPolicy,RestrictedUfs,SmmuGroupPlan,UfsObservation,UfsPlatform}.h`：
  只读 UFS 与 SMMU 资源策略；
- `r41/`：只读根卷窗口、已知块引用与 UFS 传输层（含 `R41Entry.cpp`、`R41UfsTransport.cpp` 等）；
- `r41/bootstrap-domain/Tb371fcStorageDomain.*`：存储域引导。

## 外部依赖

以下头/源由 Format 2 的 SoC 层（`socs/sm8250/kits/Sm8250Platform`）、组件层与构建期生成提供，
不属于本 kit 内闭环：

- `AppsSmmuOwner.h`、`Sm8250UfsIo.h`、`Sm8250UfsRuntime.h`：SoC 层；
- `r41/KnownBlockReference.cpp`、`r41/R35Record.c`、`r41/R41Entry.cpp`、`r41/R41UfsTransport.cpp`、
  `r41/bootstrap-domain/Tb371fcStorageDomain.cpp`：由板级构建脚本从对应源编译（参照 j716f 的
  `scripts/build-j716f-storage-active.py`）；
- `native_ram_block` / `IOBlockStorageDevice` ABI：由 `prepare-storage-headers.py` 与构建期补丁提供。

## 板级几何（已确定）

`userdata` `first_lba=3308072`、`last_lba=30693370`、`lba_bytes=4096`（见 `board.toml`）；
`boot_a/b` 96 MiB、`super` 12 GiB、`recovery_a/b` 100 MiB。

## 状态

派生源码已就位；尚未编译，需先完成 `docs/porting-plan.md` 第 1、3 步。
