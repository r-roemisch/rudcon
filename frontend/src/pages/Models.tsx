import { type FormEvent, useState } from "react";
import { Link } from "react-router";

import { ApiError, asApiError } from "../api";
import { ErrorNotice } from "../components/ErrorNotice";
import { ReloadFailed } from "../components/ReloadFailed";
import { CouncilSeats } from "../components/CouncilSeats";
import { ThumbsByModel } from "../components/ThumbsByModel";
import { ScreenTitle } from "../components/ScreenTitle";
import {
  changeCap,
  changeTask,
  checkModels,
  defaultEffortLabel,
  type Effort,
  EFFORT_LABELS,
  KIND_LABELS,
  type ModelEntry,
  type ModelsPageData,
  getModelsPage,
  priceLabel,
  type Spending,
  type TaskRow,
  thinkingLabel,
  usd,
} from "../models";
import { MODELS } from "../screens";
import { useLoad } from "../useLoad";

// Which Model does each task, what the month has cost, the monthly cap, and the catalogue.

export function ModelsPage() {
  const page = useLoad(getModelsPage, []);

  return (
    <article>
      <ScreenTitle screen={MODELS} />
      <p className="purpose">{MODELS.purpose}</p>
      {page.state.status === "failed" ? <ErrorNotice error={page.state.error} onRetry={page.reload} /> : null}
      {page.state.status === "loading" ? <p className="quiet">Loading…</p> : null}
      {page.state.status === "ready" ? <ReloadFailed error={page.state.reloadError} onRetry={page.reload} /> : null}
      {page.state.status === "ready" ? <ModelsBody data={page.state.data} reload={page.reload} /> : null}
      <CouncilSeats />
      <ThumbsByModel />
    </article>
  );
}

function ModelsBody({ data, reload }: { data: ModelsPageData; reload: () => void }) {
  const byId = new Map(data.catalogue.map((model) => [model.id, model]));
  return (
    <>
      {!data.key_set ? (
        <p className="quiet-note">
          No OpenRouter key is set, so no Model can be called yet. Put it in .env as
          RUDCON_OPENROUTER_API_KEY and start Rudcon again.
        </p>
      ) : null}
      <SpendingSection spending={data.spending} onChanged={reload} />

      <section className="section" aria-labelledby="tasks-heading">
        <h2 id="tasks-heading" className="section-title">
          Which Model does what
        </h2>
        <table className="data-table tasks-table">
          <caption className="visually-hidden">The Model each task uses</caption>
          <thead>
            <tr>
              <th scope="col">Task</th>
              <th scope="col">Model</th>
              <th scope="col">Settings</th>
              <th scope="col">This month</th>
            </tr>
          </thead>
          <tbody>
            {data.tasks.map((task) => (
              // Keyed by the Model too, so the settings start afresh when the Model changes.
              <TaskLine
                key={`${task.key}:${task.model}`}
                task={task}
                catalogue={data.catalogue}
                byId={byId}
                onChanged={reload}
              />
            ))}
          </tbody>
        </table>
        {data.other_usage.map((row) => (
          <p key={row.task} className="quiet small-print">
            {OTHER_TASKS[row.task] ?? row.task}: {callsLabel(row.calls)}, {usd(row.cost_usd)}
            {row.reasoning_tokens > 0 ? `, ${row.reasoning_tokens.toLocaleString()} tokens of thinking` : ""}.
          </p>
        ))}
      </section>

      <CatalogueSection catalogue={data.catalogue} keySet={data.key_set} onChecked={reload} />
    </>
  );
}

// Ledger entries that are not a Model task: they count toward the cap all the same.
const OTHER_TASKS: Record<string, string> = {
  check: "Model checks",
  x: "Reading X (the X Connection)",
  council: "The Council",
  web_search: "Web searches",
};

function callsLabel(calls: number): string {
  return calls === 1 ? "1 call" : `${calls.toLocaleString()} calls`;
}

