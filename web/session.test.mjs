import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
async function send(op, fields = {}, status = 200) {
  const res = await fetch("http://127.0.0.1:3000/api/session", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ op, ...fields }),
  });
  assert.equal(res.status, status, op);
  return res.json();
}
test("single-use link, credentials, consent, SDP restrictions, teardown", async () => {
  const { id, join, token } = await send("create");
  const d = { id, token };
  await send("status", { id, token: join }, 403);
  const p = { id, token: (await send("join", { id, token: join })).token };
  await send("join", { id, token: join }, 403);
  await send("approve", p, 403);
  await send("offer", p, 403);
  await send("approve", d);
  await send("offer", { ...p, sdp: "m=audio" }, 400);
  const sdp = "v=0\r\nm=video 1\r\na=ice-ufrag:x\r\na=fingerprint:test\r\na=";
  await send("offer", { ...p, sdp: sdp + "sendonly" });
  await send("answer", { ...d, sdp: sdp + "recvonly" });
  assert.equal((await send("status", p)).answer, sdp + "recvonly");
  await send("disconnect", p);
  await send("status", d, 410);
});
test("expired link", async () => {
  const { id, token } = await send("create");
  const path = "pair-" + id;
  const data = JSON.parse(fs.readFileSync(path));
  fs.writeFileSync(path, JSON.stringify({ ...data, expires: 0 }));
  await send("status", { id, token }, 410);
  assert(!fs.existsSync(path));
});
