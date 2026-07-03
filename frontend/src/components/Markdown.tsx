import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

// Defensive: earlier generations could store a whole JSON response as the body when the model's
// JSON failed to parse. Salvage the real body text so it always displays properly.
function cleanBody(raw: string): string {
  const body = raw ?? "";
  const trimmed = body.trim();
  const looksLikeJsonBlob =
    (trimmed.startsWith("```json") || trimmed.startsWith("{")) &&
    trimmed.includes('"body"');
  if (looksLikeJsonBlob) {
    const m = trimmed.match(/"body"\s*:\s*"((?:[^"\\]|\\.)*)"/s);
    if (m) {
      try {
        return JSON.parse('"' + m[1] + '"');
      } catch {
        return m[1]
          .replace(/\\n/g, "\n")
          .replace(/\\"/g, '"')
          .replace(/\\t/g, "\t");
      }
    }
  }
  return body;
}

export function Markdown({ children }: { children: string }) {
  return (
    <div className="md">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>
        {cleanBody(children)}
      </ReactMarkdown>
    </div>
  );
}
