// The dashboard serializes run requests. Keep Python warm between road closures.
let engine;
function requestRun(payload) {
  engine ??= new Worker("/worker.js");
  return new Promise((resolve, reject) => {
    engine.onmessage = ({ data }) => {
      if (data.error) reject(new Error(data.error));
      else resolve(data.run);
    };
    engine.onerror = event => {
      engine.terminate();
      engine = null;
      reject(new Error(event.message || "The simulation runtime could not start."));
    };
    engine.postMessage(payload);
  });
}
