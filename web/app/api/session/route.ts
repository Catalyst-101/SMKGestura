import { createHash, createHmac, randomBytes, randomInt } from "node:crypto";
import { get, put, del } from "@vercel/blob";
import { ipAddress } from "@vercel/functions";
import { readFileSync, writeFileSync, unlinkSync, existsSync } from "node:fs";
export const runtime = "nodejs";
type Session = {
  expires: number;
  desktop: string;
  join?: string;
  phone?: string;
  code?: string;
  approved?: boolean;
  offer?: string;
  answer?: string;
};
const random = () => randomBytes(32).toString("hex");
const hash = (s: string) => createHash("sha256").update(s).digest("hex");
const local = !process.env.VERCEL && process.env.CONNECT_LOCAL === "1";
function reply(data: object, status = 200) {
  return Response.json(data, {
    status,
    headers: { "Cache-Control": "no-store" },
  });
}
const fail = (error: string, status = 400) => reply({ error }, status);
async function read(path: string) {
  if (local) {
    if (!existsSync(path)) return;
    const raw = readFileSync(path, "utf8");
    return { raw, tag: hash(raw) };
  }
  const item = await get(path, { access: "private", useCache: false });
  if (item?.statusCode === 200)
    return { raw: await new Response(item.stream).text(), tag: item.blob.etag };
}
async function write(path: string, raw: string, tag?: string) {
  if (local) {
    if (tag && (!existsSync(path) || hash(readFileSync(path, "utf8")) !== tag))
      throw Error();
    writeFileSync(path, raw, { flag: tag ? "w" : "wx", mode: 0o600 });
    return;
  }
  await put(path, raw, {
    access: "private",
    addRandomSuffix: false,
    allowOverwrite: !!tag,
    ifMatch: tag,
    ttlDays: 1,
  });
}
function ice() {
  const list: RTCIceServer[] = [
    { urls: process.env.STUN_URL || "stun:stun.l.google.com:19302" },
  ];
  const secret = process.env.TURN_SECRET,
    urls = process.env.TURN_URL;
  if (secret && urls) {
    const username =
      Math.ceil(Date.now() / 1000 + 1800) + ":" + random().slice(0, 12);
    list.push({
      urls,
      username,
      credential: createHmac("sha1", secret).update(username).digest("base64"),
    });
  }
  return list;
}
const buckets = new Map<string, number>();
export async function POST(req: Request) {
  const origin = req.headers.get("origin");
  if (
    origin &&
    origin !== (local ? "http://" : "https://") + req.headers.get("host")
  )
    return fail("Use the original pairing page.", 403);
  if (
    !req.headers.get("content-type")?.startsWith("application/json") ||
    Number(req.headers.get("content-length")) > 36000
  )
    return fail("Invalid request");
  const raw = await req.text();
  if (raw.length > 36000) return fail("Request too large", 413);
  let data;
  try {
    data = JSON.parse(raw);
  } catch {
    return fail("Invalid JSON");
  }
  const { op, id, token, sdp } = data || {};
  if (
    ![
      "create",
      "join",
      "approve",
      "offer",
      "answer",
      "status",
      "disconnect",
    ].includes(op)
  )
    return fail("Invalid operation");
  const key = hash(
    (ipAddress(req) || "local") +
      Math.floor(Date.now() / 60000) +
      (op === "create" ? "create" : "signal"),
  );
  if (buckets.size > 5000) buckets.clear();
  const n = (buckets.get(key) || 0) + 1;
  buckets.set(key, n);
  if (n > (op === "create" ? 10 : 210))
    return fail("Slow down and try again in one minute.", 429);
  try {
    if (op === "create") {
      const id = random(),
        desktop = random(),
        join = random(),
        expires = Date.now() + 180000;
      if (!local) {
        const gate = "limit-" + hash(key + Math.floor(Date.now() / 6000));
        try {
          await write(gate, "1");
        } catch {
          return fail("Wait six seconds and generate a new code.", 429);
        }
      }
      await write(
        "pair-" + id,
        JSON.stringify({ desktop: hash(desktop), join: hash(join), expires }),
      );
      return reply({ id, token: desktop, join, expires });
    }
    if (
      ![id, token].every(
        (v) => typeof v === "string" && /^[a-f0-9]{64}$/.test(v),
      )
    )
      return fail("Invalid pairing link.");
    const path = "pair-" + id,
      item = await read(path);
    const expired = () =>
      fail("Session closed or expired. Scan a new desktop QR code.", 410);
    if (!item) return expired();
    const s: Session = JSON.parse(item.raw);
    const answerPath = "answer-" + id;
    const remove = async () => {
      if (local) {
        unlinkSync(path);
        if (existsSync(answerPath)) unlinkSync(answerPath);
      } else await del([path, answerPath]);
    };
    if (s.expires <= Date.now()) {
      await remove();
      return expired();
    }
    const digest = hash(token),
      desktop = digest === s.desktop,
      phone = digest === s.phone;
    const denied = () =>
      fail("Invalid or already used code. Generate another QR code.", 403);
    let result: object = {};
    if (op === "join" && digest === s.join) {
      const phone = random();
      delete s.join;
      s.phone = hash(phone);
      s.code = String(randomInt(100000, 1000000));
      result = { token: phone, code: s.code };
    } else if (!desktop && !phone) return denied();
    else if (op === "disconnect") {
      await remove();
      return reply({ closed: true });
    } else if (op === "status")
      return reply({
        code: s.code,
        approved: s.approved,
        offer: desktop ? s.offer : undefined,
        answer: phone && s.offer ? (await read(answerPath))?.raw : undefined,
        ice: s.approved && (s.offer || phone) ? ice() : undefined,
      });
    else if (op === "approve" && desktop && s.phone && !s.approved)
      s.approved = true;
    else if (
      s.approved &&
      ((op === "offer" && phone && !s.offer) ||
        (op === "answer" && desktop && s.offer && !s.answer))
    ) {
      if (
        typeof sdp !== "string" ||
        sdp.length > 32000 ||
        !sdp.startsWith("v=0") ||
        (sdp.match(/^m=/gm)?.length !== 1 &&
          !(
            sdp.match(/^m=/gm)?.length === 2 &&
            /^m=application [0-9]+ UDP\/DTLS\/SCTP webrtc-datachannel\r?$/m.test(
              sdp,
            )
          )) ||
        !/^m=video /m.test(sdp) ||
        !sdp.includes("a=ice-ufrag:") ||
        !sdp.includes("a=fingerprint:") ||
        !sdp.includes(op === "offer" ? "a=sendonly" : "a=recvonly")
      )
        return fail("Expected a single WebRTC camera track.");
      if (op === "offer") s.offer = sdp;
      else {
        try {
          await write(answerPath, sdp);
          return reply({});
        } catch {
          return fail("Answer already sent or unavailable.", 409);
        }
      }
    } else return denied();
    try {
      await write(path, JSON.stringify(s), item.tag);
    } catch {
      return fail("Session changed. Scan a new code.", 409);
    }
    return reply(result);
  } catch {
    return fail("Pairing service unavailable. Retry from the desktop.", 503);
  }
}
