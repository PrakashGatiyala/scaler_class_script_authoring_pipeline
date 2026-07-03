import { useState } from "react";
import { BriefFormPage } from "./pages/BriefFormPage";
import { ScriptViewPage } from "./pages/ScriptViewPage";

export function App() {
  const [scriptId, setScriptId] = useState<string | null>(null);

  return (
    <div className="container">
      <header className="app-header">
        <div>
          <h1>Class Script Authoring Pipeline</h1>
          <div className="sub">
            Draft a teaching-ready class script from a structured brief —
            review, regenerate, sign off.
          </div>
        </div>
        {scriptId && (
          <button className="secondary" onClick={() => setScriptId(null)}>
            + New brief
          </button>
        )}
      </header>

      {scriptId ? (
        <ScriptViewPage scriptId={scriptId} />
      ) : (
        <BriefFormPage onGenerated={(id) => setScriptId(id)} />
      )}
    </div>
  );
}
