/* 知识栏目 Canvas 板书画笔：从 t 单独绘制每一帧，种子伪随机保证确定性。 */
(function () {
  "use strict";

  function mulberry32(seed) {
    return function () {
      seed |= 0; seed = (seed + 0x6D2B79F5) | 0;
      let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function clamp01(v) { return Math.max(0, Math.min(1, v)); }

  function easeOut(p) { return 1 - Math.pow(1 - p, 2.2); }

  /* 沿矩形周长生成带手抖的采样点，progress 控制画到哪。 */
  function rectPoints(x, y, w, h, rnd, steps) {
    const pts = [];
    const corners = [[x, y], [x + w, y], [x + w, y + h], [x, y + h], [x, y]];
    for (let i = 0; i < corners.length - 1; i++) {
      const [ax, ay] = corners[i];
      const [bx, by] = corners[i + 1];
      for (let s = 0; s <= steps; s++) {
        const f = s / steps;
        pts.push([ax + (bx - ax) * f + (rnd() * 2 - 1) * 1.6,
                  ay + (by - ay) * f + (rnd() * 2 - 1) * 1.6]);
      }
    }
    return pts;
  }

  function drawPartial(ctx, pts, progress) {
    if (progress <= 0) return;
    const total = pts.length - 1;
    const end = progress >= 1 ? total : Math.floor(progress * total);
    ctx.beginPath();
    ctx.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i <= end; i++) ctx.lineTo(pts[i][0], pts[i][1]);
    if (progress < 1 && end < total) {
      const f = progress * total - end;
      ctx.lineTo(pts[end][0] + (pts[end + 1][0] - pts[end][0]) * f,
                 pts[end][1] + (pts[end + 1][1] - pts[end][1]) * f);
    }
    ctx.stroke();
  }

  /* 双笔道手绘方框：progress 从 0 到 1 逐步画完。 */
  function sketchRect(ctx, box, progress, rnd, ink) {
    if (progress <= 0) return;
    const p = easeOut(progress);
    ctx.save();
    ctx.strokeStyle = ink;
    ctx.lineWidth = 3;
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    ctx.globalAlpha = 0.9;
    drawPartial(ctx, rectPoints(box.x, box.y, box.w, box.h, rnd, 6), p);
    ctx.globalAlpha = 0.38;
    ctx.lineWidth = 2;
    const pts2 = rectPoints(box.x + 3.5, box.y + 3.5, box.w - 4, box.h - 4, rnd, 6);
    drawPartial(ctx, pts2, Math.max(0, p * 1.15 - 0.15));
    ctx.restore();
  }

  /* 标记笔高亮：横向往返涂抹，progress 控制覆盖宽度。 */
  function markerSwipe(ctx, box, progress, color) {
    if (progress <= 0) return;
    const p = easeOut(progress);
    ctx.save();
    ctx.fillStyle = color;
    ctx.globalAlpha = 0.12;
    const pad = 8;
    const w = (box.w + pad * 2) * p;
    ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(box.x - pad, box.y - pad, w, box.h + pad * 2, 14);
    else ctx.rect(box.x - pad, box.y - pad, w, box.h + pad * 2);
    ctx.fill();
    ctx.restore();
  }

  /* 手绘箭头：轻微弧度，progress 画线，尾部出现箭头。 */
  function sketchArrow(ctx, arrow, progress, rnd, color) {
    if (progress <= 0) return;
    const p = easeOut(progress);
    const mx = (arrow.x1 + arrow.x2) / 2 + arrow.bend;
    const my = (arrow.y1 + arrow.y2) / 2 + arrow.bendY;
    const pts = [];
    const steps = 26;
    for (let s = 0; s <= steps; s++) {
      const f = s / steps;
      const u = 1 - f;
      pts.push([u * u * arrow.x1 + 2 * u * f * mx + f * f * arrow.x2 + (rnd() * 2 - 1) * 1.2,
                u * u * arrow.y1 + 2 * u * f * my + f * f * arrow.y2 + (rnd() * 2 - 1) * 1.2]);
    }
    ctx.save();
    ctx.strokeStyle = color;
    ctx.lineWidth = 3.5;
    ctx.lineCap = "round";
    drawPartial(ctx, pts, p);
    if (p >= 0.96) {
      const angle = Math.atan2(arrow.y2 - my, arrow.x2 - mx);
      ctx.translate(arrow.x2, arrow.y2);
      ctx.rotate(angle);
      ctx.beginPath();
      ctx.moveTo(-16, -9); ctx.lineTo(0, 0); ctx.lineTo(-16, 9);
      ctx.stroke();
    }
    ctx.restore();
  }

  /* 标题手绘下划线。 */
  function sketchUnderline(ctx, line, progress, rnd, color) {
    if (progress <= 0) return;
    const p = easeOut(progress);
    const pts = [];
    const steps = 14;
    for (let s = 0; s <= steps; s++) {
      const f = s / steps;
      pts.push([line.x + line.w * f, line.y + Math.sin(f * Math.PI) * -4 + (rnd() * 2 - 1) * 1.5]);
    }
    ctx.save();
    ctx.strokeStyle = color;
    ctx.lineWidth = 5;
    ctx.lineCap = "round";
    drawPartial(ctx, pts, p);
    ctx.restore();
  }

  function paintPaper(ctx, spec, rnd) {
    ctx.fillStyle = spec.paper;
    ctx.fillRect(0, 0, spec.width, spec.height);
    ctx.save();
    ctx.strokeStyle = spec.grid;
    ctx.lineWidth = 1;
    for (let x = 64; x < spec.width; x += 64) {
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, spec.height); ctx.stroke();
    }
    for (let y = 64; y < spec.height; y += 64) {
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(spec.width, y); ctx.stroke();
    }
    ctx.fillStyle = spec.grain;
    for (let i = 0; i < spec.grainDots; i++) {
      ctx.globalAlpha = 0.05 + rnd() * 0.05;
      ctx.fillRect(rnd() * spec.width, rnd() * spec.height, 1.6, 1.6);
    }
    ctx.restore();
  }

  /* 数据包沿手绘弧线流动：位置完全由 t 决定。 */
  function drawPacket(ctx, item, t) {
    const f = clamp01((t - item.start) / item.dur);
    if (f <= 0 || f >= 1) return;
    const u = 1 - f;
    const mx = (item.x1 + item.x2) / 2 + item.bend;
    const my = (item.y1 + item.y2) / 2 + item.bendY;
    const x = u * u * item.x1 + 2 * u * f * mx + f * f * item.x2;
    const y = u * u * item.y1 + 2 * u * f * my + f * f * item.y2;
    ctx.save();
    ctx.globalAlpha = Math.min(f, 1 - f) * 2.2;
    ctx.fillStyle = item.color;
    ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(x - 17, y - 12, 34, 24, 5);
    else ctx.rect(x - 17, y - 12, 34, 24);
    ctx.fill();
    ctx.strokeStyle = "#fff";
    ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(x - 9, y - 3); ctx.lineTo(x + 9, y - 3);
    ctx.moveTo(x - 9, y + 3); ctx.lineTo(x + 4, y + 3); ctx.stroke();
    ctx.restore();
  }

  window.paintBoard = function (canvas, spec, t) {
    const ctx = canvas.getContext("2d");
    const rnd = mulberry32(spec.seed);
    paintPaper(ctx, spec, rnd);
    sketchUnderline(ctx, spec.titleLine, clamp01((t - spec.titleLine.start) / spec.titleLine.dur), rnd, spec.accent);
    for (const item of spec.items) {
      const p = clamp01((t - item.start) / item.dur);
      if (item.type === "box") sketchRect(ctx, item, p, rnd, item.ink);
      else if (item.type === "marker") markerSwipe(ctx, item, p, item.color);
      else if (item.type === "arrow") sketchArrow(ctx, item, p, rnd, item.color);
      else if (item.type === "packet") drawPacket(ctx, item, t);
    }
  };
})();