// ── Spending and the cap ──────────────────────────────────────────────────────────────

function SpendingSection({ spending, onChanged }: { spending: Spending; onChanged: () => void }) {
  const [cap, setCap] = useState(String(spending.cap_usd));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [saved, setSaved] = useState(false);
  const share = spending.cap_usd > 0 ? Math.min(100, (spending.total_usd / spending.cap_usd) * 100) : 100;

  const save = async (event: FormEvent) => {
    event.preventDefault();
    const value = Number(cap);
    if (!Number.isFinite(value) || value < 0) {
      setError(new ApiError("invalid_input", "The cap is an amount in USD, 0 or more.", false));
      return;
    }
    setBusy(true);
    setError(null);
    setSaved(false);
    try {
      await changeCap(value);
      setSaved(true);
      onChanged();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="section" aria-labelledby="spending-heading">
      <h2 id="spending-heading" className="section-title">
        Spending in {spending.month}
      </h2>
      <p className="spend-line">
        <strong>{usd(spending.total_usd)}</strong> of your {usd(spending.cap_usd)} cap, over{" "}
        {callsLabel(spending.calls)}.
      </p>
      <div
        className="spend-meter"
        role="meter"
        aria-label="Share of the monthly cap spent"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(share)}
        data-level={spending.reached ? "reached" : share >= 80 ? "near" : "ok"}
      >
        <span style={{ width: `${Math.max(share, spending.total_usd > 0 ? 0.5 : 0)}%` }} />
      </div>
      {spending.reached ? (
        <p className="notice notice-error" role="alert">
          The cap is reached, so Rudcon calls no Model until you raise it or the month ends.
        </p>
      ) : null}
      {spending.calls_without_cost > 0 ? (
        <p className="quiet">
          {callsLabel(spending.calls_without_cost)} had no cost reported or known, so the true total is
          a little higher.
        </p>
      ) : null}
      <form className="cap-form" onSubmit={(event) => void save(event)}>
        <label htmlFor="cap">Monthly cap in USD</label>
        <input
          id="cap"
          type="number"
          min={0}
          max={10000}
          step={0.01}
          inputMode="decimal"
          value={cap}
          onChange={(event) => {
            setCap(event.target.value);
            setSaved(false);
          }}
        />
        <button type="submit" className="button" disabled={busy || Number(cap) === spending.cap_usd}>
          Save cap
        </button>
        {saved ? (
          <span className="saved" role="status">
            Saved.
          </span>
        ) : null}
      </form>
      {error ? <ErrorNotice error={error} /> : null}
    </section>
  );
}

// ── The tasks ─────────────────────────────────────────────────────────────────────────

