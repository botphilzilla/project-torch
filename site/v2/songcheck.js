/* Songwriter Studio's own checks: worn-out phrases, syllables, stress and vocal range. Runs on the writer's device as they type, and
   again on the server before a review (server/studio.js). No network, no storage: a lyric goes in, notes come out.
   The phrase list is TORCH's editorial pick of lines Christian writers lean on a lot. It is not a ban list and not chart data. */

/* [what to look for, how it is named, fresh lines of about the same length (within one syllable; test/studio.test.mjs checks)] */
export const CLICHES = [
  ['chains? (?:are |have |will |will all |all |that |must |gonna )?(?:fall|falls|falling|fell|break|breaks|breaking|broke|broken)(?: off| down)?', 'chains fall', ['locks turn', 'doors give']],
  ['break(?:s|ing)? (?:every|my|our|these|those|the|all the|all my) chains?', 'break every chain', ['open the old locks', 'unhook every latch']],
  ['(?:let )?(?:your |the )?fire (?:rain|fall|falls|come|comes)(?:ing)? down', 'fire rain down', ['burn slow in me', 'light the dry wood']],
  ['fall(?:s|ing)? like (?:the )?rain', 'fall like rain', ['soak the cracked ground', 'drip from the eaves']],
  ['oceans? (?:so |too )?deep', 'ocean deep', ['past the last buoy', 'below the light']],
  ['deep(?:er)? (?:than|as) (?:the |any )?(?:ocean|sea)s?', 'deeper than the ocean', ['farther down than anchors', 'under where the maps stop']],
  ['mountains? (?:will |must |can |to |have to |gonna )?(?:move|moves|moved|moving|bow|crumble)', 'mountains move', ['bedrock shifts', 'boulders roll']],
  ['move(?:s|d)? (?:the |every |these |any |my )?mountains?', 'move the mountains', ['shoulder the hill', 'carry off the ridge']],
  ['walls? (?:will |must |are |come |came |all |have to |gonna )*(?:fall|falling|fell|tumbling|crashing|crumble|down)(?: down)?', 'walls come down', ['bricks work loose', 'gates swing wide']],
  ['storms? (?:of life|that rage|rages?|raging|may come|will come|is raging)', 'storms of life', ['rent due and rain', 'four nights, no heat']],
  ['(?:calm|calms|calmed|still|stills|stilled) (?:the|my|every|this) (?:storm|storms|sea|seas|raging sea)', 'calm the storm', ['hush the wind', 'steady the boat']],
  ['(?:through|in|into) (?:the )?(?:fire|flood|flames)(?: and| or)(?: the)? (?:rain|flood|storm|fire|flames)', 'through the fire and the flood', ['from the wreck to the front porch', 'in the smoke and the water']],
  ['walk(?:ed|ing|s)? (?:through|in) (?:the )?(?:fire|flames)', 'walk through the fire', ['cross the hot coals', 'stand in the furnace']],
  ['walk(?:ed|ing|s)? (?:on|upon) (?:the )?waters?', 'walk on water', ['step off the boat', 'stand on the lake']],
  ['(?:out )?(?:up)?on the (?:waters?|waves)', 'upon the waters', ['a yard past the rail', 'out where it is cold']],
  ['(?:darkest|darkness of the) (?:night|nights|hour|valley)', 'darkest night', ['three a.m.', 'no porch light']],
  ['(?:out of|from|through|into) (?:the )?dark(?:ness)?(?: and)? (?:in)?to (?:your |the |his )?(?:marvelous |glorious )?light', 'out of darkness into light', ['the curtains pulled at last', 'eyes that hurt from the morning']],
  ['light (?:of|to|in) (?:the|this|a) (?:dark |darkened )?(?:world|darkness)', 'light of the world', ['lamp in the hall', 'sun on the sill']],
  ['light (?:up |in )?(?:the|my) (?:dark|darkness|night)', 'light up the dark', ['leave the lamp on', 'strike one match']],
  ['shine (?:your |the |his )?light', 'shine your light', ['crack the blinds', 'hold the lamp']],
  ['(?:shadow|valley) of (?:the )?(?:death|shadow)', 'valley of death', ['the last long ward', 'the road with no signs']],
  ['(?:lost|blind) (?:but|and) now (?:i\'m |i am |i |am )?(?:found|see)', 'lost but now found', ['late but let in', 'missed and brought home']],
  ['(?:i once was|i was once|once i was|i was so) lost', 'I once was lost', ['I missed the turn', 'my phone was dead']],
  ['amazing grace', 'amazing grace', ['a grace with teeth', 'unhurried grace']],
  ['grace (?:so |that\'s so |is so )?(?:amazing|unending|never ending|never-ending)', 'grace so amazing', ['grace that kept my seat', 'grace that paid the tab']],
  ['reckless love', 'reckless love', ['love that runs', 'spendthrift love']],
  ['(?:unfailing|never[- ]failing|unending|endless|never[- ]ending|everlasting) love', 'unfailing love', ['love that packed lunch', 'a love that stays put']],
  ['love (?:that )?(?:never|won\'t|will not|will never) (?:fails?|ends?|lets? (?:me )?go|gives? up|runs? out)', 'love never fails', ['love kept my key', 'love waited up']],
  ['never (?:let|lets|letting) (?:me |us )?go', 'never let me go', ['still has hold of my sleeve', 'has my number by heart']],
  ['never (?:leave|leaves|left) (?:me |us )?(?:nor|or|or forsake|nor forsake|alone)(?: forsake)?(?: me| us)?', 'never leave me alone', ['pull a chair up by the bed', 'stay until the lights come on']],
  ['(?:hold|holds|holding|held) (?:me |us |my life |the world |it all )?in (?:your|his) (?:hands?|arms)', 'hold me in Your arms', ['carry me to the car', 'keep Your coat round me']],
  ['(?:in|into|to) (?:your|his) (?:loving |open )?arms', 'in Your arms', ['on Your step', 'at Your door']],
  ['(?:in|into) (?:your|the|his) presence', 'in Your presence', ['with You in the room', 'here at Your table']],
  ['(?:hands|arms) (?:lifted |held |raised |stretched )?(?:up |so )?(?:high|wide)', 'hands lifted high', ['palms up, shaking', 'both hands empty']],
  ['(?:lift|raise|lifting|raising) (?:up )?(?:my|our) (?:hands|voice|voices|hallelujah)', 'lift my hands', ['drop my guard', 'turn my palms up']],
  ['(?:fall|falling|fell|bow|bowing|down) (?:down )?(?:up)?on (?:my|our|bended) knees?', 'fall on my knees', ['sit on the tile', 'fold on the stairs']],
  ['every knee (?:will |shall |must )?bow', 'every knee will bow', ['every crown comes off', 'nobody stays standing']],
  ['at (?:the foot of )?(?:the|your) (?:cross|feet|throne)', 'at Your feet', ['by Your chair', 'on Your floor']],
  ['nail(?:ed|s)? (?:it |them |my sins? )?to (?:the|that|a) (?:cross|tree)', 'nailed to the cross', ['hung up in the sun', 'pinned there at noon']],
  ['(?:washed|wash|washes|covered|cover) (?:me |us |clean )?(?:in|by|with) (?:the|your|his) (?:precious )?blood', 'washed in the blood', ['scrubbed down to skin', 'stained and made clean']],
  ['(?:white|whiter) (?:as|than) (?:the )?snow', 'white as snow', ['clean as bone', 'bright as salt']],
  ['paid (?:the|my|our) (?:price|debt|ransom)(?: for me| for my sins?)?', 'paid the price', ['signed for it', 'took my bill']],
  ['(?:beauty|joy|life|gold) (?:from|for|out of) (?:the |my )?ashes', 'beauty from ashes', ['green in the burn scar', 'a porch on the slab']],
  ['(?:broken|shattered) (?:pieces|vessel|vessels|heart|hearts)', 'broken pieces', ['chipped blue dishes', 'the plate I glued']],
  ['(?:heal|heals|healed|healing|mend|mends|bind) (?:the|my|every|our|all) (?:broken|brokenness|broken hearts?|wounds?)', 'heal the broken', ['set the snapped bone', 'stitch the torn seam']],
  ['(?:heart|soul)s? on fire', 'heart on fire', ['chest like a stove', 'coals in my ribs']],
  ['set (?:my|our|this|a) (?:heart|soul|world|hearts) (?:on fire|ablaze|free)', 'set my heart on fire', ['light the stove in my chest', 'wake up the coals in me']],
  ['(?:open|opened) (?:the |up the |up )?(?:floodgates|flood gates|heavens?)', 'open the heavens', ['unlatch the roof', 'pull back the ceiling']],
  ['(?:heaven|heavens) (?:come|comes|came|touch|touches|invade|invades|meets?) (?:down|earth)', 'heaven come down', ['upstairs come down', 'home move in here']],
  ['(?:fill|filling|flood|shake) (?:this|the) (?:place|room|house|atmosphere)', 'fill this place', ['take a seat', 'use this room']],
  ['(?:holy )?spirit (?:come|fall|move|rain)(?: down)?', 'Spirit come', ['Breath, get in', 'Wind, come through']],
  ['wind(?:s)? and (?:the )?waves', 'wind and waves', ['chop and spray', 'gale and swell']],
  ['(?:stand|standing|stood) (?:up)?on (?:the|christ the|your) (?:solid )?(?:rock|promises|promise|word)', 'stand on the rock', ['boots on poured stone', 'both feet on slate']],
  ['(?:anchor|anchors) (?:for|of|to|in) (?:my|the|our) (?:soul|hope|storm)', 'anchor for my soul', ['weight that keeps me here', 'a knot that won\'t slip']],
  ['(?:way maker|waymaker|make a way|made a way|makes a way)(?: where there (?:is|was|seems to be) no way)?', 'make a way', ['cut a trail', 'find the gap']],
  ['(?:king of kings|lord of lords)(?: and (?:king of kings|lord of lords))?', 'King of kings', ['King in work boots', 'King who kneels']],
  ['(?:name above|above) (?:all|every|all other) (?:names?|other names?)', 'name above all names', ['the name I call at night', 'the first name I say']],
  ['(?:you are |you\'re |he is |he\'s |our god is )?(?:mighty|strong) to save', 'mighty to save', ['quick to the door', 'first on the scene']],
  ['(?:death|grave) (?:has |have )?(?:no (?:hold|sting|power|victory)|lost its sting|is defeated|could not hold|couldn\'t hold)(?: (?:on )?(?:you|him|me))?', 'death has no sting', ['the tomb got robbed', 'the guards woke up late']],
  ['(?:rise|rising|rose|risen|run|ran) (?:up )?(?:from|out of) (?:the |that |my )?graves?', 'rose from the grave', ['past the rolled stone', 'up from the clay']],
  ['(?:empty (?:grave|tomb)|(?:grave|tomb) (?:is |was |lies )?empty)', 'empty grave', ['folded sheets', 'grave clothes left']],
  ['victory (?:is (?:ours|mine|yours)|in (?:jesus|your name))', 'victory is mine', ['the last word is Yours', 'we walked out of there']],
  ['(?:i am|i\'m|we are|we\'re) (?:set |finally |truly )?free(?: indeed)?', 'I am free', ['I walked out', 'I can leave']],
  ['(?:all (?:of )?my days|all my life|forever and ever|forevermore|for all eternity)', 'all my days', ['Monday too', 'till I\'m grey']],
  ['(?:here i am|here i stand)', 'here I am', ['I showed up', 'I\'m still here']],
  ['(?:i )?surrender (?:it )?all', 'surrender all', ['hand You the keys', 'unclench my fist']],
  ['(?:you\'re|you are|he\'s|he is) (?:so |such a )?(?:good (?:good )?(?:to me|father|god)|worthy of (?:it all|all|my praise|our praise))', 'You are so good to me', ['You packed my lunch again', 'You saved me the window seat']],
  ['(?:worthy (?:is|of)|you are worthy|you\'re worthy)(?: the lamb| of praise| of it all)?', 'You are worthy', ['the seat is Yours', 'this one\'s for You']],
  ['(?:wings (?:like|as|of) (?:an? |the )?(?:eagles?|dove)|soar(?:ing)? (?:on|like|with) (?:wings|eagles?|an eagle))', 'wings like eagles', ['legs that hold out', 'one more mile in me']],
  ['(?:new|fresh) (?:mercies|mercy) (?:every|each) (?:morning|day)', 'new mercies every morning', ['coffee on and mercy waiting', 'bread left out again at sunup']],
  ['(?:joy|dancing) (?:comes |will come |is coming )?in the morning', 'joy comes in the morning', ['somebody laughs at breakfast', 'the kitchen light comes on']],
  ['(?:every|each) (?:breath (?:i|we|that i) (?:take|breathe)|beat of my heart)', 'every breath I take', ['breath fogged on the glass', 'each stair on the way']]
].map(([rx, name, alt]) => ({ rx: new RegExp('\\b(?:' + rx + ')\\b', 'gi'), name, alt }));

