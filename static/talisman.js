/* The 2027 talisman (부적).
 *
 * One picture the reader hands over when a paid reading ends: a Korean paper
 * charm, cinnabar (朱砂) on antique yellow paper (괴황지). The Day Master's
 * character is cut large in the middle inside a ring of the eight trigrams, the
 * seven stars of the Big Dipper hang above it, and the paper is signed with the
 * three seal characters a charm is signed with — 福, 壽, 吉.
 *
 * The charm is drawn here, in the page, so nothing leaves the browser: the image
 * is made on the buyer's own device and is theirs to keep or pass on. The English
 * — the month the chart opens in, one warm line, the year — is kept to a quiet
 * band at the foot, the way a printed charm carries its small print.
 *
 * It is a phone-shaped 9:16 (1080×1920) on purpose: the charm is kept in the
 * camera roll and set as a lock screen for the year, so the first quarter of the
 * sheet is left quiet for the clock, and nothing that matters sits in the bottom
 * corners where the torch and camera buttons go.
 *
 * What is deliberately not on it: the date, the hour, the four pillars, the name.
 * A talisman someone photographs and sends to a friend should still feel safe if
 * a stranger sees it.
 *
 * Every drawing below is deterministic: the same chart always makes the same
 * talisman, grain included.
 */
(function () {
  "use strict";

  var W = 1080;
  var H = 1920;

  /* The paper and its frame are painted once as an asset (tools/make_talisman_base.py):
   * antique paper, fibre, mottling, a foil rule and four corner keys. Only the
   * charm itself — the ink, the stars, the seals, the words — is drawn here. */
  var PAPER_SRC = "/static/talisman-base.webp";

  var PAPER = "#e6cfa0";
  var PAPER_LIGHT = "#f2ddb2";
  var RED = "#a51f13";
  var RED_DEEP = "#7e150c";
  var INK = "#2a1a12";
  var GOLD = "#a8801f";
  var GOLD_DEEP = "#7d5c18";

  /* The eight trigrams, bottom bar first: 1 is a solid bar, 0 a broken one.
   * 乾 兌 離 震 巽 坎 艮 坤, clockwise from the top. */
  var TRIGRAMS = [
    [1, 1, 1], [1, 1, 0], [1, 0, 1], [1, 0, 0],
    [0, 1, 1], [0, 1, 0], [0, 0, 1], [0, 0, 0]
  ];

  /* The Big Dipper, as the charm sets it: the bowl on the left, the handle
   * turning down to the right. Coordinates in a 0–1 box. */
  var DIPPER = [[0.06, 0.62], [0.10, 0.18], [0.40, 0.10], [0.44, 0.52],
                [0.62, 0.62], [0.80, 0.74], [0.96, 0.92]];

  /* The five elements, in the order a Korean chart lists them. */
  var ELEMENTS = [["Wood", "木"], ["Fire", "火"], ["Earth", "土"],
                  ["Metal", "金"], ["Water", "水"]];

  /* ---------- small helpers ---------- */

  function serif(size, italic) {
    return (italic ? "italic " : "") + "400 " + size +
      "px Georgia, 'Times New Roman', 'Nanum Myeongjo', 'Noto Serif KR', " +
      "'Apple SD Gothic Neo', 'Malgun Gothic', serif";
  }

  function hanjaFont(size) {
    return "600 " + size +
      "px 'Noto Serif KR', 'Nanum Myeongjo', 'Songti SC', 'Noto Serif CJK KR', Georgia, serif";
  }

  /* A fixed grain, so the same chart is the same picture every time. */
  function seeded(seed) {
    var state = seed % 2147483647;
    if (state <= 0) state += 2147483646;
    return function () {
      state = (state * 16807) % 2147483647;
      return (state - 1) / 2147483646;
    };
  }

  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.lineTo(x + w - r, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + r);
    ctx.lineTo(x + w, y + h - r);
    ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    ctx.lineTo(x + r, y + h);
    ctx.quadraticCurveTo(x, y + h, x, y + h - r);
    ctx.lineTo(x, y + r);
    ctx.quadraticCurveTo(x, y, x + r, y);
    ctx.closePath();
  }

  /* Letter by letter, so the spacing is the designer's and not the font's. */
  function width(ctx, text, spacing) {
    var total = 0;
    for (var i = 0; i < text.length; i += 1) total += ctx.measureText(text.charAt(i)).width;
    return total + spacing * Math.max(0, text.length - 1);
  }

  function tracked(ctx, text, x, y, spacing, align) {
    var total = width(ctx, text, spacing);
    var start = align === "center" ? x - total / 2 : (align === "right" ? x - total : x);
    var was = ctx.textAlign;
    ctx.textAlign = "left";
    for (var i = 0; i < text.length; i += 1) {
      var ch = text.charAt(i);
      ctx.fillText(ch, start, y);
      start += ctx.measureText(ch).width + spacing;
    }
    ctx.textAlign = was;
    return total;
  }

  function wrap(ctx, text, maxWidth) {
    var words = String(text || "").split(/\s+/);
    var lines = [];
    var line = "";
    for (var i = 0; i < words.length; i += 1) {
      var trial = line ? line + " " + words[i] : words[i];
      if (ctx.measureText(trial).width > maxWidth && line) {
        lines.push(line);
        line = words[i];
      } else {
        line = trial;
      }
    }
    if (line) lines.push(line);
    return lines;
  }

  /* A paragraph that shrinks until it fits the lines it is allowed. */
  function paragraph(ctx, text, x, y, maxWidth, size, lineHeight, maxLines, style) {
    var current = size;
    ctx.font = style(current);
    var lines = wrap(ctx, text, maxWidth);
    while (lines.length > maxLines && current > size * 0.72) {
      current -= 1;
      ctx.font = style(current);
      lines = wrap(ctx, text, maxWidth);
    }
    var lead = Math.round(lineHeight * current / size);
    ctx.textAlign = "center";
    for (var i = 0; i < lines.length && i < maxLines; i += 1) {
      ctx.fillText(lines[i], x, y + i * lead);
    }
    return y + Math.min(lines.length, maxLines) * lead;
  }

  function diamond(ctx, x, y, r) {
    ctx.beginPath();
    ctx.moveTo(x, y - r);
    ctx.lineTo(x + r, y);
    ctx.lineTo(x, y + r);
    ctx.lineTo(x - r, y);
    ctx.closePath();
    ctx.fill();
  }

  /* ---------- the paper ---------- */

  var base = null;
  var baseState = 0;           // 0 = loading, 1 = ready, -1 = gave up
  var mounted = [];

  function loadBase() {
    if (baseState !== 0 || base) return;
    if (typeof Image === "undefined") { baseState = -1; return; }
    var img = new Image();
    img.decoding = "async";
    img.onload = function () {
      base = img;
      baseState = 1;
      for (var i = 0; i < mounted.length; i += 1) drawInto(mounted[i]);
    };
    img.onerror = function () { baseState = -1; };
    img.src = PAPER_SRC;
  }

  /* If the asset cannot be fetched, the charm is still a charm: plain antique
   * paper, a red rule and a gold hairline, drawn here instead. */
  function fallbackPaper(ctx) {
    var paper = ctx.createRadialGradient(W / 2, 760, 80, W / 2, 900, 1180);
    paper.addColorStop(0, PAPER_LIGHT);
    paper.addColorStop(0.55, PAPER);
    paper.addColorStop(1, "#cdae78");
    ctx.fillStyle = paper;
    ctx.fillRect(0, 0, W, H);

    var rand = seeded(20270315);
    for (var i = 0; i < 2400; i += 1) {
      ctx.fillStyle = "rgba(120,86,44," + (rand() * 0.055).toFixed(3) + ")";
      ctx.fillRect(rand() * W, rand() * H, 1.6, 1.6);
    }
    ctx.strokeStyle = GOLD;
    ctx.lineWidth = 4;
    ctx.strokeRect(66, 66, W - 132, H - 132);
    ctx.strokeStyle = RED;
    ctx.lineWidth = 2;
    ctx.strokeRect(98, 98, W - 196, H - 196);
  }

  /* ---------- the ink ---------- */

  /* Cinnabar, in a brush that has been dipped once: red with a little grain in it. */
  function inkWash(ctx, x, y, r, alpha) {
    var wash = ctx.createRadialGradient(x, y, 0, x, y, r);
    wash.addColorStop(0, "rgba(172,36,25," + alpha.toFixed(3) + ")");
    wash.addColorStop(0.6, "rgba(172,36,25," + (alpha * 0.45).toFixed(3) + ")");
    wash.addColorStop(1, "rgba(172,36,25,0)");
    ctx.fillStyle = wash;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
  }

  /* A star of the Dipper: a dot pressed hard enough to bleed into the paper. */
  function star(ctx, x, y, r) {
    inkWash(ctx, x, y, r * 2.8, 0.16);
    ctx.fillStyle = "rgba(150,24,15,0.98)";
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "rgba(96,14,8,0.62)";
    ctx.beginPath();
    ctx.arc(x + r * 0.12, y + r * 0.14, r * 0.62, 0, Math.PI * 2);
    ctx.fill();
  }

  /* Seven stars, joined the way a charm joins them: one thin line, drawn fast. */
  function dipper(ctx, centre, y, width) {
    var box = width, top = y - width * 0.34;
    var points = [];
    for (var i = 0; i < DIPPER.length; i += 1) {
      points.push([centre - box / 2 + DIPPER[i][0] * box, top + DIPPER[i][1] * box * 0.72]);
    }
    ctx.strokeStyle = "rgba(148,24,15,0.62)";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(points[0][0], points[0][1]);
    for (var j = 1; j < points.length; j += 1) {
      ctx.lineTo(points[j][0], points[j][1]);
    }
    ctx.stroke();
    for (var k = 0; k < points.length; k += 1) {
      star(ctx, points[k][0], points[k][1], k % 3 === 1 ? 11 : 9);
    }
    // The three attendants (삼태성), small, under the bowl.
    for (var m = 0; m < 3; m += 1) {
      ctx.fillStyle = "rgba(148,24,15,0.80)";
      ctx.beginPath();
      ctx.arc(centre - 26 + m * 26, y + width * 0.34, 4.4, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  /* One trigram, its bars set across the radius it sits on. */
  function trigram(ctx, x, y, angle, size, pattern) {
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(angle);
    var gap = size * 0.44;
    var thick = Math.max(3, size * 0.17);
    for (var i = 0; i < 3; i += 1) {
      var by = (i - 1) * gap;
      ctx.fillStyle = "rgba(143,22,13,0.96)";
      if (pattern[i]) {
        ctx.fillRect(-size / 2, by - thick / 2, size, thick);
      } else {
        ctx.fillRect(-size / 2, by - thick / 2, size * 0.42, thick);
        ctx.fillRect(size * 0.08, by - thick / 2, size * 0.42, thick);
      }
    }
    ctx.restore();
  }

  /* A column of ink: one press of the brush, tapering as it lifts. */
  function brush(ctx, x, y, length, width, alpha, lean) {
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate((lean || 0) * Math.PI / 180);
    var grad = ctx.createLinearGradient(0, 0, 0, length);
    grad.addColorStop(0, "rgba(166,32,22," + (alpha * 0.35).toFixed(3) + ")");
    grad.addColorStop(0.18, "rgba(166,32,22," + alpha.toFixed(3) + ")");
    grad.addColorStop(0.8, "rgba(166,32,22," + (alpha * 0.9).toFixed(3) + ")");
    grad.addColorStop(1, "rgba(166,32,22,0)");
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.moveTo(-width * 0.5, 0);
    ctx.quadraticCurveTo(-width * 0.62, length * 0.55, -width * 0.22, length);
    ctx.quadraticCurveTo(0, length * 1.04, width * 0.22, length);
    ctx.quadraticCurveTo(width * 0.62, length * 0.55, width * 0.5, 0);
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  }

  /* A talisman's side column: a cap, a stroke of ink, and a hook that turns in. */
  function sigilColumn(ctx, x, y, height, dir) {
    ctx.save();
    ctx.lineCap = "round";
    ctx.strokeStyle = "rgba(148,24,15,0.66)";
    ctx.lineWidth = 8;
    ctx.beginPath();
    ctx.moveTo(x - 13, y);
    ctx.lineTo(x + 13, y);
    ctx.stroke();
    brush(ctx, x, y + 9, height, 13, 0.62, 0);
    ctx.lineWidth = 6;
    ctx.beginPath();
    ctx.moveTo(x, y + height + 3);
    ctx.quadraticCurveTo(x + dir * 5, y + height + 24, x + dir * 27, y + height + 17);
    ctx.stroke();
    ctx.restore();
  }

  /* The wave a charm draws under its character: a water line, kept short. */
  function waveLine(ctx, centre, y, width) {
    for (var pass = 0; pass < 2; pass += 1) {
      var w = width * (pass ? 0.62 : 1);
      ctx.strokeStyle = "rgba(148,24,15," + (pass ? 0.44 : 0.74) + ")";
      ctx.lineWidth = pass ? 2.4 : 4.2;
      ctx.beginPath();
      for (var i = 0; i <= 96; i += 1) {
        var t = i / 96;
        var x = centre - w / 2 + t * w;
        var py = y + pass * 13 + Math.sin(t * Math.PI * 4 + pass) * 7 - Math.sin(t * Math.PI) * 3;
        if (i === 0) ctx.moveTo(x, py); else ctx.lineTo(x, py);
      }
      ctx.stroke();
    }
    // Two hooks at the ends, the way a talisman closes a line.
    ctx.lineWidth = 2.8;
    ctx.strokeStyle = "rgba(148,24,15,0.62)";
    for (var s = -1; s <= 1; s += 2) {
      var ex = centre + s * width / 2;
      ctx.beginPath();
      ctx.moveTo(ex - s * 18, y - 13);
      ctx.quadraticCurveTo(ex + s * 2, y - 17, ex, y + 2);
      ctx.stroke();
    }
  }

  /* Cinnabar rings: the charm's own fence, drawn in one pass so it wavers. */
  function ring(ctx, cx, cy, radius, rand) {
    ctx.save();
    ctx.strokeStyle = "rgba(148,24,15,0.62)";
    ctx.lineWidth = 3.6;
    ctx.beginPath();
    for (var i = 0; i <= 220; i += 1) {
      var a = (i / 220) * Math.PI * 2;
      var r = radius + Math.sin(a * 7) * 1.4 + (rand() - 0.5) * 1.2;
      var x = cx + Math.cos(a) * r;
      var y = cy + Math.sin(a) * r;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.closePath();
    ctx.stroke();

    ctx.strokeStyle = "rgba(150,110,26,0.52)";
    ctx.lineWidth = 1.8;
    ctx.beginPath();
    ctx.arc(cx, cy, radius + 18, 0, Math.PI * 2);
    ctx.stroke();
    ctx.strokeStyle = "rgba(150,110,26,0.30)";
    ctx.beginPath();
    ctx.arc(cx, cy, radius + 26, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
  }

  /* The charm itself: a red stamp, pressed once, with the character cut out. */
  function seal(ctx, x, y, size, character, rotation, rand) {
    if (!character) return;
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(rotation || 0);

    ctx.save();
    ctx.shadowColor = "rgba(120,20,12,0.22)";
    ctx.shadowBlur = size * 0.12;
    ctx.shadowOffsetY = size * 0.02;
    var ink = ctx.createLinearGradient(0, -size / 2, 0, size / 2);
    ink.addColorStop(0, "#b0271a");
    ink.addColorStop(0.55, "#9c1d12");
    ink.addColorStop(1, RED_DEEP);
    ctx.fillStyle = ink;
    roundRect(ctx, -size / 2, -size / 2, size, size, size * 0.045);
    ctx.fill();
    ctx.restore();

    ctx.strokeStyle = "rgba(248,239,219,0.62)";
    ctx.lineWidth = Math.max(1.1, size * 0.014);
    roundRect(ctx, -size / 2 + size * 0.062, -size / 2 + size * 0.062,
              size * 0.876, size * 0.876, size * 0.028);
    ctx.stroke();

    ctx.fillStyle = PAPER_LIGHT;
    ctx.font = hanjaFont(size * 0.60);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.shadowColor = "rgba(90,14,8,0.30)";
    ctx.shadowBlur = size * 0.04;
    ctx.fillText(character, 0, size * 0.045);
    ctx.shadowColor = "transparent";

    // Where the paper took the ink unevenly: a few grains show through.
    ctx.save();
    roundRect(ctx, -size / 2, -size / 2, size, size, size * 0.045);
    ctx.clip();
    for (var i = 0; i < 30; i += 1) {
      ctx.fillStyle = "rgba(232,207,160," + (0.04 + rand() * 0.10).toFixed(3) + ")";
      var px = (rand() - 0.5) * size;
      var py = (rand() - 0.5) * size;
      ctx.fillRect(px, py, 1 + rand() * 2.6, 1 + rand() * 2.2);
    }
    ctx.restore();

    ctx.restore();
  }

  /* The big character: cinnabar that has soaked a little into the paper. */
  function inkCharacter(ctx, character, x, y, size, rand) {
    if (!character) return;
    ctx.save();
    ctx.font = hanjaFont(size);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    var ink = ctx.createLinearGradient(0, y - size * 0.55, 0, y + size * 0.55);
    ink.addColorStop(0, "#a81f12");
    ink.addColorStop(0.5, "#941c0e");
    ink.addColorStop(1, "#731107");
    ctx.fillStyle = ink;
    ctx.shadowColor = "rgba(140,28,18,0.30)";
    ctx.shadowBlur = size * 0.045;
    ctx.fillText(character, x, y);
    ctx.shadowColor = "transparent";

    // The brush went over it more than once: a few offsets thicken the strokes.
    // The brush went over it more than once, so the strokes sit heavy.
    for (var i = 0; i < 8; i += 1) {
      ctx.globalAlpha = 0.5;
      ctx.fillStyle = "rgba(138,20,10,0.30)";
      ctx.fillText(character, x + (rand() - 0.5) * size * 0.016,
                   y + (rand() - 0.5) * size * 0.016);
    }
    // The ends of the strokes dragged: a little ink around the character.
    ctx.globalAlpha = 1;
    ctx.fillStyle = "rgba(166,32,22,0.10)";
    for (var j = 0; j < 10; j += 1) {
      var px = x + (rand() - 0.5) * size * 0.95;
      var py = y + (rand() - 0.5) * size * 0.95;
      ctx.beginPath();
      ctx.arc(px, py, 1 + rand() * 2.4, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  /* The rule between the charm and its small print. */
  function divider(ctx, y) {
    var centre = W / 2;
    ctx.strokeStyle = "rgba(184,145,47,0.55)";
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.moveTo(centre - 168, y);
    ctx.lineTo(centre - 30, y);
    ctx.moveTo(centre + 30, y);
    ctx.lineTo(centre + 168, y);
    ctx.stroke();
    ctx.fillStyle = RED;
    diamond(ctx, centre, y, 6);
    ctx.fillStyle = "rgba(184,145,47,0.55)";
    diamond(ctx, centre - 186, y, 3);
    diamond(ctx, centre + 186, y, 3);
  }

  /* The five elements, with the one this chart is made of marked in red. */
  function elementRow(ctx, y, own) {
    var centre = W / 2;
    var gap = 46;
    var total = ELEMENTS.length * gap - (gap - 30);
    var start = centre - total / 2;
    ctx.textBaseline = "middle";
    for (var i = 0; i < ELEMENTS.length; i += 1) {
      var name = ELEMENTS[i][0];
      var glyph = ELEMENTS[i][1];
      var mine = own.indexOf(name.toLowerCase()) !== -1;
      var x = start + i * gap + 15;
      ctx.font = hanjaFont(mine ? 27 : 23);
      ctx.fillStyle = mine ? RED : "rgba(60,36,24,0.32)";
      ctx.fillText(glyph, x, y);
      if (mine) {
        ctx.fillStyle = "rgba(184,145,47,0.9)";
        diamond(ctx, x, y - 22, 3);
      }
    }
    ctx.textBaseline = "alphabetic";
  }

  /* ---------- the talisman itself ---------- */

  function draw(ctx, talisman) {
    var data = talisman || {};
    var rand = seeded(20270315);
    var centre = W / 2;

    ctx.textAlign = "center";
    ctx.textBaseline = "alphabetic";

    if (baseState === 1 && base) {
      ctx.drawImage(base, 0, 0, W, H);
    } else {
      fallbackPaper(ctx);
    }

    /* ---- the charm: stars, seal, ring of trigrams, character ---- */

    // The first quarter of the sheet stays quiet for the lock-screen clock.
    dipper(ctx, centre, 505, 214);

    seal(ctx, centre, 620, 74, data.seal || "福", -2.4, rand);

    ring(ctx, centre, 950, 232, rand);
    trigramRing(ctx, centre, 950, 272, rand);

    // Two sigil columns, either side of the character, as a charm is written.
    sigilColumn(ctx, 196, 828, 146, 1);
    sigilColumn(ctx, W - 196, 828, 146, -1);

    inkCharacter(ctx, data.glyph || "", centre, 950, 252, rand);

    waveLine(ctx, centre, 1210, 372);

    // The charm's two smaller seals, flanking the water line.
    seal(ctx, 206, 1200, 54, "壽", -3.6, rand);
    seal(ctx, W - 206, 1200, 56, data.seal_small || "吉", 3.4, rand);

    /* ---- the small print: what the charm is, in English ---- */

    divider(ctx, 1284);

    ctx.fillStyle = "rgba(138,26,16,0.84)";
    ctx.font = serif(22, false);
    var identity = [String(data.roman || "").toUpperCase(), String(data.element || "").toUpperCase(),
                    String(data.title || "").toUpperCase()];
    var say = [];
    for (var i = 0; i < identity.length; i += 1) if (identity[i]) say.push(identity[i]);
    tracked(ctx, say.join("   ·   "), centre, 1330, 6.5, "center");

    ctx.fillStyle = "rgba(60,36,24,0.66)";
    ctx.font = serif(25, false);
    paragraph(ctx, data.trait || "", centre, 1368, 824, 25, 33, 1, function (size) {
      return serif(size, false);
    });

    ctx.fillStyle = "rgba(138,26,16,0.80)";
    ctx.font = serif(19, false);
    tracked(ctx, String(data.breath_label || "The month you breathe again").toUpperCase(),
            centre, 1432, 6, "center");

    // The month the chart opens in, with its year.
    ctx.fillStyle = RED_DEEP;
    ctx.font = serif(48, false);
    ctx.fillText(data.breath || "", centre, 1482);

    ctx.fillStyle = "rgba(60,36,24,0.58)";
    ctx.font = serif(22, false);
    tracked(ctx, data.breath_dates || "", centre, 1518, 3.2, "center");

    // The one sentence the charm is for.
    ctx.fillStyle = "rgba(42,26,18,0.90)";
    paragraph(ctx, data.line || "", centre, 1556, 824, 31, 39, 3, function (size) {
      return serif(size, true);
    });

    elementRow(ctx, 1690, String(data.element || "").toLowerCase());

    ctx.fillStyle = GOLD_DEEP;
    ctx.font = serif(24, false);
    ctx.fillText(data.brand || "", centre, 1732);

    ctx.fillStyle = "rgba(60,36,24,0.46)";
    ctx.font = serif(18, true);
    ctx.fillText(String(data.site || "").toLowerCase(), centre, 1760);

    ctx.fillStyle = "rgba(60,36,24,0.32)";
    ctx.font = serif(13, false);
    tracked(ctx, (data.legal || "") + (data.kind ? "  ·  " + data.kind : ""), centre, 1786, 1.3,
            "center");
  }

  function trigramRing(ctx, cx, cy, radius, rand) {
    for (var i = 0; i < TRIGRAMS.length; i += 1) {
      // Turned a half step off the axes, so the seal above the charm has air.
      var a = -Math.PI / 2 + Math.PI / 8 + (i / TRIGRAMS.length) * Math.PI * 2;
      trigram(ctx, cx + Math.cos(a) * radius, cy + Math.sin(a) * radius,
              a + Math.PI / 2, 38, TRIGRAMS[i]);
    }
    // Four cinnabar points on the diagonals, where the charm's guard is set.
    for (var j = 0; j < 4; j += 1) {
      var b = Math.PI / 4 + (j / 4) * Math.PI * 2;
      ctx.fillStyle = "rgba(148,24,15,0.55)";
      diamond(ctx, cx + Math.cos(b) * (radius + 30), cy + Math.sin(b) * (radius + 30), 4);
    }
    void rand;
  }

  function drawInto(entry) {
    var canvas = entry.canvas;
    if (!canvas) return;
    canvas.width = W;
    canvas.height = H;
    var ctx = canvas.getContext("2d");
    if (!ctx) return;
    draw(ctx, entry.data);
  }

  function render(canvas, talisman) {
    if (!canvas) return null;
    loadBase();
    var entry = { canvas: canvas, data: talisman };
    var found = false;
    for (var i = 0; i < mounted.length; i += 1) {
      if (mounted[i].canvas === canvas) { mounted[i] = entry; found = true; }
    }
    if (!found) mounted.push(entry);
    drawInto(entry);
    return canvas;
  }

  /* A file, not a data URL: mobile share sheets only accept the former. */
  function toBlob(canvas, cb) {
    try {
      canvas.toBlob(function (blob) { cb(blob); }, "image/png");
    } catch (error) {
      cb(null);
    }
  }

  function fileFrom(blob, name) {
    try {
      return new File([blob], name, { type: "image/png" });
    } catch (error) {
      return null;
    }
  }

  function download(blob, name) {
    var url = URL.createObjectURL(blob);
    var link = document.createElement("a");
    link.href = url;
    link.download = name;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
  }

  function fileName(talisman) {
    var year = (talisman && talisman.year) || "2027";
    return "k-fortune-" + year + "-talisman-lockscreen.png";
  }

  /* ---------- wiring ---------- */

  function mount(root, talisman, options) {
    if (!root || !talisman) return null;
    var opts = options || {};
    var canvas = root.querySelector("canvas");
    var saveBtn = root.querySelector("[data-talisman-save]");
    var shareBtn = root.querySelector("[data-talisman-share]");
    var note = root.querySelector("[data-talisman-note]");
    if (!canvas) return null;
    render(canvas, talisman);
    root.hidden = false;

    var saved = false;

    function say(text) {
      if (!note) return;
      note.textContent = text;
      note.hidden = !text;
    }

    function keep() {
      toBlob(canvas, function (blob) {
        if (!blob) { say("Your browser held the image back — try Share instead."); return; }
        download(blob, fileName(talisman));
        saved = true;
        say("Saved — set it as your lock screen and it keeps you all year.");
      });
    }

    function pass() {
      toBlob(canvas, function (blob) {
        var file = blob && fileFrom(blob, fileName(talisman));
        if (!file || !navigator.canShare || !navigator.canShare({ files: [file] })) {
          if (blob) download(blob, fileName(talisman));
          say("Saved to your phone — send it to anyone you like.");
          return;
        }
        navigator.share({ files: [file], title: opts.shareTitle || "My 2027 talisman" })
          .then(function () { say("Thank you for passing it on."); })
          .catch(function () { if (!saved) say(""); });
      });
    }

    if (saveBtn) saveBtn.addEventListener("click", keep);
    if (shareBtn) {
      var canShareFiles = !!(navigator.canShare && window.File &&
        navigator.canShare({ files: [new File([new Blob(["x"], { type: "image/png" })], "x.png",
          { type: "image/png" })] }));
      shareBtn.hidden = !canShareFiles;
      shareBtn.addEventListener("click", pass);
    }
    if (opts.reveal !== false) root.classList.add("talisman-in");
    return { canvas: canvas, talisman: talisman };
  }

  /* A page can carry its talisman as JSON in a <script type="application/json">;
   * every [data-talisman="<that id>"] block is mounted from it. */
  function boot() {
    var roots = document.querySelectorAll("[data-talisman]");
    for (var i = 0; i < roots.length; i += 1) {
      var root = roots[i];
      var source = document.getElementById(root.getAttribute("data-talisman"));
      if (!source) continue;
      var talisman = null;
      try { talisman = JSON.parse(source.textContent || "null"); } catch (error) { talisman = null; }
      mount(root, talisman);
    }
    loadBase();
  }

  window.KSTalisman = { draw: draw, render: render, mount: mount, size: { w: W, h: H } };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
