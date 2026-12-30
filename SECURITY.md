# TracePilot security

TracePilot ships as a loopback-only local investigation workspace. It has no user accounts or tenant isolation. Keep the API and web ports on loopback unless you add authentication, TLS, ingress limits, and operational monitoring. PostgreSQL and Redis are internal services. Replace the local database password before using an environment shared with other machines.

Uploaded ZIPs are parsed without extracting member paths. The API limits compressed size, archive entries and expansion, checks required files, rejects links and encrypted entries, bounds supported table shapes, and persists accepted archives under generated identifiers. Resource limits at container or ingress level are still appropriate for untrusted, concurrent users.

Metrics, traces and log templates are data. The system instruction treats them as untrusted, raw text is truncated and sanitized, and an output must keep the fixed candidate roster and cite existing evidence identifiers. A valid citation establishes that the identifier exists. It does not establish that its associated claim follows logically from the observation. Gemini receives packaged evidence only when explicitly enabled in the worker and verified for a free-tier project. Public benchmark replay uses a stored development snapshot and never sends data to Gemini. Treat other inputs as potentially sensitive. Keep Gemini off for private incidents unless the telemetry owner permits provider processing.

Store credentials only in the ignored private configuration or the process environment. Do not include them in issues or diagnostic bundles. HTTP errors expose only stable codes and request IDs. Investigate failures locally by request ID without including telemetry or secrets in reports.

## Rate limiting behind proxies

Write requests are limited per client address (20 per minute). The API keys the limit on the socket peer and ignores `X-Forwarded-For` unless the peer is inside `TRACEPILOT_TRUSTED_PROXY_CIDRS` (comma separated CIDRs, empty by default, so nothing is trusted). For a trusted peer the API walks the header right to left, skips trusted proxies, and uses the first untrusted address. A missing or invalid header falls back to the peer. IPv6 clients are grouped by /64. The API container runs uvicorn with `--no-proxy-headers` so the server never rewrites the peer from headers.

The Next proxy cannot see the socket, so it forwards a client address only when `TRACEPILOT_WEB_PROXY_HOPS` is 1 or more. It then takes the entry that many positions from the right of the incoming `X-Forwarded-For`, validates it as an IP, and sends it as a single header. With the default of 0 it forwards nothing and all web traffic shares the proxy's bucket. Set the hop count only when that many trusted reverse proxies append to the header, and add the web container's network to `TRACEPILOT_TRUSTED_PROXY_CIDRS`. If Next is exposed directly to the internet, leave both settings at their defaults.
