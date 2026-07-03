import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "../api/client";
import { SegmentCard } from "../components/script/SegmentCard";
import { TimeBudgetBar } from "../components/script/TimeBudgetBar";
import {
  RatioBadge,
  StructuralBanner,
} from "../components/script/StructuralBanner";

export function ScriptViewPage({ scriptId }: { scriptId: string }) {
  const qc = useQueryClient();
  const [reviewer, setReviewer] = useState("Ada L.");
  const [comment, setComment] = useState("");

  const {
    data: script,
    isLoading,
    error,
  } = useQuery({
    queryKey: ["script", scriptId],
    queryFn: () => api.getScript(scriptId),
  });
  const refresh = () =>
    qc.invalidateQueries({ queryKey: ["script", scriptId] });

  const approveMut = useMutation({
    mutationFn: () =>
      api.approve(scriptId, {
        instructor_name: reviewer,
        comment: comment || undefined,
      }),
    onSuccess: refresh,
  });
  const bulkMut = useMutation({
    mutationFn: () =>
      api.regenerateAll(scriptId, { instructor_name: reviewer }),
    onSuccess: refresh,
  });

  if (isLoading) return <div className="panel">Loading script…</div>;
  if (error || !script)
    return <div className="panel error">Failed to load script.</div>;

  const approved = script.status === "approved";
  const timing = script.structural_report?.checks?.timing as
    | { duration_min?: number }
    | undefined;
  const requested =
    timing?.duration_min ??
    script.segments.reduce((s, x) => s + x.allocated_min, 0);

  return (
    <>
      <div className="panel">
        <div className="row">
          <div className="field">
            <label>Reviewer name</label>
            <input
              value={reviewer}
              onChange={(e) => setReviewer(e.target.value)}
            />
          </div>
          <div className="field" style={{ flex: 2 }}>
            <label>Script</label>
            <div className="btn-row">
              <span className={`badge ${approved ? "ok" : ""}`}>
                {script.status}
              </span>
              <span className="badge">v{script.version}</span>
              <span className="badge mono">{script.model}</span>
              <RatioBadge segments={script.segments} />
            </div>
          </div>
        </div>

        {script.annotations.length > 0 && (
          <div className="banner warn">
            {script.annotations.map((a, i) => (
              <div key={i}>⚠ {a}</div>
            ))}
          </div>
        )}

        <StructuralBanner report={script.structural_report} />
        <TimeBudgetBar segments={script.segments} duration={requested} />
      </div>

      {approved && (
        <div className="banner ok">
          This script is approved and frozen — in-place editing is disabled.
        </div>
      )}

      {script.segments.map((seg) => (
        <SegmentCard
          key={seg.id ?? seg.order_index}
          scriptId={scriptId}
          segment={seg}
          reviewer={reviewer}
          approved={approved}
          onChanged={refresh}
        />
      ))}

      {approveMut.error instanceof ApiError && (
        <div className="banner bad">
          {approveMut.error.status === 409
            ? "Resolve segments marked “changes requested” before approving."
            : "Approve failed."}
        </div>
      )}

      <div className="sticky-bar">
        <button
          className="secondary"
          onClick={() => bulkMut.mutate()}
          disabled={approved || bulkMut.isPending}
          title="Regenerates every unlocked segment; locked segments are preserved"
        >
          {bulkMut.isPending ? "Regenerating all…" : "Regenerate whole script"}
        </button>
        <div className="btn-row">
          {!approved && (
            <input
              placeholder="Approval comment (optional)"
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              style={{ width: 220 }}
            />
          )}
          <button
            className="success"
            onClick={() => approveMut.mutate()}
            disabled={approved || approveMut.isPending}
          >
            {approved ? "Approved ✓" : "Approve & sign off"}
          </button>
        </div>
      </div>
    </>
  );
}
