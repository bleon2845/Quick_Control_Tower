import { readdirSync, readFileSync, statSync, existsSync } from "node:fs";
import path from "node:path";

const root = path.resolve(import.meta.dirname, "..");
const src = path.join(root, "src");
const failures = [];

if (existsSync(path.join(src, "components"))) {
  failures.push("src/components exists. The folder was removed; do not recreate it.");
}

// The 3D scene and the public dot canvas keep their own paint.
const tokenSkip = ["features/storage-map/", "features/landing/"];

function walk(dir, out = []) {
  for (const name of readdirSync(dir)) {
    const full = path.join(dir, name);
    if (statSync(full).isDirectory()) walk(full, out);
    else if (/\.(ts|tsx|css)$/.test(name)) out.push(full);
  }
  return out;
}

function rel(file) {
  return path.relative(src, file).replaceAll("\\", "/");
}

function skipped(file) {
  const name = rel(file);
  return tokenSkip.some((item) => name === item || name.startsWith(item));
}

function featureOf(file) {
  const name = rel(file);
  const match = name.match(/^features\/([^/]+)\//);
  return match ? match[1] : null;
}

function inScope(file) {
  const name = rel(file);
  return name.startsWith("features/") || name.startsWith("shared/") || name.startsWith("app/platform/") || name.startsWith("lib/");
}

function normalizeHex(value) {
  const hex = value.slice(1).toLowerCase();
  if (hex.length === 3 || hex.length === 4) {
    return `#${hex.slice(0, 3).split("").map((char) => char + char).join("")}`;
  }
  return `#${hex.slice(0, 6)}`;
}

// approvedHex stays empty. A literal is allowed only when cabina-tokens.css
// already declares that exact value, because ECharts cannot use var().
const approvedHex = new Set();
const tokenText = readFileSync(path.join(src, "styles", "cabina-tokens.css"), "utf8");
const tokenHex = new Set(
  [...tokenText.matchAll(/#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b/g)].map((match) => normalizeHex(match[0])),
);

const importPattern = /from\s+["']@\/features\/([^"'/]+)([^"']*)["']/g;
const banned = new RegExp(`${"led"}${"ger"}|glass-card|quick-gray`, "i");
const hexPattern = /#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b/g;

for (const file of walk(src)) {
  if (!inScope(file)) continue;
  const text = readFileSync(file, "utf8");
  const name = rel(file);
  const owner = featureOf(file);

  for (const match of text.matchAll(importPattern)) {
    const target = match[1];
    const sub = match[2] || "";
    const publicDoor = sub === "" || sub === "/index" || sub === "/index.ts";
    if (owner && target === owner) continue;
    if (!publicDoor) failures.push(`${name} imports @/features/${target}${sub}. Use @/features/${target}.`);
    if (!owner && name.startsWith("shared/")) failures.push(`${name} imports a feature. Shared code cannot depend on features.`);
  }

  if (skipped(file)) continue;
  const bannedMatch = text.match(banned);
  if (bannedMatch) failures.push(`${name} still uses a removed name: ${bannedMatch[0]}.`);
  const loose = [...text.matchAll(hexPattern)]
    .map((match) => match[0])
    .filter((color) => !approvedHex.has(normalizeHex(color)) && !tokenHex.has(normalizeHex(color)));
  if (loose.length) {
    failures.push(`${name} uses a hex that is not a token: ${[...new Set(loose)].slice(0, 8).join(", ")}.`);
  }
}

if (failures.length) {
  console.error(`check:design found ${failures.length} problem(s):`);
  for (const failure of failures) console.error(`- ${failure}`);
  process.exit(1);
}

console.log("check:design passed");
