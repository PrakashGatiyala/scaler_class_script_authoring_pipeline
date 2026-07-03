import { useState } from "react";
import type { AgendaItem, BriefIn } from "../../api/types";

interface Props {
  onSubmit: (brief: BriefIn) => void;
  submitting: boolean;
}

let counter = 0;
const newItem = (title = ""): AgendaItem => ({ id: `a${counter++}`, title });

const DEFAULT_AGENDA: AgendaItem[] = [
  newItem("Why indexes matter"),
  newItem("B-Tree indexes"),
  newItem("Reading EXPLAIN plans"),
  newItem("Common indexing pitfalls"),
];

export function BriefForm({ onSubmit, submitting }: Props) {
  const [instructor, setInstructor] = useState("Ada L.");
  const [topic, setTopic] = useState("Indexing in PostgreSQL");
  const [agenda, setAgenda] = useState<AgendaItem[]>(DEFAULT_AGENDA);
  const [beginner, setBeginner] = useState(70);
  const [advanced, setAdvanced] = useState(30);
  const [duration, setDuration] = useState(90);
  const [content, setContent] = useState(60);
  const [code, setCode] = useState(40);
  const [prior, setPrior] = useState("Basic SQL SELECT");

  const splitSum = beginner + advanced;
  const ratioSum = content + code;

  function updateItem(id: string, patch: Partial<AgendaItem>) {
    setAgenda((a) => a.map((it) => (it.id === id ? { ...it, ...patch } : it)));
  }

  function submit() {
    const priorTopics = prior
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    onSubmit({
      topic,
      agenda: agenda.map((it) => ({
        id: it.id,
        title: it.title,
        time_hint_min: it.time_hint_min || null,
        content_code_pref: it.content_code_pref || null,
      })),
      beginner_pct: beginner,
      advanced_pct: advanced,
      duration_min: duration,
      content_pct: content,
      code_pct: code,
      prior_topics: priorTopics.length ? priorTopics : null,
      instructor_name: instructor,
    });
  }

  return (
    <div className="panel">
      <h2>Instructor brief</h2>

      <div className="row">
        <div className="field">
          <label>Your name</label>
          <input
            value={instructor}
            onChange={(e) => setInstructor(e.target.value)}
          />
        </div>
        <div className="field" style={{ flex: 2 }}>
          <label>Class topic</label>
          <input value={topic} onChange={(e) => setTopic(e.target.value)} />
        </div>
      </div>

      <div className="field">
        <label>Agenda (ordered)</label>
        {agenda.map((it, i) => (
          <div className="agenda-item" key={it.id}>
            <span className="muted mono small">{i + 1}.</span>
            <input
              className="title"
              placeholder="Agenda item"
              value={it.title}
              onChange={(e) => updateItem(it.id, { title: e.target.value })}
            />
            <input
              className="hint"
              type="number"
              placeholder="min"
              title="Optional per-item time hint (minutes)"
              value={it.time_hint_min ?? ""}
              onChange={(e) =>
                updateItem(it.id, {
                  time_hint_min: e.target.value ? Number(e.target.value) : null,
                })
              }
            />
            <select
              value={it.content_code_pref ?? ""}
              title="Optional per-item content/code preference"
              onChange={(e) =>
                updateItem(it.id, { content_code_pref: e.target.value || null })
              }
            >
              <option value="">auto</option>
              <option value="content">content</option>
              <option value="code">code</option>
              <option value="mixed">mixed</option>
            </select>
            <button
              className="ghost small"
              onClick={() => setAgenda((a) => a.filter((x) => x.id !== it.id))}
            >
              ✕
            </button>
          </div>
        ))}
        <button
          className="secondary small"
          onClick={() => setAgenda((a) => [...a, newItem()])}
        >
          + Add item
        </button>
      </div>

      <div className="row">
        <div className="field">
          <label>Beginner %</label>
          <input
            type="number"
            value={beginner}
            onChange={(e) => setBeginner(Number(e.target.value))}
          />
        </div>
        <div className="field">
          <label>Advanced %</label>
          <input
            type="number"
            value={advanced}
            onChange={(e) => setAdvanced(Number(e.target.value))}
          />
        </div>
        <div className="field">
          <label>Split sum</label>
          <div className={splitSum === 100 ? "badge ok" : "badge bad"}>
            {splitSum} / 100
          </div>
        </div>
      </div>

      <div className="row">
        <div className="field">
          <label>Content %</label>
          <input
            type="number"
            value={content}
            onChange={(e) => setContent(Number(e.target.value))}
          />
        </div>
        <div className="field">
          <label>Code %</label>
          <input
            type="number"
            value={code}
            onChange={(e) => setCode(Number(e.target.value))}
          />
        </div>
        <div className="field">
          <label>Ratio sum</label>
          <div className={ratioSum === 100 ? "badge ok" : "badge bad"}>
            {ratioSum} / 100
          </div>
        </div>
      </div>

      <div className="row">
        <div className="field">
          <label>Duration (minutes)</label>
          <input
            type="number"
            value={duration}
            onChange={(e) => setDuration(Number(e.target.value))}
          />
        </div>
        <div className="field" style={{ flex: 2 }}>
          <label>Already-covered topics (comma-separated, optional)</label>
          <input value={prior} onChange={(e) => setPrior(e.target.value)} />
        </div>
      </div>

      <div className="btn-row">
        <button onClick={submit} disabled={submitting}>
          {submitting ? "Validating…" : "Validate & save brief"}
        </button>
      </div>
    </div>
  );
}
