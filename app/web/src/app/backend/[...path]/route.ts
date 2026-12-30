import { isIP } from "node:net";
import type { NextRequest } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
type Context = { params: Promise<{ path: string[] }> };

const uuid = "[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}";
const getPaths = new RegExp(`^(health|cases|benchmark/results|investigations/${uuid}(?:/report)?)$`, "i");
const postPaths = new RegExp(`^(cases|cases/${uuid}/investigate)$`, "i");

// Next cannot see the socket peer, so a client-supplied X-Forwarded-For is only
// meaningful when TRACEPILOT_WEB_PROXY_HOPS trusted proxies sit in front of it.
// With 0 hops (default) nothing is forwarded. The raw client header is never passed on.
function clientAddress(request: NextRequest): string | null {
  const hops = Number.parseInt(process.env.TRACEPILOT_WEB_PROXY_HOPS ?? "0", 10);
  if (!Number.isInteger(hops) || hops < 1) return null;
  const header = request.headers.get("x-forwarded-for") ?? "";
  if (header.length > 1024) return null;
  const entries = header.split(",").map((entry) => entry.trim());
  const candidate = entries[entries.length - hops];
  return candidate && isIP(candidate) ? candidate : null;
}

async function proxy(request: NextRequest, context: Context) {
  const { path } = await context.params;
  const route = path.join("/");
  const write = request.method === "POST";
  if (!(write ? postPaths : getPaths).test(route)) return Response.json({error: {code: "route_not_found"}}, {status: 404});
  if (write) {
    const origin = request.headers.get("origin");
    const host = request.headers.get("host");
    if (origin) {
      try {
        if (new URL(origin).host !== host) return Response.json({error: {code: "origin_not_allowed"}}, {status: 403});
      } catch {
        return Response.json({error: {code: "origin_not_allowed"}}, {status: 403});
      }
    }
    const size = Number(request.headers.get("content-length") ?? 0);
    if (size > Number(process.env.TRACEPILOT_UPLOAD_MB ?? 25) * 1024 * 1024) {
      return Response.json({error: {code: "upload_too_large"}}, {status: 413});
    }
  }
  const target = new URL("/" + route, process.env.TRACEPILOT_API_INTERNAL ?? "http://127.0.0.1:8000");
  if (route.endsWith("/report")) {
    const format = request.nextUrl.searchParams.get("format");
    if (format) target.searchParams.set("format", format);
  }
  const headers = new Headers();
  for (const key of ["content-type", "content-length", "x-case-name"]) {
    const value = request.headers.get(key);
    if (value) headers.set(key, value);
  }
  const client = clientAddress(request);
  if (client) headers.set("x-forwarded-for", client);
  const init: RequestInit & { duplex?: "half" } = {method: request.method, headers, cache: "no-store",
                                                 redirect: "error", signal: AbortSignal.timeout(45_000)};
  if (write && request.body) { init.body = request.body; init.duplex = "half"; }
  try {
    const result = await fetch(target, init);
    const output = new Headers();
    for (const key of ["content-type", "content-disposition", "x-request-id", "content-security-policy", "cache-control"]) {
      const value = result.headers.get(key);
      if (value) output.set(key, value);
    }
    return new Response(result.body, {status: result.status, headers: output});
  } catch {
    return Response.json({error: {code: "queue_unavailable"}}, {status: 503});
  }
}

export const GET = proxy;
export const POST = proxy;
