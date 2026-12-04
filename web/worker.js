// Runs Python (Pyodide) off the main thread. Protocol: {id, type, ...} -> {id, result|error}
importScripts("https://cdn.jsdelivr.net/pyodide/v0.29.5/full/pyodide.js");

let api = null;

async function init() {
  // Start downloading our own Python files while the Pyodide runtime itself loads, and fetch
  // them all at once rather than one by one: on a slow network each request costs a round trip.
  // "no-cache": revalidate every time, so a new deploy never mixes old Python with a new page
  const sources = (async () => {
    const files = await (await fetch("py/manifest.json", { cache: "no-cache" })).json();
    return Promise.all(files.map(async (f) => [f, new Uint8Array(await (await fetch("py/" + f, { cache: "no-cache" })).arrayBuffer())]));
  })();
  sources.catch(() => {});   // reported below, when awaited
  const py = await loadPyodide({ packages: ["numpy", "pillow"] });
  for (const [f, bytes] of await sources) {
    const path = "/app/" + f;
    py.FS.mkdirTree(path.slice(0, path.lastIndexOf("/")));
    py.FS.writeFile(path, bytes);
  }
  py.runPython("import sys; sys.path.insert(0, '/app')");
  api = py.pyimport("core.api");
}

function toJs(proxy) {
  const out = proxy.toJs({ dict_converter: Object.fromEntries });
  proxy.destroy();
  return out;
}

const ready = init();

self.onmessage = async (e) => {
  const { id, type } = e.data;
  try {
    await ready;
    let result;
    if (type === "brands") {
      result = toJs(api.brands());
    } else if (type === "run") {
      const { data, brand, cx, cy, tol, board, order, clean, labels, swaps, texts, mirror, boardH } = e.data;
      result = toJs(api.run(data, brand, cx, cy, tol, board, order, clean, labels, swaps, texts, mirror, undefined, boardH));
    }
    self.postMessage({ id, result });
  } catch (err) {
    self.postMessage({ id, error: String(err) });
  }
};
