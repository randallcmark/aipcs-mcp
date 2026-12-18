import { spawn } from "node:child_process";
import { basename, dirname, isAbsolute, join } from "node:path";
import { fileURLToPath } from "node:url";

export function resolveDataRoot(pluginRoot, explicitRoot) {
  const extensionsDir = dirname(pluginRoot);
  if (explicitRoot !== undefined) {
    if (isAbsolute(explicitRoot)) return explicitRoot;
    throw new Error("Explicit AIPCS SQLite data root must be absolute.");
  }
  if (basename(extensionsDir) !== "extensions" || basename(pluginRoot) !== "aipcs-openclaw") {
    throw new Error("AIPCS needs a managed OpenClaw install or an explicit absolute SQLite data root.");
  }
  return join(dirname(extensionsDir), "aipcs-openclaw");
}

export function launch(pluginRoot, explicitRoot) {
  const dataRoot = resolveDataRoot(pluginRoot, explicitRoot);
  const server = spawn("uvx", [
    "--python", "3.14", "aipcs@0.2.6", "serve", "--profile", "sqlite",
    "--principal-id", "openclaw-agent", "--sqlite-data-root", dataRoot,
  ], { stdio: "inherit", shell: false });

  const handlers = new Map(["SIGINT", "SIGTERM"].map(signal => [signal, () => server.kill(signal)]));
  const removeHandlers = () => {
    for (const [signal, handler] of handlers) process.removeListener(signal, handler);
  };
  for (const [signal, handler] of handlers) process.once(signal, handler);

  server.once("error", error => {
    removeHandlers();
    console.error("Could not start AIPCS; install uv and ensure uvx is on the gateway PATH:", error.message);
    process.exitCode = 1;
  });
  server.once("exit", code => {
    removeHandlers();
    process.exitCode = code ?? 1;
  });
}

if (import.meta.main) {
  try {
    launch(dirname(fileURLToPath(import.meta.url)), process.argv[2]);
  } catch (error) {
    console.error(error.message);
    process.exitCode = 2;
  }
}
