import type { Segment, StructuralReport } from "../../api/types";

export function RatioBadge({ segments }: { segments: Segment[] }) {
  const total = segments.reduce((s, x) => s + x.allocated_min, 0) || 1;
  const code = segments
    .filter((s) => s.kind === "code" || s.kind === "mixed")
    .reduce((s, x) => s + x.allocated_min, 0);
  const pct = Math.round((code / total) * 100);
  return (
    <span className="badge">
      code {pct}% / content {100 - pct}%
    </span>
  );
}

export function StructuralBanner({
  report,
}: {
  report?: StructuralReport | null;
}) {
  if (!report) return null;
  const checks = report.checks || {};
  return (
    <div className={report.all_pass ? "banner ok" : "banner bad"}>
      <b>Faithfulness self-check: {report.all_pass ? "PASS" : "ISSUES"}</b>
      <div className="btn-row" style={{ marginTop: 6 }}>
        {Object.entries(checks).map(([k, v]) => (
          <span key={k} className={`badge ${v.pass ? "ok" : "bad"}`}>
            {k}: {v.pass ? "✓" : "✗"}
          </span>
        ))}
      </div>
    </div>
  );
}
