"use client";

import { ArrowRight, FileArchive, Radar, Search, UploadCloud } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { api, type Case } from "./client";

export default function Cases() {
  const router = useRouter();
  const [cases, setCases] = useState<Case[]>([]);
  const [filter, setFilter] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [pending, setPending] = useState("");
  const file = useRef<HTMLInputElement>(null);
  useEffect(() => {
    let live = true;
    api<Case[]>("/cases").then(rows => { if (live) setCases(rows); })
      .catch((err: Error) => { if (live) setError(err.message); })
      .finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
  }, []);
  async function investigate(id: string) {
    setPending(id); setError("");
    try {
      const job = await api<{id: string}>(`/cases/${id}/investigate`, {method: "POST"});
      router.push(`/investigations/${job.id}`);
    } catch (err) { setError((err as Error).message); setPending(""); }
  }
  async function upload(archive?: File) {
    if (!archive) return;
    setPending("upload"); setError("");
    const safeName = archive.name.replace(/[^\x20-\x7E]/g, "_").replace(/\.zip$/i, "").slice(0, 100);
    try {
      const row = await api<Case>("/cases", {method: "POST", body: archive,
        headers: {"Content-Type": "application/zip", "X-Case-Name": safeName || "Uploaded case"}});
      setCases(existing => [...existing, row]); setFilter("");
    } catch (err) { setError((err as Error).message); }
    finally { setPending(""); if (file.current) file.current.value = ""; }
  }
  const visible = cases.filter(row => `${row.name} ${row.system} ${row.source}`.toLowerCase().includes(filter.toLowerCase()));
  return <>
    <header className="topline"><span>Investigations</span><span className="local"><i />Local workspace</span></header>
    <section className="hero hero-cases">
      <div><h1>Incident cases</h1><p>Replay a benchmark incident or investigate an RCAEval archive.</p></div>
      <button className="button primary" disabled={Boolean(pending)} onClick={() => file.current?.click()}>
        <UploadCloud size={18} />{pending === "upload" ? "Uploading…" : "Upload case"}
      </button>
      <input ref={file} type="file" accept=".zip,application/zip" hidden onChange={event => void upload(event.target.files?.[0])} />
    </section>
    {error && <p role="alert" className="notice warning">{error}</p>}
    <section className="surface case-list" aria-labelledby="case-list-heading">
      <div className="section-header"><div><h2 id="case-list-heading">Case library</h2><p>{loading ? "Checking the workspace…" : `${cases.length} ${cases.length === 1 ? "case" : "cases"} available`}</p></div>
        <label className="search"><Search size={17} /><input aria-label="Filter cases" placeholder="Filter cases" value={filter} onChange={e => setFilter(e.target.value)} /></label>
      </div>
      <div className="scroll-table" tabIndex={0} role="region" aria-label="Case library table"><table><thead><tr><th>Incident</th><th>Source</th><th>Telemetry</th><th><span className="sr-only">Actions</span></th></tr></thead><tbody>
      {loading && <tr><td colSpan={4} className="table-note" role="status">Loading cases…</td></tr>}
      {visible.map(row => <tr key={row.id}>
        <td><div className="case-name"><span className="case-icon">{row.source === "benchmark" ? <Radar size={19} /> : <FileArchive size={19} />}</span><div><strong>{row.name}</strong><small>{row.system}</small></div></div></td>
        <td><span className="source-label">{row.source === "benchmark" ? "Development replay" : "Uploaded archive"}</span></td>
        <td><div className="chips">{row.modality.map(signal => <span key={signal}>{signal}</span>)}</div></td>
        <td className="action"><button className="button secondary" aria-label={`Investigate ${row.name}`} disabled={Boolean(pending)} onClick={() => void investigate(row.id)}>{pending === row.id ? "Queueing…" : "Investigate"}<ArrowRight size={16} /></button></td>
      </tr>)}
      </tbody></table></div>
      {!visible.length && !loading && <p className="empty">{filter ? "No cases match this filter." : "Upload an RCAEval ZIP to start an investigation."}</p>}
    </section>
  </>;
}
