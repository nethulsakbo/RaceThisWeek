import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const androidDir = path.join(root, "android");
const isWindows = process.platform === "win32";
const gradle = isWindows ? "gradlew.bat" : "./gradlew";

const result = spawnSync(gradle, ["assembleDebug"], {
  cwd: androidDir,
  stdio: "inherit",
  shell: isWindows,
});

if (result.status !== 0) {
  process.exit(result.status ?? 1);
}

console.log("Debug APK: android/app/build/outputs/apk/debug/app-debug.apk");
