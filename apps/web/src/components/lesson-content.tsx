/**
 * Affichage du contenu d'une leçon (Markdown simple : titres ##, listes -, paragraphes, **gras**, *italique*,
 * `code`). Rendu en éléments React uniquement : aucun HTML injecté, pas de faille XSS possible (règle 9).
 */
import type { ReactNode } from "react";

export function inline(text: string): ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g).filter(Boolean);
  return parts.map((part, i) => {
    if (part.startsWith("**")) return <strong key={i}>{part.slice(2, -2)}</strong>;
    if (part.startsWith("`")) {
      return (
        <code key={i} className="rounded bg-background px-1 font-mono text-[0.9em]">
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith("*")) return <em key={i}>{part.slice(1, -1)}</em>;
    return part;
  });
}

export function LessonContent({ source }: { source: string }) {
  const blocks: ReactNode[] = [];
  let list: string[] = [];
  let paragraph: string[] = [];

  const flush = () => {
    if (paragraph.length) {
      blocks.push(
        <p key={blocks.length} className="mt-3 leading-relaxed">
          {inline(paragraph.join(" "))}
        </p>,
      );
      paragraph = [];
    }
    if (list.length) {
      blocks.push(
        <ul key={blocks.length} className="mt-3 list-disc space-y-1 pl-5">
          {list.map((item, i) => (
            <li key={i}>{inline(item)}</li>
          ))}
        </ul>,
      );
      list = [];
    }
  };

  for (const raw of source.split("\n")) {
    const line = raw.trim();
    if (line.startsWith("## ")) {
      flush();
      blocks.push(
        <h2 key={blocks.length} className="mt-6 text-lg font-semibold">
          {line.slice(3)}
        </h2>,
      );
    } else if (line.startsWith("- ")) {
      if (paragraph.length) flush();
      list.push(line.slice(2));
    } else if (line === "") {
      flush();
    } else if (list.length && raw.startsWith("  ")) {
      list[list.length - 1] += ` ${line}`; // suite d'un élément de liste
    } else {
      if (list.length) flush();
      paragraph.push(line);
    }
  }
  flush();
  return <div className="text-sm">{blocks}</div>;
}
