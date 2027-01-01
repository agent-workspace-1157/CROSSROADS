// The materials of the sketch: wood, cracks, nails and the logo. Everything is computed, so no picture of somebody else is needed.
"use strict";

const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const smooth = (a, b, v) => { const t = clamp((v - a) / (b - a)); return t * t * (3 - 2 * t); };
const hash = (x, y) => { let n = Math.imul(x | 0, 374761393) + Math.imul(y | 0, 668265263); n = Math.imul(n ^ (n >>> 13), 1274126177); return ((n ^ (n >>> 16)) >>> 0) / 4294967296; };
function noise(x, y) {
  const i = Math.floor(x), j = Math.floor(y), u = x - i, v = y - j, a = u * u * (3 - 2 * u), b = v * v * (3 - 2 * v);
  return (hash(i, j) * (1 - a) + hash(i + 1, j) * a) * (1 - b) + (hash(i, j + 1) * (1 - a) + hash(i + 1, j + 1) * a) * b;
}
const fbm = (x, y) => noise(x, y) * 0.53 + noise(x * 2.1 + 7, y * 2.1 + 3) * 0.27 + noise(x * 4.3 + 1, y * 4.3 + 9) * 0.2;
const luckOf = seed => () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };

const WOODS = { // light, dark, the lines of the grain, the two edges
  grey: { light: [224, 214, 196], dark: [161, 143, 118], line: [92, 76, 58], side: "#8b775c", side2: "#5f4f3b" },
  brown: { light: [211, 187, 152], dark: [150, 119, 86], line: [78, 54, 34], side: "#7c5d3d", side2: "#523a24" },
};

