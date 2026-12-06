// require("./help.cjs")(__filename) first thing in a script: -h / --help prints its leading // comment block and exits 0, touching nothing.
module.exports = (file) => {
  if (!process.argv.slice(2).some((a) => a === "-h" || a === "--help")) return;
  const lines = require("node:fs").readFileSync(file, "utf8").split("\n");
  console.log(lines.slice(0, lines.findIndex((l) => !l.startsWith("//"))).join("\n"));
  process.exit(0);
};
