import { readdirSync, readFileSync, statSync, existsSync } from "node:fs";
import path from "node:path";

const root = path.resolve(import.meta.dirname, "..");
const src = path.join(root, "src");
const failures = [];

if (existsSync(path.join(src, "components"))) {
  failures.push("src/components exists. The folder was removed; do not recreate it.");
}

const tokenSkip = [
  "features/landing/",
  "features/auth/",
  "features/storage-map/",
  "features/quotes/components/QuoteRequestForm.tsx",
  "features/quotes/components/QuotePageHeader.tsx",
  "shared/ui/language-switcher.tsx",
];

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
  return name.startsWith("features/") || name.startsWith("shared/") || name.startsWith("app/platform/");
}

function styleRegions(text) {
  const regions = [];
  const marks = ["className", "style"];
  for (const mark of marks) {
    let from = 0;
    while (from < text.length) {
      const at = text.indexOf(mark, from);
      if (at < 0) break;
      const after = text.slice(at + mark.length).match(/^\s*=\s*/);
      if (!after) {
        from = at + mark.length;
        continue;
      }
      let cursor = at + mark.length + after[0].length;
      const opener = text[cursor];
      if (opener === '"' || opener === "'" || opener === "`") {
        cursor += 1;
        while (cursor < text.length && text[cursor] !== opener) {
          if (text[cursor] === "\\") cursor += 2;
          else cursor += 1;
        }
        regions.push(text.slice(at, cursor + 1));
        from = cursor + 1;
        continue;
      }
      if (opener === "{") {
        let depth = 0;
        const start = cursor;
        while (cursor < text.length) {
          const char = text[cursor];
          if (char === '"' || char === "'" || char === "`") {
            const quote = char;
            cursor += 1;
            while (cursor < text.length && text[cursor] !== quote) {
              if (text[cursor] === "\\") cursor += 2;
              else cursor += 1;
            }
          } else if (char === "{") depth += 1;
          else if (char === "}") {
            depth -= 1;
            if (depth === 0) break;
          }
          cursor += 1;
        }
        regions.push(text.slice(at, cursor + 1));
        from = cursor + 1;
        continue;
      }
      from = at + mark.length;
    }
  }
  return regions.join("\n");
}

const importPattern = /from\s+["']@\/features\/([^"'/]+)([^"']*)["']/g;
const hexPattern = /#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b/g;
// Colors locked by earlier phases. They have no Cabina token with the same value
// (the error wash is #A8332B, not --neg). A new hex still fails.
const approvedHex = new Set([
  "#0e1013",
  "#111111",
  "#141414",
  "#1c1b19",
  "#8d887d",
  "#a5a5a5",
  "#a8332b",
  "#b8860b",
  "#bdb8ac",
  "#e3ded3",
  "#edeef0",
  "#f0ede6",
  "#f4f1e8",
  "#f4f1ea",
  "#f6e3df",
  "#fbfaf7",
  "#fdd402",
]);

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
    if (!publicDoor) {
      failures.push(`${name} imports @/features/${target}${sub}. Use @/features/${target}.`);
    }
    if (!owner && name.startsWith("shared/")) {
      failures.push(`${name} imports a feature. Shared code cannot depend on features.`);
    }
  }

  if (skipped(file)) continue;
  const paint = styleRegions(text);
  if (/ledger-/.test(paint) || /data-theme=["']ledger["']/.test(paint) || /glass-card/.test(paint) || /quick-gray/.test(paint)) {
    failures.push(`${name} uses a removed Ledger or Grafito class in className or style.`);
  }
  const hex = (paint.match(hexPattern) || []).filter((color) => !approvedHex.has(color.toLowerCase()));
  if (hex.length) failures.push(`${name} uses a loose hex color in className or style: ${[...new Set(hex)].join(", ")}.`);
}

if (failures.length) {
  console.error(`check:design found ${failures.length} problem(s):`);
  for (const failure of failures) console.error(`- ${failure}`);
  process.exit(1);
}

console.log("check:design passed");
