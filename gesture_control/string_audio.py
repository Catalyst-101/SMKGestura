"""Persistent output and bounded Karplus-Strong polyphony. No audio input."""

import math
import threading
from collections import deque

import numpy as np


class Voice:
    def __init__(self, rate, frequency, strength, damping, rng):
        self.rate = rate
        self.age = 0
        self.strength = max(0.05, min(1, strength))
        # The loop filter delays the signal by a fraction of a sample. Include
        # that in the period, and interpolate the remaining fractional delay.
        period = rate / frequency
        mix = 0.5 - 0.32 * self.strength
        n = int(period - mix)
        frac = period - n - mix
        self.weights = ((1 - frac) * (1 - mix), mix * (1 - frac) + frac * (1 - mix), mix * frac)
        self.loss = math.exp(-(1.6 + 3 * damping + 1.2 * (1 - self.strength)) / frequency)
        noise = rng.uniform(-1, 1, n).astype(np.float32)
        for _ in range(round(5 * (1 - self.strength))):
            noise = (noise + np.roll(noise, 1)) * 0.5
        self.delay = (noise - noise.mean()) * (0.24 * self.strength)
        self.tail = self.delay[-2:].copy()
        self.index = 0

    def add(self, out):
        i = 0
        while i < len(out):
            length = min(len(self.delay) - self.index, len(out) - i)
            out[i : i + length] += self.delay[self.index : self.index + length]
            self.index += length
            i += length
            if self.index == len(self.delay):
                values = np.concatenate((self.tail, self.delay))
                self.tail[:] = self.delay[-2:]
                a, b, c = self.weights
                self.delay[:] = self.loss * (a * values[2:] + b * values[1:-1] + c * values[:-2])
                self.index = 0
        self.age += len(out)
        return self.age < self.rate * 3.5 and (self.age < 0.2 * self.rate or np.max(np.abs(self.delay)) > 1e-5)


class Mixer:
    def __init__(self, rate=48000):
        self.rate = rate
        self.voices = {}
        self.volume = 0.55
        self.mute = False
        self.damping = 0.38
        self.events = deque(maxlen=48)
        self.rng = np.random.default_rng()
        self.level = 0.0
        self.active = frozenset()

    def play(self, uid, freq, strength):
        if not self.mute and self.volume > 0:
            self.events.append((uid, freq, strength))

    def render(self, count):
        while self.events:
            try:
                uid, freq, strength = self.events.popleft()
            except IndexError:
                break
            if uid not in self.voices and len(self.voices) >= 24:
                del self.voices[next(iter(self.voices))]
            self.voices[uid] = Voice(self.rate, freq, strength, self.damping, self.rng)
        audio = np.zeros(count, np.float32)
        for uid, v in list(self.voices.items()):
            if not v.add(audio):
                del self.voices[uid]
        self.active = frozenset(self.voices)
        level = 0 if self.mute else self.volume
        audio *= np.linspace(self.level, level, count, dtype=np.float32)
        self.level = level
        if self.mute:
            self.voices.clear()
        return np.tanh(audio)


class Output(Mixer):
    def __init__(self):
        super().__init__()
        self.status = "Audio off"
        self.underruns = 0
        self.thread = None
        self.done = threading.Event()

    def start(self):
        if self.thread and self.thread.is_alive() and not self.done.is_set():
            return
        old = self.thread
        stop = self.done = threading.Event()
        self.status = "Opening audio…"

        def pump():
            if old:
                old.join()
            if stop.is_set():
                return
            try:
                import sounddevice as sd

                self.rate = int(sd.query_devices(kind="output")["default_samplerate"])
                with sd.OutputStream(
                    samplerate=self.rate, channels=1, blocksize=256, dtype="float32", latency="low"
                ) as stream:
                    self.status = "Audio ready"
                    while not stop.is_set():
                        if stream.write(self.render(256)):
                            self.underruns += 1
                    stream.write(self.render(256) * np.linspace(1, 0, 256, dtype=np.float32))
                    self.level = 0
                self.status = "Audio off"
            except Exception:
                self.status = "No audio · Check output device"
            finally:
                self.voices.clear()
                self.events.clear()
                self.active = frozenset()

        self.thread = threading.Thread(target=pump, name="Air Strings audio", daemon=True)
        self.thread.start()

    def stop(self):
        self.done.set()
        self.events.clear()