/** An old board with a fine grain. `cut` paints black marks, and they are carved into the wood and filled with ink. `tray` is a sunk field. */
function board(canvas, width, height, seed, kind, scale, cut, tray) {
  const w = Math.round(width * scale), h = Math.round(height * scale), one = WOODS[kind], ctx = canvas.getContext("2d", { willReadFrequently: true });
  canvas.width = w; canvas.height = h;
  const layer = blur => { // the marks, sharp or soft
    const c = document.createElement("canvas"); c.width = w; c.height = h; const k = c.getContext("2d", { willReadFrequently: true });
    if (blur) k.filter = `blur(${blur * scale}px)`;
    k.scale(scale, scale); cut(k); return k.getImageData(0, 0, w, h).data;
  };
  const sharp = layer(0), soft = layer(0.55), wide = layer(1.5), image = ctx.createImageData(w, h), data = image.data;
  const A = (d, x, y) => d[(clamp(y, 0, h - 1) * w + clamp(x, 0, w - 1)) * 4 + 3] / 255;
  for (let py = 0; py < h; py++) {
    const y = py / scale;
    for (let px = 0; px < w; px++) {
      const x = px / scale, bend = 9 * fbm(x * 0.0031 + seed * 3, y * 0.013 + seed), line = y + bend;
      // Many narrow year rings, each a little different, and fibres that are long and very thin.
      const band = line * 0.21 + 0.5 * noise(x * 0.006, line * 0.3 + seed), f = band - Math.floor(band), deep = 0.35 + 0.65 * hash(Math.floor(band), seed);
      const ring = smooth(0.25, 0.92, f) * (1 - smooth(0.94, 1, f)) * deep;
      const fibre = noise(x * 0.018 + seed, line * 2.3) * 0.55 + noise(x * 0.05, line * 4.1 + seed) * 0.45;
      const pore = smooth(0.6, 0.95, noise(x * 0.021 + 17, line * 2.7 + seed * 5) * 0.72 + 0.28 * noise(x * 0.11, line * 5.3 + seed));
      const split = smooth(0.965, 0.99, noise(x * 0.0045 + seed * 9, line * 0.62 + 40)) * smooth(0.4, 0.6, noise(x * 0.016, line * 0.05 + 8)); // cracks of age
      const worn = fbm(x * 0.006 + 3, y * 0.02 + seed), edge = Math.min(x, y, width - x, height - y), old = (1 - smooth(0, 22, edge)) * 0.5 * fbm(x * 0.03, y * 0.05 + seed);
      const v = clamp(0.44 * ring + 0.55 * (fibre - 0.2) + 0.5 * (worn - 0.34) + old), dark = clamp(0.34 * pore + 0.9 * split);
      let sink = 1;
      if (tray) {
        const tx = Math.min(x - tray.x, tray.x + tray.w - x), ty = Math.min(y - tray.y, tray.y + tray.h - y), into = Math.min(tx, ty);
        if (into > 0) { sink = 0.955; const up = y - tray.y, left = x - tray.x; sink -= 0.34 * Math.exp(-up / 3.2) + 0.2 * Math.exp(-left / 2.6); if (Math.min(tray.y + tray.h - y, tray.x + tray.w - x) < 1.4) sink += 0.24; }
        else if (into > -1.3) sink = y > tray.y + tray.h || x > tray.x + tray.w ? 1.16 : 0.9;
      }
      // The groove: its upper left wall lies in the shadow, its lower right wall catches the light.
      const qx = px;
      const gx = A(soft, qx + 1, py) - A(soft, qx - 1, py), gy = A(soft, qx, py + 1) - A(soft, qx, py - 1), lit = -(0.62 * gx + 0.78 * gy) * scale * 0.9;
      const inside = A(sharp, qx, py), near = A(wide, qx, py) * (1 - inside);
      const ink = clamp(inside * (1.06 - 1.05 * Math.max(0, lit)) * (0.93 + 0.07 * noise(x * 0.3, y * 2.2)) - 0.16 * pore * (1 - inside));
      const lift = 1 + 0.07 * (noise(x * 0.018 + seed, (line - 0.5) * 2.3) - noise(x * 0.018 + seed, (line + 0.5) * 2.3)), at = (py * w + px) * 4;
      for (let c = 0; c < 3; c++) {
        let tone = one.light[c] + (one.dark[c] - one.light[c]) * v; tone += (one.line[c] - tone) * dark; tone *= lift * sink;
        tone *= 1 + 0.75 * lit * (inside > 0.5 ? 1.1 : 0.8) - 0.1 * near; // the walls, and the wood around them that was pressed down
        if (inside < 0.5 && lit > 0) tone += 34 * lit;
        const black = [17, 13, 10][c] + 46 * Math.max(0, lit) + 7 * fibre;
        data[at + c] = clamp(tone + (black - tone) * ink, 0, 255);
      }
      data[at + 3] = 255 * smooth(0.1, 0.9, edge + 0.5 - 0.9 * noise(x * 0.11 + seed, y * 0.11));
    }
  }
  ctx.putImageData(image, 0, 0);
}

/** A sheet of paper with fibres and stains that stay at the edges. */
function paper(canvas, width, height, seed, scale, stain = 1) {
  const w = Math.round(width * scale), h = Math.round(height * scale);
  canvas.width = w; canvas.height = h;
  const ctx = canvas.getContext("2d"), image = ctx.createImageData(w, h), data = image.data;
  for (let py = 0; py < h; py++) for (let px = 0; px < w; px++) {
    const x = px / scale, y = py / scale, edge = Math.min(x, y, width - x, height - y);
    const torn = 2.2 * fbm(x * 0.09 + seed, y * 0.09) + 1.2 * noise(x * 0.5, y * 0.5 + seed) - 0.9;
    const old = stain * (0.95 * (1 - smooth(0, 26 + 22 * fbm(x * 0.02 + seed, y * 0.02), edge)) * (0.35 + 0.9 * fbm(x * 0.03, y * 0.03 + seed)) + 0.12 * fbm(x * 0.008 + seed, y * 0.008));
    const grain = (noise(x * 0.9, y * 0.9) - 0.5) * 5 + (noise(x * 0.12 + 9, y * 0.5) - 0.5) * 4, at = (py * w + px) * 4;
    data[at] = clamp(253 - 30 * old + grain, 0, 255); data[at + 1] = clamp(249 - 56 * old + grain, 0, 255); data[at + 2] = clamp(239 - 100 * old + grain, 0, 255);
    data[at + 3] = 255 * smooth(0, 0.9, edge - torn);
  }
  ctx.putImageData(image, 0, 0);
}

