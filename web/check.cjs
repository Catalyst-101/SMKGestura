const { chromium } = require("playwright");
(async () => {
  const url = await new Promise((resolve) =>
    process.stdin.once("data", (data) => resolve(data.toString().trim())),
  );
  const browser = await chromium.launch({
    channel: "chrome",
    args: [
      "--use-fake-device-for-media-stream",
      "--use-fake-ui-for-media-stream",
    ],
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 375, height: 740 },
    });
    page.setDefaultTimeout(65000);
    await page.goto(url);
    const click = (name) => page.getByRole("button", { name }).click();
    try {
      await page.locator("strong").waitFor();
      console.log(await page.locator("strong").innerText());
      await click(/Allow camera/);
      if (!process.env.SKIP_SWITCH) await click(/Switch camera/);
      await click(/Start streaming/);
      await page.getByText("Streaming", { exact: true }).waitFor();
      console.log(
        "browser streaming",
        await page
          .locator("video")
          .evaluate((v) => [
            v.videoWidth,
            v.videoHeight,
            v.srcObject.getAudioTracks().length,
          ]),
      );
      await click("Switch camera");
      await page
        .getByText("Camera stopped", { exact: true })
        .waitFor({ timeout: 15000 });
      await click("Resume camera");
      await page.getByText("Streaming", { exact: true }).waitFor();
      await page.waitForTimeout(2700);
      await click("Disconnect");
      console.log(
        "stopped",
        await page
          .locator("video")
          .evaluate((v) => v.srcObject.getTracks()[0].readyState),
      );
    } catch (e) {
      console.error(e.name);
      console.error((await page.locator("body").innerText()).slice(0, 260));
      process.exitCode = 1;
    }
  } finally {
    await browser.close();
  }
})();
