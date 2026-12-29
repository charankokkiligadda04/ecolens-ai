# Controlled Local Load Test Report

Generated: 2026-12-29T09:33:16Z
Target: `http://127.0.0.1:8011` (local uvicorn, in-memory DB, AI keys disabled)
Concurrency: 10, requests per endpoint: 120

| Endpoint | OK / Total | RPS | Mean ms | Median ms | P95 ms | Max ms |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| GET /health | 120 / 120 | 63.88 | 83.86 | 82.58 | 125.56 | 163.76 |
| GET /api/guides | 120 / 120 | 90.42 | 104.42 | 101.56 | 153.42 | 175.86 |
| GET /api/guides/plastic | 120 / 120 | 90.62 | 104.77 | 104.71 | 123.21 | 131.54 |
| POST /api/visit | 120 / 120 | 118.05 | 79.51 | 80.84 | 103.78 | 174.99 |

These numbers measure one local machine and one endpoint set. They do not describe the deployed Render free tier or LLM latency.
