import Link from "next/link";

export default function NotFound() {
  return <>
    <header className="topline"><Link href="/">Cases</Link><span>Not found</span></header>
    <section className="not-found">
      <h1>Page not found</h1>
      <p>This address does not match a TracePilot screen.</p>
      <Link className="button primary" href="/">Back to Cases</Link>
    </section>
  </>;
}
