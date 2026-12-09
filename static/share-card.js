/* The keepsake card.
 *
 * One picture the reader hands over at the end of a reading: the Day Master's
 * glyph and its plain picture, the 2027 month the chart opens in, one warm
 * sentence, the brand line and the address. Drawn here, in the page, so nothing
 * leaves the browser — the image is made on the visitor's own device and is
 * theirs to keep or pass on.
 *
 * What is deliberately not on it: the birth date, the birth hour, the four
 * pillars, the name. A card someone forwards to a friend should still feel safe
 * if a stranger sees it.
 *
 * Every drawing below is deterministic: the same chart always produces the same
 * pixels, grain included, so a card kept today matches the one kept next month.
 */
(function () {
  "use strict";

  var W = 1080;
  var H = 1350;

  var INK = "#100e0b";
  var IVORY = "#f7f1e4";
  var GOLD = "#e6c68d";
  var GOLD_DEEP = "#c79a52";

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

  /* A fixed grain: the hanji paper of the site, carried onto the card. */
  function seeded(seed) {
    var state = seed % 2147483647;
    if (state <= 0) state += 2147483646;
    return function () {
      state = (state * 16807) % 2147483647;
      return (state - 1) / 2147483646;
    };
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

  function cornerTicks(ctx, inset, length, colour) {
    ctx.strokeStyle = colour;
    ctx.lineWidth = 1.4;
    var pairs = [[inset, inset, 1, 1], [W - inset, inset, -1, 1],
                 [inset, H - inset, 1, -1], [W - inset, H - inset, -1, -1]];
    for (var i = 0; i < pairs.length; i += 1) {
      var p = pairs[i];
      ctx.beginPath();
      ctx.moveTo(p[0] + p[2] * length, p[1]);
      ctx.lineTo(p[0], p[1]);
      ctx.lineTo(p[0], p[1] + p[3] * length);
      ctx.stroke();
    }
  }

  /* ---------- the card itself ---------- */

  function draw(ctx, card) {
    var data = card || {};
    var rand = seeded(20270315);
    var centre = W / 2;

    // The ground: near-black ink with a low warm glow behind the glyph.
    ctx.textAlign = "center";
    ctx.textBaseline = "alphabetic";
    ctx.fillStyle = INK;
    ctx.fillRect(0, 0, W, H);

    var glow = ctx.createRadialGradient(centre, 420, 20, centre, 470, 780);
    glow.addColorStop(0, "rgba(228,188,118,0.20)");
    glow.addColorStop(0.45, "rgba(180,131,58,0.07)");
    glow.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, W, H);

    // Hanji grain: fine fibres, never in the way.
    for (var i = 0; i < 2400; i += 1) {
      var gx = rand() * W;
      var gy = rand() * H;
      ctx.fillStyle = "rgba(255,240,210," + (rand() * 0.045).toFixed(3) + ")";
      ctx.fillRect(gx, gy, 1.4, 1.4);
    }

    // Two hairlines and four corner ticks: a printed card, not a screenshot.
    ctx.strokeStyle = "rgba(230,198,141,0.28)";
    ctx.lineWidth = 1.2;
    ctx.strokeRect(46.5, 46.5, W - 93, H - 93);
    ctx.strokeStyle = "rgba(230,198,141,0.09)";
    ctx.strokeRect(66.5, 66.5, W - 133, H - 133);
    cornerTicks(ctx, 92, 16, "rgba(230,198,141,0.34)");

    // Top rule of the card: who printed it, and for which year.
    ctx.fillStyle = "rgba(230,198,141,0.92)";
    ctx.font = mono(22);
    tracked(ctx, data.eyebrow || "K·FORTUNE", 112, 128, 6.5, "left");
    var yearLine = (data.year || "2027") + (data.year_hanja ? " · " + data.year_hanja : "");
    ctx.fillStyle = "rgba(247,241,228,0.62)";
    ctx.font = mono(21);
    tracked(ctx, yearLine, W - 112, 128, 4.5, "right");

    // The Day Master, as the character and then as the picture.
    var glyph = data.glyph || "";
    ctx.save();
    ctx.shadowColor = "rgba(230,186,112,0.35)";
    ctx.shadowBlur = 48;
    var glyphFill = ctx.createLinearGradient(0, 250, 0, 560);
    glyphFill.addColorStop(0, "#f8e8c6");
    glyphFill.addColorStop(0.55, GOLD);
    glyphFill.addColorStop(1, GOLD_DEEP);
    ctx.fillStyle = glyphFill;
    ctx.font = hanjaFont(250);
    ctx.textBaseline = "middle";
    ctx.fillText(glyph, centre, 408);
    ctx.restore();
    ctx.textBaseline = "alphabetic";

    ctx.fillStyle = "rgba(247,241,228,0.66)";
    ctx.font = mono(23);
    var roman = [String(data.roman || "").toUpperCase(), String(data.element || "").toUpperCase()];
    tracked(ctx, roman.join("  ·  "), centre, 566, 7.5, "center");

    ctx.fillStyle = IVORY;
    ctx.font = serif(78, true);
    ctx.fillText(data.title || "", centre, 646);

    ctx.fillStyle = "rgba(247,241,228,0.52)";
    paragraph(ctx, data.trait || "", centre, 700, 790, 27, 37, 2, function (size) {
      return serif(size, false);
    });

    // The mark between the two halves of the card.
    ctx.fillStyle = "rgba(230,198,141,0.42)";
    ctx.fillRect(centre - 120, 786, 78, 1);
    ctx.fillRect(centre + 42, 786, 78, 1);
    ctx.fillStyle = GOLD;
    diamond(ctx, centre, 786.5, 5.5);

    // The month the chart opens in.
    ctx.fillStyle = "rgba(230,198,141,0.80)";
    ctx.font = mono(21);
    tracked(ctx, String(data.breath_label || "").toUpperCase(), centre, 846, 6.5, "center");

    ctx.fillStyle = IVORY;
    ctx.font = serif(52, false);
    ctx.fillText(data.breath || "", centre, 914);

    ctx.fillStyle = "rgba(247,241,228,0.55)";
    ctx.font = mono(23);
    tracked(ctx, data.breath_dates || "", centre, 958, 3.5, "center");

    // The one sentence the card exists for.
    ctx.fillStyle = "rgba(247,241,228,0.90)";
    paragraph(ctx, data.line || "", centre, 1032, 810, 34, 48, 3, function (size) {
      return serif(size, true);
    });

    // The signature.
    ctx.fillStyle = "#d8b271";
    ctx.font = serif(27, false);
    ctx.fillText(data.brand || "", centre, 1194);

    ctx.fillStyle = "rgba(247,241,228,0.44)";
    ctx.font = mono(20);
    tracked(ctx, String(data.site || "").toLowerCase(), centre, 1238, 3, "center");

    ctx.fillStyle = "rgba(247,241,228,0.26)";
    ctx.font = mono(15);
    tracked(ctx, (data.legal || "") + (data.kind ? "  ·  " + data.kind : ""), centre, 1274, 1.6, "center");
  }

  function render(canvas, card) {
    if (!canvas) return null;
    // Always the file's own size: the page shows it shrunk, the kept image is
    // 1080×1350, sharp on a phone at three times the preview's width.
    canvas.width = W;
    canvas.height = H;
    var ctx = canvas.getContext("2d");
    if (!ctx) return null;
    draw(ctx, card);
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

  function fileName(card) {
    var year = (card && card.year) || "2027";
    return "k-fortune-" + year + "-card.png";
  }

  /* ---------- wiring ---------- */

  function mount(root, card, options) {
    if (!root || !card) return null;
    var opts = options || {};
    var canvas = root.querySelector("canvas");
    var saveBtn = root.querySelector("[data-card-save]");
    var shareBtn = root.querySelector("[data-card-share]");
    var note = root.querySelector("[data-card-note]");
    if (!canvas) return null;
    render(canvas, card);
    root.hidden = false;

    var saved = false;
    var shareText = opts.shareText || "";

    function say(text) {
      if (!note) return;
      note.textContent = text;
      note.hidden = !text;
    }

    function keep() {
      toBlob(canvas, function (blob) {
        if (!blob) { say("Your browser held the image back — try Share instead."); return; }
        download(blob, fileName(card));
        saved = true;
        say("Saved. It is yours to keep.");
      });
    }

    function pass() {
      toBlob(canvas, function (blob) {
        var file = blob && fileFrom(blob, fileName(card));
        if (!file || !navigator.canShare || !navigator.canShare({ files: [file] })) {
          if (blob) download(blob, fileName(card));
          say("Saved to your device — send it to anyone you like.");
          return;
        }
        var payload = { files: [file], title: opts.shareTitle || "My 2027 card" };
        if (shareText) payload.text = shareText;
        navigator.share(payload).then(function () {
          say("Thank you for passing it on.");
        }).catch(function () {
          if (!saved) say("");
        });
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
    if (opts.reveal !== false) root.classList.add("keep-in");
    return { canvas: canvas, card: card };
  }

  /* A page can carry its card as JSON in a <script type="application/json">;
   * every [data-keep-card="<that id>"] block is mounted from it. */
  function boot() {
    var roots = document.querySelectorAll("[data-keep-card]");
    for (var i = 0; i < roots.length; i += 1) {
      var root = roots[i];
      var source = document.getElementById(root.getAttribute("data-keep-card"));
      if (!source) continue;
      var card = null;
      try { card = JSON.parse(source.textContent || "null"); } catch (error) { card = null; }
      mount(root, card);
    }
  }

  window.KSShareCard = { draw: draw, render: render, mount: mount, size: { w: W, h: H } };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
