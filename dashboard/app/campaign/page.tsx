import { Suspense } from "react";
import { CampaignCard } from "@/components/campaign-card";
import { getData } from "@/lib/data";
import type { Job } from "@/lib/types";

const COLUMNS: { title: string; statuses: Job["status"][]; hint: string }[] = [
  { title: "Forged", statuses: ["queued"], hint: "Tailored, not yet sent" },
  { title: "On Hold", statuses: ["hold"], hint: "Waiting on a referral or follow-up" },
  { title: "Sent", statuses: ["applied"], hint: "Applications out" },
  { title: "Summoned", statuses: ["interview"], hint: "Interviews" },
  { title: "Crowned", statuses: ["offer"], hint: "Offers" },
  { title: "Fallen", statuses: ["rejected", "skipped", "closed"], hint: "Rejected, skipped or closed" },
];

export default function Campaign() {
  return (
    <div>
      <p className="text-engraved text-xs text-ash">Campaign</p>
      <h1 className="text-engraved mt-1 text-3xl text-silver">The Board</h1>
      <Suspense fallback={<div className="mt-6 h-96 animate-pulse bg-crypt/60" />}>
        <Board />
      </Suspense>
    </div>
  );
}

async function Board() {
  const { jobs } = await getData();
  return (
    <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-6">
      {COLUMNS.map((c) => {
        const items = jobs.filter((j) => c.statuses.includes(j.status) && (j.tailored || !["skipped", "closed"].includes(j.status)))
          .sort((a, b) => (b.fit_score ?? 0) - (a.fit_score ?? 0));
        return (
          <section key={c.title} className="notched min-w-0 border border-edge bg-crypt/70 p-3">
            <div className="flex items-baseline justify-between px-1">
              <h2 className="text-engraved text-sm text-silver">{c.title}</h2>
              <span className="font-mono text-xs text-ash">{items.length}</span>
            </div>
            <p className="px-1 text-[11px] text-dim">{c.hint}</p>
            <ul className="mt-3 max-h-[70dvh] space-y-2 overflow-y-auto pr-1">
              {items.map((j) => <CampaignCard key={j.id} job={j} />)}
            </ul>
          </section>
        );
      })}
    </div>
  );
}
