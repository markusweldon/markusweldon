// Draws the AI secure pipeline picture: a glass pipe in 3D with the workshop
// app's own code running through it. The red parts are real mistakes from that
// repo. Each one turns into its fix as it goes through the scan that finds it.
// Shared by covers.html and heroes.html. `t` runs from 0 to 1 and loops.

// [scan, before, the mistake, its fix, after]
const LINES = [
  [0, "const DB_PASSWORD = ", "'Sup3rS3cretP@ssw0rd!'", "process.env.DB_PASSWORD", ";"],
  [3, "", "publicly_accessible = true", "publicly_accessible = false", ""],
  [1, '"dependencies": { ', '"lodash": "4.17.4"', '"lodash": "4.17.21"', ","],
  [-1, "app.get('/users', (req, res) => { const { username } = req.query;", "", "", ""],
  [2, "", "FROM node:14", "FROM node:20-alpine", "  WORKDIR /app"],
  [0, "WHERE username = ", `'" + username + "'`, '?", [username]', ""],
  [-1, "app.use(express.json()); app.use(express.urlencoded());", "", "", ""],
  [3, 'Effect = "Allow"  ', 'Action = "*"', 'Action = "s3:GetObject"', ""],
  [-1, 'resource "aws_s3_bucket" "app_assets" { bucket = "app-assets"', "", "", ""],
  [1, "", '"node-serialize": "0.0.4"', "JSON.parse(req.body.data)", ""],
  [-1, "db.query(query, (err, results) => res.json(results));", "", "", ""],
  [0, "", "const JWT_SECRET = 'mysecretkey123'", "const JWT_SECRET = process.env.JWT", ";"],
  [3, "acl = ", '"public-read"', '"private"', "  versioning = true"],
  [-1, "const app = express(); const _ = require('lodash');", "", "", ""],
  [2, "", "privileged: true", "privileged: false", "  containerPort: 3000"],
  [-1, "app.listen(3000, () => console.log('API on 3000'));", "", "", ""],
  [3, "storage_encrypted = ", "false", "true", ""],
  [-1, "const filePath = path.join(__dirname, 'uploads', name);", "", "", ""],
];
const PERIOD = 62; // letters before a line repeats
const STARTS = [4, 30, 12, 0, 44, 20, 8, 38, 0, 26, 5, 50, 16, 9, 34, 2, 46, 3];

const rows = LINES.map(([scan, before, bad, good, after], i) => {
  const wide = Math.max(bad.length, good.length);
  const make = (mid) => (before + mid.padEnd(wide) + after).padEnd(PERIOD).slice(0, PERIOD);
  const a = make(bad), b = make(good);
  return { scan, start: STARTS[i], before: a, after: b, from: before.length, to: before.length + wide, bad: bad.length };
});

const noise = (n) => { const v = Math.sin(n * 127.1 + 311.7) * 43758.5453; return v - Math.floor(v); };
const mix = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);
const rgb = (c, a = 1) => `rgba(${c.map(Math.round).join()},${a})`;