/* ---- syllables: a rule of thumb for English, with the words worship songs use most fixed by hand ---- */
const FIX = { every: 2, heaven: 2, heavens: 2, power: 2, powers: 2, fire: 1, desire: 2, hour: 1, our: 1, prayer: 1, prayers: 1, jesus: 2, isaiah: 3, zion: 2, israel: 3, being: 2, seeing: 2, holy: 2, hallelujah: 4, alleluia: 4, hosanna: 3, messiah: 3, emmanuel: 4, immanuel: 4, glorious: 3, victorious: 4, savior: 2, saviour: 2, covenant: 3, sovereign: 3, evening: 2, different: 2, chapel: 2, people: 2, little: 2, table: 2, able: 2, lion: 2, giant: 2, quiet: 2, poem: 2, science: 2, create: 2, created: 3, creator: 3, creation: 3, idea: 3, real: 1, really: 2, cruel: 2, fuel: 2, 'i\'m': 1, area: 3, wednesday: 2, business: 2, beloved: 3, blessed: 1, wicked: 2, sacred: 2, naked: 2, hundred: 2, kindred: 2, 'a.m.': 2, something: 2, someone: 2, sometimes: 2, somewhere: 2, somebody: 3, everything: 3, everyone: 3, everybody: 4, everywhere: 3, lonely: 2, homeless: 2, careless: 2, hopeless: 2, forever: 3, forevermore: 4, therefore: 2, wherever: 3, whatever: 3, unhook: 2, furnace: 2, 'spendthrift': 2, pieces: 2, voices: 2, places: 2, graces: 2, faces: 2, houses: 2, mercies: 2, spirit: 2, worthy: 2, 'didn\'t': 2, 'couldn\'t': 2, 'wouldn\'t': 2, 'doesn\'t': 2, 'isn\'t': 2, 'wasn\'t': 2, 'hasn\'t': 2, 'haven\'t': 2, 'shouldn\'t': 2, safely: 2, surely: 2, lately: 2, movement: 2, basement: 2, mary: 2, joseph: 2, zacharias: 4, simeon: 3, anna: 2, eyes: 1, clothes: 1 };
export function syllables(word) {
  let w = String(word).toLowerCase().replace(/[’`]/g, "'").replace(/^[^a-z0-9]+|[^a-z0-9.]+$/g, ''); if (!w) return 0;
  if (FIX[w]) return FIX[w]; w = w.replace(/\.$/, ''); if (FIX[w]) return FIX[w];
  if (/^\d+$/.test(w)) return Math.max(1, w.length); w = w.replace(/'(?:s|re|ve|ll|d|m|t)$/, '').replace(/[^a-z]/g, ''); if (FIX[w]) return FIX[w]; if (!w) return 1;
  let n = (w.replace(/(?:[^laeiouy]es|[^dt]ed|[^l]e)$/, m => m[0]).match(/[aeiouy]+/g) || []).length;
  if (/[cgszx]es$|shes$|ches$/.test(w)) n++; // graces, wishes
  if (/[^aeiouy]les?$/.test(w) && !/[aeiouy]les?$/.test(w)) n = Math.max(n, 2); else if (/[aeiouy]les?$/.test(w) && w.length > 3) n--; // table, but not whole
  if (/[^aeioul]led$/.test(w) && w.length > 4) n = Math.max(n, 2);
  if (/i(?:a|o(?!u?s?n|u)|um|en(?!d|ds)|er|est)/.test(w) && !/(?:ti|ci|si|gi)(?:a|o|en|er)/.test(w) && !/(?:friend|view)/.test(w)) n++; // dial, science
  if (/[iu]e(?:tly|t)$/.test(w) && !/[qg]uet/.test(w)) n++; // quietly
  if (/(?:going|doing|ea(?:tor|ted?)|ying|eing|uing|ism)$/.test(w)) n++;
  return Math.max(1, n);
}
const words = s => String(s).replace(/[’`]/g, "'").split(/[\s—–/-]+/).filter(w => /[a-z0-9]/i.test(w));
export const count = line => words(line).reduce((n, w) => n + syllables(w), 0);

/* ---- the lyric as sections: "[Chorus]" or "Chorus:" names one, a blank line starts the next ---- */
const HEAD = /^\s*[\[(]?\s*(verse|chorus|pre[- ]?chorus|bridge|hook|refrain|tag|intro|outro|vamp|interlude|ending)\b[^\])]{0,20}[\])]?\s*:?\s*$/i;
export function sections(text) {
  const out = []; let cur = null, kind = '';
  String(text || '').replace(/\r\n?/g, '\n').split('\n').forEach((t, i) => {
    const h = t.match(HEAD); if (h) { kind = h[1].toLowerCase().replace(/[- ]/g, ''); cur = null; return }
    if (!t.trim()) { cur = null; return }
    if (!cur) { cur = { kind, lines: [] }; out.push(cur); kind = '' }
    cur.lines.push({ n: i + 1, t: t.trim(), s: count(t) })
  });
  return out
}

