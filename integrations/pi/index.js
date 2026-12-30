import { resolve } from "node:path";
import { getAgentDir } from "@earendil-works/pi-coding-agent";

export default function aipcs(pi) {
  if (typeof pi.registerMcpServer !== "function") {
    throw new Error("AIPCS requires Pi with native MCP registration. Update Pi and reload.");
  }
  pi.registerMcpServer("aipcs", {
    description: "Local memory for Pi. Your agent can recall past decisions, revise them and check what changed.",
    command: "uvx",
    args: [
      "--python", "3.14", "aipcs@0.2.8", "serve", "--profile", "sqlite",
      "--principal-id", "pi-agent", "--sqlite-data-root", resolve(getAgentDir(), "aipcs"),
    ],
  });
}
