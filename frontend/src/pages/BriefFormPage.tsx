import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api, ApiError, type GenerateBody } from "../api/client";
import type { CreateBriefResponse, ValidationReport } from "../api/types";
import { BriefForm } from "../components/brief/BriefForm";
import { ConsistencyWarnings } from "../components/brief/ConsistencyWarnings";

const describe = (d: unknown) =>
  typeof d === "string" ? d : JSON.stringify(d);

function HardErrors({ detail }: { detail: unknown }) {
  const errs = (detail as ValidationReport | undefined)?.errors;
  if (Array.isArray(errs)) {
    return (
      <ul>
        {errs.map((e, i) => (
          <li key={i} className="error">
            {e}
          </li>
        ))}
      </ul>
    );
  }
  return <div className="error small mono">{describe(detail)}</div>;
}

export function BriefFormPage({
  onGenerated,
}: {
  onGenerated: (id: string) => void;
}) {
  const [created, setCreated] = useState<CreateBriefResponse | null>(null);
  const [directive, setDirective] = useState<Record<string, unknown> | null>(
    null,
  );
  const [ack, setAck] = useState(false);

  const createMut = useMutation({
    mutationFn: api.createBrief,
    onSuccess: (d) => {
      setCreated(d);
      setDirective(null);
      setAck(false);
    },
  });

  const genMut = useMutation({
    mutationFn: (v: { briefId: string; body: GenerateBody }) =>
      api.generate(v.briefId, v.body),
    onSuccess: (s) => s.id && onGenerated(s.id),
  });

  const report = created?.report;
  const hasTensions = !!report && report.tensions.length > 0;
  const blocked = hasTensions && !directive && !ack;

  function generate() {
    if (!created) return;
    const body: GenerateBody = {};
    if (directive) body.directives = [directive];
    else if (ack) body.acknowledge = true;
    genMut.mutate({ briefId: created.brief.id, body });
  }

  const createErr =
    createMut.error instanceof ApiError ? createMut.error : null;
  const genErr = genMut.error instanceof ApiError ? genMut.error : null;

  return (
    <>
      <BriefForm
        onSubmit={(b) => {
          setCreated(null);
          createMut.mutate(b);
        }}
        submitting={createMut.isPending}
      />

      {createErr && (
        <div className="panel">
          <div className="banner bad">
            Brief rejected — fix these and resubmit:
          </div>
          <HardErrors detail={createErr.detail} />
        </div>
      )}

      {created && report && (
        <>
          <ConsistencyWarnings
            report={report}
            selectedDirective={directive}
            onSelectDirective={setDirective}
            acknowledge={ack}
            onToggleAcknowledge={setAck}
          />
          <div className="panel">
            <div className="btn-row">
              <button onClick={generate} disabled={genMut.isPending || blocked}>
                {genMut.isPending ? "Generating…" : "Generate script"}
              </button>
              {genMut.isPending && (
                <span className="spinner">
                  Calling the model per segment — this can take a bit…
                </span>
              )}
              {blocked && (
                <span className="muted small">
                  Resolve a tension above or check “proceed anyway”.
                </span>
              )}
            </div>
            {genErr && (
              <div className="banner bad" style={{ marginTop: 10 }}>
                {genErr.status === 409
                  ? "Unresolved tensions — pick an option above, then generate."
                  : `Generation failed: ${describe(genErr.detail)}`}
              </div>
            )}
          </div>
        </>
      )}
    </>
  );
}
