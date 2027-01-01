// Bounded breadth-first synthesis over trusted, deterministic string operations.
export type Example = { input: string; expected: string };
export type Registry = Readonly<Record<string, (text: string) => string>>;
const maxSteps = 4;
export function run(registry: Registry, steps: string[], text: string) {
  if (!steps.length || steps.length > maxSteps)
    throw Error("Invalid skill length");
  for (const step of steps) {
    if (!Object.hasOwn(registry, step)) throw Error("Unknown operation");
    text = registry[step](text);
    if (text.length > 65536) throw Error("Result too large");
  }
  return text;
}
export function compose(registry: Registry, examples: Example[]): string[] {
  if (
    examples.length < 2 ||
    examples.length > 5 ||
    new Set(examples.map((e) => e.input)).size !== examples.length ||
    examples.some(
      (e) =>
        !e.input ||
        !e.expected ||
        e.input.length > 256 ||
        e.expected.length > 256,
    )
  )
    throw Error("Use two to five different inputs and fill in every result.");
  const values = examples.map((e) => e.input);
  const seen = new Set([JSON.stringify(values)]);
  const queue = [{ steps: [] as string[], values }];
  for (const state of queue) {
    for (const name of Object.keys(registry)) {
      const steps = [...state.steps, name];
      const next = state.values.map((value) => run(registry, [name], value));
      if (next.every((value, i) => value === examples[i].expected))
        return steps;
      const key = JSON.stringify(next);
      if (steps.length < maxSteps && !seen.has(key)) {
        if (seen.size >= 512)
          throw Error("Search limit reached. Try simpler examples.");
        seen.add(key);
        queue.push({ steps, values: next });
      }
    }
  }
  throw Error("No matching combination in four steps. Check the examples.");
}
