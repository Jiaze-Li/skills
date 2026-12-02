# Choreography: animation implementation reference

Read representation.md for the decision to animate and the intended speaking/click sequence. Once animation is chosen, apply the defaults below (L3); a different effect or order is justified when it communicates the physics better. Preserve an agreed click sequence during unrelated local edits.

## 1. Default animation style (L3)

- Organize clicks by meaningful logical stages, not individual shapes. Begin with a readable initial state; reveal the equation, explanation and corresponding figure of a stage on the same click. Keep the agreed number of logical beats rather than adding arbitrary clicks.
- Reveal the conclusion (normally the orange key sentence) last in a progressive explanation. Keep context, title and starting figure visible; do not animate every object.
- Use directional Wipe when the argument has a direction: top-down for vertical text/equation chains, left-to-right for horizontal figure series. Fade for isolated items with no direction; motion to explain an actual combination/change. Default duration about 0.5 s; avoid decorative spinning or bouncing.
- Within a single click, sequential wipes should follow the origin side: first the upper/left item, then the next item after it, so the argument reads as a continuous progression. Labels belonging to the same object may appear together. This sequence is still one logical click, not one click per shape.
- Useful patterns when appropriate: show a cause label/operator (e.g. Applied E and +) ahead of the resulting term if the operator is itself the story beat; reveal each term with its correction map; show higher orders with the last explicit term; reveal a highlight with its explanation. For a genuine merge, fly copies toward the result (~1.2 s), fade copies out as the result appears, keep the originals. Remove obsolete animation copies within the authorized scope. These are examples, not required content.

## 2. Building it (technical)
- Sequential wipes within one click: use one inner group per step, first as click effect, subsequent steps as after-previous effects. Match the delay/offset of the next group to the previous step's duration (typically 500 ms for a wipe; adjust for actual timing nesting); related labels may run with previous. Inspect the generated click count, target and sequence/timing configuration; follow build-workflow.md for optional actual playback, which must not take over the desktop by default.
- A group animates only as a whole. To reveal parts of a panel one by one, ungroup it first, baking the group's scaling into the children (new position = group offset + (old position − child origin) × scale, same for size). The slide must look identical afterwards.
- An equation or text shape can be revealed paragraph by paragraph: target `p:txEl/p:pRg` (start/end paragraph index) and list the shape in `p:bldLst` with `build="p"`. Count empty paragraphs. The first paragraph that should already be there at the start is revealed by an after-previous effect in the first click par, whose start condition also carries `evt="onBegin"` with `tn val="2"`.
- Every effect on a text-bearing shape needs `grpId="0"` and a matching `p:bldP` entry (`animBg="1"` for filled shapes).
- Merge copies must be the whole `p:pic` element (not just `nvPicPr`). If the source is inside a group, add the group's offset − child-origin to the copy's position, because the copy sits at the top level.
- Motion path target = centre of the result minus centre of the source, divided by the slide width/height (path coordinates are fractions of the slide).
- Group animation: put the later build steps of a figure into one `p:grpSp` and add an appear-on-click `p:timing` block targeting the group id (after `clrMapOvr`). PowerPoint shows a star next to the slide thumbnail when the animation is read.
- Animated figure as video: mp4 (H.264, yuv420p), not GIF; add with python-pptx `add_movie` with a poster frame (gives a click-to-play block). To mix it with other clicks, write the main sequence yourself: click 1 a `mediacall` `playFrom(0.0)` on the movie, later clicks the other effects, plus a `p:video` `cMediaNode` in the root list (`repeatCount="indefinite"` to loop). Re-read the movie's shape id after setting ids. Render frames with matplotlib piped to ffmpeg; text inside the video ≥ 14 pt at slide size.
- Check by opening the deck in PowerPoint: a repair prompt means the XML is wrong; restore the saved deck at once and fix (build-workflow.md). Opening the original in editing view does not verify playback. Jack confirms actual slideshow behavior by default; use real supplied playback evidence if available, or operate slideshow mode only on his explicit request. Report the distinction between configuration checks and actual observation.

## 3. Keeping clicks intact
- When Jack replaces the shape that triggers a click, give the new shape the intended click effect and move the old follow-on effects under it. Count the clicks after every change.
- The set of effects per click is part of the design. When I move shapes, I keep effects and their order unchanged.

## 4. Report
For significant animated slides or changed click sequences, record a short click list ("click 1: Applied E, ↓, f = f₀ + f⁽¹⁾ + f⁽²⁾ + ⋯, red box, f⁽¹⁾ map"), in the common outline or short report so Jack can check the story order by playing it.
