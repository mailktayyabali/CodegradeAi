import { NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";

const MAX_PROXY_BODY_BYTES = 12 * 1024 * 1024; // 12 MB ceiling (above 10 MB bulk ZIP limit)

const SECURITY_RESPONSE_HEADERS = [
  "content-type",
  "x-request-id",
  "x-content-type-options",
  "x-frame-options",
  "referrer-policy",
  "permissions-policy",
  "content-security-policy",
];

function hasUnsafeSegment(segments: string[]): boolean {
  return segments.some((seg) => seg === ".." || seg === "." || seg.includes("\\"));
}

async function readBoundedBody(req: NextRequest): Promise<ArrayBuffer | null> {
  const declaredLen = req.headers.get("content-length");
  if (declaredLen !== null) {
    const parsed = Number(declaredLen);
    if (Number.isFinite(parsed) && parsed > MAX_PROXY_BODY_BYTES) {
      return null;
    }
  }

  const reader = req.body?.getReader();
  if (!reader) {
    return new ArrayBuffer(0);
  }

  const chunks: Uint8Array[] = [];
  let totalBytes = 0;
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    totalBytes += value.byteLength;
    if (totalBytes > MAX_PROXY_BODY_BYTES) {
      await reader.cancel().catch(() => undefined);
      return null;
    }
    chunks.push(value);
  }

  const combined = new Uint8Array(totalBytes);
  let offset = 0;
  for (const chunk of chunks) {
    combined.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return combined.buffer;
}

async function proxyRequest(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  const { path } = await context.params;
  if (hasUnsafeSegment(path)) {
    return NextResponse.json({ detail: "Invalid request path." }, { status: 400 });
  }

  const internalApiUrl = (process.env.INTERNAL_API_URL || "http://localhost:8000").replace(
    /\/$/,
    ""
  );
  const targetUrl = `${internalApiUrl}/api/${path.join("/")}${req.nextUrl.search}`;

  const forwardHeaders = new Headers();
  const passthroughHeaderNames = [
    "cookie",
    "content-type",
    "x-csrf-token",
    "x-request-id",
    "accept",
  ];
  for (const name of passthroughHeaderNames) {
    const val = req.headers.get(name);
    if (val) forwardHeaders.set(name, val);
  }

  // Only forward client-supplied X-Forwarded-For behind a trusted reverse proxy.
  if (process.env.TRUST_PROXY_HEADERS === "true") {
    const forwardedFor = req.headers.get("x-forwarded-for");
    if (forwardedFor) forwardHeaders.set("x-forwarded-for", forwardedFor);
  }

  let body: ArrayBuffer | undefined;
  if (!["GET", "HEAD"].includes(req.method)) {
    const bounded = await readBoundedBody(req);
    if (bounded === null) {
      return NextResponse.json(
        { detail: "Request body exceeds maximum allowed size." },
        { status: 413 }
      );
    }
    body = bounded;
  }

  const upstream = await fetch(targetUrl, {
    method: req.method,
    headers: forwardHeaders,
    body,
    redirect: "manual",
    cache: "no-store",
  });

  const respHeaders = new Headers();
  for (const name of SECURITY_RESPONSE_HEADERS) {
    const val = upstream.headers.get(name);
    if (val) respHeaders.set(name, val);
  }

  const setCookies =
    typeof upstream.headers.getSetCookie === "function"
      ? upstream.headers.getSetCookie()
      : [];
  for (const cookie of setCookies) {
    respHeaders.append("set-cookie", cookie);
  }

  const respBody = await upstream.arrayBuffer();
  return new NextResponse(respBody, {
    status: upstream.status,
    headers: respHeaders,
  });
}

export async function GET(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  return proxyRequest(req, context);
}

export async function POST(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  return proxyRequest(req, context);
}

export async function PUT(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  return proxyRequest(req, context);
}

export async function PATCH(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  return proxyRequest(req, context);
}

export async function DELETE(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  return proxyRequest(req, context);
}

export async function OPTIONS(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  return proxyRequest(req, context);
}
