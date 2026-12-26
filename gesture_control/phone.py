"""A video-only WebRTC receiver with an expiring, one-use pairing link."""

import asyncio
import json
import os
import threading
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from .capture import Frame, preprocess

DEFAULT = "https://smkgestura-connect.vercel.app"


def endpoint():
    return os.environ.get("SMKGESTURA_CONNECT_URL", DEFAULT)


class Phone:
    def __init__(self):
        self.thread = None
        self.url = ""
        self.status = "Disconnected"
        self.code = ""
        self.expiry = 0
        self.received = 0
        self.stats = ""
        self.approve = threading.Event()
        self.stop = threading.Event()
        self.condition = threading.Condition()
        self.frame = None

    @property
    def active(self):
        return self.thread is not None and self.thread.is_alive()

    def start(self, url):
        if self.active:
            return
        base = (url or endpoint()).rstrip("/")
        parsed = urlsplit(base)
        if (
            not parsed.hostname
            or parsed.username
            or parsed.path
            or parsed.query
            or parsed.fragment
            or not (
                parsed.scheme == "https" or (parsed.scheme == "http" and parsed.hostname in ["localhost", "127.0.0.1"])
            )
        ):
            self.status = "Enter the HTTPS address of your Connect deployment."
            return
        self.stop.clear()
        self.approve.clear()
        self.status = "Generating code…"
        self.stats = ""
        self.thread = threading.Thread(target=lambda: asyncio.run(self.run(base)), daemon=True, name="Connect")
        self.thread.start()

    def close(self):
        self.stop.set()
        self.url = self.code = ""
        with self.condition:
            self.frame = None
            self.condition.notify_all()

    def live(self):
        return not self.stop.is_set() and self.received > 0 and time.monotonic() - self.received < 0.8

    def source(self, cfg, f):
        return PhoneSource(self, cfg, f)

    async def receive(self, track):
        start = time.monotonic()
        count = 0
        try:
            while not self.stop.is_set():
                frame = await asyncio.wait_for(track.recv(), 12 if not self.received else 4)
                raw = frame.to_ndarray(format="bgr24")
                now = time.monotonic()
                with self.condition:
                    self.received = now
                    self.frame = (raw, now)
                    self.condition.notify_all()
                count += 1
                self.status = "Connected · Streaming"
                if now - start >= 1:
                    self.stats = f"{frame.width} × {frame.height}  ·  {count / (now - start):.1f} fps"
                    count = 0
                    start = now
        finally:
            self.close()

    async def run(self, base):
        auth = {}
        pc = task = None

        def post(op, **extra):
            req = Request(
                base + "/api/session",
                data=json.dumps(dict(op=op, **auth, **extra)).encode(),
                headers={"Content-Type": "application/json"},
            )
            try:
                with urlopen(req, timeout=10) as res:
                    return json.loads(res.read(65536))
            except HTTPError as err:
                raise RuntimeError(json.loads(err.read(4096))["error"]) from None

        async def api(op, **extra):
            return await asyncio.to_thread(post, op, **extra)

        final = "Disconnected"
        try:
            data = await api("create")
            auth.update(id=data["id"], token=data["token"])
            self.expiry = data["expires"] / 1000
            self.url = base + "/#" + data["id"] + "." + data["join"]
            self.status = "Scan the code with your phone"
            approved = False
            while not self.stop.is_set():
                if time.time() > self.expiry:
                    raise RuntimeError("Pairing expired. Generate a new code.")
                await asyncio.sleep(1)
                if self.stop.is_set():
                    break
                state = await api("status")
                if self.stop.is_set():
                    break
                if state.get("code") and not approved:
                    self.url = ""
                    self.code = state["code"]
                    self.status = "Check the code on both screens"
                    if self.approve.is_set():
                        await api("approve")
                        approved = True
                        self.code = ""
                        self.status = "Approved · Start streaming on your phone"
                if not approved or not state.get("offer"):
                    continue
                from aiortc import RTCConfiguration, RTCIceServer, RTCPeerConnection, RTCSessionDescription

                self.status = "Connecting…"
                pc = RTCPeerConnection(RTCConfiguration(iceServers=[RTCIceServer(**s) for s in state["ice"]]))

                @pc.on("connectionstatechange")
                def changed():
                    if pc.connectionState in ("failed", "closed", "disconnected"):
                        self.close()

                await pc.setRemoteDescription(RTCSessionDescription(sdp=state["offer"], type="offer"))
                trans = pc.getTransceivers()
                if len(trans) != 1 or trans[0].kind != "video":
                    raise RuntimeError("Expected camera video only.")
                trans[0].direction = "recvonly"
                await pc.setLocalDescription(await pc.createAnswer())
                if self.stop.is_set():
                    break
                await api("answer", sdp=pc.localDescription.sdp)
                task = asyncio.create_task(self.receive(trans[0].receiver.track))
                while not self.stop.is_set():
                    await asyncio.sleep(0.075)
                if not self.received:
                    final = "No video. Check Wi-Fi and pair again."
                break
        except RuntimeError as err:
            final = str(err)[:140]
        except Exception:
            final = "Connection failed. Check the address, Wi-Fi and QR expiry."
        finally:
            self.close()
            self.received = self.expiry = 0
            self.status = final
            if task:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
            if pc:
                await pc.close()
            if auth:
                try:
                    await api("disconnect")
                except Exception:
                    pass


class PhoneSource:
    def __init__(self, phone, cfg, f):
        self.phone = phone
        self.cfg = cfg
        self.f = f

    def start(self):
        if not self.live():
            raise RuntimeError("Start streaming in Settings → Connect Phone first.")
        return self

    def live(self):
        return self.phone.live()

    def read(self, timeout):
        import numpy as np

        p = self.phone
        with p.condition:
            if not p.frame:
                p.condition.wait(timeout)
            if not self.live():
                raise RuntimeError("Phone video interrupted. Reconnect in Settings.")
            if not p.frame:
                return None
            raw, t = p.frame
            p.frame = None
        if time.monotonic() - t > 0.35:
            return None
        raw = np.ascontiguousarray(np.rot90(raw, -self.f.rotation // 90))
        return Frame(*preprocess(raw, self.f.mirror, self.cfg.processing_scale), t)

    def stop(self):
        self.phone.close()
