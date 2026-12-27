# SPDX-License-Identifier: GPL-3.0-only
"""Manual Windows helper. Starting this script opens a waiting screen only."""
from .session import Session, focus
import csv, time, threading, queue, winsound, ctypes
from datetime import datetime
from dataclasses import astuple, fields
from pathlib import Path
import tkinter as tk
from .core import Sample, query

GREEN = "#69e3b1"
GOLD = "#ffc671"
RED = "#ff937e"
BLUE = "#93c8ff"
BG = "#101d2c"
STATES = {
    "waiting": (
        "已切至后台 · 仍未恢复",
        "保持低负载。若持续不恢复，请暂停本局并保留日志。",
        GOLD,
    ),
    "wait": ("等待启动", "进入游戏前点击开始。关闭窗口即可退出。", BLUE),
    "normal": ("监测中", "尚未检测到持续的高负载低频组合。", GREEN),
    "check": ("疑似掉频", "正在核对下一个样本。", GOLD),
    "lost": ("读数中断", "正在重试。暂时无法判断是否恢复。", GOLD),
    "alarm": ("持续低频 · 请切出游戏", "按 Alt + Tab 切到桌面，暂时降低负载，等待提示。", RED),
    "checking": ("频率回升中", "等待连续 3 条读数确认。", GOLD),
    "idle": ("负载已降低 · 可试切回", "后台低频无法确认恢复。切回后若仍卡顿，请再次切出。", BLUE),
    "recovered": ("频率已回升", "已连续 3 次达到观察条件。切回后仍需确认帧率。", GREEN),
    "protect": ("温度或供电保护", "请暂停游戏并检查散热与供电。不要强行恢复。", RED),
    "stopped": ("已停止", "可重新开始，新会话将单独记录。", BLUE),
}


def advice(key, s=None, elapsed=None):
    if key == "protect":
        heat = s is not None and (s.hw_heat or s.sw_heat)
        power = s is not None and s.brake
        return (
            "暂停游戏，停止高负载操作。不要反复切回测试。",
            (
                "检查进出风口和电源连接。"
                if heat and power
                else "检查进出风口，等温度下降。" if heat else "检查原装适配器和插头是否接稳。"
            ),
            "保护反复触发时，退出游戏并联系售后。",
        )
    if key == "lost":
        return (
            "读数中断，先暂停游戏，等待自动重试。",
            "仍无读数时，停止监测后重新开始。",
            "无法确认温度和频率时，不要继续加负载。",
        )
    if key in ("alarm", "waiting") and (elapsed or 0) >= 30:
        return (
            "低频已持续至少 30 秒，先退出游戏。",
            "记录发生时间，保留本次 logs 日志。",
            "反复出现时，停止高负载并联系设备售后。",
        )
    return {
        "alarm": (
            "按 Alt + Tab 切到桌面，暂时降低负载。",
            "暂停后台录屏、直播或其他高负载程序。",
            "等助手提示可试切回，再检查游戏帧率。",
        ),
        "waiting": (
            "保持游戏在后台，先不要反复切换。",
            "暂停录屏等额外负载，观察温度和频率。",
            "等提示可试切回。仍卡顿就暂停游戏。",
        ),
        "idle": (
            "可切回游戏一次，观察帧率是否恢复。",
            "若仍卡顿，再次切出并暂停游戏。",
            "后台低频本身不能证明显卡仍然锁频。",
        ),
        "checking": (
            "保持当前状态，等待连续读数。",
            "暂时不要增加负载。",
            "听到升调后再核对游戏帧率。",
        ),
        "recovered": (
            "切回后核对帧率，避免立即增加画质。",
            "若短时间内反复掉频，暂停本局。",
            "保留本次日志和异常时间。",
        ),
    }.get(key, ())


def sound(up):
    def play():
        try:
            for pitch in (550, 900) if up else (950, 540):
                winsound.Beep(pitch, 170)
        except RuntimeError:
            winsound.MessageBeep()

    threading.Thread(target=play, daemon=True).start()


def worker(stop, out, index, track):
    while not stop.is_set():
        start = time.monotonic()
        try:
            data = query(index)
            error = ""
        except Exception as e:
            data = None
            error = type(e).__name__
        stamp = time.monotonic()
        if stamp - start > 3.5:
            data = None
            error = "显卡查询延迟过长"
        out.put(
            (
                stamp,
                datetime.now().astimezone().isoformat(timespec="milliseconds"),
                data,
                error,
                focus() if track else "unknown",
            )
        )
        stop.wait(max(0.5, 1.5 - (stamp - start)))


