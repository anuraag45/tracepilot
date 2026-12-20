import type { Metadata } from "next";
import "@fontsource-variable/dm-sans";
import "@fontsource/ibm-plex-mono/400.css";
import "./style.css";
import { Rail } from "./rail";

export const metadata: Metadata = {
  title: "TracePilot",
  description: "Evidence-grounded microservice incident investigations",
};

export default function Layout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body><div className="shell"><Rail /><main className="workspace">{children}</main></div></body></html>;
}
