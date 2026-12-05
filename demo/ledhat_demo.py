#!/usr/bin/env python3
"""LED matrix HAT demo: stopwatch, timer, snake and video.

Started at boot by /etc/init.d/S99ledhat-demo. Hold the board with the 40-pin
header at the top; the four buttons are on the right edge, from top to bottom:

  button               menu        stopwatch   timer        snake
  UP    BTN_3 GPIO21   previous    -           +10 s        turn left
  DOWN  BTN_2 GPIO20   next        reset       -10 s        turn right
  OK    BTN_1 GPIO26   start demo  start/stop  start/pause  new game (after game over)
  BACK  BTN_0 GPIO19   -           in every demo (video too): stop, back to the menu
"""
import fcntl
import glob
import math
import os
import queue
import random
import signal
import subprocess
import sys
import time

import mygpio as GPIO

UP, DOWN, OK, BACK = 21, 20, 26, 19     # BCM numbers; buttons pull the pin to GND
W, H = 16, 8                            # LED matrix size
DIM = 80                                # brightness of dim pixels (0-255)
FPS = 30                                # video frame rate
VIDEO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "video.mp4")
KDSETMODE, KD_TEXT, KD_GRAPHICS = 0x4B3A, 0, 1  # <linux/kd.h>

FONT = {  # 3x5 digits, rows separated by spaces
    "0": "### #.# #.# #.# ###",
    "1": ".#. ##. .#. .#. ###",
    "2": "### ..# ### #.. ###",
    "3": "### ..# ### ..# ###",
    "4": "#.# #.# ### ..# ..#",
    "5": "### #.. ### ..# ###",
    "6": "### #.. ### #.# ###",
    "7": "### ..# ..# ..# ..#",
    "8": "### #.# ### #.# ###",
    "9": "### #.# ### ..# ###",
}

ICONS = [  # menu icons, in the order of the demos in main(); '#' bright, '+' dim
    ["...###...",  # stopwatch
     "....#....",
     "..#####..",
     ".#..#..#.",
     ".#..#..#.",
     ".#..##.#.",
     ".#.....#.",
     "..#####.."],
    ["#######",  # timer
     ".#...#.",
     "..#.#..",
     "...#...",
     "...#...",
     "..#+#..",
     ".#+++#.",
     "#######"],
    ["...........",  # snake
     "...........",
     ".+++++#..#.",
     ".+.........",
     ".+++++.....",
     ".....+.....",
     ".+++++.....",
     "..........."],
    ["++++++++++++",  # video
     "+....#.....+",
     "+....##....+",
     "+....###...+",
     "+....###...+",
     "+....##....+",
     "+....#.....+",
     "++++++++++++"],
]

fb = None               # LED HAT framebuffer, opened in main()
events = queue.Queue()  # GPIO numbers of pressed buttons


def key(timeout=0.02):
    """Return the next pressed button, or None after timeout seconds."""
    try:
        return events.get(timeout=timeout)
    except queue.Empty:
        return None


def show(buf):
    os.pwrite(fb, buf, 0)


def blit(buf, rows, x0, y0=0):
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c != ".":
                buf[(y0 + y) * W + x0 + x] = 255 if c == "#" else DIM


def text(buf, s, x, y=1):
    for ch in s:
        blit(buf, FONT[ch].split(), x, y)
        x += 4


def clock(sec, bar):
    """'MM SS' on top and a bar pixels long line on the bottom row."""
    buf = bytearray(W * H)
    m, s = divmod(int(sec), 60)
    text(buf, "%02d" % (m % 100), 0)
    text(buf, "%02d" % s, 9)
    for x in range(int(bar)):
        buf[(H - 1) * W + x] = 255
    return buf


def stopwatch():
    start, elapsed = None, 0.0          # start is set while running
    while True:
        k = key()
        if k == BACK:
            return
        now = time.monotonic()
        if start is not None:
            elapsed = now - start
        if k == OK:                     # start / stop
            start = now - elapsed if start is None else None
        elif k == DOWN:                 # reset
            elapsed = 0.0
            if start is not None:
                start = now
        show(clock(elapsed, elapsed % 1 * W))   # the bar sweeps once a second


def timer():
    total = left = 30.0
    end = None                          # deadline while running
    while True:
        k = key()
        if k == BACK:
            return
        now = time.monotonic()
        if end is not None:
            left = max(0.0, end - now)
        if k == OK:
            if left == 0:               # time is up: reload
                end, left = None, total
            elif end is None:           # start / resume
                end = now + left
            else:                       # pause
                end = None
        elif k in (UP, DOWN) and end is None:
            total = left = min(max(total + (10 if k == UP else -10), 10), 5990)
        if left == 0 and int(now * 4) % 2:
            show(bytes(W * H))          # time is up: blink
        else:
            show(clock(math.ceil(left), left / total * W))


