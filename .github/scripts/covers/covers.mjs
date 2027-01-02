// Turns covers.html into agentinel.webp, skills.webp and pipeline.webp.
// The other covers are each project's own link-preview picture, resized.
//
//   npm i playwright sharp @fontsource-variable/space-grotesk @fontsource-variable/jetbrains-mono
//   node .github/scripts/covers/covers.mjs <that node_modules folder>
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const modules = resolve(process.argv[2] ?? "node_modules");
const require = createRequire(`${modules}/`);
const { chromium } = require("playwright");
const sharp = require("sharp");
const face = (name, file) =>
  `@font-face{font-family:"${name}";font-weight:300 800;src:url(data:font/woff2;base64,${readFileSync(`${modules}/@fontsource-variable/${file}`).toString("base64")})}`;

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1200, height: 1900 } });
await page.goto(new URL("covers.html", import.meta.url).href);
await page.addStyleTag({
  content:
    face("Space Grotesk Variable", "space-grotesk/files/space-grotesk-latin-wght-normal.woff2") +
    face("JetBrains Mono Variable", "jetbrains-mono/files/jetbrains-mono-latin-wght-normal.woff2"),
});
await page.evaluate(async () => {
  await document.fonts.ready;
  await Promise.all([500, 700].map((w) => document.fonts.load(`${w} 20px "JetBrains Mono Variable"`)));
  drawPipe();
});
for (const id of ["agentinel", "skills", "pipeline"]) {
  const png = await page.locator(`#${id}`).screenshot();
  await sharp(png).resize(800, 420).webp({ quality: 88 }).toFile(new URL(`${id}.webp`, import.meta.url).pathname);
}
await browser.close();
