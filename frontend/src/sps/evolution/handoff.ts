export type Item = {
  id?: string;
  title: string;
  done: boolean;
  due?: string;
  until?: number;
  silent?: boolean;
};
export type Target = "Tasks" | "Notes" | "Draft";
export function plan(text: string, target: Target, existing: Item[]) {
  if (!text.trim()) throw Error("Nothing to transfer.");
  if (target === "Draft") return [text];
  const parts =
    target === "Tasks"
      ? text
          .split(/\r?\n/)
          .map((s) => s.trim())
          .filter(Boolean)
      : [text.trim()];
  if (target === "Tasks" && parts.some((s) => s.length > 500))
    throw Error("Keep each task within 500 characters.");
  const seen = new Set(
    existing.filter((item) => !item.done).map((item) => item.title.trim()),
  );
  const additions = [...new Set(parts)].filter((s) => !seen.has(s));
  if (!additions.length) throw Error("Already saved.");
  if (additions.length > 100)
    throw Error("Transfer up to 100 new tasks at a time.");
  return additions;
}
