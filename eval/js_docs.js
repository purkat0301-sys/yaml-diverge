// Reads {"version","docs":[text,...]} on stdin; prints, for each text, the
// normalised data of every document in it, as read by the JS `yaml` package.
// Merge keys are applied only when the input has "merge": true.
const YAML = require("yaml");
const input = JSON.parse(require("fs").readFileSync(0, "utf8"));
function norm(v) {
  if (v === null || v === undefined) return ["n"];
  if (typeof v === "boolean") return ["b", v];
  if (typeof v === "bigint") return ["i", v.toString()];
  if (typeof v === "number") return ["f", String(v)];
  if (typeof v === "string") return ["s", v];
  if (v instanceof Date) return ["t"];
  if (v instanceof Uint8Array) return ["y"];
  if (Array.isArray(v)) return ["l", v.map(norm)];
  if (v instanceof Map) return ["m", [...v.entries()].map(([k, x]) => [norm(k), norm(x)])];
  if (v instanceof Set) return ["m", [...v.values()].map((k) => [norm(k), ["n"]])];
  return ["o", String(v)];
}
const out = input.docs.map((text) => {
  try {
    const docs = YAML.parseAllDocuments(text, { version: input.version, intAsBigInt: true, merge: !!input.merge });
    if (docs.some((d) => d.errors.length)) return { error: docs.flatMap((d) => d.errors).map((e) => e.code)[0] };
    return { docs: docs.map((d) => norm(d.toJS({ mapAsMap: true }))) };
  } catch (e) {
    return { error: String(e).slice(0, 60) };
  }
});
console.log(JSON.stringify(out));
