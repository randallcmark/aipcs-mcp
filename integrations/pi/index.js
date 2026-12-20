import { resolve } from "node:path";
import { getAgentDir } from "@earendil-works/pi-coding-agent";

export default function aipcs(pi) {
  if (typeof pi.registerMcpServer !== "function") {
    throw new Error("AIPCS requires Pi with native MCP registration. Update Pi and reload.");
  }
  pi.registerMcpServer("aipcs", {
    description: "Recall and revise structured project memory across sessions, including decision history.",
    command: "uvx",
    args: [
      "--python", "3.14", "aipcs@0.2.6", "serve", "--profile", "sqlite",
      "--principal-id", "pi-agent", "--sqlite-data-root", resolve(getAgentDir(), "aipcs"),
    ],
  });
}
