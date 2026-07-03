import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { Segment } from "../../api/types";
import { Markdown } from "../Markdown";

const REASONS = [
  "",
  "tone",
  "inaccuracy",
  "too_shallow",
  "too_deep",
  "pacing",
  "other",
];

interface Props {
  scriptId: string;
  segment: Segment;
  reviewer: string;
  approved: boolean;
  onChanged: () => void;
}

export function SegmentCard({
  scriptId,
  segment,
  reviewer,
  approved,
  onChanged,
}: Props) {
  const sid = segment.id ?? "";
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(segment.body);
  const [reason, setReason] = useState("");
  const [showRegen, setShowRegen] = useState(false);
  const [instruction, setInstruction] = useState("");
  const [candidate, setCandidate] = useState<Segment | null>(null);
  const [diff, setDiff] = useState<string | null>(null);

  const editMut = useMutation({
    mutationFn: () =>
      api.editSegment(scriptId, sid, {
        instructor_name: reviewer,
        body: draft,
        reason: reason || null,
      }),
    onSuccess: () => {
      setEditing(false);
      onChanged();
    },
  });

  const regenMut = useMutation({
    mutationFn: () =>
      api.regenerateSegment(scriptId, sid, {
        instructor_name: reviewer,
        instruction: instruction || undefined,
      }),
    onSuccess: (cand) => {
      setCandidate(cand);
      setShowRegen(false);
    },
  });

  const acceptMut = useMutation({
    mutationFn: () => api.acceptCandidate(scriptId, candidate!.id!),
    onSuccess: () => {
      setCandidate(null);
      onChanged();
    },
  });

  const rejectMut = useMutation({
    mutationFn: () => api.rejectCandidate(scriptId, candidate!.id!),
    onSuccess: () => {
      setCandidate(null);
      onChanged();
    },
  });

  const lockMut = useMutation({
    mutationFn: () => api.lockSegment(scriptId, sid, !segment.locked),
    onSuccess: onChanged,
  });

  const rcMut = useMutation({
    mutationFn: () => api.requestChanges(scriptId, sid, reviewer),
    onSuccess: onChanged,
  });

  const diffMut = useMutation({
    mutationFn: () => api.getDiff(scriptId, sid),
    onSuccess: (d) => setDiff(d.diff || "(no textual changes)"),
  });

  const locked = !!segment.locked;
  const busy =
    editMut.isPending ||
    regenMut.isPending ||
    acceptMut.isPending ||
    rejectMut.isPending ||
    lockMut.isPending ||
    rcMut.isPending;

  return (
    <div
      className={`segment ${locked ? "locked" : ""} ${candidate ? "candidate" : ""}`}
    >
      <div className="segment-head">
        <div className="segment-title">
          {segment.title}
          {segment.role !== "agenda" && (
            <span className="muted small"> · {segment.role}</span>
          )}
        </div>
        <div className="segment-meta">
          <span className={`badge kind-${segment.kind}`}>{segment.kind}</span>
          <span className="badge">{segment.allocated_min} min</span>
          <span className="badge">v{segment.version}</span>
          {segment.status === "changes_requested" && (
            <span className="badge bad">changes requested</span>
          )}
          {locked && <span className="badge locked">locked</span>}
        </div>
      </div>

      {editing ? (
        <div>
          <textarea value={draft} onChange={(e) => setDraft(e.target.value)} />
          <div className="row" style={{ marginTop: 8 }}>
            <div className="field" style={{ maxWidth: 200 }}>
              <label>Reason (optional)</label>
              <select
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              >
                {REASONS.map((r) => (
                  <option key={r} value={r}>
                    {r || "—"}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div className="btn-row">
            <button
              className="success small"
              onClick={() => editMut.mutate()}
              disabled={busy}
            >
              Save edit
            </button>
            <button
              className="secondary small"
              onClick={() => {
                setEditing(false);
                setDraft(segment.body);
              }}
            >
              Cancel
            </button>
          </div>
        </div>
      ) : (
        <Markdown>{segment.body}</Markdown>
      )}

      {segment.code_blocks.map((cb, i) => (
        <div key={i} style={{ marginTop: 8 }}>
          <div className="small muted mono">{cb.language}</div>
          <pre className="code">{cb.code}</pre>
          {cb.walkthrough?.length > 0 && (
            <ol className="small muted">
              {cb.walkthrough.map((w, j) => (
                <li key={j}>{w}</li>
              ))}
            </ol>
          )}
        </div>
      ))}

      {segment.checkpoints.map((c, i) => (
        <div className="checkpoint" key={i}>
          <b>{c.kind}:</b> {c.prompt}
          {c.answer && <div className="muted">↳ {c.answer}</div>}
        </div>
      ))}

      {segment.rationale && (
        <div className="rationale">Why: {segment.rationale}</div>
      )}

      {candidate && (
        <div
          className="panel"
          style={{ marginTop: 10, background: "var(--panel-2)" }}
        >
          <h3>Regenerated candidate (preview)</h3>
          <Markdown>{candidate.body}</Markdown>
          <div className="btn-row" style={{ marginTop: 8 }}>
            <button
              className="success small"
              onClick={() => acceptMut.mutate()}
              disabled={busy}
            >
              Accept
            </button>
            <button
              className="danger small"
              onClick={() => rejectMut.mutate()}
              disabled={busy}
            >
              Reject
            </button>
          </div>
        </div>
      )}

      {showRegen && !candidate && (
        <div style={{ marginTop: 8 }}>
          <input
            placeholder="Optional instruction (e.g. 'more advanced', 'different analogy')"
            value={instruction}
            onChange={(e) => setInstruction(e.target.value)}
          />
          <div className="btn-row" style={{ marginTop: 6 }}>
            <button
              className="small"
              onClick={() => regenMut.mutate()}
              disabled={busy}
            >
              {regenMut.isPending ? "Regenerating…" : "Run regeneration"}
            </button>
            <button
              className="secondary small"
              onClick={() => setShowRegen(false)}
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {diff !== null && (
        <pre className="diff" style={{ marginTop: 8 }}>
          {diff}
        </pre>
      )}

      {!approved && !editing && !candidate && (
        <div className="btn-row" style={{ marginTop: 10 }}>
          <button
            className="secondary small"
            onClick={() => {
              setDraft(segment.body);
              setEditing(true);
            }}
          >
            Edit
          </button>
          <button
            className="secondary small"
            onClick={() => setShowRegen((v) => !v)}
            disabled={locked}
            title={locked ? "Unlock to regenerate" : ""}
          >
            Regenerate
          </button>
          <button
            className="ghost small"
            onClick={() => lockMut.mutate()}
            disabled={busy}
          >
            {locked ? "Unlock" : "Lock"}
          </button>
          <button
            className="ghost small"
            onClick={() => rcMut.mutate()}
            disabled={busy}
          >
            Request changes
          </button>
          {segment.version > 1 && (
            <button
              className="ghost small"
              onClick={() => (diff === null ? diffMut.mutate() : setDiff(null))}
            >
              {diff === null ? "Show diff" : "Hide diff"}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
