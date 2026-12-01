importScripts("/runtime/pyodide.js");

async function initialize() {
  const py = await loadPyodide({ indexURL: new URL("/runtime/", self.location.href).href });
  const response = await fetch("/backend.zip");
  if (!response.ok) throw new Error("Could not load the simulation backend.");
  py.unpackArchive(await response.arrayBuffer(), "zip");
  py.runPython("import json\nfrom backend.dispatch import run_demo");
  return py;
}

let runtime;
self.onmessage = async ({ data }) => {
  try {
    runtime ??= initialize().catch(error => {
      runtime = undefined;
      throw error;
    });
    const py = await runtime;
    py.globals.set("request_json", JSON.stringify(data));
    const result = py.runPython("json.dumps(run_demo(json.loads(request_json)), allow_nan=False)");
    self.postMessage({ run: JSON.parse(result) });
  } catch (error) {
    self.postMessage({ error: error.message || String(error) });
  }
};
