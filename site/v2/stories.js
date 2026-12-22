/* TORCH Magazine stories. Figures are TORCH's own; these three were measured Dec 20 to 21, 2026 (site/d/insights.json, smap.json,
   miles.json that night) and approved by Philip on Dec 22, 2026.
   status       'live' = public, 'draft' = only on the preview site. A new story starts as a draft; Philip approves each one.
   hero_image   a photo in site/img/mag/, 16:9, WebP, about 1600x900 and under 250 KB, e.g. 'psalms.webp'. Empty = the navy and flame
                card drawn from the story's own numbers. Add hero_alt (what the photo shows) and hero_credit with it.
                TORCH's own or licensed photos only: never a YouTube thumbnail with anything added to it.
   After adding a story: node scripts/mag_cards.js, which draws the share picture for stories without a photo. */
const A = (k, n) => ({ live: k, n });
const list = [
  { id: 'global-shift', status: 'live', hero_image: '', cat: 'The numbers', date: '2026-12-21', min: 3, t: 'Two in five daily views now belong to Latin and Afrogospel', dek: 'The center of Christian music on YouTube is not where the industry looks for it.', hero: ['38.8%', 'of daily Christian music views go to Latin and Afrogospel artists'],
    body: [
      { p: 'Ask someone in the business to name the sound of Christian music and you will probably hear about Nashville. Look at what people pressed play on over one December day and you get a different answer.' },
      { p: 'Between December 20 and 21, TORCH measured about 47.7 million new views across the Christian songs and artist videos it tracks. Latin artists took 24.1% of them. Afrogospel took 14.7%. Together that is 38.8%, close to two in every five plays, and more than CCM and gospel combined.' },
      { bars: [['Praise & Worship', 24.5], ['Latin', 24.1], ['Afrogospel', 14.7], ['CCM / Pop', 14.2], ['Gospel', 12.3], ['Hip-Hop', 5.1], ['Rock & Metal', 3.2]], cap: 'Share of daily views by genre, December 20 to 21. TORCH genre tags.' },
      { h: 'Fewer artists, bigger audiences' },
      { p: 'The Latin number comes from a small group. TORCH measured gains for 72 Latin artists that day, against 498 in CCM and pop. Brazil does most of the lifting: it holds 20.5% of all daily views by artist home country, second only to the United States at 41%.' },
      { q: '72 Latin artists drew more of the day than 498 in CCM and pop.' },
      { p: 'At least four of the ten biggest artists on the Daily chart that night sing in Portuguese.' }, { cards: [A('jullianysouza', 'Julliany Souza'), A('gabrielarocha', 'Gabriela Rocha'), A('fernandinho', 'Fernandinho')] },
      { h: 'Africa is not one scene' },
      { p: 'Afrogospel on TORCH takes in Nigeria, Rwanda, South Africa, Tanzania and DR Congo, among others. Israel Mbonyi of Rwanda led the genre on December 21. South Africa’s Spirit of Praise sat second, two places higher than the day before.' }, { cards: [A('israelmbonyi', 'Israel Mbonyi'), A('spiritofpraise', 'Spirit of Praise'), A('joellwaga', 'Joel Lwaga')] },
      { h: 'What this does not say' },
      { p: 'This is a snapshot, not a trend line. TORCH began daily tracking on December 17, so we can tell you how big these scenes are today and not yet how fast they grew to get here. It also counts where artists are from. YouTube does not tell us where the viewers are.' },
      { p: 'Even so, one day this lopsided is worth a second look from anyone booking a festival, building a playlist or signing an artist for next year.' }], note: 'Method: views gained on the same videos between two daily readings. Shares cover every tracked artist video. Genres and home countries are TORCH tags.' },
  { id: 'psalms', status: 'live', hero_image: '', cat: 'Scripture', date: '2026-12-21', min: 3, t: 'The Psalms are still the songbook', dek: 'One book of the Bible accounts for a quarter of all Scripture-tied listening on TORCH.', hero: ['6.6M', 'daily views on songs that draw on the Psalms'],
    body: [
      { p: 'Three thousand years ago the Psalms were written to be sung. On December 21 they still were, about 6.6 million times in a day.' },
      { p: 'TORCH matches songs to the passages they draw on. About 60% of the day’s views went to songs with a clear Scripture tie. A quarter of those, 25.3%, trace back to the Psalms. No other book comes close: John is second with 7.3%, then Revelation at 7.2% and Luke at 6.9%.' },
      { bars: [['Psalms', 25.3], ['John', 7.3], ['Revelation', 7.2], ['Luke', 6.9], ['Isaiah', 6.8], ['Romans', 5.6], ['Matthew', 5.0], ['Exodus', 4.5]], cap: 'Share of Scripture-tied daily views by book, December 20 to 21.' },
      { h: 'Not only the 23rd' },
      { p: 'Psalm 23 leads, as you would expect, with 15% of the Psalms total. After that it spreads out. Psalm 34 and Psalm 150 hold 8% each, then Psalm 40 at 7%. The rest is shared by more than 1,900 songs.' },
      { q: 'More than 1,900 songs on TORCH reach for the Psalms first.' },
      { p: 'The biggest of them that day was “Praise” by Elevation Worship. Isaias Saad’s Portuguese “Bondade de Deus” came next, which is a reminder that the songbook travels.' }, { cards: [A('elevationworship', 'Elevation Worship'), A('isaiassaad', 'Isaias Saad'), A('philwickham', 'Phil Wickham')] },
      { h: 'The quiet books' },
      { p: 'Seven books had no song leading with them that day: Ezra, Obadiah, Nahum, 2 Thessalonians, Philemon, and 2 and 3 John. If you write songs, that is an open invitation.' }, { link: ['#scripture-map', 'See all 66 books on The Scripture Map'] }], note: 'Method: each song counts once, under the main passage it draws on, so the books add up to the whole. Matches are made by TORCH and checked over time. Song lyrics are never shown.' },
  { id: 'milestones', status: 'live', hero_image: '', cat: 'Milestones', date: '2026-12-21', min: 2, t: '45 songs, one week, and a lot of round numbers', dek: 'From a Congolese worship anthem nearing 50 million to a wave of first-time 100Ks.', hero: ['45', 'songs on pace to pass a YouTube milestone by December 28'],
    body: [
      { p: 'Round numbers are a little silly and everybody loves them. At the pace TORCH measured on December 21, 45 Christian songs will cross one before December 28.' },
      { p: 'The biggest is Dena Mwana’s “Saint Esprit.” The Congolese singer’s song is 99.85% of the way to 50 million views, about three days out.' }, { cards: [A('denamwana', 'Dena Mwana'), A('spiritofpraise', 'Spirit of Praise'), A('marvinsapp', 'Marvin Sapp')] },
      { h: 'Five songs closing in on 10 million' },
      { p: 'Spirit of Praise should get there first with “Jeso Rato La hao,” in two to three days. Isadora Pompeo’s “Ovelha Em Treinamento” is right behind. Factor de Cambio’s “Aparto Todo,” Marvin Sapp’s “Praise Him In Advance” and Dunsin Oyekan’s “Nagode” are due later in the week.' },
      { bars: [['50 million', 1], ['10 million', 5], ['5 million', 3], ['1 million', 8], ['500 thousand', 11], ['100 thousand', 17]], cap: 'Songs due to pass each mark within seven days, as of December 21.', raw: 1 },
      { q: 'The artists come from a dozen countries.' },
      { p: 'Eight more are about to reach their first million, from Esther Smith and Ryan Ellis to David Phelps and Mack Brock. Another 17 are nearing 100,000, the mark where a new song usually starts to travel on its own.' }, { link: ['#countdown', 'Watch every countdown live'] },
      { p: 'Paces change. A song that slows down will miss its date, and one that catches fire will beat it.' }], note: 'Method: views left to the milestone, divided by views gained on the latest day. Only songs measured on every daily reading are included.' }
];
export default { list };
