// Reads {"version":"1.1"|"1.2","items":[...]} on stdin, prints the reading
// of each plain scalar by the JavaScript `yaml` package (eemeli/yaml).
const YAML = require(process.env.YAML_JS || "yaml");
const input = JSON.parse(require("fs").readFileSync(0, "utf8"));
function conv(v) {
  if (v === null) return { t: "null" };
  if (typeof v === "boolean") return { t: "bool", v };
  if (typeof v === "bigint") return { t: "int", v: v.toString() };
  if (typeof v === "number") return { t: "float", v: Number.isNaN(v) ? "nan" : String(v) };
  if (typeof v === "string") return { t: "str", v };
  if (v instanceof Date) return { t: "timestamp" };
  return { t: "other", v: String(v) };
}
function load(s) {
  const d = YAML.parseDocument("- " + s + "\n", { version: input.version, intAsBigInt: true });
  if (d.errors.length) return { t: "error" };
  const js = d.toJS();
  if (!Array.isArray(js) || js.length !== 1) return { t: "error" };
  return conv(js[0]);
}
console.log(JSON.stringify(input.items.map(load)));