/* phrases with their line numbers; the longest match on a line wins where two overlap */
export function findCliches(text) {
  const out = [], used = {};
  for (const sec of sections(text)) for (const l of sec.lines) {
    const line = l.t.replace(/[’`]/g, "'"), hits = [];
    for (const c of CLICHES) for (const m of line.matchAll(c.rx)) hits.push({ a: m.index, z: m.index + m[0].length, phrase: m[0], c });
    hits.sort((x, y) => (y.z - y.a) - (x.z - x.a));
    const keep = []; for (const h of hits) if (!keep.some(k => h.a < k.z && k.a < h.z)) keep.push(h);
    for (const h of keep.sort((x, y) => x.a - y.a)) { const n = used[h.c.name] = (used[h.c.name] ?? -1) + 1, s = count(h.phrase), alt = [...h.c.alt].sort((x, y) => Math.abs(count(x) - s) - Math.abs(count(y) - s))[n % h.c.alt.length]; out.push({ phrase: h.phrase, line_number: l.n, suggestion: alt }) }
  }
  return out
}

const WEAK = new Set('a an the of to and or but in on at by for with from as if than that which is are was were be been am my your his her our their its'.split(' '));
const mid = l => { const s = [...l].sort((a, b) => a - b); return s.length ? s[Math.floor(s.length / 2)] : 0 };
/* lines a room would trip over: too long for one breath, out of step with their neighbours or with the same line of the other verse,
   ending on a word nobody can hold, or a run of small words with nowhere to lean */
export function singability(text) {
  const S = sections(text), notes = new Map(), add = (n, t) => { const x = notes.get(n) || []; if (x.length < 2) x.push(t); notes.set(n, x) }, first = {};
  for (const sec of S) {
    const m = mid(sec.lines.map(l => l.s)), alt = i => mid(sec.lines.filter((_, j) => j % 2 === i % 2).map(l => l.s)), twin = sec.kind === 'verse' ? first.verse : null;
    sec.lines.forEach((l, i) => {
      if (l.s > 16) add(l.n, `${l.s} syllables is a lot for one breath. Split it, or cut to about 12.`);
      else if (sec.lines.length > 2 && Math.abs(l.s - m) >= 4 && Math.abs(l.s - alt(i)) >= 3) add(l.n, `${l.s} syllables beside lines of about ${m}. The melody will have to ${l.s > m ? 'cram' : 'stretch'} here.`);
      const o = twin && twin.lines[i]; if (o && twin.lines.length === sec.lines.length && Math.abs(o.s - l.s) >= 3) add(l.n, `The same line of the first verse (line ${o.n}) has ${o.s} syllables and this one has ${l.s}, so the tune won't match.`);
      const ws = words(l.t).map(w => w.toLowerCase().replace(/[^a-z']/g, '')).filter(Boolean), last = ws[ws.length - 1];
      if (ws.length > 2 && ['a', 'an', 'the', 'of', 'to', 'and', 'or', 'but', 'with', 'from', 'by', 'than'].includes(last)) add(l.n, `Ends on “${last}”, which is hard to hold. Land on a stronger word.`);
      let run = 0; for (const w of ws) { run = WEAK.has(w) ? run + 1 : 0; if (run === 4) { add(l.n, 'Four small words in a row leave nowhere for the stress to land.'); break } }
      if (ws.filter(w => syllables(w) >= 4).length > 1) add(l.n, 'Two long words in one line are hard for a room to sing together.');
    });
    if (sec.kind && !first[sec.kind]) first[sec.kind] = sec
  }
  return [...notes].sort((a, b) => a[0] - b[0]).map(([line_number, n]) => ({ line_number, note: n.join(' ') }))
}

/* ---- vocal range ---- */
const STEP = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 }, NAMES = ['C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B'];
export const midi = s => { const m = String(s || '').trim().replace('♯', '#').replace('♭', 'b').match(/^([a-gA-G])([#b]?)([0-8])$/); return m ? 12 * (+m[3] + 1) + STEP[m[1].toUpperCase()] + (m[2] === '#' ? 1 : m[2] === 'b' ? -1 : 0) : null };
export const note = n => NAMES[((n % 12) + 12) % 12] + (Math.floor(n / 12) - 1);
export const clean = s => { const m = String(s || '').trim().replace('♯', '#').replace('♭', 'b').match(/^([a-gA-G])([#b]?)([0-8])$/); return m ? m[1].toUpperCase() + m[2] + m[3] : '' };
export const ROOM = ['A3', 'D5']; // comfortable for most of a room; men sing the same tune an octave down
const semis = n => `${n} ${n === 1 ? 'half step' : 'half steps'}`;
export function range(low, high) {
  const lo = midi(low), hi = midi(high), [A, Z] = ROOM.map(midi); if (lo == null || hi == null) return null;
  if (lo > hi) return { ok: false, title: 'Those two are swapped', text: `${clean(low)} is higher than ${clean(high)}.` };
  const span = hi - lo, room = Z - A, put = d => `${note(lo + d)} to ${note(hi + d)}`;
  if (lo >= A && hi <= Z) return { ok: true, title: 'Fits a room', text: `${clean(low)} to ${clean(high)} sits inside ${ROOM[0]} to ${ROOM[1]}, where most people can sing along.` };
  if (span > room) return { ok: false, title: 'Too wide for a room', text: `This melody covers ${semis(span)}. A room is comfortable with about ${room}. Bring the top note down or the bottom one up by ${semis(span - room)}, or keep it as a solo.` };
  if (lo >= A - 12 && hi <= Z - 12) return { ok: true, title: 'Fits a room', text: `Sung here it suits lower voices. Higher voices take it an octave up, ${put(12)}.` };
  const d = hi > Z ? Z - hi : A - lo;
  if (Math.abs(d) > 11) { const o = Math.round(-d / 12) * -12, r = range(note(lo + o), note(hi + o)); return { ok: false, title: d < 0 ? 'Very high for a room' : 'Very low for a room', text: `Try writing it an octave ${d < 0 ? 'lower' : 'higher'}, ${put(o)}.${r && !r.ok && r.shift ? ` Then shift the key ${semis(Math.abs(r.shift))}.` : ''}`, shift: o } }
  return { ok: false, title: d < 0 ? 'Top notes are high for a room' : 'Low notes are low for a room', text: `Move the key ${d < 0 ? 'down' : 'up'} ${semis(Math.abs(d))} and it runs ${put(d)}, which most people can sing.`, shift: d }
}

/* ---- "Luke 2:36-38", "Ps 23", "1 cor 13:4": a passage the writer typed, or null ---- */
export const BOOKS = 'Genesis|Exodus|Leviticus|Numbers|Deuteronomy|Joshua|Judges|Ruth|1 Samuel|2 Samuel|1 Kings|2 Kings|1 Chronicles|2 Chronicles|Ezra|Nehemiah|Esther|Job|Psalms|Proverbs|Ecclesiastes|Song of Solomon|Isaiah|Jeremiah|Lamentations|Ezekiel|Daniel|Hosea|Joel|Amos|Obadiah|Jonah|Micah|Nahum|Habakkuk|Zephaniah|Haggai|Zechariah|Malachi|Matthew|Mark|Luke|John|Acts|Romans|1 Corinthians|2 Corinthians|Galatians|Ephesians|Philippians|Colossians|1 Thessalonians|2 Thessalonians|1 Timothy|2 Timothy|Titus|Philemon|Hebrews|James|1 Peter|2 Peter|1 John|2 John|3 John|Jude|Revelation'.split('|');
export function passage(ref) {
  const m = String(ref || '').trim().toLowerCase().replace(/[–—]/g, '-').replace(/^(i{1,3}|1st|2nd|3rd|first|second|third) /, (_, a) => ({ i: 1, ii: 2, iii: 3, '1st': 1, '2nd': 2, '3rd': 3, first: 1, second: 2, third: 3 })[a] + ' ').match(/^((?:[1-3] ?)?[a-z][a-z .]*?)\.? ?(\d{1,3})(?:[:.](\d{1,3})(?: ?- ?(\d{1,3}))?)?$/);
  if (!m) return null; const k = m[1].replace(/[ .]/g, ''), N = BOOKS.map(b => b.toLowerCase().replace(/ /g, '')), A = { mt: 39, mk: 40, lk: 41, jn: 42, phil: 49, phm: 56, jas: 58, songofsongs: 21, sos: 21, jdg: 6, gn: 0, ex: 1, dt: 4, ezk: 25, dn: 26 };
  const b = k in A ? A[k] : N.indexOf(k) >= 0 ? N.indexOf(k) : k.replace(/^\d/, '').length > 1 ? N.findIndex(n => n.startsWith(k)) : -1; if (b < 0) return null;
  const c = +m[2], v = +m[3] || 0, w = Math.max(v, +m[4] || v); return { b, c, v, w, ref: `${BOOKS[b] === 'Psalms' ? 'Psalm' : BOOKS[b]} ${c}${v ? ':' + v + (w > v ? '-' + w : '') : ''}` }
}
/* its words, from that book's file in site/bible/ (chapters of verses) */
export function verses(book, p, max = 1500) { const ch = p && book && book[p.c - 1]; if (!ch || p.v > ch.length) return ''; const t = (p.v ? ch.slice(p.v - 1, p.w) : ch).join(' ').replace(/\s+/g, ' ').trim(); return t.length > max ? t.slice(0, max).replace(/\s\S*$/, '') + ' …' : t }

/* Scores from the rules above alone. The preview shows these, marked as samples, because it does not call the AI. */
export function ruleScores(d, passage = '') {
  const S = sections(d.lyrics), L = S.flatMap(s => s.lines), n = Math.max(1, L.length), cap = x => Math.max(5, Math.min(95, Math.round(x)));
  const norm = t => t.toLowerCase().replace(/[^a-z' ]/g, '').trim(), seen = {}; L.forEach(l => seen[norm(l.t)] = (seen[norm(l.t)] || 0) + 1);
  const rep = Object.values(seen).filter(x => x > 1).length, ti = norm(d.title || ''), inTitle = ti.length > 2 && ti !== 'untitled' && L.some(l => norm(l.t).includes(ti)), short = L.filter(l => l.s <= 9).length / n;
  const cl = findCliches(d.lyrics).length, sn = singability(d.lyrics).length, stem = t => new Set((t.toLowerCase().match(/[a-z]{4,}/g) || []).map(w => w.slice(0, 5)).filter(w => !/^(?:that|with|this|have|will|unto|them|they|from|when|were|your|shall|which|their|there|upon|thou|thee|hath)$/.test(w)));
  const P = stem(passage), Y = stem(d.lyrics || ''), hit = [...P].filter(w => Y.has(w)).length;
  return { score_hook: cap(42 + 8 * Math.min(3, rep) + (inTitle ? 14 : 0) + 16 * short), score_originality: cap(88 - 150 * cl / Math.max(8, n)), score_singability: cap(90 - 110 * sn / Math.max(6, n)), score_scripture: P.size ? cap(35 + 60 * Math.min(1, hit / Math.min(6, P.size))) : null }
}
export default { BOOKS, passage, verses, CLICHES, syllables, count, sections, findCliches, singability, midi, note, clean, range, ruleScores, ROOM };
