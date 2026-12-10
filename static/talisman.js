/* The 2027 talisman (부적).
 *
 * One picture the reader hands over when a paid reading ends: red ink on hanji,
 * the Day Master's character cut square in the middle, the 2027 month the chart
 * opens in, one warm sentence, a seal in the corner. Drawn here, in the page, so
 * nothing leaves the browser — the image is made on the buyer's own device and
 * is theirs to keep or pass on.
 *
 * What is deliberately not on it: the birth date, the birth hour, the four
 * pillars, the name. A talisman someone photographs and sends to a friend should
 * still feel safe if a stranger sees it.
 *
 * Every drawing below is deterministic: the same chart always makes the same
 * talisman, grain included.
 */
(function () {
  "use strict";

  var W = 1080;
  var H = 1350;

  var PAPER = "#f2e5c6";
  var PAPER_LIGHT = "#f7eed6";
  var RED = "#b0261a";
  var RED_DEEP = "#8c1c12";
  var INK = "#2a1a12";

  /* ---------- small helpers ---------- */

  function serif(size, italic) {
    return (italic ? "italic " : "") + "400 " + size +
      "px Georgia, 'Times New Roman', 'Nanum Myeongjo', serif";
  }

  function hanjaFont(size) {
    return "600 " + size +
      "px 'Noto Serif KR', 'Nanum Myeongjo', 'Songti SC', 'Noto Serif CJK KR', Georgia, serif";
  }

  function mono(size) {
    return "500 " + size +
      "px ui-monospace, 'SF Mono', 'SFMono-Regular', Menlo, 'DejaVu Sans Mono', monospace";
  }

  /* A fixed grain: the hanji of the site, carried onto the paper. */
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
    ctx.textAlign = "center";
    var lines = wrap(ctx, text, maxWidth);
    while (lines.length > maxLines && current > size * 0.7) {
      current -= 2;
      ctx.font = style(current);
      lines = wrap(ctx, text, maxWidth);
    }
    ctx.textAlign = "center";
    for (var i = 0; i < lines.length && i < maxLines; i += 1) {
      ctx.fillText(lines[i], x, y + i * lineHeight);
    }
    return y + Math.min(lines.length, maxLines) * lineHeight;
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

  /* The charm itself: a red stamp with the character cut out of it. */
  function seal(ctx, x, y, size, character, rotation) {
    if (!character) return;
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(rotation || 0);
    ctx.fillStyle = RED;
    roundRect(ctx, -size / 2, -size / 2, size, size, size * 0.10);
    ctx.fill();
    ctx.strokeStyle = "rgba(247,238,214,0.62)";
    ctx.lineWidth = Math.max(1.2, size * 0.018);
    roundRect(ctx, -size / 2 + size * 0.075, -size / 2 + size * 0.075,
              size * 0.85, size * 0.85, size * 0.06);
    ctx.stroke();
    ctx.fillStyle = PAPER_LIGHT;
    ctx.font = hanjaFont(size * 0.60);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(character, 0, size * 0.04);
    ctx.restore();
  }

  /* A printed bujeok is framed before anything is written on it. */
  function frame(ctx) {
    ctx.strokeStyle = RED;
    ctx.lineWidth = 2.2;
    ctx.strokeRect(44, 44, W - 88, H - 88);
    ctx.lineWidth = 0.9;
    ctx.strokeStyle = "rgba(176,38,26,0.55)";
    ctx.strokeRect(58.5, 58.5, W - 117, H - 117);

    // Corner marks: four small cuts, the way a paper charm is folded and stamped.
    ctx.strokeStyle = RED_DEEP;
    ctx.lineWidth = 1.6;
    var inset = 76;
    var corners = [[inset, inset, 1, 1], [W - inset, inset, -1, 1],
                   [inset, H - inset, 1, -1], [W - inset, H - inset, -1, -1]];
    for (var i = 0; i < corners.length; i += 1) {
      var c = corners[i];
      ctx.beginPath();
      ctx.moveTo(c[0] + c[2] * 18, c[1]);
      ctx.lineTo(c[0], c[1]);
      ctx.lineTo(c[0], c[1] + c[3] * 18);
      ctx.stroke();
    }
    ctx.fillStyle = RED;
    diamond(ctx, W / 2, 44, 5);
    diamond(ctx, W / 2, H - 44, 5);
  }

  /* ---------- the talisman itself ---------- */

  function draw(ctx, talisman) {
    var data = talisman || {};
    var rand = seeded(20270315);
    var centre = W / 2;

    ctx.textAlign = "center";
    ctx.textBaseline = "alphabetic";

    // Hanji: warm paper, lighter in the middle, fibre in the grain.
    var paper = ctx.createRadialGradient(centre, 520, 60, centre, 620, 900);
    paper.addColorStop(0, PAPER_LIGHT);
    paper.addColorStop(0.55, PAPER);
    paper.addColorStop(1, "#e9d7b0");
    ctx.fillStyle = paper;
    ctx.fillRect(0, 0, W, H);

    for (var i = 0; i < 2600; i += 1) {
      var gx = rand() * W;
      var gy = rand() * H;
      ctx.fillStyle = "rgba(120,86,44," + (rand() * 0.055).toFixed(3) + ")";
      ctx.fillRect(gx, gy, 1.6, 1.6);
    }

    frame(ctx);

    // Top rule of the sheet: who printed it, and for which year.
    ctx.fillStyle = "rgba(140,28,18,0.92)";
    ctx.font = mono(21);
    tracked(ctx, data.eyebrow || "K·FORTUNE", 106, 124, 6.5, "left");
    ctx.fillStyle = "rgba(60,36,24,0.66)";
    ctx.font = mono(20);
    var yearLine = (data.year || "2027") + (data.year_hanja ? " · " + data.year_hanja : "");
    tracked(ctx, yearLine, W - 106, 124, 4.5, "right");

    // 福, pressed at the head of the charm.
    seal(ctx, centre, 214, 92, data.seal || "福", -2.5);

    // The Day Master, cut square in the middle: the character, then the picture.
    ctx.fillStyle = RED;
    ctx.font = hanjaFont(258);
    ctx.textBaseline = "middle";
    ctx.fillText(data.glyph || "", centre, 452);
    ctx.textBaseline = "alphabetic";

    ctx.fillStyle = "rgba(140,28,18,0.86)";
    ctx.font = mono(22);
    var roman = [String(data.roman || "").toUpperCase(), String(data.element || "").toUpperCase()];
    tracked(ctx, roman.join("  ·  "), centre, 636, 7, "center");

    ctx.fillStyle = INK;
    ctx.font = serif(72, true);
    ctx.fillText(data.title || "", centre, 706);

    ctx.fillStyle = "rgba(60,36,24,0.62)";
    paragraph(ctx, data.trait || "", centre, 754, 760, 26, 34, 2, function (size) {
      return serif(size, false);
    });

    // The mark between the two halves of the sheet.
    ctx.fillStyle = "rgba(176,38,26,0.55)";
    ctx.fillRect(centre - 108, 832, 74, 1.4);
    ctx.fillRect(centre + 34, 832, 74, 1.4);
    ctx.fillStyle = RED;
    diamond(ctx, centre, 832.7, 5.5);

    // The month the chart opens in.
    ctx.fillStyle = "rgba(140,28,18,0.82)";
    ctx.font = mono(20);
    tracked(ctx, String(data.breath_label || "").toUpperCase(), centre, 884, 6, "center");

    ctx.fillStyle = RED_DEEP;
    ctx.font = serif(50, false);
    ctx.fillText(data.breath || "", centre, 944);

    ctx.fillStyle = "rgba(60,36,24,0.60)";
    ctx.font = mono(22);
    tracked(ctx, data.breath_dates || "", centre, 986, 3.5, "center");

    // The one sentence the talisman exists for.
    ctx.fillStyle = "rgba(42,26,18,0.92)";
    paragraph(ctx, data.line || "", centre, 1054, 790, 33, 46, 3, function (size) {
      return serif(size, true);
    });

    // The signature, in the brand's own gold-red voice.
    ctx.fillStyle = "#8c1c12";
    ctx.font = serif(25, false);
    ctx.fillText(data.brand || "", centre, 1208);

    ctx.fillStyle = "rgba(60,36,24,0.52)";
    ctx.font = mono(19);
    tracked(ctx, String(data.site || "").toLowerCase(), centre, 1244, 3, "center");

    ctx.fillStyle = "rgba(60,36,24,0.34)";
    ctx.font = mono(14);
    tracked(ctx, (data.legal || "") + (data.kind ? "  ·  " + data.kind : ""), centre, 1278, 1.5, "center");

    // 吉, pressed into the corner the way a charm is signed.
    seal(ctx, W - 128, H - 140, 68, data.seal_small || "吉", 3.5);
  }

  function render(canvas, talisman) {
    if (!canvas) return null;
    // Always the file's own size: the page shows it shrunk, the kept image is
    // 1080×1350, sharp on a phone at several times the preview's width.
    canvas.width = W;
    canvas.height = H;
    var ctx = canvas.getContext("2d");
    if (!ctx) return null;
    draw(ctx, talisman);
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
    return "k-fortune-" + year + "-talisman.png";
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
        say("Saved. It is yours to keep.");
      });
    }

    function pass() {
      toBlob(canvas, function (blob) {
        var file = blob && fileFrom(blob, fileName(talisman));
        if (!file || !navigator.canShare || !navigator.canShare({ files: [file] })) {
          if (blob) download(blob, fileName(talisman));
          say("Saved to your device — send it to anyone you like.");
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
