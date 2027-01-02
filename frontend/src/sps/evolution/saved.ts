import { run } from "./composition";
import { operations } from "./text";
export type Skill = { name: string; versions: string[][] };
export const key = "mia.compositions";
export function load(): Skill[] {
  const skills: Skill[] = JSON.parse(localStorage.getItem(key) ?? "[]");
  if (
    !Array.isArray(skills) ||
    skills.some(
      (s) =>
        typeof s.name !== "string" ||
        !Array.isArray(s.versions) ||
        !s.versions.length,
    )
  )
    throw Error("Invalid skills");
  for (const skill of skills)
    for (const steps of skill.versions) {
      if (!Array.isArray(steps)) throw Error("Invalid steps");
      run(operations, steps, "");
    }
  return skills;
}
