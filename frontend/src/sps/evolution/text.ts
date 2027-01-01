export const operations = {
  Slug: (input: string) =>
    input
      .trim()
      .toLowerCase()
      .replace(/[^\p{L}\p{N}]+/gu, "-")
      .replace(/^-|-$/g, ""),
  Uppercase: (input: string) => input.toUpperCase(),
  "Normalize spaces": (input: string) => input.trim().replace(/\s+/g, " "),
  Lowercase: (input: string) => input.toLowerCase(),
  "Trim lines": (input: string) =>
    input
      .split("\n")
      .map((line) => line.trim())
      .join("\n"),
  "Unique lines": (input: string) =>
    Array.from(new Set(input.split("\n"))).join("\n"),
  "Sort lines": (input: string) => input.split("\n").sort().join("\n"),
  "Remove blank lines": (input: string) =>
    input
      .split("\n")
      .filter((line) => line.trim())
      .join("\n"),
};
