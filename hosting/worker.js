importScripts("/runtime/pyodide.js");

async function initialize() {
  const py = await loadPyodide({ indexURL: new URL("/runtime/", self.location.href).href });
  await Promise.all(["demo.py", "simulator.py", "dispatch.py"].map(async name => {
    const response = await fetch("/python/" + name);
    if (!response.ok) throw new Error("Could not load " + name);
    py.FS.writeFile(name, await response.text());
  }));
  py.runPython("import json\nfrom dispatch import run_demo");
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