class App:
    def __init__(self, w, index=0, track=False):
        self.index = index
        self.track = track
        self.w = w
        self.stop = None
        self.file = None
        self.mute = tk.BooleanVar(value=False)
        w.title("210 MHz Watch  ·  掉频监测与恢复提示")
        w.configure(bg=BG)
        w.minsize(700, 570)

        def label(parent, text, size, color=BLUE, bold=False):
            return tk.Label(
                parent,
                text=text,
                bg=BG,
                fg=color,
                anchor="w",
                font=("Microsoft YaHei UI", size, "bold" if bold else "normal"),
            )

        frame = tk.Frame(w, bg=BG, padx=26, pady=22)
        frame.pack(fill="both", expand=True)
        label(frame, f"NVIDIA GPU #{index}    /    只读监测", 11).pack(fill="x")
        self.title = label(frame, "", 20, GREEN, True)
        self.title.pack(fill="x", pady=(18, 4))
        self.tip = label(frame, "", 11, "#dae5ef")
        self.tip.pack(fill="x")
        box = tk.Frame(frame, bg=BG)
        box.pack(fill="x", pady=22)
        self.numbers = []
        for i, unit in enumerate(("频率 MHz", "利用率 %", "报告功耗 W", "温度 ℃")):
            box.columnconfigure(i, weight=1, uniform="n")
            label(box, unit, 10).grid(row=0, column=i, sticky="w")
            a = label(box, "—", 18, "white", True)
            a.grid(row=1, column=i, sticky="w")
            self.numbers.append(a)
        self.detail = label(frame, "无需开启 HWiNFO，不会自动操作游戏或显卡。", 10, "#d3dfeb")
        self.detail.pack(fill="x")
        self.activity = label(
            frame,
            "记录无畏契约前后台状态。" if track else "已关闭游戏前后台识别，不读取进程列表。",
            10,
            BLUE,
        )
        self.activity.pack(fill="x")
        self.history = label(frame, "降调提醒切出，升调提醒频率回升。", 10, GOLD)
        self.history.pack(fill="x", pady=5)
        self.steps = label(frame, "", 10, "#ebf3ff")
        self.steps.config(bg="#1b3046", padx=12, pady=8, justify="left", height=4)
        self.steps.pack(fill="x", pady=(6, 0))
        self.steps.config(wraplength=610)
        self.last_help = ""
        row = tk.Frame(frame, bg=BG)
        row.pack(fill="x", pady=(15, 8))
        self.toggle = tk.Button(
            row,
            text="开始监测",
            command=self.switch,
            relief="flat",
            bg=GREEN,
            fg=BG,
            padx=22,
            pady=6,
            font=("Microsoft YaHei UI", 11, "bold"),
        )
        self.toggle.pack(side="left")
        tk.Checkbutton(
            row,
            text="静音",
            variable=self.mute,
            bg=BG,
            fg="white",
            selectcolor=BG,
            activebackground=BG,
            activeforeground="white",
        ).pack(side="left", padx=16)
        tk.Button(row, text="试听降调", command=lambda: sound(False)).pack(side="right")
        self.log = label(frame, "手动开始后，约每 1.5 秒记录一次。", 9, BLUE)
        self.log.pack(fill="x")
        self.show("wait")
        w.protocol("WM_DELETE_WINDOW", self.close)
        w.after(250, self.poll)

    def show(self, key, s=None, elapsed=None):
        title, tip, color = STATES[key]
        self.title.config(text=title, fg=color)
        self.tip.config(text=tip)
        lines = advice(key, s, elapsed)
        if key == "wait":
            self.last_help = ""
        if lines:
            content = "\n".join(f"{i}.  {line}" for i, line in enumerate(lines, 1))
            if key in ("protect", "alarm", "waiting", "lost"):
                self.last_help = title + "\n" + content
            self.steps.config(text="当前建议\n" + content, fg=color)
        elif self.last_help:
            self.steps.config(text="上次异常建议 · " + self.last_help, fg=BLUE)
        else:
            self.steps.config(
                text="检测到异常时，这里会列出缓解办法。\n降调提醒切出，升调提醒频率回升。\n助手不会自动切换窗口或更改显卡设置。",
                fg=BLUE,
            )

    def switch(self):
        if self.stop is not None:
            self.stop.set()
            self.stop = None
            if self.file:
                self.file.close()
                self.file = None
            self.toggle.config(text="开始监测", bg=GREEN)
            self.activity.config(text="监测线程已停止采样请求。")
            self.show("stopped")
            return
        self.stop = threading.Event()
        self.q = queue.SimpleQueue()
        self.session = Session()
        self.show("wait")
        self.prev = ""
        self.last_beep = -100
        self.history.config(text="降调提醒切出，升调提醒频率回升。")
        try:
            folder = Path(__file__).resolve().parent.parent / "logs"
            folder.mkdir(exist_ok=True)
            path = folder / datetime.now().strftime("GPU-%Y%m%d-%H%M%S-%f.csv")
            self.file = path.open("x", encoding="utf-8-sig", newline="", buffering=1)
            self.writer = csv.writer(self.file)
            self.writer.writerow(
                [
                    "local_time",
                    *[f.name for f in fields(Sample)],
                    "status",
                    "error",
                    "focus",
                    "transition",
                    "incident",
                    "elapsed_s",
                ]
            )
            self.log.config(text="日志   logs / " + path.name)
        except OSError:
            self.file = None
            self.log.config(text="日志不可写，仍会显示实时读数。")
        self.toggle.config(text="停止监测", bg=GOLD)
        self.activity.config(text="等待游戏状态…")
        self.title.config(text="连接独显…", fg=BLUE)
        self.tip.config(text="正在等待实时读数。")
        threading.Thread(
            target=worker, args=(self.stop, self.q, self.index, self.track), daemon=True
        ).start()

    def poll(self):
        if self.stop is not None:
            while not self.q.empty():
                t, stamp, s, err, fg = self.q.get()
                if time.monotonic() - t > 3.5:
                    s, err = None, "样本已过期"
                key, event, elapsed = self.session.update(t, s, fg)
                state = {
                    "game": "游戏前台",
                    "away": "游戏后台",
                    "absent": "未识别到游戏",
                    "unknown": "未识别前后台",
                }[fg]
                duration = "" if elapsed is None else f"   本次 {elapsed:.0f} 秒"
                self.activity.config(
                    text=f"{state}   本次运行告警 {self.session.count} 次" + duration
                )
                self.show(key, s, elapsed)
                values = (
                    ("—",) * 4
                    if s is None
                    else (f"{s.mhz:.0f}", f"{s.util:.0f}", f"{s.watts:.1f}", f"{s.temp:.1f}")
                )
                for v, l in zip(values, self.numbers):
                    l.config(text=v)
                info = (
                    err
                    if s is None
                    else "软件功耗限制 "
                    + ("触发" if s.cap else "未触发")
                    + "    热限制 "
                    + ("触发" if s.hw_heat or s.sw_heat else "未触发")
                    + "    供电保护 "
                    + ("触发" if s.brake else "未触发")
                )
                self.detail.config(text=stamp[11:19] + "    " + info)
                if key != self.prev and key in (
                    "alarm",
                    "waiting",
                    "protect",
                    "recovered",
                    "idle",
                ):
                    self.history.config(text=stamp[11:19] + "    " + STATES[key][0])
                    if (
                        not self.mute.get()
                        and key != "idle"
                        and (key == "recovered" or t - self.last_beep >= 6)
                    ):
                        sound(key == "recovered")
                        if key != "recovered":
                            self.last_beep = t
                self.prev = key
                if self.file:
                    try:
                        self.writer.writerow(
                            [
                                stamp,
                                *(astuple(s) if s else [""] * 8),
                                key,
                                err,
                                fg,
                                event,
                                self.session.count,
                                "" if elapsed is None else round(elapsed, 2),
                            ]
                        )
                    except OSError:
                        try:
                            self.file.close()
                        except OSError:
                            pass
                        self.log.config(text="日志写入中断，仍在监测。")
                        self.file = None
        self.w.after(250, self.poll)

    def close(self):
        if self.stop is not None:
            self.switch()
        self.w.destroy()


def launch(index, track):
    try:
        root = tk.Tk()
        app = App(root, index, track)
        root.mainloop()
    except Exception as e:
        ctypes.windll.user32.MessageBoxW(None, str(e), "掉频助手启动失败", 16)
        raise
