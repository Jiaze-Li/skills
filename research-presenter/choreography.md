# Choreography: animation implementation reference

Read representation.md for the decision to animate and the intended speaking/click sequence. The techniques below are optional implementation knowledge, not a requirement to use a particular effect. Preserve the agreed sequence during local edits.

## 1. Building it (technical)
- A group animates only as a whole. To reveal parts of a panel one by one, ungroup it first, baking the group's scaling into the children (new position = group offset + (old position − child origin) × scale, same for size). The slide must look identical afterwards.
- An equation or text shape can be revealed paragraph by paragraph: target `p:txEl/p:pRg` (start/end paragraph index) and list the shape in `p:bldLst` with `build="p"`. Count empty paragraphs. The first paragraph that should already be there at the start is revealed by an after-previous effect in the first click par, whose start condition also carries `evt="onBegin"` with `tn val="2"`.
- Every effect on a text-bearing shape needs `grpId="0"` and a matching `p:bldP` entry (`animBg="1"` for filled shapes).
- Merge copies must be the whole `p:pic` element (not just `nvPicPr`). If the source is inside a group, add the group's offset − child-origin to the copy's position, because the copy sits at the top level.
- Motion path target = centre of the result minus centre of the source, divided by the slide width/height (path coordinates are fractions of the slide).
- Group animation: put the later build steps of a figure into one `p:grpSp` and add an appear-on-click `p:timing` block targeting the group id (after `clrMapOvr`). PowerPoint shows a star next to the slide thumbnail when the animation is read.
- Animated figure as video: mp4 (H.264, yuv420p), not GIF; add with python-pptx `add_movie` with a poster frame (gives a click-to-play block). To mix it with other clicks, write the main sequence yourself: click 1 a `mediacall` `playFrom(0.0)` on the movie, later clicks the other effects, plus a `p:video` `cMediaNode` in the root list (`repeatCount="indefinite"` to loop). Re-read the movie's shape id after setting ids. Render frames with matplotlib piped to ffmpeg; text inside the video ≥ 14 pt at slide size.
- Check by opening the deck in PowerPoint: a repair prompt means the XML is wrong; restore the saved deck at once and fix (build-workflow.md). Playback can only be judged by Jack in slideshow mode unless full-screen control is granted; say so in the report.

## 2. Keeping clicks intact
- When Jack replaces the shape that triggers a click, give the new shape the intended click effect and move the old follow-on effects under it. Count the clicks after every change.
- The set of effects per click is part of the design. When I move shapes, I keep effects and their order unchanged.

## 3. Report
For significant animated slides or changed click sequences, record a short click list ("click 1: Applied E, ↓, f = f₀ + f⁽¹⁾ + f⁽²⁾ + ⋯, red box, f⁽¹⁾ map"), in the common outline or short report so Jack can check the story order by playing it.
