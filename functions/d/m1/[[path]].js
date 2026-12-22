import { gate } from "../../../server/members.js";
// Torchbearer files (#101 to #250, Top 50 Radar and Countdown, Birthday Week): any membership opens them.
export const onRequestGet = gate(1);
