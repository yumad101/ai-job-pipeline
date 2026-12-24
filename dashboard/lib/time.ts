// Request-time clock helpers (data loading already opts the route into request-time rendering).
export const nowMs = () => Date.now();
export const daysAgo = (n: number) => new Date(Date.now() - n * 864e5);
