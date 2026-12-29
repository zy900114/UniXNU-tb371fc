# TB371FC 首次点亮实验清单（不写分区）

> 只做实验记录，不代表镜像已可刷。**不要 `fastboot flash` 任何分区。**
> 任何一步出问题：长按电源键 10 秒强制重启，回 ZUI；必要时用 ZUI 16.0.474 线刷包 + 9008 救砖。

## 0. 前置（确认过才继续）

- [ ] 平板当前系统能正常进 ZUI（16.0.474），数据已备份
- [ ] 手边有 ZUI 16.0.474 官方线刷包和 9008 救砖工具
- [ ] `fastboot getvar current-slot` 为 `b`（记录，不要切换槽位）
- [ ] 产物：最新云端 run 的 `boot.img`（下载并核对 SHA-256）
- [ ] 平板电量 ≥ 50%，USB 线直接连电脑（不经 hub）

## 1. 确认 ABL 是否接受 `fastboot boot`（不写分区）

```sh
fastboot devices
fastboot getvar current-slot
fastboot boot boot.img
```

- **成功**：屏幕出现变化/进入 UEFI 或内核（或至少不立刻黑屏），记下现象与时间
- **被拒**（`unknown command` / `not allowed`）：停止；改用 `tb-bootmenu` + SD 卡 kexec 路线
  （cyjin-yl 已在本机型验证，不写平板分区）

## 2. 观察点（按 first-light 契约，来自 cyjin-yl 文档）

| 出现的东西 | 说明 |
| --- | --- |
| 屏幕亮起/出现彩色条带 | loader/UEFI 启动成功 |
| 出现内核文字 | 内核进入并走到 console 初始化 |
| 约 35 秒后自动重启 | APSS watchdog 复位（未续喂），属正常现象 |
| RAM log（`0x1f9000000`，256 KiB，`DBGC` 头） | 重启后**不可依赖**（该机 RAM 不保持内容） |

**没有串口**：主要靠拍屏幕（从开始到重启），以及重启后尽早从 Android 侧读 RAM log（若仍存在）。

## 3. 记录表（每次实验填一行）

| 时间 | boot.img SHA-256 前 8 位 | 操作 | 屏幕现象 | 结果/耗时 | 结论 |
| --- | --- | --- | --- | --- | --- |
|  |  |  |  |  |  |

## 4. 如果什么都没显示

1. 确认 `fastboot boot` 是否真被接受（fastboot 输出）
2. 对照 UEFI 内存表（`MemoryMapLib.c`：FD `0xCE000000`、DXE Heap `0xC0000000`、High RAM
   `0xD0000000` 8 GiB 候选）——`first-light` 的 XNU 窗口契约是 `0xc0000000`–`0xe8000000`
3. 不要写分区；把现象发回，本小姐据此调整候选值（内存窗口、FD 基址、framebuffer 几何等）
