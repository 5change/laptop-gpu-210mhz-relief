import argparse
import sys
from .review import summary


def main():
    p = argparse.ArgumentParser(description="210 MHz Watch · Windows 监测或离线 CSV 复盘")
    p.add_argument("--review", metavar="CSV", help="只读已有日志，不启动监测")
    p.add_argument("--gpu", type=int, default=0, help="NVIDIA GPU 序号，默认 0")
    p.add_argument("--valorant", action="store_true", help="选择记录游戏前后台，需要 psutil")
    args = p.parse_args()
    if args.review:
        try:
            with open(args.review, encoding="utf-8-sig", newline="") as f:
                summary(f)
        except (OSError, ValueError) as e:
            p.error(str(e))
        return
    if sys.platform != "win32" or args.gpu < 0:
        p.error("实时监测仅适用于 Windows，GPU 序号须非负。")
    if args.valorant:
        try:
            import psutil  # noqa: F401
        except ImportError:
            p.error("请先安装可选依赖 psutil 或省略 --valorant。")
    try:
        from .gui import launch
    except ImportError as e:
        p.error("需要带 Tk 的 Python 3。" + str(e))
    launch(args.gpu, args.valorant)


if __name__ == "__main__":
    main()
