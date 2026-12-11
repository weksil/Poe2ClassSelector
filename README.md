# Ascendancy Roulette

<p align="center">
  <a href="https://weksil.github.io/Poe2ClassSelector/">
    <img src="https://img.shields.io/badge/%E2%96%B6%20Open%20the%20roulette-weksil.github.io-c8a050?style=for-the-badge&labelColor=1a1410" alt="Open the roulette" height="56">
  </a>
</p>

One-page site: a roulette wheel that picks an ascendancy class and generates a character nickname. It covers both games, switched with the toggle in the header — **Path of Exile 2** (27 ascendancies, game version 1.0.0) and **Path of Exile** (21 ascendancies).

- Open `index.html` in a browser, or serve the folder statically, e.g. `python -m http.server`.
- Wheel sectors show *ascendancy + character class*; after the spin the page background switches to the class art, the drawn name rises off the hub and its own sector on the wheel is switched on — the same as the last one standing gets in a knockout run.
- The sectors are laid out in a fresh random order on every page load, with a plain random comparator, since this is only the visual arrangement.
- The page opens already showing whichever ascendancy the pointer happens to be aiming at, art and tree included.
- Two modes, side by side above the button. **Single roll** draws one ascendancy. **Elimination** knocks the sector under the pointer off the wheel on every spin — the remaining sectors widen, the panel keeps the ladder of who went out and in which place, and the last one standing is crowned. Every round waits for a click: the button and the wheel itself read *Spin again*, and *Start over* once there is a winner.
- **Minimum spin** sets the least number of seconds a spin may last (2–60). The wheel cruises at full speed until only the braking is left to do, so the drawn sector still arrives under the pointer with no jump in speed; a short minimum shortens the braking too, so asking for a quick spin really gets one.
- A knockout throws an ember burst in the colours of the character class off the pointer, shakes the wheel and strikes the name through. Those embers live on one full-screen canvas that only animates while something is alive on it.
- Winning is not a shower of sparks but the sector itself coming on: the rest of the wheel goes dark, the winning wedge fills with gold from the hub outwards, beats a few times and then simply stays lit until the next spin. Reduced motion gets the lit sector without the run-up, and the fitted label sizes are cached since the wheel is now redrawn every frame while it plays.
- A badge beside the title links to [twitch.tv/blindermine](https://www.twitch.tv/blindermine), the channel this is made for. It loads the channel picture: decapi.me answers with the current Twitch CDN url, unavatar.io serves the picture itself if it does not, and the Twitch glyph stays in place if neither answers — nothing on the page waits on either service.
- The wheel clacks once for every sector edge that passes the pointer, the way a peg wheel does. The knock is synthesised in the Web Audio API — a short noise burst through a bandpass, louder and brighter the faster the wheel goes — so there is no audio file to load. The speaker button mutes it, and the choice is remembered.
- The sparkle button turns the effects off: no bursts, no labels, no shake, no lit sector, and whatever is in the air at that moment is cleared. It is remembered too, and the browser's reduced-motion setting still turns the particles off on its own.
- The pointer is hinged at its base and rides the sectors like the flapper of a peg wheel: an edge drags it along the way the wheel turns, a spring pulls it back once the edge clears, and on the way back it slaps against the rim instead of swinging freely, in step with the clack. It rides held over while the wheel is fast and flicks once per sector as it slows. The knock is the same event as the sound, so the pointer keeps swinging with the sound muted; only reduced-motion turns it off.
- The wheel line-up is editable: the panel lists every class of the active game, clicking one takes it off the wheel or puts it back. Two always stay on, and the choice is kept per game between visits.
- Language selector with the 9 languages of the official language switcher on pathofexile2.com.
- Randomness comes from the random.org HTTP API (true random numbers). If random.org is unreachable, the page falls back to `crypto.getRandomValues` and says so in the status line.
- The wheel starts turning on the click itself: it spins freely while random.org is being asked, then brakes onto the drawn sector, so the button never feels like it is waiting for the network. The sector is drawn on the wheel as it currently stands, so a knocked-out one can never come up again.
- Nickname generator builds Path-of-Exile-compatible names (3–23 characters, letters and underscores), flavoured by the rolled character class.
- The result card draws the ascendancy passive tree the way poe2db and poedb do: the round class art with the nodes and their connections on top. Nodes that sit on the same spot are alternatives, like the four warbands of the Master at Arms: one set shows at a time with a small 1/4 counter, and clicking any of them brings up the next set. Hovering or tapping a node opens a Path-of-Exile-style tooltip with its name and effect in the selected language. A node that grants a skill — in both games, whether it grants, triggers or supports it — shows it the way poe2db does: the skill icon on the line that names it and the skill's gem card beside the node card — tags, level, cost, cooldown, description, the stats of each part of the skill and the quality bonus. The cards sit side by side where the screen has room; a node with two skills (Chieftain's Tukohama, War's Herald) puts its own card on top and the two skills side by side under it when that fits better, and on a phone everything stacks. The skill name in the node line is highlighted only where the line spells it exactly; a declined form (Russian *Метки убийцы*) keeps just the icon. An effect the node grants that has a description of its own — Sands of Time, Jade, Combo, Tailwind, Volatility, the Flames of Chayula and the like, 41 in Path of Exile 2 and 2 in Path of Exile — gets a card of its own with that description, taken from the keyword popups of poe2db and poedb, and its word in the node line is underlined. Generic game terms the sites also link (Hit, Armour, Spell…) are left out, so a node never turns into a stack of glossary cards.

## Settings and privacy

Language, game, mode, minimum spin, sound, effects and the per-game wheel line-up all survive between
visits. They live in one `localStorage` entry, `poe-roulette-prefs`, and nowhere else: no cookies, no
identifier, no third-party storage, nothing sent anywhere. An earlier visit's one-key-per-setting
layout is folded into it on first load and the old keys are removed.

This is storage of preferences the user asked for, which under the ePrivacy rules needs no consent
banner — so there is none, and the page is built to keep it that way:

- Nothing is written until the user actually changes something. A first visit stores nothing at all;
  a language merely guessed from the browser is applied but never saved.
- Only the user's own choices are kept. The single timestamp in the entry exists to expire it and for
  nothing else — no identifier, no history, no counters.
- The entry is dropped on the next load once it is a year untouched.
- The footer says in every language what is kept and where, and clears it on request.
- Storage that is blocked — private mode, a locked-down browser — is not an error: the page runs on
  its defaults.

The page still asks three third parties for things over the network: random.org for the draw,
decapi.me or unavatar.io for the channel picture, and Google Fonts for the two typefaces. Those are
requests, not storage, but they do show the visitor's IP to those hosts. Self-hosting the fonts would
be the one that removes a third party for every visitor.

## Data

Each game has one data file, fetched only when that game is selected.

- `data/poe2.js` — 27 ascendancies, 498 tree nodes. Class names are the official translations from the pathofexile2.com locale dictionaries; trees come from the ascendancy SVG and passive list on the localized class pages of [poe2db.tw](https://poe2db.tw/us/Ascendancy_class).
- `data/poe1.js` — 21 ascendancies, 390 tree nodes, all of it from the localized class pages of [poedb.tw](https://poedb.tw/us/Ascendancy_class).

Each file holds the class list, the ascendancy and character names in 9 languages, and per tree the viewBox, node coordinates, connections and the name plus description of every node in 9 languages. System lines are left out of the node text: the internal stat ids the sites keep hidden (`max jade stacks [10]`) and the few bare untranslated identifiers they print as is (`generic_buff_aura`) — in Path of Exile 2 and 8 lines in Path of Exile. The skill cards leave out the hidden stats poe2db folds away the same way.

- `data/poe2-skills/<lang>.js` — the 90 skills Path of Exile 2 ascendancy nodes grant, from the gem popups on poe2db.tw, and 53 effects with a description of their own, from its keyword popups (`k:1`, with `a` the words the node text uses for them).
- `data/poe1-skills/<lang>.js` — the 12 skills and support gems Path of Exile ascendancy nodes grant or trigger, from the gem popups on the poedb.tw skill pages, and 2 effects from its keyword popups.

One file per language, so only the current one is fetched, and only once a tree that needs it is shown. A node lists its skills and effects as `[line, key]` pairs (`s` in the node text), the line being the one that names them.

Where the source has no translation the page falls back to English. In Path of Exile 2 that is only the skill card of Izaro's Prototype, which poe2db does not fill in yet: it keeps the English text taken from the patch notes. For the same reason The Grand Heist lists only two of its three choices: poe2db leaves the first one, Maligaro's Perfection, empty.

### Updating the data

`python tools/import_poe2db.py` rebuilds `data/poe2.js`, `data/poe2-skills/*.js` and the Path of Exile 2 art, node and skill icons from poe2db.tw: the class list, every ascendancy page in the 9 languages, the gem popups and the keyword popups. It needs nothing beyond Python 3.9+.

- Pages are cached in `tools/.cache/` (ignored by git); `--refresh` downloads them again, which is what a new game patch needs.
- `--out DIR --no-assets` writes the data elsewhere and touches no asset, for comparing a run with what is in the repository.
- A new ascendancy on poe2db is added to the wheel by itself, its names taken from the localized class lists; the official translations already in the file are kept.
- A class poe2db has no tree for keeps the tree it has. Round art follows poe2db for every imported tree, since the nodes are placed on it; wide art and icons are only downloaded when missing, and icons no tree uses any more are deleted.
- Effects with a card of their own are every keyword a node links to except the generic game terms listed in `tools/generic_keywords.json`. The run prints the effects it has not seen before: a generic one goes into that list.

## Assets

- `assets/poe2/bg/*.webp` — wide class artworks used as the page background. `assets/poe2/art/*.webp` — round ascendancy illustrations used in the result card and as the tree background. Abyssal Lich has no wide art, so its illustration serves as the background too. The wide art of the four 1.0.0 ascendancies comes from the official press kit and the class panels of the full release.
- `assets/poe1/bg/*.webp` — the round ascendancy-screen medallion of each class, used for the tree, the result card, and as the page background where it is blown up to fill the screen, capped at three times the size it would need to fit.
- `assets/<game>/nodes/*.webp` — passive node icons, 289 for Path of Exile 2 and 271 for Path of Exile.
- `assets/<game>/skills/*.webp` — the icons of the granted skills, 90 for Path of Exile 2 and 12 for Path of Exile.
- `assets/<game>/ui/` — the node frames, plus the centre ornament of the Path of Exile ascendancy panel.

Class names and art © Grinding Gear Games. Art hosted by poe2db.tw and poedb.tw.
