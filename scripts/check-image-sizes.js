// check-image-sizes.js: pre-commit safety net for the generated WebP copies.
// If an original under assets/images/ was replaced, renamed or deleted without rerunning
// scripts/make-image-sizes.py, its copies show the OLD picture. This drops that entry from
// js/images-data.js, and the srcset of any hand-written <img> using it, so the page falls
// back to the original (right picture, larger file). Prints "image sizes: <file>" for every
// file it changed; the hook stages those. Node built-ins only, never blocks.

const fs = require("fs");
const path = require("path");
const crypto = require("crypto");

const root = path.join(__dirname, "..");
const manifestPath = path.join(root, "js", "images-data.js");
const PAGES = ["about.html", "experience.html"];

if (!fs.existsSync(manifestPath)) process.exit(0);
const text = fs.readFileSync(manifestPath, "utf8");
const start = text.indexOf("= {") + 2;
const manifest = JSON.parse(text.slice(start, text.lastIndexOf(";")));

const stale = Object.keys(manifest).filter(function (key) {
  const file = path.join(root, key);
  if (!fs.existsSync(file)) return true;
  return crypto.createHash("sha256").update(fs.readFileSync(file)).digest("hex").slice(0, 16) !== manifest[key].hash;
});
if (!stale.length) process.exit(0);

stale.forEach(function (key) { delete manifest[key]; });
const lines = Object.keys(manifest).map(function (key) {
  return "  " + JSON.stringify(key) + ": " + JSON.stringify(manifest[key]);
});
fs.writeFileSync(manifestPath, text.slice(0, start) + "{\n" + lines.join(",\n") + "\n};\n");
console.log("image sizes: js/images-data.js");

PAGES.forEach(function (name) {
  const file = path.join(root, name);
  const html = fs.readFileSync(file, "utf8");
  const next = html.replace(/<img\b[^>]*>/g, function (tag) {
    const src = /\ssrc="([^"]+)"/.exec(tag);
    return src && stale.indexOf(src[1]) !== -1 ? tag.replace(/\s+srcset="[^"]*"/, "") : tag;
  });
  if (next !== html) {
    fs.writeFileSync(file, next);
    console.log("image sizes: " + name);
  }
});

console.error("pre-commit: outdated small copies dropped for " + stale.join(", ") +
  ". The site uses the originals until you run scripts/make-image-sizes.py");
