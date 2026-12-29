import os
import subprocess
import sys
import time
from pathlib import Path

os.chdir(Path(__file__).resolve().parents[1])
sys.path.insert(0, ".")
from config import AppConfig, CaptureConfig  # noqa: E402
from gesture_control.detection import HandDetector  # noqa: E402
from gesture_control.motion import Features  # noqa: E402
from gesture_control.phone import Phone  # noqa: E402

p = Phone()
p.start(sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3000")


def until(test):
    for i in range(1200):
        if test():
            return
        if i % 30 == 0:
            print(p.status)
        if not p.active:
            break
        time.sleep(0.1)
    raise RuntimeError(p.status)


try:
    until(lambda: p.url)
    proc = subprocess.Popen(["node", "web/check.cjs"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    proc.stdin.write(p.url + "\n")
    proc.stdin.flush()
    code = proc.stdout.readline().strip()
    assert code.isdigit()
    until(lambda: p.code)
    assert code == p.code
    print("matched")
    p.approve.set()
    until(p.live)
    source = p.source(CaptureConfig(), Features()).start()

    cfg = AppConfig()
    detector = HandDetector(cfg.detection, cfg.filters)
    try:
        frame = source.read(0.5)
        print("Received BGR / RGB", frame.rgb.shape)
        detector.detect(frame.rgb, frame.timestamp)
    finally:
        detector.close()
    source.stop()
    assert p.live() and p.source(cfg.capture, Features()) is source
    source.start()
    if p.channel:
        time.sleep(2)
        p.stop_camera()
        until(lambda: p.paused and not p.deadline)
        print("video stopped, peer retained")
        until(p.live)
        print("video resumed")
    print(proc.communicate(timeout=65)[0])
    assert proc.returncode == 0
    until(lambda: not p.live())
    print("stream ended")
finally:
    p.close()
    p.thread.join(12)
