"use client";

import { Activity, ChevronLeft, Download, FileText, GitBranch, MoveDown, MoveUp, Waves } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, labels, percent, type Evidence, type Result } from "../../client";

const kinds = {metric: "Metric", logs: "Logs", traces: "Traces"};
const number = new Intl.NumberFormat("en", {maximumFractionDigits: 3});

function Timeline({ timeline }: {timeline: NonNullable<Result["timeline"]>}) {
  const points = timeline.points.map(point => ({...point, relative: (point.time - timeline.injection) / 60}));
  return <section className="surface timeline">
    <div className="section-header"><div><h2><Activity size={20} /> Anomaly timeline</h2><p>{timeline.metric ?? "No metric series was available"}</p></div></div>
    {points.length > 0 && <>
      <div className="plot-key"><span><i /> Observed metric</span><span><i /> Injection</span></div>
      <div className="plot" aria-label="Metric timeline around the injection timestamp">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={points} margin={{top: 10, right: 25, bottom: 2, left: 2}}>
            <CartesianGrid stroke="#e5edf5" vertical={false} />
            <XAxis dataKey="relative" type="number" domain={["dataMin", "dataMax"]}
              tickFormatter={value => `${Math.round(value)}m`} tick={{fill: "#58708a", fontSize: 12}} axisLine={false} tickLine={false} />
            <YAxis tick={{fill: "#58708a", fontSize: 12}} axisLine={false} tickLine={false} tickFormatter={value => number.format(value)} />
            <Tooltip labelFormatter={value => `${number.format(Number(value))} min from injection`} formatter={value => [number.format(Number(value)), "Observed metric"]} />
            <ReferenceLine x={0} stroke="#b55739" strokeWidth={2} strokeDasharray="6 4" />
            <Line type="linear" dataKey="value" stroke="#087fa2" strokeWidth={2.4} dot={false} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <p className="plot-caption">Time relative to the recorded injection.</p>
    </>}
  </section>;
}

function Observation({ item }: {item: Evidence}) {
  return <article id={item.id} className="observation">
    <div><span className="signal-kind">{kinds[item.kind]}</span><code>{item.id}</code></div>
    {item.kind === "metric" && <><h3>{item.name}</h3><p>Peak {item.peak_direction} · anomaly score {number.format(item.anomaly_score ?? 0)} · median change {number.format(item.median_delta ?? 0)}</p></>}
    {item.kind === "logs" && <><h3>Error count change {number.format(item.error_count_delta ?? 0)}</h3>{item.error_templates?.map(line => <p key={line} className="template">{line}</p>)}</>}
    {item.kind === "traces" && <><h3>Span behaviour</h3><p>{item.median_latency_delta_ms == null ? "Latency change unavailable" : `Median latency change ${number.format(item.median_latency_delta_ms)} ms`} · {item.error_rate_delta == null ? "error rate unavailable" : `error-rate change ${number.format(100 * item.error_rate_delta)} pp`}</p></>}
  </article>;
}

