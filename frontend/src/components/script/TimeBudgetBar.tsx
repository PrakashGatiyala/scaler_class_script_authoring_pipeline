import type { Segment } from "../../api/types";

const KIND_COLOR: Record<string, string> = {
  content: "#0284c7",
  code: "#4f46e5",
  mixed: "#7c3aed",
};

export function TimeBudgetBar({
  segments,
  duration,
}: {
  segments: Segment[];
  duration: number;
}) {
  const total = segments.reduce((s, x) => s + x.allocated_min, 0);
  return (
    <div>
      <div className="time-bar">
        {segments.map((s, i) => (
          <div
            key={i}
            className="seg"
            title={`${s.title} — ${s.allocated_min} min`}
            style={{
              width: `${(s.allocated_min / Math.max(total, 1)) * 100}%`,
              background: KIND_COLOR[s.kind] ?? "#64748b",
            }}
          />
        ))}
      </div>
      <div className="small muted" style={{ marginTop: 6 }}>
        Time budget:{" "}
        <b className={total === duration ? "" : "error"}>{total} min</b> /{" "}
        {duration} min requested
      </div>
    </div>
  );
}