/** Sunlight that falls through leaves onto a white wall. */
function sunlight(canvas, width, height, strength) {
  const w = Math.round(width / 3), h = Math.round(height / 3), luck = luckOf(11);
  canvas.width = w; canvas.height = h;
  const ctx = canvas.getContext("2d");
  const ground = ctx.createLinearGradient(0, 0, w, h);
  ground.addColorStop(0, "#fffdf7"); ground.addColorStop(0.5, "#fbf7ee"); ground.addColorStop(1, "#f3eee3");
  ctx.fillStyle = ground; ctx.fillRect(0, 0, w, h);
  // A cool, soft shadow of a tree, and the sun that comes through it in broad bands.
  ctx.filter = "blur(9px)"; ctx.fillStyle = `rgba(150,158,150,${0.13 * strength})`;
  for (let i = 0; i < 150; i++) { const x = w * (luck() * 1.2 - 0.1), y = h * (luck() * 1.2 - 0.1), s = 7 + luck() * 13; ctx.beginPath(); ctx.ellipse(x, y, s, s * 0.42, -0.7 + luck() * 0.9, 0, 7); ctx.fill(); }
  for (const [x, wide, much] of [[0.1, 0.1, 0.75], [0.33, 0.05, 0.6], [0.5, 0.13, 0.9], [0.82, 0.07, 0.7], [1.02, 0.12, 0.9]]) {
    ctx.filter = "blur(11px)"; ctx.fillStyle = `rgba(255,247,226,${much * strength})`;
    ctx.beginPath(); ctx.moveTo(w * x, -20); ctx.lineTo(w * (x + wide), -20); ctx.lineTo(w * (x + wide - 0.3), h + 20); ctx.lineTo(w * (x - 0.34), h + 20); ctx.fill();
  }
  ctx.filter = "none";
}

