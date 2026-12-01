import { copyFile, cp, mkdir } from "node:fs/promises";

await cp("static", "dist", { recursive: true });
await mkdir("dist/python", { recursive: true });
await mkdir("dist/runtime", { recursive: true });
for (const name of ["demo.py", "simulator.py", "dispatch.py"]) {
  await copyFile(name, "dist/python/" + name);
}
for (const name of ["pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm", "pyodide-lock.json", "python_stdlib.zip"]) {
  await copyFile("node_modules/pyodide/" + name, "dist/runtime/" + name);
}
await copyFile("hosting/transport.js", "dist/transport.js");
await copyFile("hosting/worker.js", "dist/worker.js");
