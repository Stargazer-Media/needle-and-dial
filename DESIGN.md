---
name: Needle & Dial
description: A poster for every radio station, printed live in its own four inks; tuning is the press coming into register.
colors:
  stock: "#f2e5ca"
  stock-night: "#e8dabb"
  key: "#2a191c"
  stop: "#b3301f"
  trouble: "#8c2317"
  ground-night: "#2a191c"
  key-night: "#aabaa4"
  stop-night: "#e0654a"
  trouble-night: "#f2a48e"
  power-ink-night: "#1d110d"
  whox-ground: "#7da394"
  whox-first: "#8a281c"
  whox-second: "#46606a"
  whox-key: "#2a191c"
typography:
  headline:
    fontFamily: "Archivo, 'Archivo Fallback', Arial, sans-serif"
    fontSize: "clamp(40px, 7vw, 92px)"
    fontWeight: 900
    fontVariation: "'wdth' 125"
    lineHeight: 0.95
    letterSpacing: "-0.04em"
  mark:
    fontFamily: "Archivo, 'Archivo Fallback', Arial, sans-serif"
    fontSize: "30px"
    fontWeight: 900
    fontVariation: "'wdth' 125"
    lineHeight: 1
    letterSpacing: "-0.03em"
  frequency:
    fontFamily: "Archivo, 'Archivo Fallback', Arial, sans-serif"
    fontSize: "36px"
    fontWeight: 900
    fontVariation: "'wdth' 125"
    letterSpacing: "-0.035em"
  station:
    fontFamily: "Archivo, 'Archivo Fallback', Arial, sans-serif"
    fontSize: "27px"
    fontWeight: 600
    fontVariation: "'wdth' 112"
    lineHeight: 1.1
    letterSpacing: "-0.01em"
  call:
    fontFamily: "Archivo, 'Archivo Fallback', Arial, sans-serif"
    fontSize: "36px"
    fontWeight: 900
    fontVariation: "'wdth' 112"
    lineHeight: 1
    letterSpacing: "-0.04em"
  title:
    fontFamily: "Archivo, 'Archivo Fallback', Arial, sans-serif"
    fontSize: "24px"
    fontWeight: 800
    lineHeight: 1.08
    letterSpacing: "-0.025em"
  subhead:
    fontFamily: "Archivo, 'Archivo Fallback', Arial, sans-serif"
    fontSize: "24px"
    fontWeight: 800
    fontVariation: "'wdth' 112"
    lineHeight: 1.2
    letterSpacing: "-0.02em"
  foot:
    fontFamily: "Archivo, 'Archivo Fallback', Arial, sans-serif"
    fontSize: "18px"
    fontWeight: 800
    fontVariation: "'wdth' 118"
    lineHeight: 1
  part:
    fontFamily: "Archivo, 'Archivo Fallback', Arial, sans-serif"
    fontSize: "21px"
    fontWeight: 800
    fontVariation: "'wdth' 108"
    lineHeight: 1.2
  body:
    fontFamily: "Archivo, 'Archivo Fallback', Arial, sans-serif"
    fontSize: "17px"
    fontWeight: 400
    lineHeight: 1.5
  listing:
    fontFamily: "Archivo, 'Archivo Fallback', Arial, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.3
  ticket:
    fontFamily: "Archivo, 'Archivo Fallback', Arial, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.3
  control:
    fontFamily: "Archivo, 'Archivo Fallback', Arial, sans-serif"
    fontSize: "15px"
    fontWeight: 700
  label:
    fontFamily: "Archivo, 'Archivo Fallback', Arial, sans-serif"
    fontSize: "14px"
    fontWeight: 700
  figure:
    fontFamily: "Archivo, 'Archivo Fallback', Arial, sans-serif"
    fontSize: "13px"
    fontWeight: 600
  stamp:
    fontFamily: "Archivo, 'Archivo Fallback', Arial, sans-serif"
    fontSize: "18px"
    fontWeight: 900
    fontVariation: "'wdth' 76"
    lineHeight: 0.9
  stamp-name:
    fontFamily: "Archivo, 'Archivo Fallback', Arial, sans-serif"
    fontSize: "12px"
    fontWeight: 700
    fontVariation: "'wdth' 75"
rounded:
  none: "0"
  round: "50%"
spacing:
  gutter: "max(2.4vw, 14px)"
  column: "1240px"
  section: "72px"
  section-phone: "48px"
  deck-column: "20px"
  deck-row: "10px"
  wall: "22px"
