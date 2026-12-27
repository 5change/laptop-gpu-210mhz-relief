# 工具和日志采集指南

[返回首页](../README.md) · [读一份真实案例](case.md)

## 第一次只需要一个工具

先用项目助手记录一局正常使用。需要验证帧时间时再加 PresentMon，需要定位具体功耗读数时再加 GPU-Z 或 HWiNFO。每多启动一款监测工具都可能改变独显唤醒和采样开销。先用最少工具建立基线。

| 工具 | 本次用途 | 不能直接说明什么 |
|---|---|---|
| [NVIDIA SMI](https://docs.nvidia.com/deploy/nvidia-smi/index.html) | 驱动读数、频率、占用率、四个限频原因 | 无法独立测量真实板功耗 |
| [PresentMon](https://github.com/GameTechDev/PresentMon) | 按进程采集画面提交时间、帧间隔 | 提交次数不等于屏幕实际显示帧数 |
| [GPU-Z](https://www.techpowerup.com/gpuz/) | 显卡型号、VBIOS 版本、PerfCap Reason 与各路功率 | 单张截图无法证明持续锁频 |
| [HWiNFO64](https://www.hwinfo.com/download/) | 记录温度、核心和显存传感器、限制标志和分路功率 | 同名传感器未必是独立电源轨 |
| [FurMark 2](https://www.geeks3d.com/furmark/) | 案例中用于把游戏与 GPU 负载分开观察 | 不能替代游戏对照或功率计；日常排查不要求烤机 |

第三方工具单独下载，不随仓库分发。不同驱动、语言和机型能看到的字段不同。参考版本是当时的测试环境，无需刻意降级。

## 1. 确认读到的是独显

在 Windows 终端执行以下只读命令。

```powershell
nvidia-smi -L
nvidia-smi --query-gpu=index,name,temperature.gpu,utilization.gpu,power.draw,clocks.gr --format=csv
```

找出待测独显的 NVIDIA 序号。混合显卡机型在任务管理器中的 GPU 编号可能不同。`-L` 输出包含 UUID，分享前删除。首次查询可能唤醒独显。

本项目直接调用 Windows 系统目录中的 `nvidia-smi.exe`。如果找不到文件、所需列显示 `N/A`，或者一直提示读数中断，先在终端检查 `nvidia-smi --help-query-gpu`。旧驱动可能只提供 `clocks_throttle_reasons`，该版本助手要求 `clocks_event_reasons` 四个字段完整可读。没有这些字段仍可用 GPU-Z 或 HWiNFO 记录，不要用 0 替换缺测值。

## 2. 启动助手并复盘

解压后在包含 `Start.cmd` 的目录运行。主功能使用 Python 标准库和 Windows 自带接口。启动仅打开等待窗口，按「开始监测」后才查询独显并建立日志。

```powershell
python -B -m watch210
python -B -m watch210 --gpu 1
```

上面两条任选一条，第二条用于 NVIDIA 序号 1。若 Python 命令不可用可试 `py -3` 替换 `python`。`python -m tkinter` 应能打开测试窗口。启动失败时先检查是否装有 Tk。

**可选**：想标记《无畏契约》切出和切回时刻，可以在独立虚拟环境安装 psutil。此模式会查询进程名和前台窗口所属进程，日志只保留分类，不写窗口标题、进程 ID 或按键。游戏的进程名变化或访问受限时可能识别失败。其他游戏使用默认模式即可。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install psutil
.\.venv\Scripts\python.exe -B -m watch210 --valorant
```

**复盘**：停止监测后，把 CSV 文件的实际路径放在 `--review` 后面。路径含空格时保留引号。

```powershell
python -B -m watch210 --review examples/demo.csv
```

支持助手的 `logs/*.csv` 和案例早期 `gpu.csv` 格式。早期格式需提供 `local_time`、`temp_c`、`gpu_percent`、`power_w`、`graphics_mhz` 这五列，可选附带限频字段组。缺少完整四项时仅做宽松筛查。HWiNFO、GPU-Z、PresentMon 的原生 CSV 和 `incident.csv` 是其他格式，不能直接传给 `--review`。

| 日志字段 | 如何使用 |
|---|---|
| `local_time` | 带时区的本机时间。分享时改用相对秒数 |
| `temp, util, watts, mhz` | 温度 °C、GPU 使用率 %、驱动报告功耗 W、图形时钟 MHz |
| `cap, sw_heat, hw_heat, brake` | 软件功耗、软件热、硬件热、外部供电限制，见[解释](first-aid.md) |
| `status, error` | 判定状态与错误类型。缺测行保留，不能视为 0 |
| `focus, transition` | 可选的前后台分类和切换事件。默认 unknown |
| `incident, elapsed_s` | 本次会话累计持续低频告警次数、当前事件已过秒数 |

### 告警规则

1. 若有热或供电刹车信号，优先显示保护提示。无有效读数提示中断。两条有效样本间隔超过 3.5 秒或时间倒退，会重新累计连续次数。
2. 连续两条满足 **210–300 MHz、利用率至少 90%、SW Power Cap 激活** 才确认持续低频。单个样本只显示疑似。宽松统计用 ≤300 MHz 和 ≥90%，不要求限制标志，两者不要混用。
3. 已告警后，连续三条低占用、低频且无软件功耗限制的读数可触发「负载已降低」。此处低占用为 <40%，低频为 <1000 MHz，报告功耗还需大于 0 且低于 45 W。它不会播放恢复音。
4. 连续三条达到 1000 MHz，报告功耗在 (0, 140] W 且没有热、供电保护，才会提示频率回升。若软件功耗限制仍然激活，还要求利用率至少 70%。140 W 来自本机参考范围，其他机型可能漏报回升。它不会改变任何功耗限制。
5. 听到报警后请看界面。短时间重复提示会合并，静音只作用于自动提示音。「未告警」只代表没有连续满足规则，不代表硬件正常。

## 3. 用 GPU-Z 和 HWiNFO 把一条总功耗展开

**GPU-Z 2.59.0**：底部选择 NVIDIA 独显。先在 Graphics Card 记下型号、Subvendor、VBIOS 和驱动版本。切到 Sensors，勾选 Log to file，选一个新文件。关注 GPU Clock、GPU Load、GPU Temperature、Hot Spot、Board Power Draw、GPU Chip Power Draw、MVDDC、PWR_SRC、16-Pin Power 和 PerfCap Reason。结束后取消记录。数字形式的限制原因要与同版本界面交叉核对。

**HWiNFO64 8.70-6150**：点红色温度计进入「传感器状态」，展开 dGPU 对应的 NVIDIA 项，避免把集显或 CPU 包功耗混进来。点底部带加号的日志图标，保存新的 CSV。先记一段空闲，再正常使用，出现异常后继续保留恢复阶段，最后停止日志。看不到某条传感器时保留缺失说明。

- 温度和频率：GPU 温度、热点、显存温度、GPU 频率、有效频率、核心使用率。
- 限制原因：性能受限下的功率、过热、使用率和电压子项，单看父项「是」不够。
- 功耗：GPU 功率、Core (NVVDD) 输入总和与两行输出、FBVDD 输入和输出、12VHPWR 功率、PCIe +3.3V 估计和输入 PP 源总和。保留原始列顺序，防止表格软件把第二个同名列改掉。

普通 CSV 记录无需开启共享内存。案例只在查两个同名读数的内部编号时打开了主程序设置中的「共享内存支持」并保持传感器窗口运行。该版本界面标有 12 小时限制。传感器界面的「自定义」页只显示标签和单位，无法直接给出 VBIOS 编号。

## 4. 用 PresentMon 确认游戏提交是否同时变慢

案例使用 PresentMon 控制台 2.6.1。参考[参数及 CSV 定义](https://github.com/GameTechDev/PresentMon/blob/main/README-ConsoleApplication.md)，按实际可执行文件名和游戏进程名调整。选择一个全新输出文件，结束时按 Ctrl+C。若系统不允许采集，可跳过此项。

```powershell
.\PresentMon.exe --process_name VALORANT-Win64-Shipping.exe --date_time --no_track_input --output_file run-01.csv
```

同时启动 GPU 日志，记一个明确的时间点，例如切出一次。对比两边的首尾时间及这个标记。只有双方时间轴可对齐，才比较帧提交和显卡读数。检查是否有多个交换链、菜单、加载或最小化。单个特别长的帧间隔不能单独定位问题。
