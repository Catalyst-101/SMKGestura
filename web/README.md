# SMKGestura Connect

Open [Connect](https://smkgestura-connect.vercel.app) by scanning a code from **Settings → Phone Camera → Connect Phone**. A direct visit only shows instructions. No phone app or microphone is required.

## Run the companion locally

Use Node.js 24 or newer, Chrome and the desktop Python environment. In this folder run `npm ci`, copy the example settings to a private local file if needed, then set `$env:CONNECT_LOCAL="1"` and run `npm run dev -- -H 127.0.0.1`. Use `http://localhost:3000` in the desktop Connect address for a browser on the same computer. Local mode uses ignored temporary files in this directory, intended for single-process tests. Remove residual pair files after interrupted tests. A physical phone needs an HTTPS deployment. Do not use a LAN HTTP address.

- Run `npm run lint`, `npm run typecheck` and `npm run build`. Stop the dev server before building.
- With the local server running on port 3000, run `node --test session.test.mjs` here. It exercises consent, one-use links, credentials, expiry and deletion.
- From the repository root run `.venv\Scripts\python web\stream_check.py` for an opt-in Chrome test using generated browser video. Pass an HTTPS base URL to test a deployment. It checks pairing, approval, camera switching, streaming, decoding, a MediaPipe call and disconnect. The synthetic feed cannot validate recognition accuracy. No real camera is used.

## Deployment

Vercel project **smkgestura-connect** uses GitHub main with root directory `web`. Connect a **private** Vercel Blob store to production so `BLOB_READ_WRITE_TOKEN` is injected server-side. Preview deployments need their own store for pairing. Never expose this variable to the client. The desktop defaults to the production domain. Override it in Settings or set `SMKGESTURA_CONNECT_URL` before first use. Trust only a server you control or recognize.

Optional server variables are listed in [.env.example](.env.example). Set `TURN_URL` and `TURN_SECRET` together for a compatible coturn REST deployment. The server issues time-limited credentials. Without a TURN relay, isolated Wi-Fi, some VPNs and carrier NAT can prevent connectivity. Default STUN uses Google's public STUN server. STUN and relay operators can see connection metadata. TURN forwards encrypted media.

## Data flow and limits

All signaling uses JSON POST at `/api/session`. The desktop creates a three-minute session. A single-use link puts the identifier and join credential in the URL fragment. The browser strips it from history and exchanges it for a different credential. The desktop checks six digits and approves. Only then may the phone submit one video offer. The desktop returns a receive-only answer. ICE candidates travel inside the descriptions. Both peers poll only during setup.

Private Blob stores hashed credentials, temporary pairing metadata, and SDP containing network candidates. Conditional writes protect concurrent claims. A separate write-once object holds the answer. Connected peers discard signaling state. Disconnect and expired reads request deletion. Abandoned production objects have a one-day storage TTL even though authorization expires in three minutes. Creation uses shared time buckets plus a per-instance request cap. The other endpoints have a per-instance cap. These limits are intended for a classroom demo. Monitor Vercel quotas before sharing widely.

Video travels over WebRTC, bypassing the HTTP service. QR codes give access to a pending session. Keep them private and reject unexpected codes. Treat whoever supplies the video as a potential operator of your computer. Use Practice before enabling real actions. Explicitly disconnect on either device when finished. Keep the phone unlocked and the page visible. Desktop **Stop tracking** detaches recognition. The camera may continue sending video. **Pause** suppresses actions while tracking continues. **Stop Phone Camera** stops the browser video track. **Resume camera** requests a new track on the same authorized connection. **Disconnect** closes the peer.

## Camera control protocol

Deploy the updated browser client and session route together. A v2 fragment advertises support for an optional WebRTC data channel named `camera-control`. The offer still requires one video stream and prohibits audio. Front/rear messages identify the requested or reported lens. A CSS preview flip never changes the transmitted track. Stop and disconnect messages do not grant camera permission. A stop request without acknowledgement closes the desktop peer after three seconds. Legacy peers lack the control channel, so desktop video stop disconnects them. Check the phone's camera indicator when finished.

Minor stalls suspend gesture execution while the paired peer awaits fresh frames. The video receiver allows about 15 seconds without frames while streaming. Browser tab suspension, OS background policy, ICE failure and network changes can still break a session. Resume only restores video on an existing connection. Reconnect with a new approved QR code after failure or explicit disconnect.