/** Glass that broke where something was driven in. */
function crack(ctx, x, y, reach, seed, strong = 1) {
  const luck = luckOf(seed * 131 + 7), arms = 9 + Math.floor(luck() * 4), lines = [];
  const walk = (px, py, angle, long, wild) => {
    const points = [[px, py]]; let gone = 0;
    while (gone < long) {
      const step = Math.min(long - gone, 5 + luck() * 13); gone += step;
      angle += (luck() - 0.5) * wild; px += Math.cos(angle) * step; py += Math.sin(angle) * step;
      points.push([px, py]);
    }
    return { points, angle };
  };
  const begin = luck() * 6.28;
  for (let i = 0; i < arms; i++) {
    const angle = begin + (i + (luck() - 0.5) * 0.7) * 6.283 / arms, long = reach * (0.35 + 0.65 * luck() ** 1.4);
    const arm = walk(x, y, angle, long, 0.34); lines.push({ points: arm.points, wide: 1, angle, long });
    if (luck() < 0.65 && arm.points.length > 3) {
      const from = arm.points[1 + Math.floor(luck() * (arm.points.length - 2))];
      lines.push({ points: walk(from[0], from[1], angle + (luck() < 0.5 ? -1 : 1) * (0.45 + luck() * 0.5), long * 0.35 * (0.5 + luck()), 0.4).points, wide: 0.6 });
    }
  }
  const main = lines.filter(one => one.angle !== undefined).sort((a, b) => a.angle - b.angle);
  const at = (one, far) => { let rest = far; for (let i = 1; i < one.points.length; i++) { const [a, b] = [one.points[i - 1], one.points[i]], d = Math.hypot(b[0] - a[0], b[1] - a[1]); if (rest <= d) return [a[0] + (b[0] - a[0]) * rest / d, a[1] + (b[1] - a[1]) * rest / d]; rest -= d; } return null; };
  // Broken fields between two arms: each one throws the light in another way.
  for (let i = 0; i < main.length; i++) {
    const a = main[i], b = main[(i + 1) % main.length];
    for (const [near, far, chance] of [[0, 0.16, 1], [0.16, 0.34, 0.75], [0.34, 0.6, 0.35]]) {
      if (luck() > chance) continue;
      const r0 = near * reach, r1 = far * reach * (0.85 + luck() * 0.3), p = [at(a, Math.max(r0, 0.1)), at(a, r1), at(b, r1 * (0.85 + luck() * 0.3)), at(b, Math.max(r0, 0.1))];
      if (p.some(one => !one)) continue;
      const shade = luck();
      const fill = ctx.createLinearGradient(p[0][0], p[0][1], p[2][0], p[2][1]);
      fill.addColorStop(0, shade < 0.5 ? `rgba(255,255,255,${0.85 * strong})` : `rgba(120,132,140,${0.2 * strong})`); fill.addColorStop(1, `rgba(255,255,255,${0.08 * strong})`);
      ctx.beginPath(); p.forEach((one, k) => k ? ctx.lineTo(...one) : ctx.moveTo(...one)); ctx.closePath(); ctx.fillStyle = fill; ctx.fill();
      lines.push({ points: [p[1], [(p[1][0] + p[2][0]) / 2 + (luck() - 0.5) * 3, (p[1][1] + p[2][1]) / 2 + (luck() - 0.5) * 3], p[2]], wide: 0.7 });
    }
  }
  ctx.lineCap = "round"; ctx.lineJoin = "round";
  for (const [dx, color, width] of [[0.9, `rgba(255,255,255,${0.95 * strong})`, 1.5], [0, `rgba(38,48,56,${0.78 * strong})`, 0.95]])
    for (const one of lines) {
      for (let i = 1; i < one.points.length; i++) { // thinner toward the end
        const t = i / one.points.length; ctx.lineWidth = width * one.wide * (1.25 - t * 0.9); ctx.strokeStyle = color;
        ctx.beginPath(); ctx.moveTo(one.points[i - 1][0] + dx, one.points[i - 1][1] + dx); ctx.lineTo(one.points[i][0] + dx, one.points[i][1] + dx); ctx.stroke();
      }
    }
}

/** A forged nail, seen from the front. */
const nail = (size = 15, turn = 0) => `<svg class="nail" width="${size * 2}" height="${size * 2}" viewBox="-15 -15 30 30" aria-hidden="true">
  <ellipse cx="2.2" cy="4.2" rx="8.6" ry="7.8" fill="#000" opacity=".38" filter="url(#soft2)"/>
  <g transform="rotate(${turn})"><path d="M-6.6-5.2L-1.4-7.4L5.4-6.3L7.5-.8L6 5.5L.6 7.3L-5.6 6L-7.6.6Z" fill="url(#iron)"/>
  <path d="M-6.6-5.2L-1.4-7.4L5.4-6.3L2.6-2.3L-2.6-2Z" fill="#fff" opacity=".42"/><path d="M5.4-6.3L7.5-.8L6 5.5L2.5 2.4L2.6-2.3Z" fill="#000" opacity=".16"/>
  <path d="M6 5.5L.6 7.3L-5.6 6L-2.4 2.3L2.5 2.4Z" fill="#000" opacity=".42"/><path d="M-6.6-5.2L-2.6-2L-2.4 2.3L-5.6 6L-7.6.6Z" fill="#fff" opacity=".12"/></g></svg>`;

