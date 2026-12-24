// The one place that decides whether a demo mode is on. Shared by proxy.ts (auth bypass), lib/demo.ts and the actions.
// Dev only: NODE_ENV=production always yields no demo, whatever JOBQUEST_DEMO says.
//   JOBQUEST_DEMO=1      committed, invented sample dataset in dashboard/demo/
//   JOBQUEST_DEMO=local  the pipeline's own ../out and ../state
const MODE = process.env.NODE_ENV !== "production" ? process.env.JOBQUEST_DEMO : undefined;
export const DEMO = MODE === "1" || MODE === "local";
export const DEMO_SAMPLE = MODE === "1";
