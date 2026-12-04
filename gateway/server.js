const express = require("express");

const app = express();
app.use(express.json());

const GATEWAY_PORT = Number(process.env.GATEWAY_PORT || 3000);
const INTAKE_URL = process.env.INTAKE_URL || "http://127.0.0.1:5001";
const SEARCH_URL = process.env.SEARCH_URL || "http://127.0.0.1:5002";

app.use((req, res, next) => {
  const start = Date.now();
  res.on("finish", () => {
    const durationMs = Date.now() - start;
    console.log(
      JSON.stringify({
        ts: new Date().toISOString(),
        component: "api-gateway",
        method: req.method,
        path: req.originalUrl,
        status: res.statusCode,
        duration_ms: durationMs,
      }),
    );
  });
  next();
});

async function forwardRequest(targetUrl, options = {}) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 5000);
  try {
    const resp = await fetch(targetUrl, {
      ...options,
      signal: controller.signal,
    });
    const text = await resp.text();
    let body;
    try {
      body = text ? JSON.parse(text) : {};
    } catch {
      body = { raw: text };
    }
    return { status: resp.status, body };
  } catch (err) {
    console.error(
      JSON.stringify({
        ts: new Date().toISOString(),
        component: "api-gateway",
        event: "upstream_error",
        target: targetUrl,
        error: err.message,
      }),
    );
    return {
      status: 502,
      body: {
        error: "Upstream module unavailable",
        code: "UPSTREAM_UNAVAILABLE",
        detail: err.message,
      },
    };
  } finally {
    clearTimeout(timeout);
  }
}

app.get("/health", (req, res) => {
  res.status(200).json({
    service: "api-gateway",
    status: "ok",
    intake: INTAKE_URL,
    search: SEARCH_URL,
  });
});

app.post("/api/items", async (req, res) => {
  const result = await forwardRequest(`${INTAKE_URL}/items`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req.body || {}),
  });
  res.status(result.status).json(result.body);
});

app.get("/api/items/:id", async (req, res) => {
  const result = await forwardRequest(
    `${INTAKE_URL}/items/${encodeURIComponent(req.params.id)}`,
    {
      method: "GET",
    },
  );
  res.status(result.status).json(result.body);
});

app.patch("/api/items/:id/status", async (req, res) => {
  const result = await forwardRequest(
    `${INTAKE_URL}/items/${encodeURIComponent(req.params.id)}/status`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(req.body || {}),
    },
  );
  res.status(result.status).json(result.body);
});

app.get("/api/items/search", async (req, res) => {
  const qs = new URLSearchParams(req.query).toString();
  const target = qs
    ? `${SEARCH_URL}/items/search?${qs}`
    : `${SEARCH_URL}/items/search`;
  const result = await forwardRequest(target, { method: "GET" });
  res.status(result.status).json(result.body);
});

app.listen(GATEWAY_PORT, "0.0.0.0", () => {
  console.log(
    JSON.stringify({
      ts: new Date().toISOString(),
      component: "api-gateway",
      event: "listening",
      port: GATEWAY_PORT,
      intake: INTAKE_URL,
      search: SEARCH_URL,
    }),
  );
});
