import type { Language, ProblemDetail } from "../types/api";

const COMMENT_PREFIX: Record<Language, string> = {
  python: "#",
  c: "//",
  rust: "//",
  java: "//",
};

function isCommentOnly(code: string, lang: Language): boolean {
  const prefix = COMMENT_PREFIX[lang];
  const lines = code
    .split("\n")
    .map((l) => l.trim())
    .filter((l) => l.length > 0);
  if (lines.length === 0) return false;
  return lines.every((l) => l.startsWith(prefix));
}

function extractDriverSignature(starterCode: string, lang: Language): string | null {
  const lines = starterCode.split("\n").map((l) => l.trim());
  if (lang === "python") {
    const defLine = lines.find((l) => l.startsWith("def ") || l.startsWith("class "));
    return defLine ? defLine.replace(/:$/, "") : null;
  }
  if (lang === "rust") {
    const fnLine = lines.find((l) => /^(pub\s+)?fn\s+/.test(l));
    return fnLine ? fnLine.replace(/\{.*$/, "").trim() : null;
  }
  if (lang === "java") {
    const clsLine = lines.find((l) => /^(public\s+)?class\s+/.test(l));
    const methodLine = lines.find((l) =>
      /^(public|private|protected|static)\s+[\w<>[\],\s]+\s+\w+\s*\(/.test(l)
    );
    if (clsLine && methodLine) {
      const cls = clsLine.replace(/\{.*$/, "").trim();
      const method = methodLine.replace(/\{.*$/, "").trim();
      return `${cls} { ${method} }`;
    }
    return methodLine ? methodLine.replace(/\{.*$/, "").trim() : null;
  }
  if (lang === "c") {
    const fnLine = lines.find(
      (l) =>
        !l.startsWith("#") &&
        !l.startsWith("//") &&
        !l.startsWith("/*") &&
        /\w+\s*\([^)]*\)\s*\{?$/.test(l) &&
        !l.startsWith("if") &&
        !l.startsWith("while") &&
        !l.startsWith("for")
    );
    return fnLine ? fnLine.replace(/\{.*$/, "").trim() : null;
  }
  return null;
}

/**
 * Returns the clean comment-only initial editor note for a problem & language.
 * Never pre-fills boilerplate code; only surfaces essential notes (I/O format,
 * Java `public class Main` requirement, or driver-mode function signature).
 */
export function getDefaultEditorNote(problem: ProblemDetail, language: Language): string {
  const starter = problem.templates[language]?.starter_code ?? "";
  if (starter && isCommentOnly(starter, language)) {
    return starter.endsWith("\n") ? starter : `${starter}\n`;
  }

  const prefix = COMMENT_PREFIX[language];
  const isDriver = problem.io_mode === "driver" || Boolean(problem.templates[language]?.has_driver);

  if (isDriver) {
    const sig = starter ? extractDriverSignature(starter, language) : null;
    if (sig) {
      return `${prefix} Driver mode (I/O handled automatically) — implement: ${sig}\n`;
    }
    return `${prefix} Driver mode — implement the required function/class (I/O handled automatically).\n`;
  }

  if (language === "java") {
    return `${prefix} Read input from stdin and print output to stdout. Public class must be named Main.\n`;
  }
  return `${prefix} Read input from stdin and print output to stdout.\n`;
}
