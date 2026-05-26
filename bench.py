#!/usr/bin/env python3
"""bench — terminal system monitor"""

import curses
import time
import signal
import sys
import platform
import socket
from datetime import timedelta

try:
    import psutil
except ImportError:
    print("psutil is required:  pip install psutil")
    sys.exit(1)

REFRESH = 1.0
BAR_W   = 22


# ── helpers ────────────────────────────────────────────────────────────────────

def fmt_bytes(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"

def fmt_uptime(seconds: float) -> str:
    td  = timedelta(seconds=int(seconds))
    h, rem = divmod(td.seconds, 3600)
    m   = rem // 60
    if td.days:
        return f"{td.days}d {h}h {m}m"
    return f"{h}h {m}m"

def make_bar(pct: float, width: int = BAR_W) -> str:
    filled = round(width * min(max(pct, 0), 100) / 100)
    return "█" * filled + "░" * (width - filled)

def pct_pair(pct: float) -> int:
    if pct >= 80: return 3   # red
    if pct >= 50: return 2   # yellow
    return 1                  # green

def put(win, y: int, x: int, text: str, attr: int = 0) -> None:
    h, w = win.getmaxyx()
    if y < 0 or y >= h - 1 or x < 0 or x >= w:
        return
    try:
        win.addstr(y, x, text[: w - x - 1], attr)
    except curses.error:
        pass

def sep(win, y: int, title: str, w: int) -> None:
    label = f"── {title} "
    put(win, y, 0, label, curses.A_BOLD)
    rest = w - len(label)
    if rest > 0:
        put(win, y, len(label), "─" * rest, curses.A_DIM)

def bar_row(win, y: int, label: str, pct: float, detail: str, w: int) -> None:
    lw  = 10
    prefix = f"  {label:<{lw}}"
    put(win, y, 0, prefix)
    x = len(prefix)
    put(win, y, x,         "[")
    put(win, y, x + 1,     make_bar(pct), curses.color_pair(pct_pair(pct)))
    put(win, y, x + 1 + BAR_W, "]")
    suffix = f"  {pct:5.1f}%  {detail}"
    put(win, y, x + BAR_W + 2, suffix)


# ── sections ───────────────────────────────────────────────────────────────────

def draw_header(win, y: int, w: int) -> int:
    try:
        hostname = socket.gethostname().split(".")[0]
        os_str   = f"{platform.system()} {platform.release()}"
        uptime   = fmt_uptime(time.time() - psutil.boot_time())
        cpu_c    = psutil.cpu_count(logical=True)
        text     = f" BENCH  {hostname}  {os_str}  up {uptime}  {cpu_c} cores  [q]uit "
        put(win, y, 0, text[:w], curses.color_pair(4) | curses.A_BOLD)
    except Exception:
        pass
    return y + 2


def draw_cpu(win, y: int, w: int, per_core: list[float], total: float) -> int:
    sep(win, y, "CPU", w)
    y += 1

    freq = psutil.cpu_freq()
    detail = f"{psutil.cpu_count()} cores"
    if freq:
        detail += f"  {freq.current / 1000:.2f} GHz"
    bar_row(win, y, "total", total, detail, w)
    y += 1

    # show up to 8 cores; two columns if terminal is wide enough
    cores   = per_core[:8]
    cols    = 2 if w >= 90 else 1
    col_w   = w // cols
    for i, pct in enumerate(cores):
        col  = i % cols
        row  = y + i // cols
        bar_row(win, row, f"core {i}", pct, "", col_w)

    y += (len(cores) + cols - 1) // cols + 1
    return y


def draw_memory(win, y: int, w: int) -> int:
    sep(win, y, "Memory", w)
    y += 1

    mem  = psutil.virtual_memory()
    swap = psutil.swap_memory()

    bar_row(win, y, "RAM",  mem.percent,
            f"{fmt_bytes(mem.used)} / {fmt_bytes(mem.total)}", w)
    y += 1
    bar_row(win, y, "swap", swap.percent,
            f"{fmt_bytes(swap.used)} / {fmt_bytes(swap.total)}", w)
    y += 2
    return y


def draw_disk(win, y: int, w: int) -> int:
    sep(win, y, "Disk", w)
    y += 1

    for part in psutil.disk_partitions(all=False)[:4]:
        try:
            usage = psutil.disk_usage(part.mountpoint)
            label = part.mountpoint[:10]
            bar_row(win, y, label, usage.percent,
                    f"{fmt_bytes(usage.used)} / {fmt_bytes(usage.total)}", w)
            y += 1
        except PermissionError:
            pass
    y += 1
    return y


def draw_network(win, y: int, w: int,
                 recv_rate: float, sent_rate: float) -> int:
    sep(win, y, "Network", w)
    y += 1

    put(win, y, 2,
        f"↓ recv  {fmt_bytes(recv_rate)}/s",
        curses.color_pair(1))
    put(win, y, 28,
        f"↑ sent  {fmt_bytes(sent_rate)}/s",
        curses.color_pair(2))
    y += 2
    return y


def draw_processes(win, y: int, w: int, h: int) -> None:
    if y >= h - 4:
        return
    sep(win, y, "Processes", w)
    y += 1

    hdr = f"  {'PID':>6}  {'NAME':<22}  {'CPU%':>6}  {'MEM%':>6}  {'MEM':>10}"
    put(win, y, 0, hdr, curses.A_BOLD | curses.A_DIM)
    y += 1

    procs = []
    for p in psutil.process_iter(["pid", "name", "cpu_percent",
                                   "memory_percent", "memory_info"]):
        try:
            procs.append(p.info)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    procs.sort(key=lambda x: x.get("cpu_percent") or 0, reverse=True)

    rows_left = h - y - 1
    for proc in procs[:max(0, rows_left)]:
        try:
            pid      = proc.get("pid", 0)
            name     = (proc.get("name") or "")[:22]
            cpu      = proc.get("cpu_percent") or 0.0
            mem_pct  = proc.get("memory_percent") or 0.0
            mem_info = proc.get("memory_info")
            mem_rss  = mem_info.rss if mem_info else 0

            row = (f"  {pid:>6}  {name:<22}  {cpu:>6.1f}"
                   f"  {mem_pct:>6.1f}  {fmt_bytes(mem_rss):>10}")
            cp = curses.color_pair(pct_pair(cpu)) if cpu >= 10 else 0
            put(win, y, 0, row, cp)
            y += 1
        except curses.error:
            break


# ── main loop ──────────────────────────────────────────────────────────────────

def main(stdscr: "curses.window") -> None:
    curses.curs_set(0)
    stdscr.nodelay(True)
    stdscr.timeout(100)

    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_GREEN,  -1)
    curses.init_pair(2, curses.COLOR_YELLOW, -1)
    curses.init_pair(3, curses.COLOR_RED,    -1)
    curses.init_pair(4, curses.COLOR_CYAN,   -1)

    # prime cpu_percent — first call always returns 0
    psutil.cpu_percent(interval=None)
    psutil.cpu_percent(interval=None, percpu=True)

    net_prev      = psutil.net_io_counters()
    net_time_prev = time.time()
    recv_rate     = 0.0
    sent_rate     = 0.0
    last_draw     = 0.0

    while True:
        key = stdscr.getch()
        if key in (ord("q"), ord("Q"), 27):
            break

        now = time.time()
        if now - last_draw < REFRESH:
            continue
        last_draw = now

        h, w = stdscr.getmaxyx()
        stdscr.erase()

        # update network rates
        try:
            net_now  = psutil.net_io_counters()
            dt       = now - net_time_prev
            if dt > 0:
                recv_rate = (net_now.bytes_recv - net_prev.bytes_recv) / dt
                sent_rate = (net_now.bytes_sent - net_prev.bytes_sent) / dt
            net_prev      = net_now
            net_time_prev = now
        except Exception:
            pass

        # snapshot cpu (non-blocking; accurate because of the REFRESH interval)
        total_cpu = psutil.cpu_percent(interval=None)
        core_cpu  = psutil.cpu_percent(interval=None, percpu=True)

        y = 0
        try:
            y = draw_header(stdscr, y, w)
            if y < h: y = draw_cpu(stdscr,     y, w, core_cpu, total_cpu)
            if y < h: y = draw_memory(stdscr,   y, w)
            if y < h: y = draw_disk(stdscr,     y, w)
            if y < h: y = draw_network(stdscr,  y, w, recv_rate, sent_rate)
            if y < h:    draw_processes(stdscr, y, w, h)
        except Exception:
            pass

        try:
            foot = f" refresh {REFRESH}s · q quit "
            stdscr.addstr(h - 1, w - len(foot) - 1, foot, curses.A_DIM)
        except curses.error:
            pass

        stdscr.refresh()


if __name__ == "__main__":
    signal.signal(signal.SIGINT, lambda *_: sys.exit(0))
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        pass
