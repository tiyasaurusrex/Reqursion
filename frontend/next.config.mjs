import { fileURLToPath } from "node:url";
const config = { output: "standalone", outputFileTracingRoot: fileURLToPath(new URL(".", import.meta.url)) };
export default config;
