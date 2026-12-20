# {{res.document_data.title}}

## Progress report one

Scheduled milestone: {{res.document_data.schedule.progress_1}}. Status snapshot: intermediate reproduction.

The benchmark harness reproduced service-level BARO on the reserved RE2-TT CPU stratum. On {{res.g0_reproduction.count}} reproduction cases, Top-1 was {{res.g0_reproduction.measured.top1|pct}}, Top-3 was {{res.g0_reproduction.measured.top3|pct}}, and Avg@5 was {{res.g0_reproduction.measured.avg5|pct}}. These match the paper at its displayed precision.

The next stage freezes dev/test membership and compares the baseline inventory under a shared time budget. Slow or unavailable implementations and missing telemetry can limit the comparison. Preserve those outcomes and keep the reproduction stratum separate.
