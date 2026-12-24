// Which pasted job links the cloud routine can read, and the job id each one becomes.
// Must stay in step with pipeline/sources/manual.py (normalize_url, classify, paste_id).

export const MAX_LINKS = 25;  // the pipeline's hard cap per run
export const MIN_PASTE = 200; // a pasted description shorter than this is probably not the whole posting

export type Site = "linkedin" | "greenhouse" | "lever" | "ashby" | "yc" | "paste";

export const SITE_LABEL: Record<Site, string> = {
  linkedin: "LinkedIn", greenhouse: "Greenhouse", lever: "Lever", ashby: "Ashby", yc: "YC", paste: "Paste description",
};

const TRACKING = new Set(["ref", "refid", "src", "source", "trk", "trackingid", "gclid", "fbclid", "gh_src", "lever-source",
  "lever-origin", "utm", "origin", "from", "referrer", "position", "pagenum", "eid", "trkinfo"]);
const GH_HOSTS = new Set(["boards.greenhouse.io", "job-boards.greenhouse.io", "job-boards.eu.greenhouse.io", "boards.eu.greenhouse.io"]);
const UUID = /^[0-9a-f-]{36}$/;

// Python's urlencode (quote_plus): only letters, digits and _.-~ stay as they are.
const enc = (s: string) =>
  encodeURIComponent(s).replace(/[!'()*]/g, (c) => "%" + c.charCodeAt(0).toString(16).toUpperCase()).replace(/%20/g, "+");

/** https, lower-case host without www., no fragment, no trailing slash, tracking params dropped, rest sorted. */
export function normalizeUrl(raw: string): string | null {
  let u: URL;
  try {
    u = new URL(raw.trim());
  } catch {
    return null;
  }
  if (u.protocol !== "https:" && u.protocol !== "http:") return null;
  const host = u.hostname.toLowerCase().replace(/^www\./, "");
  const path = u.pathname.replace(/\/+$/, "");
  const q = [...u.searchParams.entries()]
    .filter(([k, v]) => v !== "" && !k.toLowerCase().startsWith("utm_") && !TRACKING.has(k.toLowerCase()))
    .sort(([a, x], [b, y]) => (a < b ? -1 : a > b ? 1 : x < y ? -1 : x > y ? 1 : 0));
  const qs = q.map(([k, v]) => `${enc(k)}=${enc(v)}`).join("&");
  return `https://${host}${path}${qs ? `?${qs}` : ""}`;
}

/** Site and native id of a normalized link; `paste` = the routine can't read it, so the description is needed. */
export function classify(norm: string): { site: Site; id: string } {
  const u = new URL(norm);
  const host = u.hostname;
  const parts = u.pathname.split("/").filter(Boolean);
  const q = u.searchParams;
  if (host.endsWith("linkedin.com")) {
    const cur = q.get("currentJobId") ?? "";
    if (/^\d+$/.test(cur)) return { site: "linkedin", id: cur };
    const m = parts[0] === "jobs" && parts[1] === "view" ? /(\d{6,})$/.exec(parts[2] ?? "") : null;
    if (m) return { site: "linkedin", id: m[1] };
  }
  if (GH_HOSTS.has(host)) {
    if (parts.length >= 3 && parts[1] === "jobs" && /^\d+$/.test(parts[2])) return { site: "greenhouse", id: parts[2] };
    if (parts[0] === "embed" && parts[1] === "job_app" && q.get("for") && /^\d+$/.test(q.get("token") ?? ""))
      return { site: "greenhouse", id: q.get("token")! };
  }
  if (host === "jobs.lever.co" && parts.length >= 2 && UUID.test(parts[1])) return { site: "lever", id: parts[1] };
  if (host === "jobs.ashbyhq.com" && parts.length >= 2 && UUID.test(parts[1])) return { site: "ashby", id: parts[1] };
  if (host === "ycombinator.com" && parts.length >= 4 && parts[0] === "companies" && parts[2] === "jobs") {
    const m = /^([A-Za-z0-9]+)-/.exec(parts[3]);
    if (m) return { site: "yc", id: m[1] };
  }
  return { site: "paste", id: "" };
}
