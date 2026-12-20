"use client";

import { Activity, ChartNoAxesCombined, FolderOpen, Network } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

export function Rail() {
  const pathname = usePathname();
  const benchmark = pathname === "/benchmark";
  return <aside className="rail">
    <Link href="/" className="brand"><span className="brand-mark"><Network size={23} /></span><span>TracePilot</span></Link>
    <nav aria-label="Workspace">
      <Link className={!benchmark ? "selected" : ""} href="/" aria-current={!benchmark ? "page" : undefined}><FolderOpen size={19} /> Cases</Link>
      <Link className={benchmark ? "selected" : ""} href="/benchmark" aria-current={benchmark ? "page" : undefined}><ChartNoAxesCombined size={19} /> Benchmark</Link>
    </nav>
    <div className="rail-foot"><Activity size={16} /><div><strong>Local workspace</strong><small>Microservice RCA</small></div></div>
  </aside>;
}