const ROPES = { hemp: ["#3b2812", "#e6c88f", "#a97c41"], dark: ["#120d08", "#9a7a52", "#4e3820"] };
/** A twisted rope through all these places. Each strand lies slanted over the next one. `lift` is how far its shadow falls. */
function rope(places, wide, kind, lift = [1.2, 2.2]) {
  const [line] = ROPES[kind], all = [places[0], ...places, places.at(-1)], way = [];
  for (let i = 1; i < all.length - 2; i++) for (let k = 0; k < 24; k++) { // a soft line (Catmull-Rom)
    const t = k / 24, [p, q, r, z] = [all[i - 1], all[i], all[i + 1], all[i + 2]];
    way.push([0, 1].map(c => 0.5 * (2 * q[c] + (r[c] - p[c]) * t + (2 * p[c] - 5 * q[c] + 4 * r[c] - z[c]) * t * t + (3 * q[c] - p[c] - 3 * r[c] + z[c]) * t ** 3)));
  }
  way.push(places.at(-1));
  const d = "M" + way.map(p => p.map(v => v.toFixed(2)).join(" ")).join("L"), step = wide * 0.56, h = wide / 2; let strands = "", rest = step / 2;
  for (let i = 1; i < way.length; i++) {
    const [a, b] = [way[i - 1], way[i]], long = Math.hypot(b[0] - a[0], b[1] - a[1]), turn = Math.atan2(b[1] - a[1], b[0] - a[0]) * 180 / Math.PI;
    for (; rest <= long; rest += step) strands += `<ellipse transform="translate(${(a[0] + (b[0] - a[0]) * rest / long).toFixed(2)} ${(a[1] + (b[1] - a[1]) * rest / long).toFixed(2)}) rotate(${(turn - 52).toFixed(1)})" rx="${(h * 1.18).toFixed(2)}" ry="${(step * 0.5).toFixed(2)}" fill="url(#rope-${kind})" stroke="${line}" stroke-width=".55"/>`;
    rest -= long;
  }
  return `<path d="${d}" stroke="#000" stroke-width="${wide}" fill="none" opacity=".42" filter="url(#ropeshade)" transform="translate(${lift})"/><path d="${d}" stroke="${line}" stroke-width="${wide * 1.1}" fill="none" stroke-linecap="round" stroke-linejoin="round"/>${strands}`;
}
/** A round pipe, bent into an O: a true ring in space, with light on it. (x, y) is its middle, `ring` the radius of its middle line, `pipe` half of its thickness.
 *  `lean` tips it: below 0, its top is further away than its bottom. Above 0, its top comes out toward you. `swing` turns it to the side, `roll` turns it like a wheel (degrees). `gloss` from 0 (iron) to 1 (lacquer). */