// left and right: [x, y, radius] of the pipe where it meets each side.
// rings: how far along the picture each scan sits, 0 to 1.
function drawPipeline(x, { W, H, left, right, rings, t = 0, turn = 0 }) {
  const F = 1500, cx = W / 2, cy = H / 2;
  const at = ([px, py, r]) => { const z = F / r; return [((px - cx) * z) / F, ((py - cy) * z) / F, z]; };
  const A = at(left), B = at(right), d = B.map((v, i) => v - A[i]), long = Math.hypot(...d), D = d.map((v) => v / long);
  // Two directions across the pipe: U points up the picture, V towards us.
  let U = [0, -1, 0]; const dot = U[1] * D[1]; U = U.map((v, i) => v - D[i] * dot); const ul = Math.hypot(...U); U = U.map((v) => v / ul);
  let V = [D[1] * U[2] - D[2] * U[1], D[2] * U[0] - D[0] * U[2], D[0] * U[1] - D[1] * U[0]]; if (V[2] > 0) V = V.map((v) => -v);
  const point = (s, a, r = 1) => [0, 1, 2].map((i) => A[i] + D[i] * s + r * (Math.cos(a) * V[i] + Math.sin(a) * U[i]));
  const flat = (p) => [cx + (p[0] * F) / p[2], cy + (p[1] * F) / p[2], F / p[2]];
  const P = (s, a, r) => flat(point(s, a, r));
  // How squarely the surface faces us: 1 head on, 0 at the edge, less than 0 behind.
  const facing = (s, a) => { const p = point(s, a), n = [0, 1, 2].map((i) => Math.cos(a) * V[i] + Math.sin(a) * U[i]), l = Math.hypot(...p); return -(p[0] * n[0] + p[1] * n[1] + p[2] * n[2]) / l; };
  const spot = rings.map((f) => { const zi = (1 - f) / A[2] + f / B[2]; return ((1 / zi - A[2]) / (B[2] - A[2])) * long; });
  const GREEN = [74, 222, 128], GREY = [150, 165, 192], RED = [255, 77, 79];
  const shape = (pts, fill) => { x.beginPath(); pts.forEach((p, i) => (i ? x.lineTo(p[0], p[1]) : x.moveTo(p[0], p[1]))); x.closePath(); x.fillStyle = fill; x.fill(); };
  const end = long * 1.02, N = 72;

  // The glass: a dark body that brightens at its edges, greener past each scan.
  // The front is added in strips that only just touch, so no seams show.
  const wall = (front) => {
    if (front) x.globalCompositeOperation = "lighter";
    const stops = [0, ...spot, end];
    for (let j = 0; j < stops.length - 1; j++) for (let i = 0; i < N; i++) {
      const a = (i / N) * Math.PI * 2, b = ((i + (front ? 1 : 1.12)) / N) * Math.PI * 2, f = facing((stops[j] + stops[j + 1]) / 2, a);
      if (f > 0 !== front) continue;
      const rim = (1 - Math.abs(f)) ** 2.4, k = j / 4, tint = mix([70, 88, 120], GREEN, k);
      shape([P(stops[j], a), P(stops[j + 1], a), P(stops[j + 1], b), P(stops[j], b)], front ? rgb(tint, 0.03 + rim * 0.42) : rgb(mix([9, 14, 23], [8, 38, 27], k), 0.96));
    }
    x.globalCompositeOperation = "source-over";
  };

  const CH = 0.168, ROW = (Math.PI * 2) / rows.length, size = 0.285;
  x.textBaseline = "middle"; x.textAlign = "center";
  const sparks = [];
  // The coloured patch behind one letter. Neighbours share their corners, so no seams show.
  const block = (s, a, fill) => { x.setTransform(x.base); x.globalCompositeOperation = "lighter"; shape([[-0.5, -0.46], [0.5, -0.46], [0.5, 0.46], [-0.5, 0.46]].map(([i, j]) => P(s + i * CH, a + j * ROW)), fill); x.globalCompositeOperation = "source-over"; };
  const text = (front) => rows.forEach((row, i) => {
    const a = (i + 0.5) * ROW + turn;
    const move = t * PERIOD * CH;
    const count = Math.ceil(end / CH) + PERIOD;
    for (let c = -PERIOD; c < count - PERIOD; c++) {
      const s = (c + row.start) * CH + move;
      if (s < 0 || s > end) continue;
      const f = facing(s, a);
      if (f > 0.04 !== front || Math.abs(f) < 0.04) continue;
      const n = ((c % PERIOD) + PERIOD) % PERIOD, inside = row.scan >= 0 && n >= row.from && n < row.to;
      const passed = spot.filter((v) => s > v).length, caught = row.scan >= 0 && s > spot[row.scan];
      const since = row.scan >= 0 ? (s - spot[row.scan]) / CH : -99; // letters since this one went through
      const letter = caught ? row.after[n] : row.before[n];
      const isBad = inside && !caught && n < row.from + row.bad, isNew = inside && caught;
      const p = P(s, a), q = P(s + CH, a), v = P(s, a + 0.02);
      const ux = (q[0] - p[0]) / CH, uy = (q[1] - p[1]) / CH, vx = -(v[0] - p[0]) / 0.02, vy = -(v[1] - p[1]) / 0.02;
      const light = front ? 0.25 + 0.75 * Math.min(1, f * 1.5) : 0.13;
      if (isBad && front) block(s, a, rgb(RED, 0.62 * light));
      if (isNew && front) block(s, a, rgb(GREEN, (0.13 + 0.3 * Math.exp(-since / 9)) * light));
      if (letter !== " ") {
        x.setTransform(x.base.a * ux, x.base.a * uy, x.base.a * vx, x.base.a * vy, x.base.a * p[0], x.base.a * p[1]);
        const plain = mix(GREY, GREEN, passed / 4);
        const c3 = isBad ? [255, 214, 208] : isNew ? mix([190, 255, 212], [255, 255, 255], Math.exp(-since / 6)) : plain;
        x.fillStyle = rgb(c3, light * (isBad || isNew ? 1 : 0.62 + passed * 0.05));
        x.font = `${isBad || isNew ? 700 : 500} ${100}px "JetBrains Mono Variable", "JetBrains Mono", monospace`;
        x.save(); x.scale(size / 100, size / 100); x.fillText(letter, 0, 4); x.restore();
      }
      // A mistake that has just been caught breaks up at the ring.
      if (front && inside && n < row.from + row.bad && since > -0.5 && since < 11) for (let k = 0; k < 4; k++) {
        const id = i * 977 + n * 31 + k * 7, age = (since + 0.5) / 11.5;
        sparks.push([spot[row.scan] - (noise(id) * 1.1 - 0.15) * age, a + (noise(id + 1) - 0.5) * 0.5 * age, 1.14 + noise(id + 2) * 0.75 * age, (1 - age) ** 1.4, 0.03 + noise(id + 3) * 0.045]);
      }
    }
    x.setTransform(x.base);
  });

  const ring = (s, front, k) => {
    const wide = 0.13, r0 = 1.09, r1 = 1.2, M = 240;
    for (let i = 0; i < M; i++) {
      const a = (i / M) * Math.PI * 2, b = ((i + 1.15) / M) * Math.PI * 2, f = facing(s, a);
      if (f > 0 !== front) continue;
      const shine = 0.22 + (front ? Math.min(1, f * 2.2) * (0.3 + 0.48 * Math.max(0, Math.cos(a - 0.9)) ** 2) : 0);
      shape([P(s - wide, a, r1), P(s + wide, a, r1), P(s + wide, b, r1), P(s - wide, b, r1)], rgb(mix([8, 44, 27], [150, 255, 190], shine * 0.62)));
    }
    // The end of the ring that faces us, and its two bright edges.
    for (let i = 0; i < M; i++) {
      const a = (i / M) * Math.PI * 2, b = ((i + 1.1) / M) * Math.PI * 2;
      if (facing(s, a) > 0 === front) shape([P(s + wide, a, r0), P(s + wide, a, r1), P(s + wide, b, r1), P(s + wide, b, r0)], rgb(mix([42, 128, 80], [217, 255, 231], Math.max(0, Math.min(1, facing(s, a) * 2.4 + 0.12)))));
    }
    const scale = P(s, 0)[2];
    for (const [e, r] of [[-wide, r1], [wide, r1]]) {
      x.beginPath(); let pen = false;
      for (let i = 0; i <= M; i++) { const a = (i / M) * Math.PI * 2; if (facing(s, a) > 0 !== front) { pen = false; continue; } const p = P(s + e, a, r); pen ? x.lineTo(p[0], p[1]) : x.moveTo(p[0], p[1]); pen = true; }
      x.strokeStyle = front ? "#eafff2" : "#2d8f58"; x.lineWidth = Math.max(1, scale * 0.018); x.shadowColor = "#4ade80"; x.shadowBlur = front ? scale * 0.3 * x.base.a : 0; x.stroke(); x.shadowBlur = 0;
    }
  };
  // Light the ring throws on the glass either side of it.
  const spill = (s) => { x.globalCompositeOperation = "lighter"; for (let j = 0; j < 14; j++) for (const side of [-1, 1]) {
    const s0 = s + side * (0.13 + j * 0.06), s1 = s0 + side * 0.06, al = 0.3 * (1 - j / 14) ** 2;
    for (let i = 0; i < 36; i++) { const a = (i / 36) * Math.PI * 2, b = ((i + 1) / 36) * Math.PI * 2; if (facing(s, a) < 0) continue; shape([P(s0, a), P(s1, a), P(s1, b), P(s0, b)], rgb(GREEN, al * 0.7)); }
  } x.globalCompositeOperation = "source-over"; };

  x.base = x.getTransform();
  // A soft glow behind, growing with the pipe.
  for (const [i, s] of spot.entries()) { const p = P(s, 0, 0), g = x.createRadialGradient(p[0], p[1], 0, p[0], p[1], p[2] * 2.3); g.addColorStop(0, rgb(GREEN, 0.1 + i * 0.03)); g.addColorStop(1, rgb(GREEN, 0)); x.fillStyle = g; x.fillRect(0, 0, W, H); }
  wall(false); text(false);
  spot.forEach((s, i) => ring(s, false, i));
  spot.forEach(spill);
  text(true); wall(true);
  // One long highlight along the top of the glass.
  for (let j = 0; j < 6; j++) { const a = 0.86 + j * 0.03; shape([P(0, a), P(end, a), P(end, a + 0.03), P(0, a + 0.03)], `rgba(255,255,255,${0.1 * (1 - Math.abs(j - 2.5) / 3)})`); }
  spot.forEach((s, i) => ring(s, true, i));
  for (const [s, a, r, al, w] of sparks) { const p = P(s, a, r), k = w * p[2]; x.fillStyle = rgb(mix(RED, [255, 210, 160], al * 0.6), al); x.shadowColor = "#ff4d4f"; x.shadowBlur = k * 2.5 * x.base.a; x.fillRect(p[0] - k / 2, p[1] - k / 2, k, k); }
  x.shadowBlur = 0;
  return spot.map((s) => { const p = P(s, Math.PI / 2, 1.2); return { x: p[0], y: p[1], scale: p[2] }; });
}
