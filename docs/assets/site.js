(() => {
  "use strict";

  const root = document.documentElement;
  const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const $ = (selector, scope = document) => scope.querySelector(selector);
  const $$ = (selector, scope = document) => Array.from(scope.querySelectorAll(selector));

  const css = getComputedStyle(root);
  const theme = {
    plot: css.getPropertyValue("--ink-plot").trim() || "#030c1b",
    paper: css.getPropertyValue("--paper").trim() || "#ece7da",
    faint: css.getPropertyValue("--faint").trim() || "#8591a9",
    mint: css.getPropertyValue("--mint").trim() || "#7bf1dc",
  };

  const MONO_FONT = '"Azeret Mono", "Cascadia Mono", Consolas, monospace';
  const GRID = "rgba(236,231,218,0.10)";
  const GRID_STRONG = "rgba(236,231,218,0.16)";
  const THRESHOLD = "rgba(236,231,218,0.065)";
  const X_TICKS = [-0.5, -0.25, 0, 0.25, 0.5];

  const countFormatter = new Intl.NumberFormat("en-US");

  function formatCount(value) {
    return Number.isFinite(value) ? countFormatter.format(Math.round(value)) : "—";
  }

  function formatSer(value) {
    if (!Number.isFinite(value)) return "—";
    if (value === 0) return "0";
    const magnitude = Math.abs(value);
    if (magnitude < 0.1 || magnitude >= 1e4) {
      return value.toExponential(2).replace("e+", "e");
    }
    return value.toPrecision(3);
  }

  function formatTarget(value) {
    if (!Number.isFinite(value)) return "—";
    return value.toExponential(0).replace("e+", "e");
  }

  function formatOffset(value) {
    const sign = value >= 0 ? "+" : "-";
    return `${sign}${Math.abs(value).toFixed(3)} UI`;
  }

  function formatFixed(value, digits) {
    return Number.isFinite(value) ? value.toFixed(digits) : "—";
  }

  function roundSize(value) {
    return Math.max(1, Math.round(value));
  }

  function fitCanvas(canvas) {
    const rect = canvas.getBoundingClientRect();
    const width = Math.max(1, Math.round(rect.width));
    const height = Math.max(1, Math.round(rect.height));
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const pixelWidth = Math.max(1, Math.round(width * dpr));
    const pixelHeight = Math.max(1, Math.round(height * dpr));

    if (canvas.width !== pixelWidth) canvas.width = pixelWidth;
    if (canvas.height !== pixelHeight) canvas.height = pixelHeight;

    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { ctx, width, height, dpr };
  }

  function createLayer(width, height, dpr) {
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(width * dpr));
    canvas.height = Math.max(1, Math.round(height * dpr));
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { canvas, ctx, width, height, dpr };
  }

  function eyeGeometry(width, height, data, labels) {
    const small = width < 430;
    const pad = labels
      ? {
          top: 14,
          right: small ? 18 : 16,
          bottom: 38,
          left: small ? 42 : 54,
        }
      : { top: 4, right: 4, bottom: 4, left: 4 };

    const levels = data.levels;
    const margin = 1;
    const yMin = levels[0] - margin;
    const yMax = levels[levels.length - 1] + margin;
    const xMin = -0.5;
    const xMax = 0.5;
    const plotLeft = pad.left;
    const plotTop = pad.top;
    const plotW = Math.max(1, width - pad.left - pad.right);
    const plotH = Math.max(1, height - pad.top - pad.bottom);

    return {
      width,
      height,
      labels,
      small,
      pad,
      plotLeft,
      plotTop,
      plotW,
      plotH,
      xMin,
      xMax,
      yMin,
      yMax,
      levels,
      x: (value) => plotLeft + ((value - xMin) / (xMax - xMin)) * plotW,
      y: (value) => plotTop + ((yMax - value) / (yMax - yMin)) * plotH,
    };
  }

  function drawEyeGrid(ctx, geom, data) {
    const left = geom.plotLeft;
    const top = geom.plotTop;
    const right = left + geom.plotW;
    const bottom = top + geom.plotH;

    ctx.save();
    ctx.lineWidth = 1;

    ctx.strokeStyle = GRID;
    ctx.beginPath();
    for (const tick of X_TICKS) {
      const px = geom.x(tick);
      ctx.moveTo(px, top);
      ctx.lineTo(px, bottom);
    }
    for (const level of geom.levels) {
      const py = geom.y(level);
      ctx.moveTo(left, py);
      ctx.lineTo(right, py);
    }
    ctx.stroke();

    ctx.strokeStyle = THRESHOLD;
    ctx.setLineDash([3, 5]);
    ctx.beginPath();
    for (const threshold of data.thresholds || []) {
      const py = geom.y(threshold);
      ctx.moveTo(left, py);
      ctx.lineTo(right, py);
    }
    ctx.stroke();

    ctx.strokeStyle = GRID_STRONG;
    ctx.setLineDash([2, 4]);
    ctx.beginPath();
    ctx.moveTo(geom.x(0), top);
    ctx.lineTo(geom.x(0), bottom);
    ctx.stroke();

    ctx.restore();
  }

  function drawEyeLabels(ctx, geom, data) {
    const fontSize = 11;
    ctx.save();
    ctx.fillStyle = theme.faint;
    ctx.font = `${fontSize}px ${MONO_FONT}`;

    ctx.textAlign = "right";
    ctx.textBaseline = "middle";
    for (const level of geom.levels) {
      ctx.fillText(String(level), geom.plotLeft - 8, geom.y(level));
    }

    ctx.textAlign = "center";
    ctx.textBaseline = "alphabetic";
    for (const tick of X_TICKS) {
      ctx.fillText(String(tick), geom.x(tick), geom.plotTop + geom.plotH + 15);
    }

    ctx.fillText(
      "Time (UI)",
      geom.plotLeft + geom.plotW / 2,
      geom.height - 5
    );

    ctx.translate(geom.small ? 10 : 14, geom.plotTop + geom.plotH / 2);
    ctx.rotate(-Math.PI / 2);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("Level", 0, 0);
    ctx.restore();
  }

  function drawEyeTraces(ctx, geom, data, layers) {
    const xAxis = data.x_ui;
    ctx.save();
    ctx.beginPath();
    ctx.rect(geom.plotLeft, geom.plotTop, geom.plotW, geom.plotH);
    ctx.clip();
    ctx.lineJoin = "round";
    ctx.lineCap = "round";

    for (const layer of layers) {
      if (!layer.stage) continue;
      ctx.strokeStyle = layer.stage.color;
      ctx.lineWidth = layer.lineWidth || 0.72;
      ctx.globalAlpha = layer.alpha;
      for (const trace of layer.stage.traces) {
        ctx.beginPath();
        ctx.moveTo(geom.x(xAxis[0]), geom.y(trace[0]));
        for (let index = 1; index < xAxis.length; index += 1) {
          ctx.lineTo(geom.x(xAxis[index]), geom.y(trace[index]));
        }
        ctx.stroke();
      }
    }
    ctx.restore();
  }

  function drawEyeScene(ctx, geom, data, options = {}) {
    if (options.background) {
      ctx.save();
      ctx.fillStyle = theme.plot;
      ctx.fillRect(0, 0, geom.width, geom.height);
      ctx.restore();
    }
    if (options.grid !== false) drawEyeGrid(ctx, geom, data);
    if (options.labels !== false) drawEyeLabels(ctx, geom, data);
    if (options.traces && options.traces.length) {
      drawEyeTraces(ctx, geom, data, options.traces);
    }
  }

  function drawEyeCursor(ctx, geom, offset, alpha = 1) {
    const px = geom.x(offset);
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.strokeStyle = theme.paper;
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.moveTo(px, geom.plotTop);
    ctx.lineTo(px, geom.plotTop + geom.plotH);
    ctx.stroke();
    ctx.fillStyle = theme.paper;
    ctx.beginPath();
    ctx.arc(px, geom.plotTop, 2.1, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  function bathGeometry(width, height, targetSer) {
    const small = width < 430;
    const pad = {
      top: 14,
      right: small ? 20 : 18,
      bottom: 40,
      left: small ? 58 : 66,
    };
    const floor = Math.max(targetSer / 100, 1e-30);
    const logFloor = Math.log10(floor);
    const xMin = -0.5;
    const xMax = 0.5;
    const plotLeft = pad.left;
    const plotTop = pad.top;
    const plotW = Math.max(1, width - pad.left - pad.right);
    const plotH = Math.max(1, height - pad.top - pad.bottom);

    const tickExponents = [];
    for (let exponent = 0; exponent > Math.floor(logFloor); exponent -= 3) {
      tickExponents.push(exponent);
    }
    if (!tickExponents.includes(0)) tickExponents.unshift(0);

    return {
      width,
      height,
      small,
      pad,
      plotLeft,
      plotTop,
      plotW,
      plotH,
      floor,
      logFloor,
      targetSer,
      tickExponents,
      x: (value) => plotLeft + ((value - xMin) / (xMax - xMin)) * plotW,
      yLog: (value) => {
        const clamped = Math.max(value, floor);
        const exponent = Math.min(0, Math.max(logFloor, Math.log10(clamped)));
        return plotTop + ((0 - exponent) / (0 - logFloor)) * plotH;
      },
    };
  }

  function drawBathGrid(ctx, geom) {
    ctx.save();
    ctx.lineWidth = 1;
    ctx.strokeStyle = GRID;
    ctx.beginPath();
    for (const tick of X_TICKS) {
      const px = geom.x(tick);
      ctx.moveTo(px, geom.plotTop);
      ctx.lineTo(px, geom.plotTop + geom.plotH);
    }
    for (const exponent of geom.tickExponents) {
      const py = geom.yLog(10 ** exponent);
      ctx.moveTo(geom.plotLeft, py);
      ctx.lineTo(geom.plotLeft + geom.plotW, py);
    }
    ctx.stroke();

    ctx.strokeStyle = "rgba(236,231,218,0.24)";
    ctx.setLineDash([4, 4]);
    ctx.beginPath();
    const targetY = geom.yLog(geom.targetSer);
    ctx.moveTo(geom.plotLeft, targetY);
    ctx.lineTo(geom.plotLeft + geom.plotW, targetY);
    ctx.stroke();
    ctx.restore();
  }

  function drawBathLabels(ctx, geom) {
    const fontSize = 11;
    ctx.save();
    ctx.fillStyle = theme.faint;
    ctx.font = `${fontSize}px ${MONO_FONT}`;

    ctx.textAlign = "right";
    ctx.textBaseline = "middle";
    for (const exponent of geom.tickExponents) {
      ctx.fillText(
        exponent === 0 ? "1" : `1e${exponent}`,
        geom.plotLeft - 8,
        geom.yLog(10 ** exponent)
      );
    }

    ctx.textAlign = "center";
    ctx.textBaseline = "alphabetic";
    for (const tick of X_TICKS) {
      ctx.fillText(String(tick), geom.x(tick), geom.plotTop + geom.plotH + 15);
    }

    ctx.fillText(
      "Sampling offset (UI)",
      geom.plotLeft + geom.plotW / 2,
      geom.height - 5
    );

    ctx.translate(geom.small ? 9 : 12, geom.plotTop + geom.plotH / 2);
    ctx.rotate(-Math.PI / 2);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("Gaussian SER", 0, 0);
    ctx.restore();
  }

  function drawBathCurves(ctx, geom, data, selectedId) {
    const selected = data.stages.find((stage) => stage.id === selectedId) || data.stages[0];
    const ordered = data.stages.filter((stage) => stage !== selected).concat(selected);

    ctx.save();
    ctx.beginPath();
    ctx.rect(geom.plotLeft, geom.plotTop, geom.plotW, geom.plotH);
    ctx.clip();
    ctx.lineJoin = "round";
    ctx.lineCap = "round";

    for (const stage of ordered) {
      const isSelected = stage === selected;
      ctx.globalAlpha = isSelected ? 1 : 0.55;
      ctx.strokeStyle = stage.color;
      ctx.lineWidth = isSelected ? 2.15 : 1.15;
      ctx.beginPath();
      const offsets = stage.bathtub.offsets;
      for (let index = 0; index < offsets.length; index += 1) {
        const px = geom.x(offsets[index]);
        const py = geom.yLog(stage.bathtub.gaussian[index]);
        if (index === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      }
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawBathCursor(ctx, geom, data, selectedId, offset) {
    const selected = data.stages.find((stage) => stage.id === selectedId) || data.stages[0];
    const offsets = selected.bathtub.offsets;
    const step = offsets[1] - offsets[0];
    const index = Math.min(
      offsets.length - 1,
      Math.max(0, Math.round((offset - offsets[0]) / step))
    );
    const value = selected.bathtub.gaussian[index];
    const px = geom.x(offset);
    const py = geom.yLog(value);

    ctx.save();
    ctx.strokeStyle = "rgba(236,231,218,0.7)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(px, geom.plotTop);
    ctx.lineTo(px, geom.plotTop + geom.plotH);
    ctx.stroke();

    ctx.fillStyle = selected.color;
    ctx.strokeStyle = theme.paper;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.arc(px, py, 3.4, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.restore();
  }

  function drawBathScene(ctx, geom, data, selectedId, offset) {
    ctx.save();
    ctx.fillStyle = theme.plot;
    ctx.fillRect(0, 0, geom.width, geom.height);
    ctx.restore();
    drawBathGrid(ctx, geom);
    drawBathCurves(ctx, geom, data, selectedId);
    drawBathLabels(ctx, geom);
    drawBathCursor(ctx, geom, data, selectedId, offset);
  }

  const FIELD_INK = "#071225";
  const FIELD_CMAP = ["#081225", "#11354d", "#1d6872", "#77b9a7", "#e7d8a7", "#f3aa4e"].map(
    (hex) => ({
      r: parseInt(hex.slice(1, 3), 16),
      g: parseInt(hex.slice(3, 5), 16),
      b: parseInt(hex.slice(5, 7), 16),
    })
  );

  function fieldColor(normalized) {
    const t = Math.min(1, Math.max(0, normalized));
    const scaled = t * (FIELD_CMAP.length - 1);
    const index = Math.min(FIELD_CMAP.length - 2, Math.floor(scaled));
    const fraction = scaled - index;
    const start = FIELD_CMAP[index];
    const end = FIELD_CMAP[index + 1];
    return {
      r: Math.round(start.r + (end.r - start.r) * fraction),
      g: Math.round(start.g + (end.g - start.g) * fraction),
      b: Math.round(start.b + (end.b - start.b) * fraction),
    };
  }

  function fieldColorCss(rgb) {
    return `rgb(${rgb.r}, ${rgb.g}, ${rgb.b})`;
  }

  function fieldLuminance(rgb) {
    const channels = [rgb.r, rgb.g, rgb.b].map((channel) => {
      const value = channel / 255;
      return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
  }

  function fieldTextColor(rgb) {
    return fieldLuminance(rgb) > 0.42 ? FIELD_INK : theme.paper;
  }

  function parseSweepCsv(text) {
    const lines = text.trim().split(/\r?\n/).filter((line) => line.trim());
    if (lines.length < 2) throw new Error("sweep CSV is empty");
    const headers = lines[0].split(",").map((part) => part.trim());
    const xColumn = headers.indexOf("channel_bw");
    const yColumn = headers.indexOf("snr_db");
    const valueColumn = headers.indexOf("gaussian_ser_center");
    if (xColumn < 0 || yColumn < 0 || valueColumn < 0) {
      throw new Error("sweep CSV does not have the expected columns");
    }
    const rows = lines.slice(1).map((line) => line.split(",").map((part) => Number(part)));
    const xs = Array.from(new Set(rows.map((row) => row[xColumn]))).sort((a, b) => a - b);
    const ys = Array.from(new Set(rows.map((row) => row[yColumn]))).sort((a, b) => a - b);
    if (xs.length < 2 || ys.length < 2) throw new Error("sweep grid is too small");
    const lookup = new Map();
    for (const row of rows) {
      const x = row[xColumn];
      const y = row[yColumn];
      const value = row[valueColumn];
      if (![x, y, value].every(Number.isFinite) || value <= 0) {
        throw new Error("sweep CSV has an invalid value");
      }
      lookup.set(`${x}|${y}`, value);
    }
    const values = ys.map((y) =>
      xs.map((x) => {
        const value = lookup.get(`${x}|${y}`);
        if (value === undefined) throw new Error("sweep grid has a hole");
        return value;
      })
    );
    return { xs, ys, values, target: rows[0][headers.indexOf("target_ser")] };
  }

  function fieldGeometry(width, height) {
    const compact = width < 480;
    const small = width < 620;
    const pad = {
      top: 12,
      right: small ? 62 : 82,
      bottom: small ? 46 : 50,
      left: compact ? 38 : small ? 44 : 52,
    };
    return {
      width,
      height,
      compact,
      small,
      pad,
      plotLeft: pad.left,
      plotTop: pad.top,
      plotW: Math.max(1, width - pad.left - pad.right),
      plotH: Math.max(1, height - pad.top - pad.bottom),
    };
  }

  function drawFieldScene(ctx, width, height, data, options = {}) {
    const geom = fieldGeometry(width, height);
    const { plotLeft, plotTop, plotW, plotH } = geom;
    const nx = data.xs.length;
    const ny = data.ys.length;
    const logs = data.values.flat().map((value) => Math.log10(value));
    const lowLog = Math.min(...logs);
    let highLog = Math.max(...logs);
    if (!(highLog > lowLog)) highLog = lowLog + 1;
    const span = highLog - lowLog;
    const showValues = plotW / nx >= 84;
    const valueFont = 11;

    ctx.save();
    ctx.fillStyle = theme.plot;
    ctx.fillRect(0, 0, width, height);

    const cellW = plotW / nx;
    const cellH = plotH / ny;
    for (let row = 0; row < ny; row += 1) {
      for (let column = 0; column < nx; column += 1) {
        const value = data.values[ny - 1 - row][column];
        const rgb = fieldColor((Math.log10(value) - lowLog) / span);
        const x = plotLeft + column * cellW;
        const y = plotTop + row * cellH;
        ctx.fillStyle = fieldColorCss(rgb);
        ctx.fillRect(x, y, cellW + 0.5, cellH + 0.5);
        if (showValues) {
          ctx.fillStyle = fieldTextColor(rgb);
          ctx.font = `${valueFont}px ${MONO_FONT}`;
          ctx.textAlign = "center";
          ctx.textBaseline = "middle";
          ctx.fillText(formatSer(value), x + cellW / 2, y + cellH / 2 + 0.5);
        }
      }
    }

    ctx.strokeStyle = "rgba(3,12,27,0.55)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let column = 1; column < nx; column += 1) {
      const x = plotLeft + column * cellW;
      ctx.moveTo(x, plotTop);
      ctx.lineTo(x, plotTop + plotH);
    }
    for (let row = 1; row < ny; row += 1) {
      const y = plotTop + row * cellH;
      ctx.moveTo(plotLeft, y);
      ctx.lineTo(plotLeft + plotW, y);
    }
    ctx.stroke();
    ctx.strokeStyle = "rgba(236,231,218,0.2)";
    ctx.strokeRect(plotLeft + 0.5, plotTop + 0.5, plotW - 1, plotH - 1);

    if (options.hover) {
      const x = plotLeft + options.hover.column * cellW;
      const y = plotTop + options.hover.row * cellH;
      ctx.save();
      ctx.strokeStyle = "rgba(3,12,27,0.8)";
      ctx.lineWidth = 3;
      ctx.strokeRect(x + 1.5, y + 1.5, cellW - 3, cellH - 3);
      ctx.strokeStyle = theme.paper;
      ctx.lineWidth = 1.5;
      ctx.strokeRect(x + 1.5, y + 1.5, cellW - 3, cellH - 3);
      ctx.restore();
    }

    ctx.fillStyle = theme.faint;
    ctx.font = `11px ${MONO_FONT}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "alphabetic";
    for (let column = 0; column < nx; column += 1) {
      ctx.fillText(
        String(data.xs[column]),
        plotLeft + column * cellW + cellW / 2,
        plotTop + plotH + 15
      );
    }
    ctx.textAlign = "right";
    ctx.textBaseline = "middle";
    for (let row = 0; row < ny; row += 1) {
      ctx.fillText(
        String(data.ys[ny - 1 - row]),
        plotLeft - 6,
        plotTop + row * cellH + cellH / 2
      );
    }

    ctx.textAlign = "center";
    ctx.textBaseline = "alphabetic";
    ctx.fillText("Channel -3 dB bandwidth / baud", plotLeft + plotW / 2, height - 8);
    ctx.translate(geom.compact ? 9 : geom.small ? 11 : 14, plotTop + plotH / 2);
    ctx.rotate(-Math.PI / 2);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("SNR / dB", 0, 0);
    ctx.restore();

    const barX = plotLeft + plotW + 12;
    const barW = width < 480 ? 8 : 10;
    const labelX = barX + barW + 5;
    const gradient = ctx.createLinearGradient(0, plotTop, 0, plotTop + plotH);
    for (let step = 0; step <= 10; step += 1) {
      gradient.addColorStop(step / 10, fieldColorCss(fieldColor(1 - step / 10)));
    }
    ctx.save();
    ctx.fillStyle = gradient;
    ctx.fillRect(barX, plotTop, barW, plotH);
    ctx.strokeStyle = "rgba(236,231,218,0.25)";
    ctx.lineWidth = 1;
    ctx.strokeRect(barX + 0.5, plotTop + 0.5, barW - 1, plotH - 1);
    ctx.fillStyle = theme.faint;
    ctx.font = "11px " + MONO_FONT;
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    const tickStep = Math.max(1, Math.round(span / 5));
    const firstTick = Math.ceil(lowLog / tickStep) * tickStep;
    for (let exponent = firstTick; exponent <= highLog + 1e-9; exponent += tickStep) {
      const y = plotTop + ((highLog - exponent) / span) * plotH;
      ctx.fillText(exponent === 0 ? "1" : `1e${exponent}`, labelX, y);
      ctx.beginPath();
      ctx.strokeStyle = "rgba(236,231,218,0.35)";
      ctx.moveTo(barX + barW, y);
      ctx.lineTo(barX + barW + 3, y);
      ctx.stroke();
    }
    ctx.restore();
  }

  class FieldMap {
    constructor(canvas, shell, data, readout, tableHost) {
      this.canvas = canvas;
      this.shell = shell;
      this.data = data;
      this.readout = readout;
      this.tableHost = tableHost;
      this.ready = false;
      this.hover = null;
      this.geometry = null;
      this.resizeObserver = new ResizeObserver(() => this.handleResize());
      this.resizeObserver.observe(this.shell);
      this.buildTable();
      if (this.readout) {
        this.readout.hidden = false;
        this.updateReadout();
      }
      this.canvas.addEventListener("pointermove", (event) => {
        this.setHover(this.cellAt(event));
      });
      this.canvas.addEventListener("pointerdown", (event) => {
        this.setHover(this.cellAt(event));
      });
      this.canvas.addEventListener("pointerleave", (event) => {
        if (event.pointerType === "mouse") this.setHover(null);
      });
      this.draw();
    }

    buildTable() {
      if (!this.tableHost) return;
      const table = document.createElement("table");
      table.className = "field__table";
      const caption = document.createElement("caption");
      caption.textContent =
        "Gaussian-fit SER at the center of the eye. The CSV has measured SER, eye height and eye width as well.";
      table.append(caption);

      const head = document.createElement("thead");
      const headRow = document.createElement("tr");
      for (const label of [
        "Channel BW / baud",
        "SNR / dB",
        "Gaussian-fit SER",
      ]) {
        const cell = document.createElement("th");
        cell.scope = "col";
        cell.textContent = label;
        headRow.append(cell);
      }
      head.append(headRow);
      table.append(head);

      const body = document.createElement("tbody");
      for (let row = 0; row < this.data.ys.length; row += 1) {
        const yIndex = this.data.ys.length - 1 - row;
        for (let column = 0; column < this.data.xs.length; column += 1) {
          const tableRow = document.createElement("tr");
          const values = [
            String(this.data.xs[column]),
            String(this.data.ys[yIndex]),
            formatSer(this.data.values[yIndex][column]),
          ];
          for (const value of values) {
            const cell = document.createElement("td");
            cell.textContent = value;
            tableRow.append(cell);
          }
          body.append(tableRow);
        }
      }
      table.append(body);
      this.tableHost.replaceChildren(table);
      const details = this.tableHost.closest("details");
      if (details) {
        const summary = details.querySelector("summary");
        if (summary) {
          summary.textContent = `Show all ${this.data.xs.length * this.data.ys.length} values`;
        }
        details.hidden = false;
      }
    }

    cellAt(event) {
      if (!this.geometry) return null;
      const rect = this.canvas.getBoundingClientRect();
      const x = event.clientX - rect.left;
      const y = event.clientY - rect.top;
      const { plotLeft, plotTop, plotW, plotH } = this.geometry;
      if (x < plotLeft || x > plotLeft + plotW || y < plotTop || y > plotTop + plotH) {
        return null;
      }
      const nx = this.data.xs.length;
      const ny = this.data.ys.length;
      const column = Math.min(nx - 1, Math.floor(((x - plotLeft) / plotW) * nx));
      const row = Math.min(ny - 1, Math.floor(((y - plotTop) / plotH) * ny));
      return { row, column };
    }

    setHover(cell) {
      const current = this.hover;
      const same =
        (!current && !cell) ||
        (current &&
          cell &&
          current.row === cell.row &&
          current.column === cell.column);
      if (same) return;
      this.hover = cell;
      this.draw();
      this.updateReadout();
    }

    updateReadout() {
      if (!this.readout) return;
      if (!this.hover) {
        this.readout.textContent =
          "Point at a cell, or tap one, to read its channel bandwidth, SNR and Gaussian-fit SER.";
        this.readout.classList.add("is-empty");
        return;
      }
      const yIndex = this.data.ys.length - 1 - this.hover.row;
      const x = this.data.xs[this.hover.column];
      const y = this.data.ys[yIndex];
      const value = this.data.values[yIndex][this.hover.column];
      this.readout.textContent = `Channel BW ${x}× baud · SNR ${y} dB · Gaussian-fit SER ${formatSer(value)}`;
      this.readout.classList.remove("is-empty");
    }

    draw() {
      const fit = fitCanvas(this.canvas);
      this.fit = fit;
      this.geometry = fieldGeometry(fit.width, fit.height);
      this.ready = true;
      drawFieldScene(fit.ctx, fit.width, fit.height, this.data, {
        hover: this.hover,
      });
    }

    handleResize() {
      if (this.ready) this.draw();
    }
  }

  class HeroEye {
    constructor(canvas, shell, data) {
      this.canvas = canvas;
      this.shell = shell;
      this.data = data;
      this.raf = 0;
      this.animating = false;
      this.ready = false;
      this.geom = null;
      this.fit = null;
      this.staticLayer = null;
      this.traceLayer = null;
      this.build();
      if (prefersReducedMotion) {
        this.draw(1);
      } else {
        this.reveal();
      }
      this.resizeObserver = new ResizeObserver(() => this.handleResize());
      this.resizeObserver.observe(this.shell);
    }

    build() {
      const fit = fitCanvas(this.canvas);
      const geom = eyeGeometry(fit.width, fit.height, this.data, true);
      const raw = this.data.stages.find((stage) => stage.id === "raw") || this.data.stages[0];
      const equalized =
        this.data.stages.find((stage) => stage.id === "eq") ||
        this.data.stages[this.data.stages.length - 1];
      const staticLayer = createLayer(fit.width, fit.height, fit.dpr);
      drawEyeScene(staticLayer.ctx, geom, this.data, {
        background: false,
        grid: true,
        labels: true,
        traces: [],
      });
      const traceLayer = createLayer(fit.width, fit.height, fit.dpr);
      drawEyeScene(traceLayer.ctx, geom, this.data, {
        background: false,
        grid: false,
        labels: false,
        traces: [
          { stage: raw, alpha: 0.032, lineWidth: 0.68 },
          { stage: equalized, alpha: 0.062, lineWidth: 0.72 },
        ],
      });
      this.fit = fit;
      this.geom = geom;
      this.staticLayer = staticLayer;
      this.traceLayer = traceLayer;
      this.ready = true;
    }

    draw(progress) {
      if (!this.ready) return;
      const { ctx, width, height, dpr } = this.fit;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, width, height);
      ctx.drawImage(this.staticLayer.canvas, 0, 0, width, height);

      if (progress > 0) {
        if (progress >= 1) {
          ctx.drawImage(this.traceLayer.canvas, 0, 0, width, height);
        } else {
          const revealWidth = this.geom.plotLeft + this.geom.plotW * progress;
          ctx.save();
          ctx.beginPath();
          ctx.rect(this.geom.plotLeft, this.geom.plotTop, revealWidth - this.geom.plotLeft, this.geom.plotH);
          ctx.clip();
          ctx.drawImage(this.traceLayer.canvas, 0, 0, width, height);
          ctx.restore();

          ctx.save();
          ctx.strokeStyle = "rgba(236,231,218,0.28)";
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(revealWidth, this.geom.plotTop);
          ctx.lineTo(revealWidth, this.geom.plotTop + this.geom.plotH);
          ctx.stroke();
          ctx.restore();
        }
      }

      if (progress >= 1) {
        drawEyeCursor(ctx, this.geom, 0, 0.46);
      }
    }

    reveal() {
      this.animating = true;
      this.draw(0);
      const duration = 1500;
      const start = performance.now();
      const tick = (now) => {
        const elapsed = Math.min(1, (now - start) / duration);
        const eased = 1 - (1 - elapsed) ** 3;
        this.draw(eased);
        if (elapsed < 1) {
          this.raf = requestAnimationFrame(tick);
        } else {
          this.animating = false;
          this.draw(1);
        }
      };
      this.raf = requestAnimationFrame(tick);
    }

    handleResize() {
      if (!this.ready) return;
      const rect = this.canvas.getBoundingClientRect();
      const width = Math.max(1, Math.round(rect.width));
      const height = Math.max(1, Math.round(rect.height));
      if (width === this.fit.width && height === this.fit.height) return;
      if (this.animating) {
        cancelAnimationFrame(this.raf);
        this.animating = false;
      }
      this.build();
      this.draw(1);
    }
  }

  class LabEye {
    constructor(canvas, shell, data) {
      this.canvas = canvas;
      this.shell = shell;
      this.data = data;
      this.stageId = null;
      this.offset = 0;
      this.ready = false;
      this.geom = null;
      this.base = null;
      this.resizeObserver = new ResizeObserver(() => this.handleResize());
      this.resizeObserver.observe(this.shell);
    }

    setStage(stageId) {
      if (this.stageId === stageId && this.ready) return;
      this.stageId = stageId;
      this.buildBase();
      this.draw();
    }

    setOffset(offset) {
      this.offset = offset;
      this.draw();
    }

    buildBase() {
      const fit = fitCanvas(this.canvas);
      const geom = eyeGeometry(fit.width, fit.height, this.data, true);
      const stage =
        this.data.stages.find((item) => item.id === this.stageId) ||
        this.data.stages[this.data.stages.length - 1];
      const base = createLayer(fit.width, fit.height, fit.dpr);
      drawEyeScene(base.ctx, geom, this.data, {
        background: true,
        grid: true,
        labels: true,
        traces: [{ stage, alpha: 0.06, lineWidth: 0.72 }],
      });
      this.fit = fit;
      this.geom = geom;
      this.base = base;
      this.ready = true;
    }

    draw() {
      if (!this.ready) return;
      const fit = fitCanvas(this.canvas);
      if (fit.width !== this.geom.width || fit.height !== this.geom.height) {
        this.buildBase();
        return this.draw();
      }
      const { ctx } = fit;
      ctx.clearRect(0, 0, fit.width, fit.height);
      ctx.drawImage(this.base.canvas, 0, 0, fit.width, fit.height);
      drawEyeCursor(ctx, this.geom, this.offset, 1);
    }

    handleResize() {
      if (!this.ready) return;
      const rect = this.canvas.getBoundingClientRect();
      const width = Math.max(1, Math.round(rect.width));
      const height = Math.max(1, Math.round(rect.height));
      if (width === this.geom.width && height === this.geom.height) return;
      this.buildBase();
      this.draw();
    }
  }

  class LabBath {
    constructor(canvas, shell, data) {
      this.canvas = canvas;
      this.shell = shell;
      this.data = data;
      this.stageId = null;
      this.offset = 0;
      this.ready = false;
      this.resizeObserver = new ResizeObserver(() => this.handleResize());
      this.resizeObserver.observe(this.shell);
    }

    setStage(stageId) {
      this.stageId = stageId;
      this.draw();
    }

    setOffset(offset) {
      this.offset = offset;
      this.draw();
    }

    draw() {
      const fit = fitCanvas(this.canvas);
      const target =
        this.data.stages[0].metrics.target_ser ?? 1e-12;
      const geom = bathGeometry(fit.width, fit.height, target);
      drawBathScene(fit.ctx, geom, this.data, this.stageId, this.offset);
      this.ready = true;
    }

    handleResize() {
      if (!this.ready) return;
      this.draw();
    }
  }

  function initSky() {
    if (typeof window.Galaxy === "undefined" || typeof window.Galaxy.create !== "function") {
      return;
    }
    try {
      window.Galaxy.create("starfield", "#sky", {
        speed: 0.16,
        exposure: 0.52,
        twinkle: 0.9,
        interactive: false,
      });
    } catch (error) {
      console.warn("SerDesLab: the sky failed to start.", error);
    }
  }

  function setupCopy() {
    const button = $("#copy-command");
    const status = $("#copy-status");
    const commands = $("#commands");
    if (!button || !status || !commands) return;
    let statusTimer = 0;

    const writeStatus = (message) => {
      status.textContent = message;
      window.clearTimeout(statusTimer);
      if (message) {
        statusTimer = window.setTimeout(() => {
          status.textContent = "";
        }, 2400);
      }
    };

    const copyFallback = (text) => {
      const textarea = document.createElement("textarea");
      textarea.value = text;
      textarea.setAttribute("readonly", "");
      textarea.style.position = "fixed";
      textarea.style.left = "-9999px";
      textarea.style.top = "0";
      document.body.appendChild(textarea);
      textarea.select();
      let copied = false;
      try {
        copied = document.execCommand("copy");
      } catch (error) {
        copied = false;
      }
      textarea.remove();
      return copied;
    };

    button.addEventListener("click", async () => {
      const text = commands.textContent;
      try {
        await navigator.clipboard.writeText(text);
        writeStatus("Copied");
      } catch (error) {
        if (copyFallback(text)) {
          writeStatus("Copied");
        } else {
          writeStatus("Copy failed. Select the commands.");
        }
      }
    });
  }

  function showLoadError() {
    $$(".chart-shell:not(.field__plot)").forEach((shell) => shell.classList.add("is-error"));
    const bench = $("#bench");
    if (bench) bench.dataset.state = "error";
    const status = $("#lab-status");
    if (status) {
      status.textContent = "Could not load data/lab.json. Serve the docs folder over HTTP (python -m http.server 8000 --directory docs) and reload.";
    }
  }

  function buildBathLegend(container, data) {
    if (!container) return;
    container.replaceChildren();
    for (const stage of data.stages) {
      const item = document.createElement("li");
      item.className = "chart-legend__item";
      item.dataset.stage = stage.id;
      const swatch = document.createElement("span");
      swatch.className = "chart-legend__swatch";
      swatch.style.setProperty("--dot", stage.color);
      const label = document.createElement("span");
      label.textContent = stage.label;
      const value = document.createElement("span");
      value.className = "chart-legend__value";
      value.textContent = `${formatFixed(stage.metrics.eye_width, 3)} UI`;
      item.append(swatch, label, value);
      container.append(item);
    }
    const target = document.createElement("li");
    target.className = "chart-legend__target";
    const dash = document.createElement("span");
    dash.className = "chart-legend__dash";
    const targetLabel = document.createElement("span");
    targetLabel.textContent = `${formatTarget(data.stages[0].metrics.target_ser ?? 1e-12)} target`;
    target.append(dash, targetLabel);
    container.append(target);
  }

  function initLab(data) {
    if (!data || !Array.isArray(data.stages) || data.stages.length === 0) {
      throw new Error("lab dataset has no stages");
    }

    const byId = new Map(data.stages.map((stage) => [stage.id, stage]));
    const defaultStage = byId.has("eq") ? "eq" : data.stages[data.stages.length - 1].id;
    const radios = $$('input[name="stage"]');
    const stageLabels = $$(".stage");
    const range = $("#offset");
    const offsetOutput = $("#offset-out");
    const centerButton = $("#center-clock");
    const serHere = $("#ser-here");
    const measuredSer = $("#measured-ser");
    const eyeHeight = $("#eye-height");
    const eyeWidth = $("#eye-width");
    const bench = $("#bench");
    const statusEl = $("#lab-status");
    const bathLegend = $("#bath-legend");
    const stageLabelList = data.stages.map((stage) => stage.label).join(", ");
    const targetSer = data.stages[0].metrics.target_ser ?? 1e-12;

    const stageColor = (stageId) => {
      const stage = byId.get(stageId);
      return stage ? stage.color : theme.mint;
    };

    stageLabels.forEach((label) => {
      const stage = byId.get(label.dataset.stage);
      if (!stage) return;
      const text = label.querySelector(".stage__label");
      const dot = label.querySelector(".stage__dot");
      if (text) text.textContent = stage.label;
      if (dot) dot.style.setProperty("--dot", stage.color);
    });

    const state = {
      stageId: defaultStage,
      offset: 0,
      eye: null,
      bath: null,
    };

    radios.forEach((radio) => {
      radio.disabled = false;
      radio.checked = radio.value === state.stageId;
    });
    if (range) range.disabled = false;
    if (centerButton) centerButton.disabled = false;

    const heroCanvas = $("#hero-eye");
    const heroShell = heroCanvas ? heroCanvas.closest(".chart-shell") : null;
    if (heroCanvas && heroShell) new HeroEye(heroCanvas, heroShell, data);

    const eyeCanvas = $("#lab-eye");
    const eyeShell = eyeCanvas ? eyeCanvas.closest(".chart-shell") : null;
    const bathCanvas = $("#lab-bath");
    const bathShell = bathCanvas ? bathCanvas.closest(".chart-shell") : null;
    if (!eyeCanvas || !eyeShell || !bathCanvas || !bathShell) {
      throw new Error("lab chart canvases are missing");
    }
    state.eye = new LabEye(eyeCanvas, eyeShell, data);
    state.bath = new LabBath(bathCanvas, bathShell, data);

    const updateStageUI = () => {
      radios.forEach((radio) => {
        radio.checked = radio.value === state.stageId;
      });
      stageLabels.forEach((label) => {
        const active = label.dataset.stage === state.stageId;
        label.classList.toggle("is-active", active);
      });
      $$(".chart-legend__item").forEach((item) => {
        item.classList.toggle("is-active", item.dataset.stage === state.stageId);
      });
      if (serHere) serHere.style.color = stageColor(state.stageId);
    };

    const updateOffsetUI = () => {
      if (offsetOutput) offsetOutput.textContent = formatOffset(state.offset);
    };

    const updateReadout = () => {
      const stage = byId.get(state.stageId);
      if (!stage) return;
      const offsets = stage.bathtub.offsets;
      const step = offsets[1] - offsets[0];
      const index = Math.min(
        offsets.length - 1,
        Math.max(0, Math.round((state.offset - offsets[0]) / step))
      );
      const localSer = stage.bathtub.gaussian[index];
      if (serHere) serHere.textContent = formatSer(localSer);
      if (measuredSer) measuredSer.textContent = formatSer(stage.metrics.measured_ser);
      if (eyeHeight) eyeHeight.textContent = formatFixed(stage.metrics.eye_height, 2);
      if (eyeWidth) eyeWidth.textContent = `${formatFixed(stage.metrics.eye_width, 3)} UI`;
      if (range) {
        range.setAttribute("aria-valuetext", `${formatOffset(state.offset)}, Gaussian-fit SER ${formatSer(localSer)}`);
      }
      eyeCanvas.setAttribute(
        "aria-label",
        `PAM4 eye diagram for ${stage.label} at ${formatOffset(state.offset)} sampling offset.`
      );
      bathCanvas.setAttribute(
        "aria-label",
        `Timing bathtub of Gaussian-fit SER versus sampling offset for ${stageLabelList}; ${stage.label} is selected at ${formatOffset(state.offset)}. The dashed line is the ${formatTarget(stage.metrics.target_ser ?? targetSer)} target.`
      );
    };

    const selectStage = (stageId) => {
      if (!byId.has(stageId)) return;
      state.stageId = stageId;
      state.eye.setStage(stageId);
      state.bath.setStage(stageId);
      updateStageUI();
      updateReadout();
    };

    const setOffset = (offset) => {
      state.offset = Math.min(0.5, Math.max(-0.5, Number(offset)));
      if (range) range.value = String(state.offset);
      state.eye.setOffset(state.offset);
      state.bath.setOffset(state.offset);
      updateOffsetUI();
      updateReadout();
    };

    radios.forEach((radio) => {
      radio.addEventListener("change", () => {
        if (radio.checked) selectStage(radio.value);
      });
    });

    if (range) {
      range.addEventListener("input", () => setOffset(range.value));
    }

    if (centerButton) {
      centerButton.addEventListener("click", () => setOffset(0));
      centerButton.disabled = false;
    }

    if (range) range.value = "0";
    if (offsetOutput) offsetOutput.textContent = formatOffset(0);
    const evalCount = $("#eval-count");
    const widthTarget = $("#width-target");
    if (evalCount) evalCount.textContent = formatCount(data.scenario.eval_symbols);
    if (widthTarget) {
      widthTarget.textContent = formatTarget(data.stages[0].metrics.target_ser ?? 1e-12);
    }
    if (statusEl) {
      const traces = data.stages[0].traces.length;
      statusEl.textContent = `${formatCount(data.scenario.n_symbols)} symbols per stage, ${formatCount(data.scenario.eval_symbols)} held out. ${formatCount(traces)} traces per stage.`;
    }
    if (bench) bench.dataset.state = "ready";

    buildBathLegend(bathLegend, data);
    updateStageUI();
    updateOffsetUI();
    state.eye.setStage(state.stageId);
    state.bath.setStage(state.stageId);
    state.eye.setOffset(state.offset);
    state.bath.setOffset(state.offset);
    updateReadout();
  }

  async function initFieldMap() {
    const canvas = $("#field-map");
    const shell = canvas ? canvas.closest(".field__plot") : null;
    const readout = $("#field-readout");
    const tableHost = $("#field-table");
    if (!canvas || !shell) return;
    try {
      const response = await fetch("data/sweep_pam4.csv");
      if (!response.ok) {
        throw new Error(`HTTP ${response.status} while loading data/sweep_pam4.csv`);
      }
      const data = parseSweepCsv(await response.text());
      if (document.fonts && document.fonts.ready) {
        await document.fonts.ready;
      }
      new FieldMap(canvas, shell, data, readout, tableHost);
      shell.dataset.state = "ready";
    } catch (error) {
      console.error("SerDesLab: failed to load the sweep data.", error);
      shell.classList.add("is-error");
      shell.dataset.state = "error";
      if (readout) {
        readout.hidden = true;
        readout.textContent = "";
      }
      const details = $("#field-data");
      if (details) details.hidden = true;
    }
  }

  async function main() {
    initSky();
    setupCopy();
    initFieldMap();

    try {
      const response = await fetch("data/lab.json");
      if (!response.ok) {
        throw new Error(`HTTP ${response.status} while loading data/lab.json`);
      }
      const data = await response.json();
      if (document.fonts && document.fonts.ready) {
        await document.fonts.ready;
      }
      initLab(data);
    } catch (error) {
      console.error("SerDesLab: failed to load the lab data.", error);
      showLoadError();
    }
  }

  main();
})();
