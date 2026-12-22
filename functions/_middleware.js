// The gate in front of the member files (rules in server/members.js). It has to be here and not in functions/d: Cloudflare
// serves a file under odd spellings of its address (d//m2/radar.json) without running a folder's function, but always runs this.
// The private preview replaces this file with its passphrase lock (preview/_middleware.js), so every tier can be tried there.
import { guard } from "../server/members.js";
export const onRequest = guard;