function pipeO(x, y, ring, pipe, { lean = 24, swing = -16, roll = 9, gloss = 0.7, far = [7, 10], tall = 1, near = 2 } = {}) {
  const body = ring * tall + pipe + 4, half = body * 1.4, fine = 6, n = Math.ceil(half * 2 * fine), c = document.createElement("canvas"); c.width = c.height = n;
  const ctx = c.getContext("2d"), image = ctx.createImageData(n, n), data = image.data, rad = Math.PI / 180, [ca, sa, cb, sb, cg, sg] = [lean, swing, roll].flatMap(w => [Math.cos(w * rad), Math.sin(w * rad)]);
  const into = (p, q, z) => { const y1 = q * ca - z * sa, z1 = q * sa + z * ca, x2 = p * cb + z1 * sb, z2 = -p * sb + z1 * cb; return [x2 * cg + y1 * sg, (-x2 * sg + y1 * cg) / tall, z2]; };
  const away = (p, q, z) => { const [a, b, d] = into(p, q, z); return Math.hypot(Math.hypot(a, b) - ring, d) - pipe; };
  const unit = v => { const l = Math.hypot(...v); return v.map(one => one / l); }, dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const sun = unit([-0.4, -0.24, 1]), mid = unit([sun[0], sun[1], sun[2] + 1]), eye = body * near;
  for (let py = 0; py < n; py++) for (let px = 0; px < n; px++) {
    const u = px / fine - half, v = py / fine - half, way = unit([u, v, -eye]); let t = Math.max(0.5, eye - body * 1.2), close = 9, hit = null; // seen from the front, with a little perspective
    for (let k = 0; k < 70 && t < eye + body * 1.6; k++) {
      const p = [way[0] * t, way[1] * t, eye + way[2] * t], d = away(...p); close = Math.min(close, d);
      if (d < 0.01) { hit = p; break; } t += d * 0.86;
    }
    if (!hit && close > 0.16) continue;
    const p = hit || [way[0] * t, way[1] * t, eye + way[2] * t], at = (py * n + px) * 4; let tone = 8;
    if (hit) {
      const e = 0.05, N = unit([0, 1, 2].map(a => { const q = [...p], w = [...p]; q[a] += e; w[a] -= e; return away(...q) - away(...w); }));
      let lit = 1; for (let k = 1; k < 14; k++) { const s = 0.8 + k * ring * 0.14, d = away(p[0] + sun[0] * s, p[1] + sun[1] * s, p[2] + sun[2] * s); lit = Math.min(lit, clamp(0.5 + d * 0.8)); } // its own shadow
      const soft = Math.max(0, dot(N, sun)) * lit, shine = Math.max(0, dot(N, mid)) ** (14 + 70 * gloss) * lit, rim = (1 - Math.max(0, N[2])) ** 3, ground = Math.max(0, N[1]) * 0.5 + 0.5;
      const band = Math.max(0, dot(N, mid)) ** 9 * lit; tone = 6 + 46 * soft ** 1.4 + (50 + 40 * gloss) * band + (40 + 130 * gloss) * shine + 44 * rim * ground;
    }
    data[at] = clamp(tone, 0, 255); data[at + 1] = clamp(tone * 0.99, 0, 255); data[at + 2] = clamp(tone * 1.01 + 1, 0, 255); data[at + 3] = hit ? 255 : 255 * (1 - close / 0.16);
  }
  ctx.putImageData(image, 0, 0);
  const url = c.toDataURL(), one = (dx, dy, high, more) => `<image href="${url}" preserveAspectRatio="none" x="${(x - half + dx).toFixed(2)}" y="${(y - half + dy + (half - body) * (1 - high)).toFixed(2)}" width="${(half * 2).toFixed(2)}" height="${(half * 2 * high).toFixed(2)}" ${more}/>`;
  // Where the ring is close to the glass, its shadow is close to it. Where it stands out, the shadow is far away.
  const high = 1 + Math.abs(lean) / 130, top = lean > 0 ? far[1] * 2.1 : far[1] * 0.1, tail = lean > 0 ? 1 - lean / 330 : high;
  return one(far[0], top, tail, `filter="url(#farblack)" opacity=".34"`) + one(far[0] * 0.5, top * 0.5, 1 + (tail - 1) * 0.5, `filter="url(#nearblack)" opacity=".3"`) + one(0, 0, 1, "");
}

