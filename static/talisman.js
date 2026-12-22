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

  /* The sheet is a painting now, not a paper: four wishes, four paintings,
   * each with its own sigil (WISH_ART below). The element a Day Master is made
   * of still colours the charm — not by swapping the picture but by washing it
   * in that element's aura (ELEMENT_TINT below), so the same love charm is
   * green-edged for Wood and night-blue for Water. */

  /* The plain ground each sheet falls back to when its painting cannot be
   * fetched: [centre, edge] of warm hanji gold, so even the fallback is the
   * same warm sheet and not a different white page. */
  var TONES = {
    wood: ["#f7e3a6", "#dcae2c"],
    fire: ["#f9e0a8", "#d99a1c"],
    earth: ["#f3dda6", "#cf9a22"],
    metal: ["#f8de8f", "#d9a41a"],
    water: ["#f4e2b2", "#cfa32c"]
  };

  var PAPER = "#eebc2a";
  var PAPER_LIGHT = "#fdf3dc";
  var RED = "#9d1f13";
  var RED_DEEP = "#6d2413";
  var GOLD = "#8a5a22";
  var INK = "#3a2a1c";

  /* The five elements, in the order a Korean chart lists them. */
  var ELEMENTS = [["Wood", "木"], ["Fire", "火"], ["Earth", "土"],
                  ["Metal", "金"], ["Water", "水"]];

  /* Where the charm keeps its parts on the sheet. The painting runs the top two
   * thirds; the reading sits in a framed cartouche below it, so nothing is ever
   * written over a ribbon or a tassel and the small print stays crisp at the
   * size a phone shows it. */
  var L = {
    sealX: 892,          // the Day Master's seal, pressed at the foot of the column
    sealY: 1246,
    sealSize: 104,
    cartoucheTop: 1318,
    cartoucheBottom: 1784,
    dividerY: 1398,
    identityY: 1436,
    labelY: 1482,
    monthY: 1546,
    datesY: 1588,
    lineY: 1640,
    lineLead: 39,
    elementsY: 1764,
    brandY: 1822,
    siteY: 1848,
    legalY: 1874
  };

  /* ---------- small helpers ---------- */

  /* The printed hand on the charm: a warm, round-shouldered serif rather than a
   * bony one. Cormorant and Lora are loaded by the page (styles.css); Georgia
   * and the Korean serifs are the fallback, so the sheet never goes cold. */
  function serif(size, italic, weight) {
    return (italic ? "italic " : "") + (weight || 500) + " " + size +
      "px 'Cormorant Garamond', 'Lora', Georgia, 'Nanum Myeongjo', 'Noto Serif KR', " +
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
        if (wishArtOf(mounted[i].data) === src) drawInto(mounted[i]);
      }
    };
    img.onerror = function () { entry.state = -1; };
    img.src = src;
    return entry;
  }

  /* If the asset cannot be fetched, the sheet is still a sheet: the element's
   * own paper, a red rule and a gold hairline, drawn here instead. */
  function fallbackPaper(ctx, tone) {
    var paper = ctx.createRadialGradient(W / 2, 700, 60, W / 2, 980, 1240);
    paper.addColorStop(0, tone[0]);
    paper.addColorStop(0.6, PAPER);
    paper.addColorStop(1, tone[1]);
    ctx.fillStyle = paper;
    ctx.fillRect(0, 0, W, H);

    var rand = seeded(20270315);
    for (var i = 0; i < 2400; i += 1) {
      ctx.fillStyle = "rgba(214,170,96," + (rand() * 0.05).toFixed(3) + ")";
      ctx.fillRect(rand() * W, rand() * H, 1.6, 1.6);
    }
    ctx.strokeStyle = "rgba(196,150,80,0.7)";
    ctx.lineWidth = 2;
    ctx.strokeRect(33, 33, W - 67, H - 67);
    ctx.strokeStyle = "rgba(180,54,34,0.85)";
    ctx.lineWidth = 3;
    ctx.strokeRect(47, 47, W - 95, H - 95);
  }

  /* ---------- the wish: four charms, four paintings ---------- */

  /* A charm is cut for a purpose, and the purpose is not a label stuck on the
   * same picture. Each of the four is its own painted sheet (a 9:16 painting,
   * see tools/make_talisman_wishes.py): warm golden hanji, cinnabar and
   * sepia ink, one great sigil laid on with a wide loaded brush, a few heavy
   * blunt strokes and the silence of the paper left around them —
   *
   *   love        緣  a heart-knot of two thick ribbons, one gold, side strokes in
   *   wealth      財  a wide coin-ring holding one huge money sigil (horizontal)
   *   success     成  three loaded strokes leaping the diagonal, the seven stars
   *   protection  安  an eight-sided fence of gate posts around one tall sigil
   *
   * The four read as four different charms from across a room: the silhouette
   * says which one it is before a word of English is read. */
  var WISH_ART = {
    love: "/static/talisman-wish-love.webp",
    wealth: "/static/talisman-wish-wealth.webp",
    success: "/static/talisman-wish-success.webp",
    protection: "/static/talisman-wish-protection.webp",
    blessing: "/static/talisman-wish-blessing.webp"
  };

  /* The aura each element lays over the smoking gold: pine-green for Wood, ember
   * for Fire, the mountain's ochre for Earth, clean gold for Metal, night indigo
   * for Water. A wash, not a filter — the painting stays the painting. */
  var ELEMENT_TINT = {
    wood: "rgba(70, 132, 78, 0.20)",
    fire: "rgba(196, 62, 28, 0.18)",
    earth: "rgba(176, 118, 34, 0.20)",
    metal: "rgba(236, 196, 96, 0.10)",
    water: "rgba(56, 86, 150, 0.22)"
  };
  var ELEMENT_EDGE = {
    wood: "rgba(60, 122, 74, 0.30)",
    fire: "rgba(190, 68, 34, 0.26)",
    earth: "rgba(170, 114, 34, 0.28)",
    metal: "rgba(214, 168, 66, 0.18)",
    water: "rgba(56, 84, 146, 0.32)"
  };

  /* Which painting this charm is. The server names it in `wish_art`; the map
   * above is the fallback, so a page cached between deploys still draws. */
  function wishArtOf(data) {
    var key = String((data && data.wish_type) || "").toLowerCase();
    if (WISH_ART[key]) return WISH_ART[key];
    return (data && data.wish_art) || WISH_ART.love;
  }

  function elementName(data) {
    var said = String((data && data.element_key) || (data && data.element) || "").toLowerCase();
    for (var name in ELEMENT_TINT) {
      if (ELEMENT_TINT.hasOwnProperty(name) && said.indexOf(name) !== -1) return name;
    }
    return "metal";
  }

  function tintOf(data) {
    return ELEMENT_TINT[elementName(data)];
  }

  /* The painting, the element's aura, and the two scrims that keep the English
   * small print readable on so busy a sheet: one under the year at the head,
   * one under the reading at the foot. */
  function paintWish(ctx, data) {
    var art = loadBase(wishArtOf(data));
    if (art.state === 1 && art.img) {
      ctx.drawImage(art.img, 0, 0, W, H);
    } else {
      fallbackPaper(ctx, toneOf(data));
    }

    ctx.save();
    ctx.globalCompositeOperation = "multiply";
    ctx.fillStyle = tintOf(data);
    ctx.fillRect(0, 0, W, H);

    /* The element also breathes in from the edge of the sheet: a soft wash off
     * the border, the way the old element sheets carried their colour in the
     * frame. The painting itself does not move. */
    var edge = ELEMENT_EDGE[elementName(data)];
    var depth = 150;
    var sides = [
      ctx.createLinearGradient(0, 0, depth, 0),
      ctx.createLinearGradient(W, 0, W - depth, 0),
      ctx.createLinearGradient(0, 0, 0, depth),
      ctx.createLinearGradient(0, H, 0, H - depth)
    ];
    for (var i = 0; i < sides.length; i += 1) {
      sides[i].addColorStop(0, edge);
      sides[i].addColorStop(1, "rgba(0,0,0,0)");
    }
    ctx.globalCompositeOperation = "multiply";
    ctx.globalAlpha = 0.7;
    ctx.fillStyle = sides[0]; ctx.fillRect(0, 0, depth, H);
    ctx.fillStyle = sides[1]; ctx.fillRect(W - depth, 0, depth, H);
    ctx.fillStyle = sides[2]; ctx.fillRect(0, 0, W, depth);
    ctx.fillStyle = sides[3]; ctx.fillRect(0, H - depth, W, depth);
    ctx.globalAlpha = 1;

    /* And the double rule the old element sheets carried at the frame: the one
     * place the element is allowed to say its name outright. */
    if (elementName(data) !== "metal") {
      ctx.globalCompositeOperation = "source-over";
      ctx.strokeStyle = ELEMENT_EDGE[elementName(data)];
      ctx.lineWidth = 2.4;
      ctx.strokeRect(24, 24, W - 49, H - 49);
      ctx.globalAlpha = 0.5;
      ctx.lineWidth = 1.2;
      ctx.strokeRect(34, 34, W - 69, H - 69);
      ctx.globalAlpha = 1;
    }
    ctx.restore();

    var head = ctx.createLinearGradient(0, 0, 0, 210);
    head.addColorStop(0, "rgba(250,232,186,0.72)");
    head.addColorStop(1, "rgba(250,232,186,0)");
    ctx.fillStyle = head;
    ctx.fillRect(0, 0, W, 210);

    /* The foot is a wash of the same paper, not a shadow: the small print sits
     * in the sheet the way a note is written on hanji. */
    var foot = ctx.createLinearGradient(0, 1340, 0, H);
    foot.addColorStop(0, "rgba(248,226,170,0)");
    foot.addColorStop(0.40, "rgba(248,226,170,0.52)");
    foot.addColorStop(0.78, "rgba(248,226,170,0.86)");
    foot.addColorStop(1, "rgba(248,226,170,0.93)");
    ctx.fillStyle = foot;
    ctx.fillRect(0, 1340, W, H - 1340);

    /* A soft pool of the same paper under the wish's name, so a ribbon or a
     * tassel that reaches this far fades into the sheet instead of crossing the
     * letters — an ellipse, because a straight edge would read as a band. */
    ctx.save();
    ctx.translate(W / 2, 1478);
    ctx.scale(1, 0.34);
    var pool = ctx.createRadialGradient(0, 0, 30, 0, 0, 640);
    pool.addColorStop(0, "rgba(248,226,170,0.90)");
    pool.addColorStop(0.62, "rgba(248,226,170,0.62)");
    pool.addColorStop(1, "rgba(248,226,170,0)");
    ctx.fillStyle = pool;
    ctx.beginPath();
    ctx.arc(0, 0, 640, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }


  /* ---------- the mount: frame, vignette, cartouche ---------- */

  /* The sheet is mounted like a small painting: an aged-paper vignette so the
   * gold is not a flat poster, a cinnabar-and-foil double rule with fret corners
   * inside the edge, and a pale hanji cartouche under the charm that holds the
   * reading — a certificate frame around the part that is only yours. */
  function frameSheet(ctx, data) {
    ctx.save();

    /* the aged edge: the paper darkens toward the mount */
    var edge = ctx.createRadialGradient(W / 2, H * 0.44, W * 0.34, W / 2, H * 0.5, W * 0.78);
    edge.addColorStop(0, "rgba(96,54,12,0)");
    edge.addColorStop(0.72, "rgba(96,54,12,0.05)");
    edge.addColorStop(1, "rgba(78,40,8,0.24)");
    ctx.fillStyle = edge;
    ctx.fillRect(0, 0, W, H);

    /* the mount: an outer cinnabar rule, a foil hairline, and fret corners */
    ctx.strokeStyle = "rgba(122,28,16,0.62)";
    ctx.lineWidth = 4;
    roundRect(ctx, 26, 26, W - 52, H - 52, 10);
    ctx.stroke();
    ctx.strokeStyle = "rgba(150,104,44,0.55)";
    ctx.lineWidth = 1.4;
    roundRect(ctx, 38, 38, W - 76, H - 76, 6);
    ctx.stroke();

    ctx.strokeStyle = "rgba(130,34,18,0.55)";
    ctx.lineWidth = 2.2;
    var c0 = 48;
    var arm = 46;
    function fret(cx, cy, sx, sy) {
      ctx.beginPath();
      ctx.moveTo(cx + sx * arm, cy + sy * 10);
      ctx.lineTo(cx + sx * 10, cy + sy * 10);
      ctx.lineTo(cx + sx * 10, cy + sy * arm);
      ctx.moveTo(cx + sx * arm, cy + sy * 10);
      ctx.lineTo(cx + sx * (arm + 14), cy + sy * 10);
      ctx.stroke();
    }
    fret(c0, c0, 1, 1);
    fret(W - c0, c0, -1, 1);
    fret(c0, H - c0, 1, -1);
    fret(W - c0, H - c0, -1, -1);

    /* the cartouche: pale hanji laid over the foot, with a double gold rule */
    var x = 60;
    var y = L.cartoucheTop;
    var w = W - 120;
    var h = L.cartoucheBottom - L.cartoucheTop;
    ctx.save();
    ctx.shadowColor = "rgba(86,54,16,0.20)";
    ctx.shadowBlur = 18;
    ctx.shadowOffsetY = 6;
    ctx.fillStyle = "rgba(250,238,206,0.92)";
    roundRect(ctx, x, y, w, h, 16);
    ctx.fill();
    ctx.restore();

    ctx.strokeStyle = "rgba(146,100,40,0.62)";
    ctx.lineWidth = 2.2;
    roundRect(ctx, x, y, w, h, 16);
    ctx.stroke();
    ctx.strokeStyle = "rgba(146,100,40,0.30)";
    ctx.lineWidth = 1;
    roundRect(ctx, x + 8, y + 8, w - 16, h - 16, 11);
    ctx.stroke();

    /* a foil-hairline veil inside the cartouche so it reads as printed paper */
    var sheen = ctx.createLinearGradient(0, y, 0, y + h);
    sheen.addColorStop(0, "rgba(255,252,240,0.30)");
    sheen.addColorStop(0.5, "rgba(255,250,232,0.06)");
    sheen.addColorStop(1, "rgba(214,170,96,0.10)");
    ctx.save();
    roundRect(ctx, x + 2, y + 2, w - 4, h - 4, 14);
    ctx.clip();
    ctx.fillStyle = sheen;
    ctx.fillRect(x, y, w, h);
    ctx.restore();

    ctx.restore();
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

    /* Nobody presses a seal square: a degree or two, and the whole impression —
     * block, cut line and character — sits in the paper instead of on it. */
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate((rand() - 0.5) * 0.055);
    ctx.translate(-cx, -cy);

    ctx.save();
    ctx.shadowColor = "rgba(60,20,8,0.18)";
    ctx.shadowBlur = 2;
    ctx.shadowOffsetX = 0;
    ctx.shadowOffsetY = 1;

    var ink = ctx.createLinearGradient(0, y0, 0, y0 + size);
    ink.addColorStop(0, "rgba(178,44,26,0.86)");
    ink.addColorStop(0.55, "rgba(156,30,17,0.88)");
    ink.addColorStop(1, "rgba(132,20,11,0.90)");
    ctx.fillStyle = ink;
    /* The block is ink on paper, not a sticker on top of it: multiplied in, so
     * the sheet's fibre and the brushwork underneath still show through. */
    ctx.globalCompositeOperation = "multiply";
    roundRect(ctx, x0, y0, size, size, radius);
    ctx.fill();
    ctx.globalCompositeOperation = "source-over";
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
    for (var j = 0; j < 150; j += 1) {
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
      var r = rand() * size * 0.020 + 0.5;
      ctx.fillStyle = "rgba(236,202,150," + (0.18 + rand() * 0.50).toFixed(2) + ")";
      ctx.beginPath();
      ctx.arc(ex, ey, r, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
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
    /* A soft pool of the same paper behind the year, so the printed line stays
     * legible where the charm's own script runs up to the head — an ellipse, so
     * it has no edge to see. */
    ctx.save();
    ctx.translate(centre, 96);
    ctx.scale(1, 0.20);
    var lamp = ctx.createRadialGradient(0, 0, 10, 0, 0, 330);
    lamp.addColorStop(0, "rgba(250,234,190,0.72)");
    lamp.addColorStop(0.55, "rgba(250,234,190,0.46)");
    lamp.addColorStop(1, "rgba(250,234,190,0)");
    ctx.fillStyle = lamp;
    ctx.beginPath();
    ctx.arc(0, 0, 330, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
    ctx.fillStyle = "rgba(150,34,18,0.72)";
    ctx.font = hanjaFont(21, 600);
    var span = tracked(ctx, label, centre, 106, 10, "center");
    var gap = span / 2 + 26;
    ctx.strokeStyle = "rgba(146,100,40,0.38)";
    ctx.lineWidth = 1.3;
    ctx.beginPath();
    ctx.moveTo(centre - 252, 98);
    ctx.lineTo(centre - gap, 98);
    ctx.moveTo(centre + gap, 98);
    ctx.lineTo(centre + 252, 98);
    ctx.stroke();
    ctx.fillStyle = "rgba(146,100,40,0.5)";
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
    ctx.fillStyle = "rgba(126,32,18,0.92)";
    ctx.font = serif(32, false, 600);
    tracked(ctx, title, W / 2, 1368, 6.2, "center");
    ctx.restore();
  }

  /* ---------- the small print ---------- */

  /* The rule between the charm and its small print: a foil line broken by a
   * cinnabar diamond and closed with two dots, drawn inside the cartouche top. */
  function divider(ctx, y) {
    var centre = W / 2;
    ctx.strokeStyle = "rgba(146,100,40,0.55)";
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.moveTo(centre - 196, y);
    ctx.lineTo(centre - 34, y);
    ctx.moveTo(centre + 34, y);
    ctx.lineTo(centre + 196, y);
    ctx.stroke();
    ctx.fillStyle = RED;
    diamond(ctx, centre, y, 8);
    ctx.fillStyle = "rgba(146,100,40,0.55)";
    diamond(ctx, centre - 212, y, 3);
    diamond(ctx, centre + 212, y, 3);
  }

  /* The five elements, with the ones this chart is made of marked in red. */
  function elementRow(ctx, y, own) {
    var centre = W / 2;
    var gap = 68;
    var start = centre - (ELEMENTS.length - 1) * gap / 2;
    ctx.textBaseline = "middle";
    for (var i = 0; i < ELEMENTS.length; i += 1) {
      var name = ELEMENTS[i][0];
      var glyph = ELEMENTS[i][1];
      var mine = own.indexOf(name.toLowerCase()) !== -1;
      var x = start + i * gap;
      ctx.font = hanjaFont(mine ? 35 : 29);
      ctx.fillStyle = mine ? "rgba(140,26,14,0.97)" : "rgba(112,80,46,0.48)";
      ctx.fillText(glyph, x, y);
      if (mine) {
        ctx.fillStyle = "rgba(150,102,40,0.85)";
        diamond(ctx, x, y - 30, 4.5);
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
    ctx.fillStyle = "rgba(118,38,22,0.95)";
    ctx.font = serif(29, false, 600);
    tracked(ctx, say.join("   ·   "), centre, L.identityY, 7.2, "center");

    ctx.fillStyle = "rgba(112,76,42,0.85)";
    ctx.font = serif(27, true);
    ctx.fillText(String(data.breath_label || "The month you breathe again").toLowerCase(),
                 centre, L.labelY);

    ctx.fillStyle = "rgba(132,28,16,0.98)";
    ctx.font = serif(62, false, 600);
    ctx.fillText(data.breath || "", centre, L.monthY);

    ctx.fillStyle = "rgba(96,66,38,0.86)";
    ctx.font = serif(28, true);
    tracked(ctx, data.breath_dates || "", centre, L.datesY, 3.6, "center");

    ctx.fillStyle = "rgba(52,36,22,0.95)";
    paragraph(ctx, data.line || "", centre, L.lineY, 860, 33, L.lineLead, 3, function (size) {
      return serif(size, true);
    });

    elementRow(ctx, L.elementsY, String(data.element || "").toLowerCase());

    ctx.fillStyle = "rgba(122,74,26,0.95)";
    ctx.font = serif(27, false, 600);
    ctx.fillText(data.brand || "", centre, L.brandY);

    ctx.fillStyle = "rgba(74,48,28,0.72)";
    ctx.font = serif(20, true);
    ctx.fillText(String(data.site || "").toLowerCase(), centre, L.siteY);

    ctx.fillStyle = "rgba(78,52,32,0.55)";
    ctx.font = serif(15, false);
    tracked(ctx, (data.legal || "") + (data.kind ? "   ·   " + data.kind : ""),
            centre, L.legalY, 1.6, "center");
  }

  /* ---------- the lock ---------- */

  /* Where the paid part of the sheet lives: the month, its dates and the one
   * warm line. A preview keeps the seal and the year and covers exactly this
   * band, so what a visitor sees is a real charm with its heart still shut. */
  var LOCK = { top: 1452, bottom: 1742, inset: 44 };

  /* Writing that is there but not readable: strokes in the places the month,
   * its dates and the three lines sit, out of focus. The month and the line are
   * not in a preview's data at all, so nothing here is hidden text — it is the
   * shape of hidden text. */
  function ghostWriting(ctx, rand) {
    var left = LOCK.inset + 62;
    var right = W - LOCK.inset - 62;
    var rows = [[1476, 0.30, 18, INK, 0.34],
                [1540, 0.62, 50, RED, 0.50],
                [1588, 0.42, 20, INK, 0.36],
                [1636, 0.84, 22, INK, 0.40],
                [1674, 0.80, 22, INK, 0.40],
                [1712, 0.58, 22, INK, 0.38]];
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
    veil.addColorStop(0, "rgba(252,240,212,0.66)");
    veil.addColorStop(0.42, "rgba(250,234,200,0.80)");
    veil.addColorStop(1, "rgba(252,240,212,0.60)");
    ctx.fillStyle = veil;
    ctx.fillRect(x, y, w, h);
    var sheen = ctx.createRadialGradient(W / 2, y + h * 0.26, 24, W / 2, y + h * 0.42, w * 0.55);
    sheen.addColorStop(0, "rgba(255,250,236,0.30)");
    sheen.addColorStop(0.6, "rgba(255,250,236,0.10)");
    sheen.addColorStop(1, "rgba(252,232,188,0)");
    ctx.fillStyle = sheen;
    ctx.fillRect(x, y, w, h);
    ctx.restore();

    ghostWriting(ctx, rand);

    ctx.save();
    ctx.strokeStyle = "rgba(150,106,46,0.60)";
    ctx.lineWidth = 2.4;
    roundRect(ctx, x, y, w, h, 20);
    ctx.stroke();
    ctx.strokeStyle = "rgba(150,106,46,0.30)";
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
    ctx.fillStyle = "rgba(255,248,232,0.88)";
    roundRect(ctx, W / 2 - pillW / 2, pillY - pillH * 0.62, pillW, pillH, pillH / 2);
    ctx.fill();
    ctx.strokeStyle = "rgba(150,106,46,0.55)";
    ctx.lineWidth = 1.6;
    roundRect(ctx, W / 2 - pillW / 2, pillY - pillH * 0.62, pillW, pillH, pillH / 2);
    ctx.stroke();
    ctx.fillStyle = "rgba(118,34,18,0.95)";
    ctx.font = serif(19, false, 600);
    tracked(ctx, "LOCKED", W / 2, pillY, 6.8, "center");
    ctx.restore();
  }

  /* ---------- the whole sheet ---------- */

  function draw(ctx, talisman) {
    var data = talisman || {};
    var rand = seeded(((String(data.glyph || "甲").charCodeAt(0) || 0) * 7919) + 20270315);

    ctx.textAlign = "center";
    ctx.textBaseline = "alphabetic";

    /* The wish's own painting, washed in this chart's element, mounted and
     * framed, then the two seals over it: the day master on the right, the wish
     * on the left, above the cartouche that holds the reading. */
    paintWish(ctx, data);
    frameSheet(ctx, data);
    seal(ctx, L.sealX, L.sealY, L.sealSize, data.glyph || "", rand);
    wishSeal(ctx, W - L.sealX, L.sealY, L.sealSize, data.wish_hanja || "", rand);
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
    var scale = (entry.data && entry.data.locked ? 0.5 : 1) * (entry.scale || 1);
    canvas.width = Math.round(W * scale);
    canvas.height = Math.round(H * scale);
    var ctx = canvas.getContext("2d");
    if (!ctx) return;
    if (scale !== 1) ctx.scale(scale, scale);
    draw(ctx, entry.data);
  }

  function render(canvas, talisman, options) {
    if (!canvas) return null;
    loadBase(wishArtOf(talisman));
    var entry = { canvas: canvas, data: talisman,
                  scale: (options && options.scale) || 1 };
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
    render(canvas, talisman, opts);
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
   * every [data-talisman="<that id>"] block is mounted from it. A source that
   * holds a list — the four wishes laid side by side — is read with
   * [data-talisman-index], so one block of JSON can dress a whole gallery. */
  function boot() {
    var roots = document.querySelectorAll("[data-talisman]");
    for (var i = 0; i < roots.length; i += 1) {
      var root = roots[i];
      var source = document.getElementById(root.getAttribute("data-talisman"));
      if (!source) continue;
      var talisman = null;
      try { talisman = JSON.parse(source.textContent || "null"); } catch (error) { talisman = null; }
      if (Object.prototype.toString.call(talisman) === "[object Array]") {
        var index = parseInt(root.getAttribute("data-talisman-index") || "0", 10) || 0;
        talisman = talisman[index] || talisman[0] || null;
      }
      mount(root, talisman, {
        scale: parseFloat(root.getAttribute("data-talisman-scale") || "0") || 1
      });
    }

    /* The printed hand is a webfont (Cormorant Garamond). A canvas bakes in
     * whatever font is ready when it draws, so once the fonts arrive every
     * mounted sheet is drawn again — nobody keeps a charm in the fallback. */
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(function () {
        for (var j = 0; j < mounted.length; j += 1) drawInto(mounted[j]);
      });
    }
  }

  window.KSTalisman = { draw: draw, render: render, mount: mount, size: { w: W, h: H } };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