export default function InvestigationPage() {
  const { id } = useParams<{id: string}>();
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState("");
  useEffect(() => {
    let live = true;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const data = await api<Result>(`/investigations/${id}`);
        if (!live) return;
        setResult(data);
        if (data.state === "running" || data.state === "queued") timer = setTimeout(poll, 800);
      } catch (err) { if (live) setError((err as Error).message); }
    }
    void poll();
    return () => { live = false; clearTimeout(timer); };
  }, [id]);
  const active = result?.ranking.find(row => row.service === selected) ?? result?.ranking[0];
  const related = result?.evidence.filter(item => active?.evidence_refs.includes(item.id) || item.service === active?.service);
  const links = result?.topology?.filter(edge => edge.source === active?.service || edge.target === active?.service) ?? [];
  const callers = links.filter(edge => edge.target === active?.service);
  const callees = links.filter(edge => edge.source === active?.service);
  return <>
    <header className="topline"><Link href="/"><ChevronLeft size={16} /> Cases</Link><span>Investigation</span></header>
    <section className="hero">
      <div><div className="incident-tag"><Waves size={15} /> {result?.case.source === "benchmark" ? "Development replay" : "Investigation"}</div>
        <h1>{result?.case.name ?? (error ? "Investigation unavailable" : "Incident investigation")}</h1>
        <p>{result?.mode ?? (result?.state === "failed" ? "Investigation failed" : error ? "This investigation could not be loaded" : "Preparing incident evidence")}</p></div>
      {result?.report_ready && <div className="report-actions">
        <a className="button secondary" href={`/backend/investigations/${id}/report?format=html`} target="_blank" rel="noreferrer"><FileText size={17} />View report</a>
        <a className="button primary" href={`/backend/investigations/${id}/report`} download><Download size={17} />Download Markdown</a>
      </div>}
    </section>
    {error && <div className="notice warning" role="alert"><p>{error}</p><p><Link href="/" className="inline-link">Return to Cases</Link> and start a new investigation.</p></div>}
    {result?.state === "failed" && <p className="notice warning" role="alert">{result.fallback === "no_rankable_metrics" ? labels.no_rankable_metrics : "The worker could not finish this case. Return to Cases and retry."}</p>}
    {result?.fallback && result.state === "completed" && <p className="notice warning" role="status">BARO fallback used. Gemini did not produce a usable ranking.</p>}
    {!error && (!result || result.state === "running" || result.state === "queued") && <div className="surface pending" role="status"><Activity size={25} /> {result?.state === "running" ? "Building evidence…" : "Waiting for the investigation worker…"}</div>}
    {result?.state === "completed" && <>
      {result.timeline && <Timeline timeline={result.timeline} />}
      <div className="investigation-grid">
        <section className="surface ranked">
          <div className="section-header"><div><h2>Ranked services</h2><p>Select a service to inspect its evidence.</p></div></div>
          <div className="rank-list">
            {result.ranking.map(item => <button key={item.service} className={`rank-button ${item.service === active?.service ? "active" : ""}`}
              aria-pressed={item.service === active?.service} onClick={() => setSelected(item.service)}>
              <span className="position">{item.rank}</span><span><strong>{item.service}</strong><small>BARO rank {item.baseline_rank}</small></span>
              {item.rank !== item.baseline_rank && <span className="rank-delta">{item.rank < item.baseline_rank ? <MoveUp size={15} /> : <MoveDown size={15} />}{Math.abs(item.rank - item.baseline_rank)}</span>}
            </button>)}
          </div>
        </section>
        <section className="surface evidence-panel" aria-live="polite">
          <div className="section-header"><div><h2>Evidence</h2><p>{active?.service}</p></div>{active?.confidence != null && <span className="source-label">{percent(active.confidence)} model confidence</span>}</div>
          {active?.reason && <p className="reason">{active.reason}</p>}
          {related?.length ? <div className="observations">{related.map(item => <Observation key={item.id} item={item} />)}</div> :
            <p className="empty">No packaged observations for this service.</p>}
          <div className="dependency">
            <h3><GitBranch size={17} /> Trace dependencies</h3>
            {!result.case.modality.includes("traces") ? <p>No traces were recorded for this case.</p> :
              !links.length ? <p>No observed connection for the selected service.</p> :
                <div className="dependency-graph" aria-label={`Trace dependency graph for ${active?.service}`}>
                  <div><small>Callers</small>{callers.length ? callers.map(edge =>
                    <span className="graph-node" key={edge.source}>{edge.source}</span>) : <small>None observed</small>}</div>
                  <span aria-hidden="true">→</span>
                  <div><small>Selected service</small><span className="graph-node graph-selected">{active?.service}</span></div>
                  <span aria-hidden="true">→</span>
                  <div><small>Callees</small>{callees.length ? callees.map(edge =>
                    <span className="graph-node" key={edge.target}>{edge.target}</span>) : <small>None observed</small>}</div>
                </div>}
          </div>
        </section>
      </div>
    </>}
  </>;
}
