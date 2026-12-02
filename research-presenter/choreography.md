# Choreography: how a slide unfolds in the slideshow

Jack plays slideshow mode and derives on the board while the slide reveals itself. A slide is a sequence of clicks, not one static picture. Plan the clicks from the story, then build them.

## 1. Design the clicks from the story
1. Write the story as 3–4 beats (e.g. "equilibrium → switch E on → each order adds a correction → they merge into the real f").
2. **Clicks are the logic stages, not the shapes.** The starting state (no click) already holds the first stage, readable on its own. Each click brings the equation line and the figure of ONE stage together (e.g. 1: applied E, equation and plot; 2: f(1), f(2), higher orders and the series equation; 3: the consequence). Jack remade a slide this way; do not invent a finer or different click order. The story is a fixed number of clicks.
3. In each beat the text and the figure move together: the equation or sentence that names the idea appears on the same click as the picture that shows it. Never reveal a result in text before the figure shows it, unless the text is the question being asked.
4. The conclusion (the orange key sentence) comes last.
5. Keep what must stay visible un-animated (titles, panels, the starting figure). Not every shape needs an effect (2026-11-03): add one only where it helps the story. The test is whether the click logic is right; a shape without a build entry is not a defect.

## 2. Patterns that work
- **Cause label, then effect:** a small label ("Applied E") and its arrow appear first, then the equation/figure it causes.
- **An operator can be the event itself (2026-11-02):** a lone "+" after f0 on click 1 says, with "Applied E", "switching E on adds something to f0". The sign or arrow that expresses a step appears on the click of that step, ahead of its content; the next click fills it. Never move it to the click where its content appears.
- **Build the sum:** f₀ visible; each correction map appears with its own term; a final click merges them into the total.
- **Open-ended tail:** "+ higher orders …" appears together with the last explicit term.
- **Highlight, then explain:** a red box around the new terms appears with the equation, with a short label saying what they are.
- **Merge:** copy the part pictures, fly the copies to the position of the result along a straight motion path (about 1.2 s), then fade the copies out while the result fades in. The originals stay.
- Remove leftovers of older builds (hidden merge copies) once Jack has replaced them.

## 3. Effects
- **Direction follows the logic (2026-11-02):** use Wipe, and let the direction say which way the argument runs. Text/equation chains wipe from the top; a figure series wipes from the left. Fade only for a lone item with no direction (red box, small label). Motion only to show things combining. No spinning, bouncing or decorative effects. Duration about 0.5 s.
- **Several wipes in one click run in sequence from the origin side (2026-11-04):** the item nearest the origin wipes first (the click item), the next is "after previous", and so on, so the eye sees one continuous wipe. From the left: arrow first, then the text to its right. From the top: upper item first. Items of the same figure (its labels) may stay "with previous". Technically: one inner group per step, the next group's delay equals the previous duration (500 ms).

## 4. Building it (technical)
- A group animates only as a whole. To reveal parts of a panel one by one, ungroup it first, baking the group's scaling into the children (new position = group offset + (old position − child origin) × scale, same for size). The slide must look identical afterwards.
- An equation or text shape can be revealed paragraph by paragraph: target `p:txEl/p:pRg` (start/end paragraph index) and list the shape in `p:bldLst` with `build="p"`. Count empty paragraphs. The first paragraph that should already be there at the start is revealed by an after-previous effect in the first click par, whose start condition also carries `evt="onBegin"` with `tn val="2"`.
- Every effect on a text-bearing shape needs `grpId="0"` and a matching `p:bldP` entry (`animBg="1"` for filled shapes).
- Merge copies must be the whole `p:pic` element (not just `nvPicPr`). If the source is inside a group, add the group's offset − child-origin to the copy's position, because the copy sits at the top level.
- Motion path target = centre of the result minus centre of the source, divided by the slide width/height (path coordinates are fractions of the slide).
- Group animation: put the later build steps of a figure into one `p:grpSp` and add an appear-on-click `p:timing` block targeting the group id (after `clrMapOvr`). PowerPoint shows a star next to the slide thumbnail when the animation is read.
- Animated figure as video: mp4 (H.264, yuv420p), not GIF; add with python-pptx `add_movie` with a poster frame (gives a click-to-play block). To mix it with other clicks, write the main sequence yourself: click 1 a `mediacall` `playFrom(0.0)` on the movie, later clicks the other effects, plus a `p:video` `cMediaNode` in the root list (`repeatCount="indefinite"` to loop). Re-read the movie's shape id after setting ids. Render frames with matplotlib piped to ffmpeg; text inside the video ≥ 14 pt at slide size.
- Check by opening the deck in PowerPoint: a repair prompt means the XML is wrong; restore the saved deck at once and fix (build-workflow.md). Playback can only be judged by Jack in slideshow mode unless full-screen control is granted; say so in the report.

## 5. Keeping clicks intact
- When Jack replaces the shape that triggers a click, give the new shape the click effect (wipe from the logic's direction) and move the old follow-on effects under it. Count the clicks after every change.
- The set of effects per click is part of the design. When I move shapes, I keep effects and their order unchanged.

## 6. Report
Give the click list, one short line per click ("click 1: Applied E, ↓, f = f₀ + f⁽¹⁾ + f⁽²⁾ + ⋯, red box, f⁽¹⁾ map"), so Jack can check the story order by playing it.
