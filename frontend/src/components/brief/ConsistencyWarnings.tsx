import type { ValidationReport } from "../../api/types";

interface Props {
  report: ValidationReport;
  selectedDirective: Record<string, unknown> | null;
  onSelectDirective: (d: Record<string, unknown> | null) => void;
  acknowledge: boolean;
  onToggleAcknowledge: (v: boolean) => void;
}

const same = (a: unknown, b: unknown) =>
  JSON.stringify(a) === JSON.stringify(b);

export function ConsistencyWarnings({
  report,
  selectedDirective,
  onSelectDirective,
  acknowledge,
  onToggleAcknowledge,
}: Props) {
  const { computed, assumptions, tensions } = report;
  return (
    <div className="panel">
      <h2>Validation</h2>
      <div className={computed.feasible ? "banner ok" : "banner warn"}>
        {computed.feasible ? "Feasible" : "Tight fit"} — needs ≈{" "}
        <b>{computed.required_min} min</b>, you allotted{" "}
        <b>{computed.duration} min</b>.
      </div>

      {assumptions.length > 0 && (
        <div>
          <h3>Assumptions applied</h3>
          {assumptions.map((a, i) => (
            <div className="assumption" key={i}>
              • {a.message}
            </div>
          ))}
        </div>
      )}

      {tensions.length > 0 && (
        <div>
          <h3>Tensions — pick a resolution</h3>
          {tensions.map((t) => (
            <div className={`tension ${t.severity}`} key={t.id}>
              <div>{t.message}</div>
              <div className="btn-row" style={{ marginTop: 8 }}>
                {t.options.map((o, i) => (
                  <button
                    key={i}
                    className={
                      same(o.directive, selectedDirective) ? "" : "secondary"
                    }
                    title={o.description}
                    onClick={() =>
                      onSelectDirective(
                        same(o.directive, selectedDirective)
                          ? null
                          : o.directive,
                      )
                    }
                  >
                    {o.label}
                  </button>
                ))}
              </div>
            </div>
          ))}
          {!selectedDirective && (
            <label
              className="small"
              style={{
                marginTop: 8,
                display: "flex",
                gap: 8,
                alignItems: "center",
              }}
            >
              <input
                type="checkbox"
                style={{ width: "auto" }}
                checked={acknowledge}
                onChange={(e) => onToggleAcknowledge(e.target.checked)}
              />
              Proceed anyway with a safe default (compress to fit) — the draft
              will be annotated.
            </label>
          )}
        </div>
      )}
    </div>
  );
}