def snake():
    dirs = [(1, 0), (0, 1), (-1, 0), (0, -1)]   # clockwise: right, down, left, up
    while True:                                 # one game per loop
        body, d, turn, food = [(5, 4), (4, 4), (3, 4)], 0, 0, (11, 4)
        t = time.monotonic()
        while True:
            k = key()
            if k == BACK:
                return
            if k == UP:
                turn = -1
            elif k == DOWN:
                turn = 1
            if time.monotonic() >= t:           # move one step
                t += 0.25
                d, turn = (d + turn) % 4, 0
                head = ((body[0][0] + dirs[d][0]) % W, (body[0][1] + dirs[d][1]) % H)
                if head in body[:-1]:
                    break                       # ran into itself
                body.insert(0, head)
                if head != food:
                    body.pop()
                else:
                    free = [(x, y) for x in range(W) for y in range(H) if (x, y) not in body]
                    if not free:
                        break                   # the board is full
                    food = random.choice(free)
            buf = bytearray(W * H)
            for x, y in body:
                buf[y * W + x] = DIM
            buf[body[0][1] * W + body[0][0]] = 255
            if int(time.monotonic() * 4) % 2:   # blinking food
                buf[food[1] * W + food[0]] = 255
            show(buf)
        buf = bytearray(W * H)                  # game over: show the score
        score = str(len(body) - 3)
        text(buf, score, (W + 1 - 4 * len(score)) // 2)
        show(buf)
        while (k := key(None)) not in (OK, BACK):
            pass
        if k == BACK:
            return


def video():
    p = subprocess.Popen(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-stream_loop", "-1", "-i", VIDEO,
         "-vf", f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase:flags=area,crop={W}:{H}",
         "-pix_fmt", "gray", "-f", "rawvideo", "-"],
        stdout=subprocess.PIPE)
    try:
        t = time.monotonic()
        while key(max(0.0, t - time.monotonic())) != BACK:
            frame = p.stdout.read(W * H)
            if len(frame) < W * H:      # ffmpeg failed (e.g. no video file)
                return
            show(frame)
            t += 1 / FPS
    finally:
        p.kill()
        p.wait()


def menu(sel):
    """Icon of the selected demo and, on the right edge, which of the 4 it is."""
    buf = bytearray(W * H)
    blit(buf, ICONS[sel], (W - 2 - len(ICONS[sel][0])) // 2)
    for i in range(len(ICONS)):
        buf[2 * i * W + W - 1] = buf[(2 * i + 1) * W + W - 1] = 255 if i == sel else DIM
    return buf


def open_fb():
    """Open the /dev/fbN of the ledhat driver, waiting for it at boot."""
    for _ in range(50):
        for name in glob.glob("/sys/class/graphics/fb*/name"):
            dev = "/dev/" + name.split("/")[4]
            with open(name) as f:
                if f.read().strip() == "ledhat" and os.path.exists(dev):
                    return os.open(dev, os.O_WRONLY)
        time.sleep(0.2)
    sys.exit("ledhat framebuffer not found")


def main():
    global fb
    fb = open_fb()
    signal.signal(signal.SIGTERM, lambda *args: sys.exit())    # init script "stop"
    for pin in (UP, DOWN, OK, BACK):
        GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
        GPIO.add_event_detect(pin, GPIO.FALLING, callback=events.put, bouncetime=50)
    demos = [stopwatch, timer, snake, video]
    sel = 0
    # Without an HDMI display the LED HAT is fb0, where the kernel console
    # draws; its blinking cursor keeps erasing part of the screen. Graphics
    # mode stops the console from drawing until we switch back on exit.
    tty = os.open("/dev/tty0", os.O_RDWR | os.O_NOCTTY)
    fcntl.ioctl(tty, KDSETMODE, KD_GRAPHICS)
    try:
        while True:
            show(menu(sel))
            k = key(None)
            if k == UP:
                sel = (sel - 1) % len(demos)
            elif k == DOWN:
                sel = (sel + 1) % len(demos)
            elif k == OK:
                demos[sel]()
    finally:
        show(bytes(W * H))
        fcntl.ioctl(tty, KDSETMODE, KD_TEXT)
        GPIO.cleanup()


if __name__ == "__main__":
    main()
