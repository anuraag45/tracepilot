"use client";

import { useEffect, useState } from "react";
import { api, percent, type Metrics } from "../client";

type Baseline = {process: string; coverage: number; eligible: boolean; scores: Metrics; outcomes: Record<string, number>; diagnostics: string[]};
type Bench = {
  dev_baselines?: {count: number; b0: string; methods: Record<string, Baseline>};
  dev_deterministic?: {count: number; methods: Record<string, Metrics & {breakdown: {fault: Record<string, Metrics>}} >};
  test_ablations?: {count: number; methods: Record<string, Metrics & {aggregate?: Record<string, {mean: number | null; std: number | null}>}>};
};

function MetricBar({value, caption}: {value: number | null | undefined; caption: string}) {
  return <div className="metric-bar"><div><span>{caption}</span><strong>{percent(value)}</strong></div>
    <div className="track"><i style={{width: `${(value ?? 0) * 100}%`}} /></div></div>;
}

export default function BenchmarkPage() {
  const [data, setData] = useState<Bench | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api<Bench>("/benchmark/results").then(setData).catch((err: Error) => setError(err.message)); }, []);
  const dev = data?.dev_deterministic;
  const baseline = data?.dev_baselines;
  return <>
    <header className="topline"><span>Research</span><span>RCAEval RE2</span></header>
    <section className="hero"><div><h1>Benchmark results</h1><p>Service-level accuracy on the frozen development and held-out splits.</p></div></section>
    {error && <p role="alert" className="notice warning">{error}</p>}
    {!data && !error && <p role="status" className="notice">Loading measured results…</p>}
    {data && !data.test_ablations && <p className="notice"><strong>Held-out Gemini evaluation pending.</strong> The results below come from development cases.</p>}
    {dev && <>
      <section className="surface bench-summary">
        <div className="section-header"><div><h2>Deterministic development comparison</h2><p>{dev.count} cases · candidate shortlist shared by both methods</p></div></div>
        <div className="method-grid">{Object.entries(dev.methods).map(([key, value]) => <article key={key}>
          <h3>{key === "B0" ? "BARO baseline (B0)" : "Rule-based fusion (B1)"}</h3>
          <MetricBar value={value.top1} caption="Top-1" /><MetricBar value={value.top3} caption="Top-3" />
          <dl><div><dt>Avg@5</dt><dd>{percent(value.avg5)}</dd></div><div><dt>Candidate Recall@5</dt><dd>{percent(value.candidate_recall_at5)}</dd></div>
            <div><dt>Conditional Top-1</dt><dd>{percent(value.conditional_top1)}</dd></div></dl>
        </article>)}</div>
      </section>
      <section className="surface baseline-table"><div className="section-header"><div><h2>Development Top-1 by fault</h2><p>Each row uses the same cases for both methods.</p></div></div>
        <div className="scroll-table" tabIndex={0} role="region" aria-label="Development Top-1 by fault"><table><thead><tr><th>Fault</th><th>Cases</th><th>BARO</th><th>Rule-based fusion</th></tr></thead>
          <tbody>{Object.entries(dev.methods.B0.breakdown.fault).map(([fault, values]) => <tr key={fault}>
            <td>{fault}</td><td>{values.n}</td><td>{percent(values.top1)}</td><td>{percent(dev.methods.B1.breakdown.fault[fault]?.top1)}</td>
          </tr>)}</tbody></table></div>
      </section>
    </>}
    {data?.test_ablations && <section className="surface baseline-table"><div className="section-header"><div><h2>Held-out ablations</h2><p>{data.test_ablations.count} cases</p></div></div>
      <div className="scroll-table" tabIndex={0} role="region" aria-label="Held-out ablations"><table><thead><tr><th>Method</th><th>Mean Top-1</th><th>Mean Top-3</th><th>Mean Avg@5</th></tr></thead>
        <tbody>{Object.entries(data.test_ablations.methods).map(([method, value]) => <tr key={method}><td>{method}</td>
          <td>{percent(value.aggregate?.top1?.mean ?? value.top1)}</td><td>{percent(value.aggregate?.top3?.mean ?? value.top3)}</td><td>{percent(value.aggregate?.avg5?.mean ?? value.avg5)}</td>
        </tr>)}</tbody></table></div></section>}
    {baseline && <section className="surface baseline-table">
      <div className="section-header"><div><h2>Baseline availability</h2><p>Every attempted method, including timeouts and unavailable implementations.</p></div></div>
      <div className="scroll-table" tabIndex={0} role="region" aria-label="Baseline availability"><table><thead><tr><th>Method</th><th>Outcome</th><th>Scored cases</th><th>Top-1</th></tr></thead><tbody>
        {Object.entries(baseline.methods).map(([name, value]) => <tr key={name}><td>{name}{name === baseline.b0 && <span className="choice">B0</span>}</td>
          <td>{value.outcomes.unavailable ? "Unavailable" : value.process}</td><td>{value.coverage} / {baseline.count}</td><td>{percent(value.scores.top1)}</td>
        </tr>)}
      </tbody></table></div>
    </section>}
  </>;
}