/** The rope is wound around a small nail, and its end hangs down. */
function tie(x, y, wide, kind, turn, size) {
  const [line, light, deep] = ROPES[kind], r = size * 0.62 + wide * 0.35; let ring = "";
  for (let i = 0; i < 11; i++) { const w = i / 11 * 360; ring += `<path transform="rotate(${w}) translate(${r} 0) rotate(64)" d="M${-wide * 0.55} 0Q0 ${-wide * 0.34} ${wide * 0.55} 0Q0 ${wide * 0.34} ${-wide * 0.55} 0Z" fill="url(#rope-${kind})"/>`; }
  const end = Array.from({ length: 4 }, (_, i) => `<path d="M${i * 0.7 - 1} 0q${i - 1.5} 2.4 ${(i - 1.5) * 1.3} 4.6" stroke="${i % 2 ? light : deep}" stroke-width=".8" fill="none"/>`).join("");
  return `<g transform="translate(${x.toFixed(2)} ${y.toFixed(2)})"><ellipse cx="1.4" cy="2.6" rx="${r + wide * 0.5}" ry="${r + wide * 0.4}" opacity=".38" filter="url(#ropeshade)"/><g transform="rotate(${turn}) translate(0 ${r + 0.6})"><path d="M0 0V3.4" stroke="${line}" stroke-width="${wide * 0.86}"/><path d="M0 0V3.4" stroke="${deep}" stroke-width="${wide * 0.6}"/><g transform="translate(0 3)">${end}</g></g>
   <circle r="${r}" fill="none" stroke="${line}" stroke-width="${wide * 1.05}"/>${ring}</g>`;
}
const ropeDefs = `<filter id="farblack" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur in="SourceAlpha" stdDeviation="2.3"/></filter><filter id="nearblack" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur in="SourceAlpha" stdDeviation="1.6"/></filter><filter id="farshade" x="-60%" y="-60%" width="240%" height="240%"><feGaussianBlur stdDeviation="3.4"/></filter><linearGradient id="oface" x1=".15" y1="0" x2=".7" y2="1"><stop offset="0" stop-color="#0d0d0f"/><stop offset=".4" stop-color="#000"/><stop offset="1" stop-color="#000"/></linearGradient><linearGradient id="orim" x1=".1" y1="0" x2=".75" y2="1"><stop offset="0" stop-color="#c3c6cb"/><stop offset=".38" stop-color="#4a4c51"/><stop offset=".6" stop-color="#000"/></linearGradient><filter id="ropeshade" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="1.3"/></filter>` + Object.entries(ROPES).map(([k, [, light, deep]]) => `<linearGradient id="rope-${k}" x1="0" y1="0" x2=".5" y2="1"><stop offset="0" stop-color="${light}"/><stop offset=".45" stop-color="${light}"/><stop offset="1" stop-color="${deep}"/></linearGradient>`).join("");
/** The first O of the logo: it leans out of the glass and would fall, but two ropes on four small nails hold it. `heavy` is how much (1 is normal). */
function tiedO(x, y, size, weight, kind, heavy = 1, wide = 5.2, look = {}) {
  const r = size * 0.36, spot = (angle, far) => [x + Math.cos(angle) * (r + far), y + Math.sin(angle) * (r + far)];
  const four = [spot(-0.83, 20), spot(2.2, 15), spot(-2.52, 12), spot(0.66, 14)], turns = [-24, 30, 18, -38], cx = x + 1.2 * heavy, cy = y + 3.4 * heavy; // it has sunk already
  const over = (from, to) => { // from a nail up over the rim, across the front, and down to the other nail. The ring pulls the rope down
    const lean = (p, q, k) => [p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k], drop = (p, v) => [p[0] + 0.4 * heavy, p[1] + v * heavy];
    return [from, drop(lean(from, to, 0.27), 1.2), drop(lean(from, to, 0.34), 2.6), drop(lean(from, to, 0.5), 4.2), drop(lean(from, to, 0.68), 4), drop(lean(from, to, 0.75), 2.4), to];
  };
  const small = four.map(([p, q], i) => nail(6.6, i * 31 + 12).replace("<svg", `<svg x="${(p - 6.6).toFixed(2)}" y="${(q - 6.6).toFixed(2)}"`)).join("");
  return { spots: four, svg: pipeO(cx, cy, r * (1.03 - (look.thick || 0.15)), r * (look.thick || 0.15), look) + rope(over(four[2], four[3]), wide, kind, [1.6, 2.6]) + rope(over(four[0], four[1]), wide, kind, [1.6, 2.6]) + four.map(([p, q], i) => tie(p, q, wide * 0.72, kind, turns[i], 4.6)).join("") + small };
}
