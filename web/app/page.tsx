"use client";
import { useCallback, useEffect, useRef, useState } from "react";
type Session = {
  id: string;
  token: string;
  ice?: RTCIceServer[];
  control?: boolean;
};
async function api(op: string, s: Session, sdp?: string) {
  const res = await fetch("/api/session", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ op, id: s.id, token: s.token, sdp }),
    keepalive: op === "disconnect",
    signal: AbortSignal.timeout(12000),
  });
  const body = await res.json();
  if (!res.ok) throw Error(body.error);
  return body;
}
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
export default function Home() {
  const [phase, set] = useState("Ready to pair"),
    [error, issue] = useState(""),
    [code, pin] = useState(""),
    [dark, theme] = useState(false),
    [rear, flip] = useState(true),
    [quality, size] = useState(720),
    [stats, info] = useState(""),
    [busy, lock] = useState(false);
  const video = useRef<HTMLVideoElement>(null),
    session = useRef<Session | null>(null),
    peer = useRef<RTCPeerConnection | null>(null),
    stream = useRef<MediaStream | null>(null);
  const control = useRef<RTCDataChannel | null>(null),
    reconnect = useRef<number | undefined>(undefined),
    lens = useRef("rear"),
    videoOff = useRef(false);
  function send(message: string) {
    if (control.current?.readyState === "open") control.current.send(message);
  }
  function stopCamera() {
    videoOff.current = true;
    stream.current?.getTracks().forEach((t) => t.stop());
    stream.current = null;
    if (video.current) video.current.srcObject = null;
    set("Camera stopped");
    info("");
    send("stopped");
  }
  const close = useCallback((message = "") => {
    const s = session.current;
    session.current = null;
    if (s) void api("disconnect", s).catch(() => {});
    clearTimeout(reconnect.current);
    send("disconnect");
    control.current = null;
    peer.current?.close();
    peer.current = null;
    stream.current?.getTracks().forEach((t) => t.stop());
    stream.current = null;
    set("Disconnected");
    pin("");
    issue(message);
    info("");
    lock(false);
  }, []);
  useEffect(() => {
    let active = true;
    async function pair() {
      const hash = location.hash.slice(1);
      if (!active || !hash) return;
      history.replaceState(null, "", "/");
      if (!navigator.mediaDevices?.getUserMedia || !window.RTCPeerConnection)
        return close(
          "Open the secure link in a current Safari or Chrome browser.",
        );
      const [id, token] = hash.split(".");
      set("Pairing");
      try {
        const joined = await api("join", { id, token });
        const s = {
          id,
          token: joined.token,
          ice: [],
          control: hash.split(".")[2] === "v2",
        };
        if (!active) return;
        session.current = s;
        pin(joined.code);
        set("Confirm on desktop");
        while (session.current === s) {
          await wait(1300);
          if (session.current !== s || peer.current?.remoteDescription) return;
          const state = await api("status", s);
          if (session.current !== s) return;
          if (state.approved && !s.ice.length) {
            s.ice = state.ice;
            set("Paired");
          }
          if (state.answer && peer.current) {
            await peer.current.setRemoteDescription({
              type: "answer",
              sdp: state.answer,
            });
            return;
          }
        }
      } catch (e) {
        if (
          (active && session.current?.id === id) ||
          (active && !session.current)
        )
          close((e as Error).message);
      }
    }
    const start = setTimeout(pair, 10);
    const visibility = () => {
      if (document.hidden) send("hidden");
    };
    document.addEventListener("visibilitychange", visibility);
    const leave = () => close();
    window.addEventListener("pagehide", leave);
    return () => {
      document.removeEventListener("visibilitychange", visibility);
      active = false;
      clearTimeout(start);
      window.removeEventListener("pagehide", leave);
      if (session.current) leave();
    };
  }, [close]);
  async function camera(back: boolean) {
    const s = session.current;
    if (!s) return;
    videoOff.current = false;
    lock(true);
    issue("");
    stream.current?.getTracks().forEach((t) => t.stop());
    try {
      const media = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: {
          facingMode: { ideal: back ? "environment" : "user" },
          height: { ideal: quality },
          width: { ideal: Math.round((quality * 4) / 3) },
          frameRate: { ideal: 24, max: 30 },
        },
      });
      if (session.current !== s || videoOff.current) {
        media.getTracks().forEach((t) => t.stop());
        return;
      }
      stream.current = media;
      const track = media.getVideoTracks()[0];
      const sender = peer.current?.getSenders()[0];
      if (sender) await sender.replaceTrack(track);
      if (video.current) video.current.srcObject = media;
      const settings = track.getSettings();
      const isRear = settings.facingMode
        ? settings.facingMode === "environment"
        : back;
      lens.current = isRear ? "rear" : "front";
      flip(isRear);
      if (sender && !videoOff.current) {
        send(lens.current);
        set("Streaming");
      }
      info(settings.width + " × " + settings.height);
      if (!sender) set("Preview");
    } catch {
      close(
        "Camera unavailable. Allow camera access, close other camera apps and scan a new code.",
      );
    } finally {
      lock(false);
    }
  }
  async function start() {
    const s = session.current;
    if (!s || !stream.current) return;
    set("Connecting");
    try {
      const pc = new RTCPeerConnection({ iceServers: s.ice });
      peer.current = pc;
      if (s.control) {
        const ch = pc.createDataChannel("camera-control");
        control.current = ch;
        ch.onopen = () => send(lens.current);
        ch.onmessage = ({ data }) => {
          if (pc !== peer.current) return;
          if (data === "stop") stopCamera();
          if (data === "disconnect") close();
        };
      }
      let started = false;
      pc.onconnectionstatechange = () => {
        if (peer.current !== pc) return;
        if (pc.connectionState === "connected") {
          clearTimeout(reconnect.current);
          set(videoOff.current ? "Camera stopped" : "Streaming");
          if (started) return;
          started = true;
          void api("disconnect", s).catch(() => {});
          let count = 0,
            last = performance.now();
          const interval = setInterval(async () => {
            if (peer.current !== pc) {
              clearInterval(interval);
              return;
            }
            const report = await pc.getStats().catch(() => null);
            report?.forEach((row) => {
              if (row.type === "outbound-rtp" && row.framesSent != null) {
                const now = performance.now();
                if (count && row.frameWidth)
                  info(
                    row.frameWidth +
                      " × " +
                      row.frameHeight +
                      "  ·  " +
                      Math.round(
                        (1000 * (row.framesSent - count)) / (now - last),
                      ) +
                      " fps",
                  );
                count = row.framesSent;
                last = now;
              }
            });
          }, 1500);
        }
        if (pc.connectionState === "disconnected") {
          set("Reconnecting");
          clearTimeout(reconnect.current);
          reconnect.current = window.setTimeout(() => {
            if (peer.current === pc && pc.connectionState !== "connected")
              close("Connection timed out.");
          }, 15000);
        }
        if (["failed", "closed"].includes(pc.connectionState))
          close("Desktop disconnected. Reconnect with a fresh QR code.");
      };
      pc.addTransceiver(stream.current.getVideoTracks()[0], {
        direction: "sendonly",
      });
      await pc.setLocalDescription(await pc.createOffer());
      for (let i = 0; i < 90 && pc.iceGatheringState !== "complete"; i++)
        await wait(100);
      if (peer.current !== pc) return;
      await api("offer", s, pc.localDescription!.sdp);
      setTimeout(() => {
        if (peer.current === pc && pc.connectionState !== "connected")
          close("Connection timed out. Check Wi-Fi and scan again.");
      }, 30000);
    } catch {
      if (session.current === s)
        close("Could not stream. Join the same Wi-Fi and pair again.");
    }
  }
  const live = phase === "Streaming",
    preview = phase === "Preview",
    paired = phase === "Paired";
  return (
    <main className={dark ? "night" : ""}>
      <header>
        <i />
        SMKGestura <span>Connect</span>
        <button onClick={() => theme(!dark)}>{dark ? "Light" : "Dark"}</button>
      </header>
      <article>
        <small>
          <b className={live || paired ? "on" : ""} />
          {phase}
        </small>
        <h1>
          {live
            ? "Camera live"
            : code && !paired && !preview && phase !== "Connecting"
              ? "Check the code"
              : paired || preview || phase === "Connecting"
                ? "Phone camera"
                : "Your phone as a webcam."}
        </h1>
        <div role="status">
          {error && <p>{error}</p>}
          {!code && !error && (
            <p>
              Send live video to SMKGestura. Your computer handles gesture
              recognition.
            </p>
          )}
        </div>
        {!code && (
          <ol>
            <li>Open Settings on your computer.</li>
            <li>Choose Phone Camera → Connect Phone.</li>
            <li>Scan the QR code with your phone camera.</li>
          </ol>
        )}
        {phase === "Confirm on desktop" && (
          <>
            <strong>{code}</strong>
            <p>Approve only if this number matches your desktop.</p>
          </>
        )}
        <video
          hidden={!preview && !live && phase !== "Connecting"}
          ref={video}
          autoPlay
          muted
          playsInline
          style={{ transform: rear ? "none" : "scaleX(-1)" }}
        />
        {paired && (
          <>
            <label>
              Camera
              <select
                value={rear ? "Rear" : "Front"}
                onChange={(e) => flip(e.target.value === "Rear")}
              >
                <option>Rear</option>
                <option>Front</option>
              </select>
            </label>
            <label>
              Video quality
              <select value={quality} onChange={(e) => size(+e.target.value)}>
                <option value="480">480p · Low bandwidth</option>
                <option value="720">720p · Standard</option>
                <option value="1080">1080p · High</option>
              </select>
            </label>
            <button
              className="action"
              disabled={busy}
              onClick={() => camera(rear)}
            >
              Allow camera & preview
            </button>
          </>
        )}
        {(preview || live) && (
          <>
            <p>{stats} · Keep this tab visible and your phone unlocked.</p>
            {preview && (
              <button className="action" disabled={busy} onClick={start}>
                Start streaming
              </button>
            )}
            <button disabled={busy} onClick={() => camera(!rear)}>
              Switch camera
            </button>
          </>
        )}
        {live && <button onClick={stopCamera}>Stop Phone Camera</button>}
        {phase === "Camera stopped" && (
          <button disabled={busy} onClick={() => camera(rear)}>
            Resume camera
          </button>
        )}
        {code && <button onClick={() => close()}>Disconnect</button>}
      </article>
      <footer>Camera only / No microphone / No recording</footer>
    </main>
  );
}
