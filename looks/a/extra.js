// looks/a/extra.js: look A's own touches: the volume knob turns as the tuning knob does.
// SPDX-License-Identifier: MPL-2.0
{ const was = setVol; setVol = function (v) { was(v); turnKnob($('#volKnob'), -135 + R.vol * 270); }; setVol(R.vol); TALL.addEventListener('change', drawDial); } // eslint-disable-line no-func-assign
