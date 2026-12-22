import { gate } from "../../../server/members.js";
// Pro files (full Radar, Countdown, Insights, Scripture Map, one-sheet details): Pro and Team only.
export const onRequestGet = gate(2);
