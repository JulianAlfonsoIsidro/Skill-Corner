// Copies ../exports to public/exports so the static app can fetch it.
// Missing exports are not an error: the app shows an empty state.
import { cpSync, existsSync, rmSync, mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const src = resolve(here, "../../exports");
const dst = resolve(here, "../public/exports");

rmSync(dst, { recursive: true, force: true });
if (existsSync(src)) {
  mkdirSync(dst, { recursive: true });
  cpSync(src, dst, { recursive: true });
  console.log(`synced ${src} -> ${dst}`);
} else {
  console.warn(`exports/ not found at ${src}; run "python -m src.pipeline"`);
}
