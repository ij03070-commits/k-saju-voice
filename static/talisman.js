/* The 2027 talisman (부적).
 *
 * One picture the reader hands over when a paid reading ends: a real Korean
 * paper charm — cinnabar (朱砂) brushed on golden paper (괴황지) — with the
 * buyer's Day Master pressed into it as a red seal, and the reading kept to a
 * quiet band of English at the foot.
 *
 * The painting and the sheet it is printed on arrive as one asset
 * (tools/make_talisman_art.py): the brushwork, the paper's fibre, the foil rule
 * and the cinnabar keyline. Everything that comes from the person is drawn
 * here, in the page, so nothing leaves the browser — the seal and the small
 * print are made on the buyer's own device and are theirs to keep or pass on.
 *
 * The sheet is a phone-shaped 9:16 (1080×1920) on purpose: the top fifth is
 * left quiet for the lock-screen clock and the frame sits square to the screen,
 * so the charm can be saved to the camera roll and kept all year.
 *
 * What is deliberately not on it: the birth date, the birth hour, the four
 * pillars, the name. A talisman someone photographs and sends to a friend
 * should still feel safe if a stranger sees it.
 *
 * Every stroke below is deterministic: the same chart always makes the same
 * talisman, down to the grain of the seal.
 */
(function () {
  "use strict";

  var W = 1080;
  var H = 1920;

  /* The sheets: five paintings, one for each element a Day Master can be made
   * of. A Korean charm is cut for an element before it is cut for a person, so
   * the painting under the seal is the buyer's own — pine-green at the edge for
   * Wood, ember light for Fire, the mountain's ochre for Earth, night ink for
   * Water, and the clean gold sheet the service was born with for Metal. The
   * server names the sheet in `element_art`; this map is only the fallback. */
  var ART = {
    wood: "/static/talisman-art-wood.webp",
    fire: "/static/talisman-art-fire.webp",
    earth: "/static/talisman-art-earth.webp",
    metal: "/static/talisman-art.webp",
    water: "/static/talisman-art-water.webp"
  };

  /* The plain paper each sheet falls back to when its painting cannot be
   * fetched: [light, deep] of the same element, so even the fallback is that
   * person's sheet and not a generic one. */
  var TONES = {
    wood: ["#f7ecc8", "#e3c257"],
    fire: ["#fbe0a8", "#d98b0c"],
    earth: ["#f0dcae", "#c69111"],
    metal: ["#f6c42a", "#d99b06"],
    water: ["#f5e3b4", "#d5a112"]
  };

  var PAPER = "#efb70e";
  var PAPER_LIGHT = "#f6e0b4";
  var RED = "#a51f13";
  var RED_DEEP = "#7e150c";
  var GOLD = "#8e621c";
  var INK = "#3a2418";

  /* The five elements, in the order a Korean chart lists them. */
  var ELEMENTS = [["Wood", "木"], ["Fire", "火"], ["Earth", "土"],
                  ["Metal", "金"], ["Water", "水"]];

  /* Where the charm keeps its parts on the sheet. */
  var L = {
    sealX: 895,          // the Day Master's seal, pressed at the foot of the column
    sealY: 1210,
    sealSize: 152,
    dividerY: 1502,
    identityY: 1540,
    monthY: 1588,
    datesY: 1616,
    labelY: 1646,
    lineY: 1682,
    lineLead: 30,
    elementsY: 1774,
    brandY: 1808,
    siteY: 1828,
    legalY: 1846
  };

  /* ---------- small helpers ---------- */

  function serif(size, italic) {
    return (italic ? "italic " : "") + "400 " + size +
      "px Georgia, 'Times New Roman', 'Nanum Myeongjo', 'Noto Serif KR', " +
      "'Apple SD Gothic Neo', 'Malgun Gothic', serif";
  }

  function hanjaFont(size, weight) {
    return (weight || 600) + " " + size +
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
    for (var i = 0; i < text.length; i += 1) {
      var ch = text.charAt(i);
      ctx.fillText(ch, start, y);
      start += ctx.measureText(ch).width + spacing;
    }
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

  function paragraph(ctx, text, x, y, maxWidth, size, lineHeight, maxLines, style) {
    var current = size;
    ctx.font = style(current);
    var lines = wrap(ctx, text, maxWidth);
    while (lines.length > maxLines && current > size * 0.7) {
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

  /* ---------- the sheet ---------- */

  var bases = {};              // src → { state: 0 loading | 1 ready | -1 gave up, img }
  var mounted = [];

  /* Which sheet this chart is printed on: the one the server named, else the
   * one its element names, else the clean gold sheet. */
  function artOf(data) {
    if (data && data.element_art) return data.element_art;
    var said = String((data && data.element) || "").toLowerCase();
    for (var name in ART) {
      if (ART.hasOwnProperty(name) && said.indexOf(name) !== -1) return ART[name];
    }
    return ART.metal;
  }

  function toneOf(data) {
    var said = String((data && data.element) || "").toLowerCase();
    for (var name in TONES) {
      if (TONES.hasOwnProperty(name) && said.indexOf(name) !== -1) return TONES[name];
    }
    return TONES.metal;
  }

  function loadBase(src) {
    var entry = bases[src];
    if (entry) return entry;
    entry = bases[src] = { state: 0, img: null };
    if (typeof Image === "undefined") { entry.state = -1; return entry; }
    var img = new Image();
    img.decoding = "async";
    img.onload = function () {
      entry.img = img;
      entry.state = 1;
      for (var i = 0; i < mounted.length; i += 1) {
        if (artOf(mounted[i].data) === src) drawInto(mounted[i]);
      }
    };
    img.onerror = function () { entry.state = -1; };
    img.src = src;
    return entry;
  }

  /* If the asset cannot be fetched, the sheet is still a sheet: the element's
   * own paper, a red rule and a gold hairline, drawn here instead. */
  function fallbackPaper(ctx, tone) {
    var paper = ctx.createRadialGradient(W / 2, 760, 80, W / 2, 900, 1180);
    paper.addColorStop(0, tone[0]);
    paper.addColorStop(0.55, PAPER);
    paper.addColorStop(1, tone[1]);
    ctx.fillStyle = paper;
    ctx.fillRect(0, 0, W, H);

    var rand = seeded(20270315);
    for (var i = 0; i < 2400; i += 1) {
      ctx.fillStyle = "rgba(120,80,20," + (rand() * 0.05).toFixed(3) + ")";
      ctx.fillRect(rand() * W, rand() * H, 1.6, 1.6);
    }
    ctx.strokeStyle = GOLD;
    ctx.lineWidth = 2;
    ctx.strokeRect(33, 33, W - 67, H - 67);
    ctx.strokeStyle = RED;
    ctx.lineWidth = 3;
    ctx.strokeRect(47, 47, W - 95, H - 95);
  }

  /* ---------- the Day Master's seal ---------- */

  /* A square Korean seal (낙관), pressed into the paper: a block of cinnabar
   * with the character cut out of it, its edge uneven where the stamp did not
   * take, and the grain of the impression left in. */
  function seal(ctx, cx, cy, size, glyph, rand) {
    if (!glyph) return;
    var x0 = cx - size / 2;
    var y0 = cy - size / 2;
    var radius = size * 0.045;

    ctx.save();
    ctx.shadowColor = "rgba(104,20,8,0.22)";
    ctx.shadowBlur = 7;
    ctx.shadowOffsetX = 1;
    ctx.shadowOffsetY = 3;

    var ink = ctx.createLinearGradient(0, y0, 0, y0 + size);
    ink.addColorStop(0, "rgba(196,52,30,0.93)");
    ink.addColorStop(0.6, "rgba(178,36,20,0.94)");
    ink.addColorStop(1, "rgba(158,26,14,0.95)");
    ctx.fillStyle = ink;
    roundRect(ctx, x0, y0, size, size, radius);
    ctx.fill();
    ctx.restore();

    /* The impression itself: the ink laid unevenly, some corners lighter, the
     * paper breathing through the block. */
    ctx.save();
    ctx.beginPath();
    roundRect(ctx, x0, y0, size, size, radius);
    ctx.clip();
    var blot = ctx.createRadialGradient(cx - size * 0.18, cy - size * 0.22, size * 0.05,
                                        cx, cy, size * 0.85);
    blot.addColorStop(0, "rgba(222,84,52,0.26)");
    blot.addColorStop(0.6, "rgba(196,58,34,0.08)");
    blot.addColorStop(1, "rgba(132,18,8,0.18)");
    ctx.fillStyle = blot;
    ctx.fillRect(x0, y0, size, size);
    for (var i = 0; i < 120; i += 1) {
      var px = x0 + rand() * size;
      var py = y0 + rand() * size;
      var pr = rand() * size * 0.02 + 0.4;
      ctx.fillStyle = "rgba(240,206,158," + (0.04 + rand() * 0.16).toFixed(2) + ")";
      ctx.beginPath();
      ctx.arc(px, py, pr, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();

    /* The cut line inside the block, in the colour of the paper. */
    ctx.save();
    ctx.strokeStyle = "rgba(247,228,190,0.50)";
    ctx.lineWidth = Math.max(1.2, size * 0.013);
    var inset = size * 0.085;
    roundRect(ctx, x0 + inset, y0 + inset, size - inset * 2, size - inset * 2, size * 0.02);
    ctx.stroke();

    /* The character, cut out of the block — drawn and thickened so the cut
     * carries the weight a carved seal has, whatever serif the device holds. */
    ctx.font = hanjaFont(Math.round(size * 0.62), 600);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.lineWidth = Math.max(1.2, size * 0.017);
    ctx.strokeStyle = "rgba(247,229,191,0.97)";
    ctx.fillStyle = "rgba(247,229,191,0.97)";
    ctx.strokeText(glyph, cx, cy + size * 0.02);
    ctx.fillText(glyph, cx, cy + size * 0.02);
    ctx.restore();

    /* Where the stamp did not take: the paper showing through the corners and
     * along the edges. */
    ctx.save();
    ctx.beginPath();
    roundRect(ctx, x0, y0, size, size, radius);
    ctx.clip();
    for (var j = 0; j < 70; j += 1) {
      var side = rand();
      var ex;
      var ey;
      if (side < 0.5) {
        ex = x0 + rand() * size;
        ey = (rand() < 0.5 ? y0 : y0 + size) + (rand() - 0.5) * size * 0.05;
      } else {
        ex = (rand() < 0.5 ? x0 : x0 + size) + (rand() - 0.5) * size * 0.05;
        ey = y0 + rand() * size;
      }
      var r = rand() * size * 0.012 + 0.5;
      ctx.fillStyle = "rgba(242,208,154," + (0.10 + rand() * 0.35).toFixed(2) + ")";
      ctx.beginPath();
      ctx.arc(ex, ey, r, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  /* ---------- the year at the head ---------- */

  /* A printed charm carries its year at the head of the sheet. Here it is one
   * quiet line — 丁未年 between two foil rules — set above the charm, clear of
   * the lock-screen clock that a phone lays over this part of the picture. */
  function headMark(ctx, data) {
    var centre = W / 2;
    var label = (data.year_hanja || "") + "\u5e74";
    if (!data.year_hanja) return;
    ctx.save();
    ctx.textAlign = "center";
    ctx.fillStyle = "rgba(150,34,18,0.58)";
    ctx.font = hanjaFont(21, 600);
    var span = tracked(ctx, label, centre, 106, 10, "center");
    var gap = span / 2 + 26;
    ctx.strokeStyle = "rgba(142,98,28,0.42)";
    ctx.lineWidth = 1.3;
    ctx.beginPath();
    ctx.moveTo(centre - 252, 98);
    ctx.lineTo(centre - gap, 98);
    ctx.moveTo(centre + gap, 98);
    ctx.lineTo(centre + 252, 98);
    ctx.stroke();
    ctx.fillStyle = "rgba(142,98,28,0.5)";
    diamond(ctx, centre - 260, 98, 3);
    diamond(ctx, centre + 260, 98, 3);
    ctx.restore();
  }

  /* The wish's own seal: the second character a buyer chose — a bond, wealth, an
   * exam, a quiet year — pressed at the foot of the left column, the day master's
   * equal and opposite. The two seals together are the charm's whole sentence:
   * *this person, this wish*. A sheet bought for love reads differently from one
   * bought for an exam before a word of the small print is read. */
  function wishSeal(ctx, cx, cy, size, glyph, rand) {
    if (!glyph) return;
    seal(ctx, cx, cy, size, glyph, rand);
  }

  /* The wish's name, said once in English under the painting: what this charm
   * was cut for, in the buyer's own language. Blank parchment on every sheet. */
  function wishLine(ctx, data) {
    var title = String(data.wish_title || "").toUpperCase();
    if (!title) return;
    ctx.save();
    ctx.fillStyle = "rgba(132,24,12,0.86)";
    ctx.font = serif(22, false);
    tracked(ctx, title, W / 2, 1488, 7.8, "center");
    ctx.restore();
  }

  /* ---------- the small print ---------- */

  /* The rule between the charm and its small print. */
  function divider(ctx, y) {
    var centre = W / 2;
    ctx.strokeStyle = "rgba(142,98,28,0.55)";
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.moveTo(centre - 196, y);
    ctx.lineTo(centre - 34, y);
    ctx.moveTo(centre + 34, y);
    ctx.lineTo(centre + 196, y);
    ctx.stroke();
    ctx.fillStyle = RED;
    diamond(ctx, centre, y, 7);
    ctx.fillStyle = "rgba(142,98,28,0.6)";
    diamond(ctx, centre - 212, y, 3);
    diamond(ctx, centre + 212, y, 3);
  }

  /* The five elements, with the ones this chart is made of marked in red. */
  function elementRow(ctx, y, own) {
    var centre = W / 2;
    var gap = 56;
    var start = centre - (ELEMENTS.length - 1) * gap / 2;
    ctx.textBaseline = "middle";
    for (var i = 0; i < ELEMENTS.length; i += 1) {
      var name = ELEMENTS[i][0];
      var glyph = ELEMENTS[i][1];
      var mine = own.indexOf(name.toLowerCase()) !== -1;
      var x = start + i * gap;
      ctx.font = hanjaFont(mine ? 27 : 22);
      ctx.fillStyle = mine ? RED : "rgba(88,58,32,0.46)";
      ctx.fillText(glyph, x, y);
      if (mine) {
        ctx.fillStyle = "rgba(142,98,28,0.9)";
        diamond(ctx, x, y - 24, 3.5);
      }
    }
    ctx.textBaseline = "alphabetic";
  }

  function smallPrint(ctx, data) {
    var centre = W / 2;

    divider(ctx, L.dividerY);

    var identity = [String(data.roman || "").toUpperCase(),
                    String(data.element || "").toUpperCase(),
                    String(data.title || "").toUpperCase()];
    var say = [];
    for (var i = 0; i < identity.length; i += 1) if (identity[i]) say.push(identity[i]);
    ctx.fillStyle = "rgba(126,28,16,0.92)";
    ctx.font = serif(21, false);
    tracked(ctx, say.join("   ·   "), centre, L.identityY, 6.4, "center");

    ctx.fillStyle = "rgba(96,58,28,0.72)";
    ctx.font = serif(17, true);
    ctx.fillText(String(data.breath_label || "The month you breathe again").toLowerCase(),
                 centre, L.labelY);

    ctx.fillStyle = RED_DEEP;
    ctx.font = serif(42, false);
    ctx.fillText(data.breath || "", centre, L.monthY);

    ctx.fillStyle = "rgba(84,54,30,0.72)";
    ctx.font = serif(19, false);
    tracked(ctx, data.breath_dates || "", centre, L.datesY, 3.2, "center");

    ctx.fillStyle = "rgba(58,36,24,0.92)";
    paragraph(ctx, data.line || "", centre, L.lineY, 830, 26, L.lineLead, 3, function (size) {
      return serif(size, true);
    });

    elementRow(ctx, L.elementsY, String(data.element || "").toLowerCase());

    ctx.fillStyle = GOLD;
    ctx.font = serif(22, false);
    ctx.fillText(data.brand || "", centre, L.brandY);

    ctx.fillStyle = "rgba(74,48,28,0.62)";
    ctx.font = serif(16, true);
    ctx.fillText(String(data.site || "").toLowerCase(), centre, L.siteY);

    ctx.fillStyle = "rgba(78,52,32,0.42)";
    ctx.font = serif(11.5, false);
    tracked(ctx, (data.legal || "") + (data.kind ? "   ·   " + data.kind : ""),
            centre, L.legalY, 1.4, "center");
  }

  /* ---------- the lock ---------- */

  /* Where the paid part of the sheet lives: the month, its dates and the one
   * warm line. A preview keeps the seal and the year and covers exactly this
   * band, so what a visitor sees is a real charm with its heart still shut. */
  var LOCK = { top: 1558, bottom: 1770, inset: 44 };

  /* Writing that is there but not readable: strokes in the places the month,
   * its dates and the three lines sit, out of focus. The month and the line are
   * not in a preview's data at all, so nothing here is hidden text — it is the
   * shape of hidden text. */
  function ghostWriting(ctx, rand) {
    var left = LOCK.inset + 62;
    var right = W - LOCK.inset - 62;
    var rows = [[1578, 0.24, 12, INK, 0.30],
                [1608, 0.56, 36, RED, 0.46],
                [1644, 0.38, 16, INK, 0.34],
                [1688, 0.80, 14, INK, 0.36],
                [1717, 0.74, 14, INK, 0.36],
                [1746, 0.46, 14, INK, 0.34]];
    ctx.save();
    ctx.beginPath();
    ctx.rect(LOCK.inset, LOCK.top, W - LOCK.inset * 2, LOCK.bottom - LOCK.top);
    ctx.clip();
    if ("filter" in ctx) ctx.filter = "blur(7px)";
    ctx.fillStyle = RED;
    for (var i = 0; i < rows.length; i += 1) {
      var y = rows[i][0];
      var width = (right - left) * rows[i][1];
      var height = rows[i][2];
      var x = W / 2 - width / 2;
      ctx.globalAlpha = rows[i][4];
      ctx.fillStyle = rows[i][3] === RED ? "#7e150c" : "#3a2418";
      roundRect(ctx, x, y - height / 2, width, height, height / 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;
    if ("filter" in ctx) ctx.filter = "none";
    ctx.restore();
  }

  /* A small gold padlock, cut the way the sheet is cut: warm foil, a shadow, one
   * dark keyhole, inside a foil ring like a seal. No words: the offer under the
   * picture says them. */
  function padlock(ctx, cx, cy, size) {
    var gold = ctx.createLinearGradient(0, cy - size * 0.6, 0, cy + size * 0.55);
    gold.addColorStop(0, "#fbecc2");
    gold.addColorStop(0.42, "#dcb96a");
    gold.addColorStop(1, "#a9822f");

    ctx.save();
    ctx.shadowColor = "rgba(24,10,3,0.55)";
    ctx.shadowBlur = 16;
    ctx.shadowOffsetY = 5;
    ctx.fillStyle = "rgba(26,12,5,0.42)";
    ctx.beginPath();
    ctx.arc(cx, cy, size * 0.52, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();

    ctx.save();
    ctx.strokeStyle = gold;
    ctx.lineWidth = size * 0.022;
    ctx.beginPath();
    ctx.arc(cx, cy, size * 0.50, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();

    /* the shackle */
    ctx.save();
    ctx.strokeStyle = gold;
    ctx.lineWidth = size * 0.10;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.arc(cx, cy - size * 0.06, size * 0.19, Math.PI * 1.02, -Math.PI * 0.02);
    ctx.stroke();
    ctx.restore();

    /* the body */
    ctx.save();
    ctx.shadowColor = "rgba(24,10,3,0.45)";
    ctx.shadowBlur = 10;
    ctx.shadowOffsetY = 3;
    ctx.fillStyle = gold;
    roundRect(ctx, cx - size * 0.27, cy - size * 0.02, size * 0.54, size * 0.40, size * 0.05);
    ctx.fill();
    ctx.restore();

    ctx.fillStyle = "rgba(52,24,8,0.80)";
    ctx.beginPath();
    ctx.arc(cx, cy + size * 0.13, size * 0.042, 0, Math.PI * 2);
    ctx.fill();
    ctx.beginPath();
    ctx.moveTo(cx - size * 0.028, cy + size * 0.15);
    ctx.lineTo(cx + size * 0.028, cy + size * 0.15);
    ctx.lineTo(cx, cy + size * 0.32);
    ctx.closePath();
    ctx.fill();
  }

  /* The frosted band: what is written there goes soft, a warm veil settles over
   * it, and the padlock is set on top. Drawn into the pixels, not laid over the
   * picture by the page — a preview cannot be un-covered from devtools. */
  function lockBand(ctx, rand) {
    var x = LOCK.inset;
    var y = LOCK.top;
    var w = W - LOCK.inset * 2;
    var h = LOCK.bottom - LOCK.top;

    /* the glass first, then what is written on it, out of focus */
    ctx.save();
    ctx.beginPath();
    roundRect(ctx, x, y, w, h, 20);
    ctx.clip();
    var veil = ctx.createLinearGradient(0, y, 0, y + h);
    veil.addColorStop(0, "rgba(46,20,9,0.42)");
    veil.addColorStop(0.42, "rgba(28,12,5,0.58)");
    veil.addColorStop(1, "rgba(46,20,9,0.40)");
    ctx.fillStyle = veil;
    ctx.fillRect(x, y, w, h);
    var sheen = ctx.createRadialGradient(W / 2, y + h * 0.26, 24, W / 2, y + h * 0.42, w * 0.55);
    sheen.addColorStop(0, "rgba(252,232,188,0.16)");
    sheen.addColorStop(0.6, "rgba(252,232,188,0.05)");
    sheen.addColorStop(1, "rgba(252,232,188,0)");
    ctx.fillStyle = sheen;
    ctx.fillRect(x, y, w, h);
    ctx.restore();

    ghostWriting(ctx, rand);

    ctx.save();
    ctx.strokeStyle = "rgba(238,206,138,0.74)";
    ctx.lineWidth = 2.4;
    roundRect(ctx, x, y, w, h, 20);
    ctx.stroke();
    ctx.strokeStyle = "rgba(120,70,24,0.40)";
    ctx.lineWidth = 1;
    roundRect(ctx, x + 8, y + 8, w - 16, h - 16, 14);
    ctx.stroke();
    ctx.restore();

    padlock(ctx, W / 2, y + h * 0.34, 128);

    /* the seal of the lock: a gold pill, the one word the picture says itself */
    ctx.save();
    var pillW = 214;
    var pillH = 46;
    var pillY = y + h * 0.80;
    ctx.fillStyle = "rgba(20,9,4,0.55)";
    roundRect(ctx, W / 2 - pillW / 2, pillY - pillH * 0.62, pillW, pillH, pillH / 2);
    ctx.fill();
    ctx.strokeStyle = "rgba(238,206,138,0.70)";
    ctx.lineWidth = 1.6;
    roundRect(ctx, W / 2 - pillW / 2, pillY - pillH * 0.62, pillW, pillH, pillH / 2);
    ctx.stroke();
    ctx.fillStyle = "rgba(250,236,204,0.96)";
    ctx.font = serif(18, false);
    tracked(ctx, "LOCKED", W / 2, pillY, 8.4, "center");
    ctx.restore();
  }

  /* ---------- the whole sheet ---------- */

  function draw(ctx, talisman) {
    var data = talisman || {};
    var rand = seeded(((String(data.glyph || "甲").charCodeAt(0) || 0) * 7919) + 20270315);

    ctx.textAlign = "center";
    ctx.textBaseline = "alphabetic";

    var sheet = loadBase(artOf(data));
    if (sheet.state === 1 && sheet.img) {
      ctx.drawImage(sheet.img, 0, 0, W, H);
    } else {
      fallbackPaper(ctx, toneOf(data));
    }

    /* The chart's own mark: the Day Master, cut into a seal and pressed at the
     * foot of the charm's right-hand column, and the wish's mark mirrored on the
     * left. */
    seal(ctx, L.sealX, L.sealY, L.sealSize, data.glyph || "", rand);
    wishSeal(ctx, W - L.sealX, L.sealY, 132, data.wish_hanja || "", rand);
    wishLine(ctx, data);

    /* The year at the head, and what the charm is in English at the foot. */
    headMark(ctx, data);
    smallPrint(ctx, data);
    if (data.locked) lockBand(ctx, rand);
  }

  function drawInto(entry) {
    var canvas = entry.canvas;
    if (!canvas) return;
    /* A preview is drawn at half size on purpose: a smaller sheet is not worth
     * keeping, and the lock is already burnt into what there is. */
    var scale = entry.data && entry.data.locked ? 0.5 : 1;
    canvas.width = Math.round(W * scale);
    canvas.height = Math.round(H * scale);
    var ctx = canvas.getContext("2d");
    if (!ctx) return;
    if (scale !== 1) ctx.scale(scale, scale);
    draw(ctx, entry.data);
  }

  function render(canvas, talisman) {
    if (!canvas) return null;
    loadBase(artOf(talisman));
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
    return "k-saju-" + year + "-talisman-lockscreen.png";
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

    /* A locked preview is never kept: no file, no share sheet, no button that
     * would hand over a smaller sheet — the charm is the five minutes' gift. */
    if (talisman.locked) {
      if (saveBtn) saveBtn.hidden = true;
      if (shareBtn) shareBtn.hidden = true;
      if (note) note.hidden = true;
      root.classList.add("talisman-locked");
      if (opts.reveal !== false) root.classList.add("talisman-in");
      return { canvas: canvas, talisman: talisman, locked: true };
    }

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
  }

  window.KSTalisman = { draw: draw, render: render, mount: mount, size: { w: W, h: H } };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
