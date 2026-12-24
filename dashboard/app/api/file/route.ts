import { readFile } from "node:fs/promises";
import path from "node:path";
import { NextResponse, type NextRequest } from "next/server";
import { DEMO, DEMO_SAMPLE, REPO, sampleFile } from "@/lib/demo";
import { createClient } from "@/lib/supabase/server";

// Resume / cover letter download: a short-lived signed URL from the private Storage bucket.
export async function GET(request: NextRequest) {
  const key = request.nextUrl.searchParams.get("key") ?? "";
  if (!key.startsWith("out/") || key.includes("..") || !/\.(pdf|md|tex)$/.test(key)) {
    return NextResponse.json({ error: "bad key" }, { status: 400 });
  }
  if (DEMO) {
    try {
      const file = DEMO_SAMPLE ? sampleFile(key) : path.join(REPO, key);
      if (!file) return NextResponse.json({ error: "not found" }, { status: 404 });
      const buf = await readFile(file);
      return new NextResponse(new Uint8Array(buf), {
        headers: { "Content-Type": key.endsWith(".pdf") ? "application/pdf" : "text/plain; charset=utf-8" },
      });
    } catch {
      return NextResponse.json({ error: "not found" }, { status: 404 });
    }
  }
  const supabase = await createClient();
  const { data, error } = await supabase.storage.from("resumes").createSignedUrl(key, 120);
  if (error || !data) return NextResponse.json({ error: error?.message ?? "not found" }, { status: 404 });
  return NextResponse.redirect(data.signedUrl);
}
