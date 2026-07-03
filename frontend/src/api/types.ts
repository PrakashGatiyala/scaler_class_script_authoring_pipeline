// Types mirroring the backend Pydantic schemas.

export interface AgendaItem {
  id: string;
  title: string;
  time_hint_min?: number | null;
  content_code_pref?: string | null;
}

export interface BriefIn {
  topic: string;
  agenda: AgendaItem[];
  beginner_pct: number;
  advanced_pct: number;
  duration_min: number;
  content_pct: number;
  code_pct: number;
  prior_topics?: string[] | null;
  instructor_name: string;
}

export interface BriefOut extends BriefIn {
  id: string;
}

export interface ResolutionOption {
  label: string;
  description: string;
  directive: Record<string, unknown>;
}

export interface Tension {
  id: string;
  severity: string;
  message: string;
  options: ResolutionOption[];
}

export interface ValidationReport {
  ok: boolean;
  errors: string[];
  tensions: Tension[];
  assumptions: { message: string }[];
  computed: {
    required_min: number;
    usable_min: number;
    duration: number;
    feasible: boolean;
  };
}

export interface CreateBriefResponse {
  brief: BriefOut;
  report: ValidationReport;
}

export interface CodeBlock {
  language: string;
  code: string;
  walkthrough: string[];
}

export interface Checkpoint {
  kind: string;
  prompt: string;
  answer?: string | null;
}

export interface Segment {
  id?: string | null;
  order_index: number;
  agenda_item_id?: string | null;
  role: string;
  title: string;
  kind: string;
  allocated_min: number;
  word_budget: number;
  body: string;
  code_blocks: CodeBlock[];
  checkpoints: Checkpoint[];
  transition_out: string;
  rationale: string;
  concepts_introduced: string[];
  concepts_assumed: string[];
  version: number;
  status: string;
  locked?: boolean;
}

export interface StructuralReport {
  all_pass: boolean;
  checks: Record<string, { pass?: boolean; [k: string]: unknown }>;
}

export interface Script {
  id?: string | null;
  brief_id: string;
  status: string;
  version: number;
  model: string;
  prompt_version: string;
  opening: string;
  closing: string;
  segments: Segment[];
  annotations: string[];
  structural_report?: StructuralReport | null;
}

export interface Approval {
  id: string;
  script_id: string;
  approved_version: number;
  content_hash: string;
  instructor_id: string;
  comment?: string | null;
  approved_at: string;
}

export interface SegmentDiff {
  segment_id: string;
  order_index: number;
  from_version: number;
  to_version: number;
  before: string;
  after: string;
  diff: string;
  source: string;
}
