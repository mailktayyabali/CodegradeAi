import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

export async function GET() {
  const internalApiUrl = (process.env.INTERNAL_API_URL || "http://localhost:8000").replace(
    /\/$/,
    ""
  );
  try {
    const upstream = await fetch(`${internalApiUrl}/health`, {
      cache: "no-store",
    });
    const text = await upstream.text();
    return new NextResponse(text, {
      status: upstream.status,
      headers: {
        "content-type": upstream.headers.get("content-type") || "application/json",
      },
    });
  } catch {
    return NextResponse.json(
      { status: "degraded", detail: "Backend API unreachable from frontend proxy." },
      { status: 503 }
    );
  }
}