function TaskLine({
  task,
  catalogue,
  byId,
  onChanged,
}: {
  task: TaskRow;
  catalogue: ModelEntry[];
  byId: Map<string, ModelEntry>;
  onChanged: () => void;
}) {
  const model = byId.get(task.model);
  const choices = catalogue.filter((entry) => entry.kind === task.kind);
  const makers = [...new Set(choices.map((entry) => entry.maker))];
  const [pending, setPending] = useState<string | null>(null);
  const [length, setLength] = useState(task.max_tokens ? String(task.max_tokens) : "");
  const [temperature, setTemperature] = useState(task.temperature === null ? "" : String(task.temperature));
  const [effort, setEffort] = useState<Effort | "">(task.effort ?? "");
  const efforts = model?.efforts ?? [];
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  const act = async (work: () => Promise<unknown>) => {
    setBusy(true);
    setError(null);
    try {
      await work();
      setPending(null);
      onChanged();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };

  const choose = (id: string) => {
    if (task.key === "embedding") {
      setPending(id); // asks first: the change empties the meaning index
    } else {
      void act(() => changeTask(task.key, { model: id }));
    }
  };

  const settingsChanged =
    (task.kind === "language" && length !== String(task.max_tokens ?? "")) ||
    (model?.temperature === true && temperature !== (task.temperature === null ? "" : String(task.temperature))) ||
    (efforts.length > 0 && effort !== (task.effort ?? ""));

  const saveSettings = (event: FormEvent) => {
    event.preventDefault();
    const change: Parameters<typeof changeTask>[1] = {};
    if (task.kind === "language" && length) {
      change.max_tokens = Number(length);
    }
    if (model?.temperature) {
      if (temperature === "") {
        change.clear_temperature = true;
      } else {
        change.temperature = Number(temperature);
      }
    }
    if (efforts.length > 0) {
      if (effort === "") {
        change.clear_effort = true;
      } else {
        change.effort = effort;
      }
    }
    void act(() => changeTask(task.key, change));
  };

  return (
    <tr>
      <td data-label="Task">
        <span className="task-name">{task.name}</span>
        <span className="task-what">{task.what}</span>
      </td>
      <td data-label="Model">
        <select
          aria-label={`Model for ${task.name}`}
          value={pending ?? task.model}
          disabled={busy}
          onChange={(event) => choose(event.target.value)}
        >
          {makers.map((maker) => (
            <optgroup key={maker} label={maker}>
              {choices
                .filter((entry) => entry.maker === maker)
                .map((entry) => (
                  <option key={entry.id} value={entry.id}>
                    {entry.name} ({priceLabel(entry)})
                  </option>
                ))}
            </optgroup>
          ))}
        </select>
        {task.model !== task.default_model ? (
          <button
            type="button"
            className="link-button small-print"
            disabled={busy}
            onClick={() => choose(task.default_model)}
          >
            Back to {byId.get(task.default_model)?.name ?? "the default"}
          </button>
        ) : null}
        {pending ? (
          <div className="confirm" role="alert">
            <p>
              A new embedding Model makes every document findable by words only, until you make each
              Knowledge base searchable by meaning again on the <Link to="/knowledge">Knowledge base</Link> page.
            </p>
            <div className="form-actions">
              <button
                type="button"
                className="button button-small"
                disabled={busy}
                onClick={() => void act(() => changeTask(task.key, { model: pending }))}
              >
                Change it
              </button>
              <button type="button" className="button button-small button-quiet" onClick={() => setPending(null)}>
                Keep {model?.name}
              </button>
            </div>
          </div>
        ) : null}
        {error ? (
          <p className="row-error" role="alert">
            {error.message}
          </p>
        ) : null}
      </td>
      <td data-label="Settings">
        {task.kind === "language" ? (
          <form className="task-settings" onSubmit={saveSettings}>
            <label>
              <span>Length limit</span>
              <input
                type="number"
                min={64}
                max={64000}
                step={1}
                value={length}
                onChange={(event) => setLength(event.target.value)}
                aria-describedby={`length-hint-${task.key}`}
              />
            </label>
            <span id={`length-hint-${task.key}`} className="visually-hidden">
              The longest answer, in tokens.
            </span>
            {model?.temperature ? (
              <label>
                <span>Temperature</span>
                <input
                  type="number"
                  min={0}
                  max={2}
                  step={0.1}
                  placeholder="Model's own"
                  value={temperature}
                  onChange={(event) => setTemperature(event.target.value)}
                />
              </label>
            ) : (
              <span className="small-print quiet">Takes no temperature.</span>
            )}
            {model && efforts.length > 0 ? (
              <label>
                <span>Effort</span>
                <select
                  value={effort}
                  onChange={(event) => setEffort(event.target.value as Effort | "")}
                  aria-describedby={`effort-hint-${task.key}`}
                >
                  <option value="">{defaultEffortLabel(model)}</option>
                  {efforts.map((level) => (
                    <option key={level} value={level}>
                      {EFFORT_LABELS[level]}
                    </option>
                  ))}
                </select>
              </label>
            ) : (
              <span className="small-print quiet">Takes no effort setting.</span>
            )}
            <span id={`effort-hint-${task.key}`} className="visually-hidden">
              How much the Model may think before it answers. Thinking counts toward the length limit and the cost.
            </span>
            {settingsChanged ? (
              <button type="submit" className="button button-small" disabled={busy}>
                Save
              </button>
            ) : null}
          </form>
        ) : (
          <span className="quiet">None</span>
        )}
      </td>
      <td data-label="This month">
        {task.usage.calls === 0 ? (
          <span className="quiet">Not used yet</span>
        ) : (
          <>
            {callsLabel(task.usage.calls)}
            <span className="small-print quiet">
              {" "}
              {usd(task.usage.cost_usd)}, {(task.usage.input_tokens + task.usage.output_tokens).toLocaleString()} tokens
              {task.usage.reasoning_tokens > 0 ? `, ${thinkingLabel(task.usage)}` : ""}
            </span>
          </>
        )}
      </td>
    </tr>
  );
}

// ── The catalogue and the check ───────────────────────────────────────────────────────

function CatalogueSection({
  catalogue,
  keySet,
  onChecked,
}: {
  catalogue: ModelEntry[];
  keySet: boolean;
  onChecked: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  const run = async () => {
    setBusy(true);
    setError(null);
    try {
      await checkModels();
      onChecked();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="section" aria-labelledby="catalogue-heading">
      <div className="section-head">
        <h2 id="catalogue-heading" className="section-title">
          All Models
        </h2>
        <button type="button" className="button button-quiet" disabled={busy || !keySet} onClick={() => void run()}>
          {busy ? `Checking ${catalogue.length} Models…` : "Check all Models"}
        </button>
      </div>
      <p className="section-lead">
        The check sends each Model one very short request, to see whether your OpenRouter account may use it.
        It costs less than a cent in all. Prices are in USD per million tokens. To add or remove Models, edit
        models.toml.
      </p>
      {error ? <ErrorNotice error={error} onRetry={() => void run()} /> : null}
      <table className="data-table">
        <caption className="visually-hidden">The Model catalogue</caption>
        <thead>
          <tr>
            <th scope="col">Model</th>
            <th scope="col">Maker</th>
            <th scope="col">Does</th>
            <th scope="col">Price</th>
            <th scope="col">Thinking</th>
            <th scope="col">Check</th>
          </tr>
        </thead>
        <tbody>
          {catalogue.map((model) => (
            <tr key={model.id}>
              <td data-label="Model">
                <span className="task-name">{model.name}</span>
                <span className="source">{model.id}</span>
                {model.note ? <span className="row-reason">{model.note}</span> : null}
              </td>
              <td data-label="Maker">{model.maker}</td>
              <td data-label="Does">{KIND_LABELS[model.kind]}</td>
              <td data-label="Price">{priceLabel(model)}</td>
              <td data-label="Thinking">
                <ThinkingCell model={model} />
              </td>
              <td data-label="Check">
                {model.check === null ? (
                  <span className="quiet">Not checked</span>
                ) : model.check.ok ? (
                  <span className="check-ok">{model.check.message}</span>
                ) : (
                  <span className="check-failed">{model.check.message}</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

// The effort a Model thinks at by default, and what it spent thinking this month: the
// Council's seats use the default, as no effort is set for them.
function ThinkingCell({ model }: { model: ModelEntry }) {
  if (model.kind !== "language") {
    return <span className="quiet">None</span>;
  }
  const level =
    model.efforts.length === 0
      ? "No effort setting"
      : model.default_effort
        ? `${EFFORT_LABELS[model.default_effort]} by default`
        : "Default not stated";
  return (
    <>
      {level}
      {model.usage.calls > 0 ? (
        <span className="model-use">
          This month: {callsLabel(model.usage.calls)}, {model.usage.output_tokens.toLocaleString()} tokens out,{" "}
          {thinkingLabel(model.usage)}.
        </span>
      ) : null}
    </>
  );
}