components:
  power-button:
    backgroundColor: "{colors.stop}"
    textColor: "{colors.stock}"
    rounded: "{rounded.round}"
    size: "104px"
  power-button-on:
    backgroundColor: "{colors.key}"
    textColor: "{colors.stock}"
  ticket:
    backgroundColor: "{colors.stock}"
    textColor: "{colors.key}"
    rounded: "{rounded.none}"
    height: "186px"
    padding: "10px 20px 8px 0"
    typography: "{typography.ticket}"
  switch:
    backgroundColor: "{colors.stock}"
    textColor: "{colors.key}"
    rounded: "{rounded.none}"
    height: "48px"
    typography: "{typography.control}"
  switch-on:
    backgroundColor: "{colors.key}"
    textColor: "{colors.stock}"
  stamp:
    backgroundColor: "{colors.whox-ground}"
    textColor: "{colors.whox-key}"
    height: "60px"
    padding: "9px 9px 0"
    typography: "{typography.stamp}"
  wall-poster:
    backgroundColor: "{colors.whox-ground}"
    textColor: "{colors.whox-first}"
    rounded: "{rounded.none}"
    width: "230px"
  wall-poster-foot:
    backgroundColor: "{colors.whox-key}"
    textColor: "{colors.whox-ground}"
    padding: "9px 10px 8px"
    typography: "{typography.foot}"
  station-ticket:
    backgroundColor: "{colors.whox-ground}"
    textColor: "{colors.whox-key}"
    rounded: "{rounded.none}"
    width: "262px"
    height: "92px"
  station-ticket-go:
    backgroundColor: "{colors.whox-key}"
    textColor: "{colors.whox-ground}"
    rounded: "{rounded.none}"
    width: "94px"
  tuning-knob:
    rounded: "{rounded.round}"
    size: "124px"
  pop-up:
    backgroundColor: "{colors.stock}"
    textColor: "{colors.key}"
    rounded: "{rounded.none}"
    width: "864px"
    padding: "32px"
  footer:
    backgroundColor: "{colors.key}"
    textColor: "{colors.stock}"
    padding: "34px 14px 52px"
  follow:
    backgroundColor: "{colors.key}"
    textColor: "#ffffff"
    rounded: "{rounded.none}"
    size: "48px"
---

# Design System: Needle & Dial

## Overview

**Creative North Star: "Every Station Is a Poster"**

A radio station has no picture until somebody prints one. Here each has its own: its call letters in a face of its own, over a building that is the station (a diner under a fedora for the detectives, a rocket on its pad, a boot with a door in it), in four inks of its own. The poster fills the first screen, printed live as the page runs, and **tuning is the press coming into register**: between stations the plates slide apart and the ink breaks up into dots of static, and on a station they land on each other. The whole page takes the inks of the station the dial is on.

It should feel like a wall of old travel posters, matchbooks and seed packets: few inks, flat grounds, a drawing in the dark ink with color laid under it in dots you can see, type as big as the paper allows, on stock that has yellowed a little and has a grain. What it isn't is a picture of a radio. The controls do what a radio's do, and are drawn as printed matter: a ruler for the dial, a ticket for what's on, postage stamps for the presets, a star target for the tuning knob.

The owner picked this look on 26 December 2026 out of three working ones, with two friends who test the site. One of them asked for older colors, so the inks are those of old printing: brick, petrol, olive, ochre and oxblood, never a pure or a bright one.

**Key Characteristics:**
- One poster a station, in four inks: a ground, two colors and a dark key ink, on aged stock.
- The page wears the station's inks, and changes them as you tune.
- A line drawing, halftone dots, a visible register, flat blocks of ink on grained stock; no gradients, no glows, no shadows but a stamp's own.
- One typeface for the page, Archivo, wide and black for the heads; a face of its own for each station's call letters.
- The radio first: the poster, the dial and every control on the first screen, on a phone too.

## Colors

### A station's four inks
They are in `src/stations.json` ("inks"), in this order, and nowhere else: `tools/ndlib.py` (poster_css) turns them into the page's style, and `tools/posters.py` prints the pictures with them.

