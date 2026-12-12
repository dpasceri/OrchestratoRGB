# orchestratorgb/page/

The viewer service, `rgb-viewer` (`fan_map.py`, run as `python3 -m orchestratorgb.page.fan_map`), and
the pages it serves: the 3D page at `/case` (`case-view.html`, `case-view.js` and a
`case-*.js` file for each case, part and thing on the desk), the layout editor at `/`
(`fan-map.html`, `fan-map.js`, `fan-layout.js`) and the mapper at `/map` (`machine-map.html`,
`machine-map.js`). Beside them: the read-only stream (`viewer_stream.py`), the shelf of
drawings (`drawings.py`) and three.js (`vendor/three`).

A new drawing starts as a copy of `case-stand.js` for a lit thing on the desk, or of
`case-antenna.js` for one that is only drawn, and its shape is traced from its maker's
manual, published dimensions and photos, never guessed; a new case's drawing starts from
`case-plain.js` ([docs/ADDING.md](../../docs/ADDING.md), "A drawing of a part" and "A case").
Where a thing stands is the PC's build, never its drawing. Pictures of the pages come
from `tools/verify/page.py` and `tools/twin.py`: a browser of an agent's own may have no
WebGL.

Read [docs/VIEWER.md](../../docs/VIEWER.md) and [docs/VIEWER_API.md](../../docs/VIEWER_API.md),
and before saving a file here the page's rules in
[AGENTS.md](../../AGENTS.md), "The case viewer is what Home Assistant shows",
and the sections after it, to "How the 3D page looks".