- **Ground** (`--g`): the paper's flood of color, a middle tone. WHOX's is a petrol green (#7da394), KRCT's an orange brick (#d07c50), WHAH's an ochre (#d6a751).
- **First color** (`--ia`): the warm one, mostly a brick or an oxblood; WGHO's is a plum, and WNOT's an apricot.
- **Second color** (`--ib`): the cool one it's set against, a petrol, a slate, a green or a navy.
- **Key** (`--k`): the darkest, never black: a near-black pushed toward plum, navy or bottle green. All the text on the page is in it, and every drawing.

One of the two colors **leads** (`--l`; "lead", 1 or 2, the first if it isn't said): the call letters are in it. The two that lead side by side on the dial are of different hues, so the wall isn't a row of red names.

A new station's inks keep to old printing (dull them, then dull them again) and pass `tools/test_page_data.py`: its key reads at 4.5:1 or better on its ground and on the stock, by day and by night; its call letters stand 3:1 or more from its ground; and its ground is 10 or more in CIE Lab from every other station's, so no two could be taken for each other.

### The page's own
- **Stock** (stock, `--paper`): aged paper. The ticket, the dial, the switches, and the page below the poster.
- **Grain** (`--grain`, `posters/grain.webp`): the stock's fibers and flecks, a tile 256px square laid over every flat color, the stock and the inks alike, on every page. It shifts a color by a few hundredths and no more, so what's written on it reads as it does on the flat.
- **Stop** (stop, `--stop`): the needle, the logo's tower, which is the needle as a building, and the power button while the set is off. Nothing else is this red.
- **Trouble** (trouble): the line on the ticket that says why there's no sound.
- **Soft** (`--soft`): the key ink at 74% on the paper, for a second line of text.

### The night print
A device in its dark setting gets another print, not a dimmed one. The station's **key ink is the ground**, and its own ground, lifted 42% toward the night's paper ("print", "lift"), letters it, so WHOX is petrol on plum-black and KRIE sand on bottle green. The pictures' paper shows through a shade darker (stock-night). Every picture has a night version printed beforehand (`-night.webp`), and the live poster has one too. The ticket, the dial and the switches are the ground with a little of the lettering in it, inside a cut edge of the stamps' own stock (`--rim`, 3px of stock-night), so they're still paper lying on paper.

### Named Rules
**The Four Inks Rule.** A station's poster, stamp, lock-screen picture and page use its own four inks and the stock. A fifth color is a mistake. The logo beside the site's name is the one thing on a station's page that keeps inks of its own.

**The Old Ink Rule.** No bright, pure or neon color, and no plain grey, black or white. If it couldn't have come off a press in 1935, it doesn't go on. The one exception is the other networks' logos in the footer.

**The Readable-Quiet Rule.** Quiet text is a lighter mix of the key ink, never an opacity, and never under 4.5:1 on what's behind it.

## Typography

**The page's face:** Archivo, a variable grotesque (weights 400 to 900, widths 75% to 125%), served from beside the page (`fonts/`, SIL Open Font License) with an Arial fallback sized to it, so the swap barely moves a line. Its italic (weights 400 to 800, one width) is for the names of shows in Updates' posts and in the pop-ups (the owner, 29 December 2026), and a page without one doesn't fetch it.

**The stations' faces:** each station's call letters are drawn once, as an outline (WHOX's is `posters/whodunit-call.svg`), from a typeface that fits it: WHOX in Alfa Slab One, WGHO in Creepster, KRIE in Rye, WGPN in Limelight. "face" in `src/stations.json` names them all, and the Stations page thanks them. They're pictures, not fonts: nothing else is ever set in them, and the page loads none. A face with hairlines is cut from its smallest size (WNOT's Bodoni Moda, at 6 points), so no stroke gets lost on a phone.

**Character:** wood type and a jobbing printer's grotesque. The heads are as wide and black as Archivo goes, set tight; the presets are the same letters at their narrowest; the reading text is plain.

### Hierarchy
Thirteen sizes and no others: 12, 13, 14, 15, 16, 17 and 18px for reading and controls, then 21, 24, 27, 30 and 36px, then the heads. A new part of the page takes one of them.

- **Headline** (900, 125% wide, clamp(40px, 7vw, 92px), 0.95): On the dial, Radio Log, How it works, and the titles of the pages beside the radio.
- **Mark** (900, 125%, 30px; 18px on phones): the site's name, always beside the logo.
- **Frequency** (900, 125%, 36px; 27px in a low window, 24px on phones), with the band and the station's name after it at 27px (21px, and 15px on phones): on the poster, under the call letters.
- **Call** (900, 112%, 36px): on the ticket's stub.
- **Title** (800, 24px, 1.08, balanced, two lines at most; 21px on phones): the program on the ticket.
- **Subhead** (800, 108 to 112%, 21 or 24px): bands, the parts of How it works, and those of the pages beside the radio (30px there in a wide window). A station's name beside its poster on Stations is 21px on a screen under 344px wide, where Gramophone would run off the edge at 24.
- **Foot** (800, 118%, 18px; 14px on phones): the frequency along the foot of a poster on the wall.
- **Body** (400, 17px, 1.5, 68 characters at most, which is `54ch`: a `ch` is as wide as a nought, and Archivo's is a wide one), **listing** (16px, 1.3) and **ticket** (15px, 1.3; 14px on phones).
- **Lede** (500, 18 to 21px, 1.4, `34em` at most, so its lines stay under 80 characters, and never as far as the picture): the words that open a page beside the radio, on its poster.
- **Control** (700, 15px): the switches; 17px on Power; 14px under the knobs.
- **Stamp** (900, 76%, 18px, with the frequency at 13px and the name at 12px, 75% wide): the presets, so a station's whole name fits a key 100px wide.

### Named Rules
**The One Voice Rule.** Everything the site says is Archivo. A second face belongs to a station, and only for its call letters.

**The No Shouting Rule.** Heads are big, not capitals. Capitals are for call letters and the bands' names.

**The Straggler Rule.** Paragraphs and list items wrap with `text-wrap: pretty` and headings with `balance`, so no line ends on a lone word where a wider column could avoid it. A dash or a dot between two titles stays at the end of its line, never at the start of the next (`titled`, `src/page/05-labels.js`).

## Layout

Everything hangs on one column, 1240px at most, with a gutter of max(2.4vw, 14px). Blocks of color run the full width of the window and their contents keep to the column.

**The first screen** is the radio, top to bottom: the poster (the logo, the site's name and one line about it at the top left, the call letters filling the left half, the frequency and name under them, the picture on the right), the dial across the whole window, then the deck: Power over Volume, the ticket, the switches over the six presets, and the tuning knob. Its last line is the way on, six links in the owner's order (1 January 2027): On the dial, Radio Log and How it works, further down the page, then About, Updates and Stations, pages of their own: a poster that fills the window looks like the whole of the site. On a phone they're two lines of three. Together the radio's parts fill the window's height, and the poster is what gives: down to 320px, or 132px on a phone, and up to 740px. In a window taller than that needs, the sleep timer and On the dial come up under the radio, so there's never a building on a lot of empty sheet.

**Below it:** the **sleep timer**, right under the radio (the owner, 2 January 2027: at the foot of the page it was "inconvenient to access") and in the radio's own columns, its name under Power, what it does under the ticket, and its switch under the presets; the hints; **On the dial**, a wall of every station's poster, whole, six across, with its words under it, by band (AM's twelve in two rows; FM's four and shortwave's one share a row until shortwave has a third station, and then it takes a row of its own); the **Radio Log** on the station's ground, in columns 310px wide; **How it works** on plain stock in two columns; and the colophon on the key ink.

- Under **1240px** everything beside the ticket draws in, to leave its words room. Under **1080px**, as half of a computer's screen is, the ticket takes a row of its own over the controls, what the sleep timer does goes under its switch, the wall is three across, and on the poster the station's name goes under its frequency. The call letters there take the room that the words above and below leave them, never a height of their own, so the two can't be printed over each other. A window like that under 900px tall has the first sentence alone of the line about the site, no clock, and the smaller frequency, with the name beside it from 760px wide up.
- On a **tablet held upright** (1050px tall or more, and taller than it's wide by a sixth or more) the call letters run across the top of the poster, and the picture stands under them at the right, beside the frequency and the name. A lower window hasn't the height for both.
- In a **tall window** (1400px or more, as on a 4K monitor or on one held upright) the poster is as tall as the controls and the sleep timer under them leave it, to 1700px, and set as a poster on a wall is: the call letters right across the column, the frequency and the name under them, and the building under those, as large as it goes (the owner, 31 December 2026, his pick of two ways). A window from 600px to 1079px wide gets it when it's also more than 1.6 times as tall as it's wide, so a tablet doesn't, and its poster stops at 240px more than 1.25 times its width.
- On a **phone** (under 600px) come the poster, the dial (67px), the ticket (146px), Power, the switches and the knob in two rows, and the presets in two rows of three. The poster has the call letters across it with the building under them, or beside it on a phone shorter than 740px, and in a narrow window taller than any phone it stops at 160px more than the window's width. All of it, to the last preset, is on the first screen of a phone 583px tall or more, and every target is 44px tall or more. The sleep timer's name and switch share a line, with what it does under both. The wall becomes a list: a whole poster 112px wide with its words beside it.
- On a **phone on its side** (500px tall or less) the poster is a strip, its call letters beside the frequency, and under the dial the ticket stands between Power over Volume and the knob, all of it on the first screen. The switches, and the six presets in one row, come under them.

**The Radio First Rule.** The poster, the dial and the controls come first and fill the window. Only one line about the site shares the poster with the station.

**The Keep Playing Rule.** Only Power and the sleep timer turn the radio off. While it plays, a link to one of the site's own pages opens it in a tab of its own, and that page's way back goes to the radio that's playing, never to a second one. In the installed app, which has one window, the page lies over the radio instead, under a bar that says what's on. A new version of the site waits until the radio is off, and until nobody is reading a page over it.
**The One Height Rule.** The ticket keeps its height whatever it says: a credit line, a warning or a long title takes room from another line, never from the page. A line is there whole or not at all: none is cut through its middle.

## Elevation & Depth

Flat. Ink lies on paper, and the only depth is what printing has: one ink over another, dots, the paper's grain, and a plate a hair out of register. Two things are objects lying on the sheet rather than printed on it: the stamps, which have a small soft shadow of their own (`drop-shadow(0 1px 1.5px rgba(45,22,8,.34))`), and the tickets, for what's on and to a new station, which have a notch punched at each end of the perforation and no shadow at all.

**The Flat Ink Rule.** No gradients, glows, bevels, glass or blurs, and no offset hard-edged shadows either: that's another decade's poster. A shade is made of dots. The one fade is the big call letters' own, dots of the key ink that thicken toward their foot, inside an edge that stays clean.

## Shapes

Square corners everywhere: paper is cut, not molded. Circles are for what turns or is pressed with a thumb (Power, the tuning knob, the needle's ring, the volume's dots, the dial's stations). A stamp's edge is perforated, and so is the ticket between its stub and its body. Lines are 1px in a mix of the key ink and the paper; a heavy rule is 4px of key ink.

## Components

### The Logo (signature)
The needle and the dial as a building (the owner, 27 December 2026): the needle is a red tower with its ring on top, standing through the dial, a long low house whose windows are a ruler's marks. It's modeled and printed as the stations' buildings are, from plates of its own (`icons/logo-plates.webp`, printed by `tools/logo.py`), in the stop red, slate, the plain key ink and the stock ("print", "logo", in `src/stations.json`), and it stands for the site wherever the site stands for itself.
- **Beside the name** on every page, cut out, with nothing behind it but the ground: 92px tall beside the name and the line under it on a computer, 46px on a tablet and 31px on a phone; 60px and 46px on the pages beside the radio. By night its outline is the ground's own ink, as a station's is.
- **Whole**, on WHOX's petrol with its waves going out: the icon on a phone's home screen and of the installed app, and the profile picture of the site's accounts.
- **In a browser's tab** it's drawn again (`icons/icon.svg`): flat ink, four marks, and edges on the pixels at 16px, where the dots would be mud. That drawing is for 48px or less.
- **Big**, on the pages beside the radio, in each page's inks. That's the only place it changes color.
- The building is never cropped, tilted or mirrored, and nothing is laid over it. Its waves are dots, never lines.

### The Poster (signature)
Printed live in WebGL on a sheet behind the whole first screen (`src/page/12-press.js`), from the station's plates (WHOX's are `posters/whodunit-plates.webp`: how much of the first color, the second and the key goes where, and the key plate's drawing) and its call letters.
- **A drawing and three screens of dots:** the building's outline and its details in lines of the key ink, over the two colors and the key's own shade, each screen at a printer's angle (75°, 15° and 45°), on paper cut out of the ground. By night the ground is the key ink, so there the outline is only where the paper stops, and what is thin (a wire, a mast, a railing) is left whole on the paper. The color plates lie a hair out of register even at rest, as they would.
- **The building stands on the dial**, as large as its place allows: a wide, low one (the diner under its hat) is let grow until it fills the width, and one that would reach the site's name moves to the right, then shrinks, until it's clear of it. Behind it the transmitter's waves cross the whole sheet, closer together the higher the station is on the AM dial, as they are in the air.
- **The call letters** are solid, in the color that leads, with clean edges and the key ink's dots at their foot. By night they're the station's own ground, lifted, and the dots at their foot are a deeper tone of it, never the ground, so every stroke stays whole.
- **Off**, the poster is its key plate alone: the drawing and the call letters in the key ink, on the station's full ground. **Power** sends out the waves, then rolls on the second color, then the first, over a second and a half.
- **Off a station**, the plates slide apart, the dots grow and break up into static that moves eight times a second, and the ground goes half way to the next station's. It lands as you tune in.
- It draws only while something moves, never out of sight, and at most at twice the page's pixels. With `prefers-reduced-motion` it changes at once and the static stands still. A browser without WebGL, or a computer with no graphics chip to run it, shows the poster printed beforehand: drawn on the processor, the live one would hold up the radio.
- **The time** comes right after the line about the site, where there's room for it, with its seconds (the owner, 1 January 2027), in figures of one width, so nothing beside them moves.
- Dragging it sideways tunes, at half the dial's rate. A scroll that starts on it scrolls, though it leans, and two fingers zoom.

### The Dial (signature)
A strip of stock across the whole window, ruled like a ruler: the band that's on is drawn whole, with its figures, its ticks, a ring for each station and their call letters; the other two are a line each with a dot a station. One **needle**, a red line under a ring, crosses all three, because one pointer serves all three bands. Its ring stands clear above the strip, and its line goes behind what's written there, so it never strikes out a figure or the name of the station it's on. The bands' names stand on the column's own edge. The logo is the two of them as a building.

**Under a hand** the needle stays under the finger or the pointer that drags it, and its ring is a handle too. Let go beside a station and it settles there (14px for a finger, 8px for a mouse). A press on a station's name tunes to it, and one on a band's name switches to it. With the arrow keys, Shift seeks. As on the poster, a scroll and two fingers are the page's.

### The Tuning Knob and the Register Mark
A star target, 124px, that turns three times across a band, and turns as a knob does, going round with the hand. In its eye is a printer's register mark in the poster's three inks, and it does what a tuning eye did: the three marks come together as the signal does.

### Power and Volume
**Power** is a disk of ink in a ring of stock, 104px across, that says Power: red while the set is off and the key ink once it's on. **Volume** is a row of ten dots that grow, printed full up to the level set: press the dot you want, or drag along them. Its name is right under them, or over them on a phone. A wheel on its way down the page passes the volume and the knob by, and turns one only once it's been pressed.

### The Ticket
What's on. The stub has the station (call letters, name, format); past the perforation are a line saying what kind of thing is on (Now playing, Station identification, A word from our sponsor), the title, a line about it, a credit where the license asks for one, the progress and the links. The line about it runs to two where there's room for both. The **progress** is a row of small dots that print full as the program plays, whole dots only. On a phone, either way up, the stub goes, since the poster just above says it.

When someone else is on the station, the first line ends in a **tally** and the number, "7 listening" (the owner's pick, 1 January 2027, over a sentence): a stroke for each listener in the key ink, 2px wide and leaning a little as a hand's do, every fifth across the four before it. It takes only the room that line has left, so a long title is never cut for it, and with too little the number stands alone, as it does past twenty-five. Alone on a station, there's nothing. A stroke is struck as someone tunes in, which is the one thing on the ticket that moves by itself but the progress.

**Just played** and **Share** (the owner, 1 January 2027) stand at the foot of the stub, under the station they're about, in the links' own 13px. Where the ticket is too narrow for that (under 1080px, and on a phone, which has no stub) they end the row of links instead. Just played **turns the ticket over**: on its back are the last three things the station had on, never a commercial, a newscast or a station break, each in two lines, its title and then the time it began with what the ticket said of it. The whole row is the link to its page on the Archive, and its ring goes round both lines. On now takes Just played's place and turns it back; so does another station, the power, an emergency alert or anything going wrong. Both sides are one height, and nothing turns on the way, as nothing else on the ticket moves. Share sends the station's own address with the phone's own share sheet, and elsewhere copies it and says Copied for two and a half seconds.

When the Archive is slow, down or has lost a recording, a line of trouble says so in plain words.

### The Switches
AM / FM / SW, seek, and Hi-Fi / Vintage: blocks on a strip of stock, 48px tall (44px on phones). The one that's on is a block of key ink with the lettering cut out of it. Hover tints a block; a press moves it 1px. The sleep timer's, Night only / Always / Off, is another, on the paper under the radio: its strip is tinted 12% with the key ink, to show there.

### The Presets
A sheet of six stamps, perforated, each in its own station's inks with its picture (WHOX's is `posters/whodunit-stamp.webp`), its call letters, its frequency, and its name on a strip along the bottom. The one the dial is on has one line of key ink around it, and the one the keyboard is on has two. On a pointer that hovers, a stamp lifts 2px. Holding one presses it down for as long as a hold takes, and it's stuck on as it saves. An empty place is a dotted outline: a gap in the sheet. Pressed, it says how to fill it.

### On the Dial
Every station's poster, whole: its call letters across the top in their own face and the color that leads, its building standing on a band of the key ink (WHOX's is `posters/whodunit.webp`), and its frequency on the band. By night the band is the station's lifted ground. Under it are its name and format, what's on now and what's next. The whole thing is one button, and it switches the radio on. On a pointer that hovers, the poster lifts 5px; the station that's on has a heavy rule around its poster.

### The Radio Log
Hours in columns under heads in black Archivo, on the station's ground. A listing is a time, call letters (underlined; pressing them tunes) and a title that links to its Archive item. What's on now is on a strip of stock. The days are blocks, like the switches.

Today opens at the present hour, on what's on now, and another day at 7 PM. Some forty listings show, and the hours before and after them fold behind a block that names those hours. An hour runs on from one column into the next, and a listing never does.

The **time** of a program still to come is underlined, as the call letters are, and has a leaf of a calendar under it, 13px square in the key ink (the owner, 2 January 2027; `src/page/17-reminders.js`). It's a button of its own, as tall as its listing and never under 44px, and it puts the program in the listener's calendar. The leaf stands in the line that gives the program's length, where the time's column was empty, so no listing is taller for it. Under the pointer the underline of either button is 2px. What's on now, and what's over, keeps a plain time: there's nothing left to be reminded of.

Pressed, it asks which calendar, on a sheet like the pop-up's, 420px wide: **Add to your calendar** at 27px (24px on phones, where that's one line), the program's title in bold, its day, time, station and length, and then the ways, each a block of the key ink: **Google Calendar**, and **Apple, Outlook, or another**, a file. An iPhone and an iPad have **Apple Calendar** in its place, and first. In a low window the two stand side by side on a sheet of 640px, so neither needs scrolling to. A way closes the sheet as it goes, except for the file, whose block then says what's left to do: "Saved. Open it to add the program". Close, Escape and a press beside the sheet go back to the time that was pressed.

### The Bar
A line across the top of the page, in the key ink, with its buttons in stock: a newer version of the site, the presets in a link somebody shared, a preview's name. It says one thing in a sentence or two, names stations by their call letters, and its buttons say what they do (Use them, Keep mine).

### The Page over the Radio
In the installed app, the site's other pages lie over the radio, which plays on underneath (the owner, 27 December 2026; `src/page/02-pages.js`). A page comes up from the foot of the screen in a quarter of a second, on its own ground from the start, and goes at once. Along its top is a bar in the station's key ink, by day and by night: the call letters, what's on, and Close. It's 56px tall whatever it says, and when something is wrong it says that instead.

Close, Escape, a phone's Back and a swipe from its edge all go back to where the radio's page was. A link on the page to the radio, or to a place on the radio's page, goes there; one to another of the pages opens it in the same place, and one off the site takes a window of its own.

### The Pop-Up
Every new station, and every major feature, says so once to those who knew the site before, on a sheet of stock over the radio, which plays on (the owner, 27 and 28 December 2026; `src/page/19-popup.js`): a title at 36px (27px on phones), a few sentences, the station's own poster with **Tune in** on a block of key ink under it, then **Close** and the way to Updates. The radio's page goes into the shade behind it, and a shade is a screen of dots, in the key ink by day and in the station's night ground by night, when the sheet has a line of the paper's color around it.

In a wide window the words are on the left with the way out under them, and the posters, 200px wide, on the right. On a phone the posters go under the words, and in a low window they shrink, so Tune in shows without scrolling. More than two stations, up to six, are stamps instead, the presets' own, with a thin line of shade round them by day, when their paper is the sheet's: two abreast beside the words and three abreast on a phone, with **Press one to tune in** in the place left empty in the sheet, or under it. Two announcements share the sheet, in the order of the day's posts, with a 4px rule between them, and their posters are smaller, 150px down to 90px as the window gets lower, so a tablet or a computer shows both whole. On a phone they scroll, and the way out stays where it is under a rule of its own; the first's posters are small enough there that the second's title always shows, because closing the box closes both. Three announcements share it too (11 January 2027 had the first): every station is a stamp then, two at one frequency each their own, and the titles are 30px, so a computer shows all three without scrolling. **More in Updates** opens that page on the day's own news. Close is a tint of the key ink, and under the pointer a block of it: a deeper tint would take its lettering below 4.5:1 by night. It's simply there, with no entrance, for a day at most, and once it's closed it never comes back.

### The Footer
The colophon, on the key ink. On the radio's page it's the way to the other pages, in two groups that keep together where a line has no room for all six: the site's own pages, then a donation to the Archive and a tip for the site. Under them is the small print, which ends in the links to the fine print. On the others it's seven links, in the type of the page's top and 44px tall for a finger. The first six are in the owner's words and order (31 December 2026): back to the radio, a donation to the Archive, a tip for the site, the privacy policy, the terms of use and takedown requests, which is a part of About. The last is Press (2 January 2027), which only a writer looks for. Seven are too many for one line beside the accounts, so where there's room they're in two, the fine print and Press in the second. They have a dot between two and none where a line starts or ends, and the page that's open is underlined as in the top. Beside that on every page, or under it where there's no room, is **Follow Needle & Dial**: the site's RSS feed by RSS's logo, on the left (the owner, 29 December 2026), and its accounts on other networks by theirs (27 December), 32px each and spread as wide as the line over them. They're the one thing on the site in plain white, by day and by night, because they aren't the site's to ink: Facebook allows its logo in its own blue or in white and in no color of a site's own, X in black or in white, and Instagram in any one color. RSS's can take a site's own colors, and here it goes with the rest. Each keeps at least half its width clear all around, as Facebook and Instagram ask, so a fifth would need smaller logos or a second line. In colors the reader has set for every page they take the text's.

### The Pages Beside the Radio
About, Updates, Stations, the app's, the privacy policy, the terms of use and Press (`tools/site_pages.py`): each opens on a poster in four inks of its own ("print", "pages"), the logo's building standing on a floor of the second color, with the title on the same ground and its waves crossing all of it. The page for an address the site doesn't have (`404.html`), Nothing on this frequency, is the poster alone, and silent ("silent"): no waves. On the others, after the poster comes each part's heading beside what it heads, on stock. The first four are linked across the top of each, after the radio: the app's as App (the owner, 31 December 2026), which the app itself leaves out. That one and the fine print's two came off the radio's page that day, to clear it. The fine print's two give the day they last changed under their first words, on the poster; the app's has the logo's own inks, as its icon does, and its one button there, a block of the key ink lettered in the paper's color, shows where the browser offers to install it.

**Stations** is the directory of the stations and their credits in one (the owner, 31 December 2026: until then it was Credits, with the sources alone). A station's poster is as On the dial has it, whole, with its frequency along the foot, 184px wide at the most and 112px on a phone. Beside it are the station's name, what it plays, and **Tune in** on a block of its key ink, 48px high; one that isn't on the air yet has its day there instead, until that day. The poster goes to the station too. The credits are in a second column, half as wide again, and in a window under 900px they go under the poster. After the stations, **Holiday programming** has a menu for each holiday, lettered with its name, one under the other, and in it each station's programs under the station's name. Those lists run long (the Gramophone's Christmas alone has 193 records), so the name stays at the top of the window, on stock and over a rule, while its own go by under it. About had a list of the stations as well until the owner took it out that day, as it was the same list twice and would only grow.

**Press** is for whoever writes about the site (the owner, 1 January 2027). What it is comes at three lengths, the shortest as large as the words on the poster (21px). The facts are a list, each beside its name over a hairline, or under it on a phone. Then what there is to save goes right across the sheet, under its heading: the radio on a computer beside it on a phone, three widths to one, which makes them as tall as each other, and the rest two and two. The logo has a row of three, as tall as each other too, and under it the name beside the logo on two grounds, the page's own and the other, so that by night it's the light one that stands out. Each has a hairline around it, its name under it, which is the link that saves it, and the file's kind and size. A press anywhere on one saves it, and under the pointer its picture lifts 2px. A picture of each station is in a menu after those. On a phone each picture fills the line, but the phone's, 240px wide. The page counts the stations and their recordings by itself. Its pictures, and a line on what's new, are brought up to date by hand with each new station and each feature worth a mention ([how](docs/adding-a-station.md#on-the-press-page)).

Updates has the way to its **RSS feed** under its first heading, by RSS's logo in the page's key ink and Follow by RSS (the owner, 29 December 2026). The feed is for a reader, but a browser that opens it shows a page like the others (`tools/feed.py`), and not the bare code that browsers show otherwise: what RSS is and the address to give a reader, on the Updates poster, and under it the posts that are out, as Updates has them (the owner, 31 December 2026: until then it was the poster alone, as high as the window, and mostly empty on a big monitor).

A **post** there is its date, its title, its picture and its words, 540px wide at most, between hairlines (the owner, 29 December 2026: "posts should use images where appropriate"). Its **picture** (`icons/posts/`, printed by `tools/icons.js`) is twice as wide as it's high and is the posters of the stations the post is about, edge to edge, each in its own four inks with its call letters over it and its number, or what the post says of it, on a block of its key ink along the foot. What they share is on a plate of stock across the middle (840 AM). A post about the site itself has the logo, printed the same way, and the RSS feed's has RSS's. By night each is its night print, inside the stamps' cut edge. Only a picture that looks as if it can be pressed goes anywhere, as RSS's logo does, and under the pointer that one lifts 2px.

A new station's post ends with a **ticket** to it (the owner, the same day: "include a button at the end that directly links to the new station"). The station's stamp is its stub, call letters, number, building and name strip, and past a perforation, on a block of the station's key ink, is **Tune in**: 262px by 92px, the two of one post side by side, each filling the line on a phone. A notch is punched at each end of the perforation, as in the ticket for what's on. Two stations at one number share a ticket, their stubs side by side, or one over the other where a phone has no room for both, with one Tune in. Under the pointer it lifts 2px, as a stamp does, with no shadow, and pressed it goes down 1px. It's a link, so it opens the radio on that station, or tunes the one that's playing.

### The Ratings Book
The owner's own page (2 January 2027; `tools/ratings.py`, `docs/ratings.md`): how many listened to each station, hour by hour. It opens on the app page's poster, lower than the others' (270px at most), in the logo's own inks. To anybody else the poster is all there is, and says that the page is private. Its figures are set in Archivo in figures of one width, and a **bar** is a flat block of the key ink with its figure over it, so nothing has to be read off an axis. Color says nothing here but which station it is, by its stamp.

Under the day's name are the **days** to pick from, in weeks that each start on their Monday: a bar for each day, as high as it was listened to, the longest with its hours over it. The day that's on is a block of key ink with its bar cut out of it, and so is the whole week that's on. Five weeks in a wide window, three in a narrower one, and two on a phone, one over the other, so a day is as wide as a finger. Then four sums at 36px, each under a 4px rule. The **table** has the stations with the most listened to first, each with its stamp, its totals and its 24 hours, whose bars are all to one scale. The line for all the stations together has figures alone, since its bars would leave theirs too low to tell apart. An hour before the book began, or still to come, has no rule over it. In a window too narrow for 24 hours the table goes sideways under the stations' names, which stay. Under the pointer, on a press and by the arrow keys, an hour says what's behind it on a block of key ink.

### Pictures Off the Site
The **icon** is the logo (above), printed by `tools/logo.py`; the one Android cuts to a phone's own shape has more ground around it. The pictures an **install window** shows are the page itself (`tools/app_pictures.js`). A **shared link** shows the name over a street of five stations' buildings, with the logo's standing over them (`tools/icons.js`). A station's **lock-screen picture** is its poster, square, with its call letters, its frequency and name, and the needle on its spot on its band's dial. What **Press** gives a writer to print is in `icons/press/`: the page itself, taken large (`tools/app_pictures.js`), and the logo (`tools/icons.js`), by itself, in a square, beside the name in the key ink or in the stock's color, and over the street.

## Do's and Don'ts

### Do:
- **Do** take every color from the station's four inks and the stock (`--key`, `--paper`, `--flood`, `--ia`, `--ib`, or a mix of the key and the paper).
- **Do** let the poster be the biggest thing on the screen, and give it whatever height the controls leave.
- **Do** give a new station its own four inks, a building of its own and a face for its call letters ([docs/adding-a-station.md](docs/adding-a-station.md)).
- **Do** print the night version of anything you add, and look at it.
- **Do** put a control's name on it (Power, the switches, the stamps) or under it (Volume, Tuning), and keep targets at 44px tall or more.
- **Do** keep hover tints to devices that can hover (`@media (hover: hover)`): on a touch screen a tap leaves `:hover` stuck.

### Don't:
- **Don't** draw a radio: no walnut, brass, bakelite, glass or glowing dial.
- **Don't** round a corner, add a gradient or a glow, or put a shadow under anything but a stamp.
- **Don't** set anything but call letters in a station's face, or anything the site says in anything but Archivo.
- **Don't** animate for show. The press moves because the dial did, or the power. In the app, a page comes up over the radio because that's where it lies.
- **Don't** put a small line of capitals over a heading, or a card inside a card.
- **Don't** show a station without its poster, or a poster in another station's inks.
