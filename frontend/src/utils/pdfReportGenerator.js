/**
 * Shared SAI ANALYSIS PDF Report Generator
 * Dynamically loads jsPDF + jspdf-autotable on demand.
 * Supports branding, metadata, multi-page wrapped text, KPI tables,
 * multi-page data tables with repeating headers, embedded SVG chart images,
 * source attributions, warnings/limitations, and consistent page numbers.
 * Never fabricates missing values.
 */

function isChartSvg(svgEl) {
  if (!svgEl || svgEl.tagName?.toLowerCase() !== 'svg') return false;
  if (svgEl.classList?.contains('lucide')) return false;
  const rect = svgEl.getBoundingClientRect?.();
  if (!rect || rect.width < 150 || rect.height < 80) return false;
  return true;
}

export async function svgToPngDataUrl(svgEl, targetWidth = 960) {
  if (!svgEl || typeof window === 'undefined' || typeof document === 'undefined') return null;
  try {
    const rect = svgEl.getBoundingClientRect?.();
    const viewBox = svgEl.getAttribute('viewBox');
    let srcW = 0;
    let srcH = 0;
    if (viewBox) {
      const parts = viewBox.split(/[\s,]+/).map(Number);
      if (parts.length === 4 && parts[2] > 0 && parts[3] > 0) {
        srcW = parts[2];
        srcH = parts[3];
      }
    }
    if ((srcW < 120 || srcH < 60) && rect && rect.width >= 120 && rect.height >= 60) {
      srcW = Math.round(rect.width);
      srcH = Math.round(rect.height);
    }
    // Reject tiny UI icons instead of upscaling 24x24 / 48x48 placeholders
    if (srcW < 120 || srcH < 60) {
      return null;
    }

    const clone = svgEl.cloneNode(true);
    if (!viewBox) {
      clone.setAttribute('viewBox', `0 0 ${srcW} ${srcH}`);
    }
    clone.setAttribute('width', String(srcW));
    clone.setAttribute('height', String(srcH));
    if (!clone.style.fontFamily) {
      clone.style.fontFamily = 'Inter, system-ui, -apple-system, sans-serif';
    }
    const xml = new XMLSerializer().serializeToString(clone);
    const svgBlob = new Blob([xml], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(svgBlob);

    const scale = Math.max(2, Math.min(3, Math.max(targetWidth, 1100) / srcW));
    const outW = Math.round(srcW * scale);
    const outH = Math.round(srcH * scale);

    const dataUrl = await new Promise((resolve) => {
      const img = new Image();
      img.onload = () => {
        const canvas = document.createElement('canvas');
        canvas.width = outW;
        canvas.height = outH;
        const ctx = canvas.getContext('2d');
        if (!ctx) {
          URL.revokeObjectURL(url);
          resolve(null);
          return;
        }
        ctx.fillStyle = '#ffffff';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
        URL.revokeObjectURL(url);
        resolve(canvas.toDataURL('image/png'));
      };
      img.onerror = () => {
        URL.revokeObjectURL(url);
        resolve(null);
      };
      img.src = url;
    });
    return dataUrl;
  } catch {
    return null;
  }
}

/**
 * Renders a crisp high-resolution Canvas 2D grouped bar chart PNG for tabular
 * financial data (e.g. Fundamental Analysis historical & peer charts).
 */
export function renderBarChartDataUrl({
  title = '',
  labels = [],
  series = [],
  width = 1100,
  height = 400,
} = {}) {
  if (typeof document === 'undefined' || !labels.length || !series.length) return null;
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;

  ctx.fillStyle = '#ffffff';
  ctx.fillRect(0, 0, width, height);

  const pad = { top: 64, right: 28, bottom: 52, left: 72 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  if (title) {
    ctx.fillStyle = '#0f172a';
    ctx.font = 'bold 18px Inter, system-ui, sans-serif';
    ctx.fillText(title, pad.left, 28);
  }

  // Legend
  let legX = pad.left;
  ctx.font = '600 13px Inter, system-ui, sans-serif';
  for (const s of series) {
    ctx.fillStyle = s.color || '#2563eb';
    ctx.fillRect(legX, 40, 12, 12);
    ctx.fillStyle = '#334155';
    ctx.fillText(s.name || '', legX + 18, 51);
    legX += ctx.measureText(s.name || '').width + 40;
  }

  const allVals = series.flatMap((s) => (s.values || []).map((v) => (Number.isFinite(Number(v)) ? Number(v) : 0)));
  const maxVal = Math.max(...allVals, 1);
  const minVal = Math.min(...allVals, 0);
  const range = Math.max(maxVal - minVal, 1e-6);

  // Gridlines & Y ticks
  const steps = 4;
  ctx.font = '12px Inter, system-ui, sans-serif';
  ctx.textAlign = 'right';
  for (let i = 0; i <= steps; i++) {
    const val = minVal + (range * i) / steps;
    const y = pad.top + plotH - ((val - minVal) / range) * plotH;
    ctx.strokeStyle = '#e2e8f0';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(width - pad.right, y);
    ctx.stroke();

    ctx.fillStyle = '#475569';
    const absV = Math.abs(val);
    const fmt =
      absV >= 1e9 ? `${(val / 1e9).toFixed(1)}B`
      : absV >= 1e6 ? `${(val / 1e6).toFixed(1)}M`
      : absV >= 1e3 ? `${(val / 1e3).toFixed(1)}K`
      : val.toFixed(1);
    ctx.fillText(fmt, pad.left - 10, y + 4);
  }

  const zeroY = pad.top + plotH - ((0 - minVal) / range) * plotH;
  ctx.strokeStyle = '#94a3b8';
  ctx.beginPath();
  ctx.moveTo(pad.left, zeroY);
  ctx.lineTo(width - pad.right, zeroY);
  ctx.stroke();

  const groupW = plotW / labels.length;
  const barGap = 4;
  const maxBarsW = Math.min(groupW * 0.72, series.length * 42);
  const barW = Math.max(8, (maxBarsW - barGap * (series.length - 1)) / series.length);

  ctx.textAlign = 'center';
  labels.forEach((lbl, i) => {
    const groupCenter = pad.left + groupW * (i + 0.5);
    const startX = groupCenter - (series.length * barW + (series.length - 1) * barGap) / 2;

    series.forEach((s, sIdx) => {
      const raw = s.values?.[i];
      if (raw === null || raw === undefined || Number.isNaN(Number(raw))) return;
      const v = Number(raw);
      const valY = pad.top + plotH - ((v - minVal) / range) * plotH;
      const barTop = Math.min(valY, zeroY);
      const barH = Math.max(2, Math.abs(zeroY - valY));
      const bx = startX + sIdx * (barW + barGap);
      ctx.fillStyle = s.color || '#2563eb';
      ctx.fillRect(bx, barTop, barW, barH);
    });

    ctx.fillStyle = '#334155';
    ctx.font = '600 12px Inter, system-ui, sans-serif';
    ctx.fillText(String(lbl).slice(0, 12), groupCenter, height - 20);
  });

  return canvas.toDataURL('image/jpeg', 0.92);
}

/**
 * Renders a high-resolution Canvas 2D line / multi-line / area chart PNG.
 */
export function renderLineChartDataUrl({
  title = '',
  subtitle = '',
  labels = [],
  series = [],
  referenceLines = [],
  fillArea = false,
  yFormatter = null,
  width = 1120,
  height = 380,
} = {}) {
  if (typeof document === 'undefined' || !labels.length || !series.length) return null;
  const numericVals = series.flatMap((s) =>
    (s.values || []).filter((v) => v !== null && v !== undefined && Number.isFinite(Number(v))).map(Number)
  );
  if (numericVals.length < 2) return null;

  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;

  ctx.fillStyle = '#ffffff';
  ctx.fillRect(0, 0, width, height);

  const pad = { top: subtitle ? 76 : 60, right: 28, bottom: 48, left: 78 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  if (title) {
    ctx.fillStyle = '#0f172a';
    ctx.font = 'bold 17px Inter, system-ui, sans-serif';
    ctx.fillText(title, pad.left, 26);
  }
  if (subtitle) {
    ctx.fillStyle = '#64748b';
    ctx.font = '12px Inter, system-ui, sans-serif';
    ctx.fillText(subtitle, pad.left, 44);
  }

  let legX = pad.left;
  const legY = subtitle ? 58 : 42;
  ctx.font = '600 12px Inter, system-ui, sans-serif';
  for (const s of series) {
    ctx.fillStyle = s.color || '#2563eb';
    ctx.fillRect(legX, legY - 9, 14, 4);
    ctx.fillStyle = '#334155';
    ctx.fillText(s.name || '', legX + 20, legY);
    legX += ctx.measureText(s.name || '').width + 38;
  }

  const refVals = (referenceLines || []).map((r) => Number(r.value)).filter(Number.isFinite);
  const rawMin = Math.min(...numericVals, ...refVals);
  const rawMax = Math.max(...numericVals, ...refVals);
  const span = Math.max(rawMax - rawMin, 1e-6);
  const minVal = rawMin - span * 0.06;
  const maxVal = rawMax + span * 0.06;
  const range = Math.max(maxVal - minVal, 1e-6);

  const fmtTick =
    typeof yFormatter === 'function'
      ? yFormatter
      : (v) => (Math.abs(v) >= 1000 ? v.toFixed(0) : Math.abs(v) >= 10 ? v.toFixed(1) : v.toFixed(2));

  // Horizontal gridlines + Y labels
  const ySteps = 4;
  ctx.font = '11px Inter, system-ui, sans-serif';
  ctx.textAlign = 'right';
  for (let i = 0; i <= ySteps; i++) {
    const val = minVal + (range * i) / ySteps;
    const y = pad.top + plotH - ((val - minVal) / range) * plotH;
    ctx.strokeStyle = '#e2e8f0';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(width - pad.right, y);
    ctx.stroke();

    ctx.fillStyle = '#475569';
    ctx.fillText(String(fmtTick(val)), pad.left - 10, y + 4);
  }

  // Reference lines (e.g., RSI 70/30 or 0% baseline)
  for (const ref of referenceLines || []) {
    const rv = Number(ref.value);
    if (!Number.isFinite(rv)) continue;
    const ry = pad.top + plotH - ((rv - minVal) / range) * plotH;
    ctx.save();
    ctx.setLineDash([5, 4]);
    ctx.strokeStyle = ref.color || '#94a3b8';
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.moveTo(pad.left, ry);
    ctx.lineTo(width - pad.right, ry);
    ctx.stroke();
    ctx.restore();
    if (ref.label) {
      ctx.fillStyle = ref.color || '#64748b';
      ctx.font = '600 10px Inter, system-ui, sans-serif';
      ctx.textAlign = 'right';
      ctx.fillText(ref.label, width - pad.right - 4, ry - 4);
    }
  }

  const xFor = (i) => pad.left + (labels.length === 1 ? plotW / 2 : (i / (labels.length - 1)) * plotW);
  const yFor = (v) => pad.top + plotH - ((v - minVal) / range) * plotH;

  // Draw series
  series.forEach((s, idx) => {
    const pts = [];
    (s.values || []).forEach((raw, i) => {
      if (raw === null || raw === undefined || !Number.isFinite(Number(raw))) return;
      pts.push({ x: xFor(i), y: yFor(Number(raw)) });
    });
    if (pts.length < 2) return;

    if (fillArea && idx === 0) {
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(pts[0].x, pad.top + plotH);
      pts.forEach((p) => ctx.lineTo(p.x, p.y));
      ctx.lineTo(pts[pts.length - 1].x, pad.top + plotH);
      ctx.closePath();
      ctx.fillStyle = s.fillColor || 'rgba(37, 99, 235, 0.10)';
      ctx.fill();
      ctx.restore();
    }

    ctx.beginPath();
    pts.forEach((p, pIdx) => {
      if (pIdx === 0) ctx.moveTo(p.x, p.y);
      else ctx.lineTo(p.x, p.y);
    });
    ctx.strokeStyle = s.color || '#2563eb';
    ctx.lineWidth = s.lineWidth || 2.2;
    ctx.stroke();
  });

  // Spaced X-axis date ticks (max 6)
  const tickCount = Math.min(6, labels.length);
  ctx.fillStyle = '#475569';
  ctx.font = '11px Inter, system-ui, sans-serif';
  ctx.textAlign = 'center';
  for (let t = 0; t < tickCount; t++) {
    const idx = tickCount === 1 ? 0 : Math.round((t * (labels.length - 1)) / (tickCount - 1));
    ctx.fillText(String(labels[idx]).slice(0, 10), xFor(idx), height - 16);
  }

  return canvas.toDataURL('image/jpeg', 0.92);
}

/**
 * Renders MACD (12, 26, 9) lines + histogram bars in a high-res PNG.
 */
export function renderDualPanelMacdDataUrl({
  title = 'MACD (12, 26, 9) Momentum Indicator',
  subtitle = 'MACD Line, Signal Line, and Histogram computed from persisted closing prices',
  labels = [],
  macd = [],
  signal = [],
  histogram = [],
  width = 1120,
  height = 360,
} = {}) {
  if (typeof document === 'undefined' || labels.length < 35) return null;
  const allVals = [...macd, ...signal, ...histogram].filter((v) => v !== null && Number.isFinite(Number(v))).map(Number);
  if (allVals.length < 5) return null;

  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;

  ctx.fillStyle = '#ffffff';
  ctx.fillRect(0, 0, width, height);

  const pad = { top: 76, right: 28, bottom: 46, left: 74 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  ctx.fillStyle = '#0f172a';
  ctx.font = 'bold 17px Inter, system-ui, sans-serif';
  ctx.fillText(title, pad.left, 26);
  ctx.fillStyle = '#64748b';
  ctx.font = '12px Inter, system-ui, sans-serif';
  ctx.fillText(subtitle, pad.left, 44);

  const legItems = [
    { name: 'MACD (12,26)', color: '#2563eb' },
    { name: 'Signal (9)', color: '#d97706' },
    { name: 'Histogram (+ / -)', color: '#0d9488' },
  ];
  let lx = pad.left;
  ctx.font = '600 12px Inter, system-ui, sans-serif';
  for (const li of legItems) {
    ctx.fillStyle = li.color;
    ctx.fillRect(lx, 51, 12, 10);
    ctx.fillStyle = '#334155';
    ctx.fillText(li.name, lx + 18, 60);
    lx += ctx.measureText(li.name).width + 38;
  }

  const maxAbs = Math.max(...allVals.map(Math.abs), 0.1) * 1.12;
  const yFor = (v) => pad.top + plotH / 2 - (v / maxAbs) * (plotH / 2);
  const zeroY = yFor(0);

  // Zero line & grid
  for (const v of [-maxAbs, -maxAbs / 2, 0, maxAbs / 2, maxAbs]) {
    const y = yFor(v);
    ctx.strokeStyle = v === 0 ? '#94a3b8' : '#e2e8f0';
    ctx.lineWidth = v === 0 ? 1.2 : 1;
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(width - pad.right, y);
    ctx.stroke();
    ctx.fillStyle = '#475569';
    ctx.font = '11px Inter, system-ui, sans-serif';
    ctx.textAlign = 'right';
    ctx.fillText(v.toFixed(2), pad.left - 10, y + 4);
  }

  const xFor = (i) => pad.left + (i / (labels.length - 1)) * plotW;
  const barW = Math.max(1.5, (plotW / labels.length) * 0.65);

  histogram.forEach((h, i) => {
    if (h === null || !Number.isFinite(Number(h))) return;
    const hv = Number(h);
    const yv = yFor(hv);
    ctx.fillStyle = hv >= 0 ? 'rgba(13, 148, 136, 0.55)' : 'rgba(220, 38, 38, 0.55)';
    ctx.fillRect(xFor(i) - barW / 2, Math.min(yv, zeroY), barW, Math.max(1, Math.abs(yv - zeroY)));
  });

  const drawSeries = (arr, color) => {
    ctx.beginPath();
    let started = false;
    arr.forEach((v, i) => {
      if (v === null || !Number.isFinite(Number(v))) return;
      const x = xFor(i);
      const y = yFor(Number(v));
      if (!started) {
        ctx.moveTo(x, y);
        started = true;
      } else {
        ctx.lineTo(x, y);
      }
    });
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.stroke();
  };
  drawSeries(macd, '#2563eb');
  drawSeries(signal, '#d97706');

  const tickCount = Math.min(6, labels.length);
  ctx.fillStyle = '#475569';
  ctx.font = '11px Inter, system-ui, sans-serif';
  ctx.textAlign = 'center';
  for (let t = 0; t < tickCount; t++) {
    const idx = Math.round((t * (labels.length - 1)) / (tickCount - 1));
    ctx.fillText(String(labels[idx]).slice(0, 10), xFor(idx), height - 16);
  }

  return canvas.toDataURL('image/jpeg', 0.92);
}

/**
 * Renders Composite Risk Score bar gauge + 6-pillar breakdown chart PNG.
 */
export function renderRiskGaugeAndPillarsDataUrl({
  score = null,
  classification = '',
  pillars = [],
  width = 1120,
  height = 360,
} = {}) {
  if (typeof document === 'undefined' || (score === null && !pillars.length)) return null;
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;

  ctx.fillStyle = '#ffffff';
  ctx.fillRect(0, 0, width, height);

  ctx.fillStyle = '#0f172a';
  ctx.font = 'bold 17px Inter, system-ui, sans-serif';
  ctx.fillText('Composite Risk Score & Six-Pillar Breakdown', 40, 28);
  ctx.fillStyle = '#64748b';
  ctx.font = '12px Inter, system-ui, sans-serif';
  ctx.fillText('Deterministic historical risk scoring (0 = Very Low Risk, 100 = Very High Risk)', 40, 46);

  // Top Gauge Strip
  if (score !== null && Number.isFinite(Number(score))) {
    const s = Math.max(0, Math.min(100, Number(score)));
    const gx = 40;
    const gy = 72;
    const gw = width - 80;
    const gh = 22;
    const bands = [
      { w: 0.2, color: '#14b8a6', label: '0–20 Very Low' },
      { w: 0.2, color: '#22c55e', label: '20–40 Low' },
      { w: 0.2, color: '#eab308', label: '40–60 Moderate' },
      { w: 0.2, color: '#f97316', label: '60–80 High' },
      { w: 0.2, color: '#ef4444', label: '80–100 Very High' },
    ];
    let cx = gx;
    ctx.font = '11px Inter, system-ui, sans-serif';
    bands.forEach((b) => {
      const bw = gw * b.w;
      ctx.fillStyle = b.color;
      ctx.fillRect(cx, gy, bw - 2, gh);
      ctx.fillStyle = '#475569';
      ctx.textAlign = 'center';
      ctx.fillText(b.label, cx + bw / 2, gy + gh + 16);
      cx += bw;
    });

    const mx = gx + (s / 100) * gw;
    ctx.fillStyle = '#0f172a';
    ctx.fillRect(mx - 2, gy - 6, 4, gh + 12);
    ctx.font = 'bold 14px Inter, system-ui, sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText(`Overall Score: ${s.toFixed(1)} / 100 (${classification || 'Classified'})`, gx, gy + gh + 40);
  }

  // Pillar horizontal bars
  const validPillars = (pillars || []).filter((p) => p.raw_score !== null && p.raw_score !== undefined);
  const startY = 158;
  const rowH = Math.min(30, Math.floor((height - startY - 20) / Math.max(validPillars.length, 1)));
  const barX = 320;
  const maxBarW = width - barX - 130;

  validPillars.forEach((p, idx) => {
    const ry = startY + idx * rowH;
    const val = Math.max(0, Math.min(100, Number(p.raw_score)));
    ctx.fillStyle = '#1e293b';
    ctx.font = '600 12px Inter, system-ui, sans-serif';
    ctx.textAlign = 'left';
    const wt = p.applied_weight_pct !== null && p.applied_weight_pct !== undefined ? ` (${p.applied_weight_pct}%)` : '';
    ctx.fillText(`${p.pillar_name}${wt}`.slice(0, 38), 40, ry + 14);

    ctx.fillStyle = '#e2e8f0';
    ctx.fillRect(barX, ry + 3, maxBarW, 14);

    ctx.fillStyle = val <= 20 ? '#14b8a6' : val <= 40 ? '#22c55e' : val <= 60 ? '#eab308' : val <= 80 ? '#f97316' : '#ef4444';
    ctx.fillRect(barX, ry + 3, (val / 100) * maxBarW, 14);

    ctx.fillStyle = '#0f172a';
    ctx.font = 'bold 12px Inter, system-ui, sans-serif';
    ctx.fillText(`${val.toFixed(1)}/100`, barX + maxBarW + 14, ry + 14);
  });

  return canvas.toDataURL('image/jpeg', 0.92);
}

export function flattenObjectToRows(obj, prefix = '') {
  if (!obj || typeof obj !== 'object') return [];
  const rows = [];
  for (const [rawKey, val] of Object.entries(obj)) {
    if (val === null || val === undefined) continue;
    const label = prefix ? `${prefix} • ${rawKey.replace(/_/g, ' ').toUpperCase()}` : rawKey.replace(/_/g, ' ').toUpperCase();
    if (Array.isArray(val)) {
      if (val.length > 0 && typeof val[0] !== 'object') {
        rows.push([label, val.join(', ')]);
      }
      continue;
    }
    if (typeof val === 'object') {
      if ('formatted' in val || 'value' in val) {
        const display = val.formatted ?? (val.value !== null && val.value !== undefined ? String(val.value) : 'Unavailable');
        const status = val.status ? ` (${val.status})` : '';
        rows.push([label, `${display}${status}`]);
      } else {
        rows.push(...flattenObjectToRows(val, rawKey.replace(/_/g, ' ').toUpperCase()));
      }
    } else {
      rows.push([label, String(val)]);
    }
  }
  return rows;
}

export async function collectChartsFromSelectors(selectors = []) {
  if (typeof document === 'undefined' || !Array.isArray(selectors)) return [];
  const results = [];
  const seenEls = new Set();
  for (const item of selectors) {
    const sel = typeof item === 'string' ? item : item?.selector;
    const baseTitle = typeof item === 'string' ? 'Chart Visualization' : item?.title || 'Chart Visualization';
    const all = typeof item === 'object' && Boolean(item?.all);
    if (!sel) continue;
    const matched = Array.from(document.querySelectorAll(sel)).filter((el) => isChartSvg(el) && !seenEls.has(el));
    const els = all ? matched.slice(0, 8) : matched.slice(0, 1);
    for (let idx = 0; idx < els.length; idx++) {
      const svgEl = els[idx];
      seenEls.add(svgEl);
      const dataUrl = await svgToPngDataUrl(svgEl);
      if (!dataUrl) continue;
      const nearbyHeading = svgEl
        .closest('.neu-card, .glass-card, section, [class*="rounded-"]')
        ?.querySelector('h2, h3, h4')
        ?.innerText?.trim();
      const chartTitle =
        els.length > 1
          ? nearbyHeading || `${baseTitle} (${idx + 1})`
          : baseTitle;
      results.push({ title: chartTitle, dataUrl });
    }
  }
  return results;
}

export function sanitizePdfFilename(rawName) {
  const base = String(rawName || 'SAI_ANALYSIS_Report.pdf')
    .trim()
    .replace(/\.pdf$/i, '')
    .replace(/[^A-Za-z0-9._-]+/g, '_')
    .replace(/_+/g, '_')
    .replace(/^[._]+|[._]+$/g, '')
    .slice(0, 120);
  return `${base || 'SAI_ANALYSIS_Report'}.pdf`;
}

export function validatePdfBuffer(bufferLike, expectedPages = 1) {
  if (!expectedPages || expectedPages < 1) {
    throw new Error('Generated PDF has zero pages.');
  }
  const bytes = bufferLike instanceof Uint8Array ? bufferLike : new Uint8Array(bufferLike || []);
  if (bytes.byteLength < 100) {
    throw new Error(`Generated PDF is empty or truncated (${bytes.byteLength} bytes).`);
  }
  if (
    bytes[0] !== 0x25 ||
    bytes[1] !== 0x50 ||
    bytes[2] !== 0x44 ||
    bytes[3] !== 0x46 ||
    bytes[4] !== 0x2d
  ) {
    throw new Error('Generated PDF failed integrity check: missing %PDF- header.');
  }
  const tailStart = Math.max(0, bytes.byteLength - 256);
  let tailStr = '';
  for (let i = tailStart; i < bytes.byteLength; i++) {
    tailStr += String.fromCharCode(bytes[i]);
  }
  if (!tailStr.includes('%%EOF')) {
    throw new Error('Generated PDF failed integrity check: missing %%EOF trailer.');
  }
  return bytes;
}

function triggerPdfBlobDownload(bytes, filename) {
  if (typeof window === 'undefined' || typeof document === 'undefined') {
    return null;
  }
  const blob = new Blob([bytes], { type: 'application/pdf' });
  if (!blob || blob.size === 0 || blob.size !== bytes.byteLength) {
    throw new Error('Failed to create a valid application/pdf Blob.');
  }
  const blobUrl = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = blobUrl;
  link.download = filename;
  link.rel = 'noopener';
  link.style.display = 'none';
  document.body.appendChild(link);
  try {
    link.click();
  } finally {
    if (link.parentNode) {
      link.parentNode.removeChild(link);
    }
    setTimeout(() => {
      try {
        URL.revokeObjectURL(blobUrl);
      } catch {
        // Ignore cleanup error
      }
    }, 60000);
  }
  return blob;
}

let _cachedNotoFonts = null;

function arrayBufferToBase64(buffer) {
  const bytes = new Uint8Array(buffer);
  const chunkSize = 0x8000;
  let binary = '';
  for (let i = 0; i < bytes.length; i += chunkSize) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
  }
  return btoa(binary);
}

async function loadUnicodeFonts() {
  if (typeof window === 'undefined' || typeof fetch !== 'function') return null;
  if (_cachedNotoFonts) return _cachedNotoFonts;
  try {
    const [regRes, boldRes] = await Promise.all([
      fetch('/fonts/NotoSans-Regular.ttf'),
      fetch('/fonts/NotoSans-Bold.ttf'),
    ]);
    if (!regRes.ok || !boldRes.ok) return null;
    const [regBuf, boldBuf] = await Promise.all([regRes.arrayBuffer(), boldRes.arrayBuffer()]);
    _cachedNotoFonts = {
      regular: arrayBufferToBase64(regBuf),
      bold: arrayBufferToBase64(boldBuf),
    };
    return _cachedNotoFonts;
  } catch {
    return null;
  }
}

export async function generatePDFReport({
  title = 'SAI ANALYSIS Report',
  subtitle = '',
  sectionName = '',
  reportType = '',
  taskId = null,
  ticker = '',
  companyName = '',
  exchange = '',
  period = '',
  dataSource = '',
  includeCoverPage = false,
  selectedSectionsCount = null,
  executiveSummary = '',
  executiveOverview = null,
  kpis = [],
  sections = [],
  charts = [],
  chartSelectors = [],
  sources = [],
  warnings = [],
  limitations = '',
  filename,
  save = true,
}) {
  const [{ jsPDF }, { default: autoTable }] = await Promise.all([
    import('jspdf'),
    import('jspdf-autotable'),
  ]);

  const doc = new jsPDF({ orientation: 'portrait', unit: 'pt', format: 'a4' });
  let pdfFont = 'helvetica';
  const unicodeFonts = await loadUnicodeFonts();
  if (unicodeFonts) {
    try {
      doc.addFileToVFS('NotoSans-Regular.ttf', unicodeFonts.regular);
      doc.addFont('NotoSans-Regular.ttf', 'NotoSans', 'normal');
      doc.addFileToVFS('NotoSans-Bold.ttf', unicodeFonts.bold);
      doc.addFont('NotoSans-Bold.ttf', 'NotoSans', 'bold');
      pdfFont = 'NotoSans';
      doc.setFont('NotoSans', 'normal');
    } catch {
      pdfFont = 'helvetica';
    }
  }
  const pageWidth = doc.internal.pageSize.getWidth();

  const attachUrlLinks = {
    didParseCell: (data) => {
      if (data.section === 'body') {
        const rawText = String(data.cell.raw || '').trim();
        if (rawText.startsWith('http://') || rawText.startsWith('https://')) {
          data.cell.styles.textColor = [37, 99, 235];
        }
      }
    },
    didDrawCell: (data) => {
      if (data.section === 'body') {
        const rawText = String(data.cell.raw || '').trim();
        if (rawText.startsWith('http://') || rawText.startsWith('https://')) {
          doc.link(data.cell.x, data.cell.y, data.cell.width, data.cell.height, { url: rawText });
        }
      }
    },
  };
  const pageHeight = doc.internal.pageSize.getHeight();
  const margin = 40;
  const contentWidth = pageWidth - margin * 2;
  const generatedAt = new Date().toLocaleString();
  const topResetY = includeCoverPage ? 56 : 48;

  const ensureSpace = (needed = 68) => {
    if (y + needed > pageHeight - 54) {
      doc.addPage();
      y = topResetY;
    }
  };

  const drawWrappedText = (text, fontSize = 9.5, color = [51, 65, 85], lineHeight = 13.5) => {
    doc.setFont(pdfFont, 'normal');
    doc.setFontSize(fontSize);
    doc.setTextColor(...color);
    const lines = doc.splitTextToSize(String(text), contentWidth);
    for (const line of lines) {
      ensureSpace(lineHeight + 8);
      doc.text(line, margin, y);
      y += lineHeight;
    }
    y += 8;
  };

  const drawSectionHeading = (headingText, minFollowSpace = 72) => {
    ensureSpace(minFollowSpace);
    doc.setFillColor(37, 99, 235);
    doc.rect(margin, y - 10, 3.5, 14, 'F');
    doc.setTextColor(15, 23, 42);
    doc.setFontSize(12);
    doc.setFont(pdfFont, 'bold');
    const headingLines = doc.splitTextToSize(String(headingText), contentWidth - 12);
    headingLines.forEach((hl) => {
      doc.text(hl, margin + 10, y);
      y += 15;
    });
    y += 2;
  };

  let y = 98;

  if (includeCoverPage) {
    // ── Dedicated Executive Cover Page (Page 1) ──
    doc.setFillColor(15, 23, 42);
    doc.rect(0, 0, pageWidth, 168, 'F');
    doc.setFillColor(37, 99, 235);
    doc.rect(0, 168, pageWidth, 5, 'F');

    doc.setTextColor(96, 165, 250);
    doc.setFont(pdfFont, 'bold');
    doc.setFontSize(10.5);
    doc.text('SAI ANALYSIS  |  MULTI-AGENT EQUITY RESEARCH PLATFORM', margin, 42);

    doc.setTextColor(255, 255, 255);
    doc.setFontSize(21);
    const titleLines = doc.splitTextToSize(String(reportType || title), contentWidth);
    titleLines.slice(0, 2).forEach((tl, idx) => {
      doc.text(tl, margin, 78 + idx * 26);
    });

    doc.setTextColor(203, 213, 225);
    doc.setFont(pdfFont, 'normal');
    doc.setFontSize(10);
    doc.text(
      String(subtitle || 'Evidence-Backed Financial Research & Quantitative Market Intelligence').slice(0, 95),
      margin,
      142
    );

    // Company & Ticker Hero Card
    y = 204;
    doc.setFillColor(248, 250, 252);
    doc.setDrawColor(203, 213, 225);
    doc.roundedRect(margin, y, contentWidth, 96, 6, 6, 'FD');

    doc.setTextColor(71, 85, 105);
    doc.setFont(pdfFont, 'bold');
    doc.setFontSize(9);
    doc.text('SUBJECT EQUITY', margin + 18, y + 24);

    doc.setTextColor(15, 23, 42);
    doc.setFontSize(18);
    const companyLines = doc.splitTextToSize(String(companyName || ticker || 'N/A'), contentWidth - 150);
    companyLines.slice(0, 2).forEach((cl, idx) => {
      doc.text(cl, margin + 18, y + 48 + idx * 21);
    });

    if (ticker) {
      doc.setFillColor(37, 99, 235);
      doc.roundedRect(pageWidth - margin - 122, y + 26, 104, 34, 4, 4, 'F');
      doc.setTextColor(255, 255, 255);
      doc.setFont(pdfFont, 'bold');
      doc.setFontSize(13);
      doc.text(String(ticker).slice(0, 12), pageWidth - margin - 70, y + 48, { align: 'center' });
    }

    y += 120;
    autoTable(doc, {
      startY: y,
      head: [['Report Specification', 'Value']],
      body: [
        ['Report Type', String(reportType || title)],
        ['Company Name', String(companyName || ticker || 'N/A')],
        ['Stock Ticker', String(ticker || 'N/A')],
        ['Market / Exchange', String(exchange || 'N/A')],
        ['Research Period', String(period || 'N/A')],
        ['Task Reference', taskId !== null && taskId !== undefined ? `Task #${taskId}` : 'N/A'],
        ['Report Generation Date', generatedAt],
        ['Data Sources', String(dataSource || 'Persisted Multi-Agent Evidence')],
        ...(selectedSectionsCount !== null
          ? [['Included Report Sections', `${selectedSectionsCount} of 9 Sections Selected`]]
          : []),
      ],
      margin: { left: margin, right: margin, bottom: 52 },
      rowPageBreak: 'avoid',
      styles: { font: pdfFont, fontSize: 9.5, cellPadding: 6.5, textColor: [30, 41, 59] },
      columnStyles: {
        0: { cellWidth: 185, fontStyle: 'bold', textColor: [71, 85, 105] },
        1: { cellWidth: contentWidth - 185 },
      },
      headStyles: { font: pdfFont, fillColor: [30, 41, 59], textColor: [255, 255, 255] },
      alternateRowStyles: { fillColor: [248, 250, 252] },
      ...attachUrlLinks,
    });

    // Evidence Separation & Disclaimer Card at bottom of cover page
    const boxY = Math.max(doc.lastAutoTable.finalY + 22, pageHeight - 165);
    doc.setFillColor(241, 245, 249);
    doc.setDrawColor(203, 213, 225);
    doc.roundedRect(margin, boxY, contentWidth, 104, 5, 5, 'FD');
    doc.setTextColor(15, 23, 42);
    doc.setFont(pdfFont, 'bold');
    doc.setFontSize(9.5);
    doc.text('Evidence Standards & Financial Research Disclaimer', margin + 14, boxY + 20);
    doc.setFont(pdfFont, 'normal');
    doc.setFontSize(8.2);
    doc.setTextColor(71, 85, 105);
    const noticeLines = doc.splitTextToSize(
      'This report strictly separates directly observed Factual Data, deterministic Calculated Metrics, and synthesized AI-Generated Interpretations. Unavailable data is disclosed explicitly without fabrication. Charts are rendered directly from persisted historical series. Provided strictly for research and educational purposes; does not constitute investment advice.',
      contentWidth - 28
    );
    noticeLines.forEach((nl, idx) => {
      doc.text(nl, margin + 14, boxY + 38 + idx * 12);
    });

    doc.addPage();
    y = topResetY;
  } else {
    // ── Compact Standard Header Band (Legacy callers) ──
    doc.setFillColor(15, 23, 42);
    doc.rect(0, 0, pageWidth, 80, 'F');
    doc.setTextColor(96, 165, 250);
    doc.setFontSize(9.5);
    doc.setFont(pdfFont, 'bold');
    doc.text('SAI ANALYSIS  |  MULTI-AGENT STOCK RESEARCH ANALYST', margin, 24);

    doc.setTextColor(255, 255, 255);
    doc.setFontSize(15);
    doc.text(String(title).slice(0, 78), margin, 46);

    const metaParts = [
      ticker && `Ticker: ${ticker}`,
      companyName && companyName !== ticker ? companyName : '',
      exchange && `Exchange: ${exchange}`,
      period && `Period: ${period}`,
      sectionName || subtitle,
    ].filter(Boolean);
    if (metaParts.length > 0) {
      doc.setTextColor(203, 213, 225);
      doc.setFontSize(8.5);
      doc.setFont(pdfFont, 'normal');
      doc.text(metaParts.join('  •  ').slice(0, 105), margin, 65);
    }

    y = 98;
    doc.setTextColor(71, 85, 105);
    doc.setFontSize(8.5);
    const sourceLabel = dataSource ? `  |  Data Source: ${dataSource}` : '';
    doc.text(`Generated: ${generatedAt}${sourceLabel}`, margin, y);
    y += 18;
  }

  // ── Executive Overview (Redesigned Mode or Standard Executive Summary) ──
  if (executiveOverview) {
    drawSectionHeading('Executive Overview', 90);
    if (executiveOverview.summary) {
      drawWrappedText(executiveOverview.summary, 9.5, [30, 41, 59]);
    }
    if (Array.isArray(executiveOverview.importantFindings) && executiveOverview.importantFindings.length > 0) {
      autoTable(doc, {
        startY: y,
        head: [['Important Finding', 'Detail']],
        body: executiveOverview.importantFindings.map((f) => [String(f.label || ''), String(f.value || '')]),
        margin: { left: margin, right: margin, top: topResetY, bottom: 52 },
        rowPageBreak: 'avoid',
        showHead: 'everyPage',
        styles: { font: pdfFont, fontSize: 8.5, cellPadding: 4.5, overflow: 'linebreak' },
        columnStyles: { 0: { cellWidth: 160, fontStyle: 'bold' }, 1: { cellWidth: contentWidth - 160 } },
        headStyles: { font: pdfFont, fillColor: [30, 41, 59], textColor: [255, 255, 255] },
        alternateRowStyles: { fillColor: [248, 250, 252] },
      });
      y = doc.lastAutoTable.finalY + 14;
    }
    if (
      (executiveOverview.positives && executiveOverview.positives.length > 0) ||
      (executiveOverview.negatives && executiveOverview.negatives.length > 0)
    ) {
      const posList = executiveOverview.positives || [];
      const negList = executiveOverview.negatives || [];
      const maxLen = Math.max(posList.length, negList.length);
      const signalRows = [];
      for (let i = 0; i < maxLen; i++) {
        signalRows.push([posList[i] || '—', negList[i] || '—']);
      }
      ensureSpace(64);
      autoTable(doc, {
        startY: y,
        head: [['Positive Signals', 'Negative Signals & Risks']],
        body: signalRows,
        margin: { left: margin, right: margin, top: topResetY, bottom: 52 },
        rowPageBreak: 'avoid',
        showHead: 'everyPage',
        styles: { font: pdfFont, fontSize: 8.5, cellPadding: 5, overflow: 'linebreak' },
        columnStyles: {
          0: { cellWidth: contentWidth / 2 },
          1: { cellWidth: contentWidth / 2 },
        },
        headStyles: { font: pdfFont, fillColor: [15, 23, 42], textColor: [255, 255, 255] },
        alternateRowStyles: { fillColor: [248, 250, 252] },
      });
      y = doc.lastAutoTable.finalY + 18;
    }
  } else if (executiveSummary) {
    drawSectionHeading('Executive Summary', 60);
    drawWrappedText(executiveSummary);
  }

  // Key Metrics Table
  if (Array.isArray(kpis) && kpis.length > 0) {
    drawSectionHeading('Key Metrics & Snapshot', 74);
    autoTable(doc, {
      startY: y,
      head: [['Metric', 'Value']],
      body: kpis.map((k) => [
        String(k.label ?? ''),
        k.value === null || k.value === undefined || k.value === '' ? 'Unavailable' : String(k.value),
      ]),
      margin: { left: margin, right: margin, top: topResetY, bottom: 52 },
      rowPageBreak: 'avoid',
      showHead: 'everyPage',
      styles: { font: pdfFont, fontSize: 8.5, cellPadding: 4.5, overflow: 'linebreak' },
      headStyles: { font: pdfFont, fillColor: [30, 41, 59], textColor: [255, 255, 255] },
      alternateRowStyles: { fillColor: [248, 250, 252] },
      ...attachUrlLinks,
    });
    y = doc.lastAutoTable.finalY + 18;
  }

  const drawChartImage = (ch) => {
    if (!ch?.dataUrl) return;
    let drawWidth = contentWidth;
    let drawHeight = 175;
    try {
      const props = doc.getImageProperties(ch.dataUrl);
      if (!props?.width || !props?.height || props.width < 120 || props.height < 60) {
        return;
      }
      const aspect = props.height / props.width;
      const maxH = 195;
      drawHeight = Math.round(drawWidth * aspect);
      if (drawHeight > maxH) {
        drawHeight = maxH;
        drawWidth = Math.round(drawHeight / aspect);
      }
    } catch {
      return;
    }
    const drawX = margin + Math.max(0, (contentWidth - drawWidth) / 2);
    // Keep chart title and image together on the same page
    ensureSpace(drawHeight + 36);
    doc.setTextColor(15, 23, 42);
    doc.setFontSize(10);
    doc.setFont(pdfFont, 'bold');
    doc.text(String(ch.title || 'Chart Visualization'), margin, y);
    y += 10;
    try {
      doc.setDrawColor(226, 232, 240);
      doc.rect(drawX - 1, y - 1, drawWidth + 2, drawHeight + 2);
      const imgFormat = String(ch.dataUrl).startsWith('data:image/jpeg') ? 'JPEG' : 'PNG';
      doc.addImage(ch.dataUrl, imgFormat, drawX, y, drawWidth, drawHeight);
      y += drawHeight + 12;
    } catch {
      // Skip malformed image rather than corrupting PDF output stream
    }
  };

  // Top-level Embedded Charts (explicit dataUrls + DOM SVG selectors)
  const domCharts = chartSelectors.length > 0 ? await collectChartsFromSelectors(chartSelectors) : [];
  const allCharts = [...(Array.isArray(charts) ? charts : []), ...domCharts].filter((c) => c?.dataUrl);
  for (const ch of allCharts) {
    drawChartImage(ch);
  }

  // Section-specific blocks, tables & section-attached charts
  for (const sec of sections) {
    if (!sec) continue;
    drawSectionHeading(sec.heading || 'Analysis Section', 86);
    if (sec.text) {
      drawWrappedText(sec.text);
    }
    if (Array.isArray(sec.columns) && Array.isArray(sec.rows) && sec.rows.length > 0) {
      ensureSpace(64);
      autoTable(doc, {
        startY: y,
        head: [sec.columns],
        body: sec.rows.map((r) =>
          r.map((c) => (c === null || c === undefined || c === '' ? 'Unavailable' : String(c)))
        ),
        margin: { left: margin, right: margin, top: topResetY, bottom: 52 },
        rowPageBreak: 'avoid',
        showHead: 'everyPage',
        styles: { font: pdfFont, fontSize: 8.5, cellPadding: 4.5, overflow: 'linebreak' },
        ...(sec.columnStyles ? { columnStyles: sec.columnStyles } : {}),
        headStyles: { font: pdfFont, fillColor: [30, 41, 59], textColor: [255, 255, 255] },
        alternateRowStyles: { fillColor: [248, 250, 252] },
        ...attachUrlLinks,
      });
      y = doc.lastAutoTable.finalY + 10;
    } else if (sec.emptyNote) {
      drawWrappedText(sec.emptyNote, 8.5, [100, 116, 139], 11.5);
    }
    if (Array.isArray(sec.charts) && sec.charts.length > 0) {
      for (const sch of sec.charts) {
        drawChartImage(sch);
      }
    }
    y += 4;
  }

  // Sources Table
  if (Array.isArray(sources) && sources.length > 0) {
    drawSectionHeading('Data Sources & References', 74);
    autoTable(doc, {
      startY: y,
      head: [['Title / Source', 'Organization', 'Published', 'URL']],
      body: sources.map((s) => [
        String(s.title || s.source || 'Source'),
        String(s.organization || s.source || 'N/A'),
        String(s.published_at || s.date || 'Unavailable'),
        String(s.url || 'Unavailable'),
      ]),
      margin: { left: margin, right: margin, top: topResetY, bottom: 52 },
      rowPageBreak: 'avoid',
      showHead: 'everyPage',
      styles: { font: pdfFont, fontSize: 8.5, cellPadding: 4.5, overflow: 'linebreak' },
      columnStyles: {
        0: { cellWidth: 165, overflow: 'linebreak' },
        1: { cellWidth: 95, overflow: 'linebreak' },
        2: { cellWidth: 85, overflow: 'linebreak' },
        3: { cellWidth: 170, overflow: 'anywhere' },
      },
      headStyles: { font: pdfFont, fillColor: [30, 41, 59], textColor: [255, 255, 255] },
      alternateRowStyles: { fillColor: [248, 250, 252] },
      ...attachUrlLinks,
    });
    y = doc.lastAutoTable.finalY + 16;
  }

  // Warnings, Limitations & Financial Disclaimer
  // Avoid creating a near-empty final page when selective 9-section mode already rendered Cover + Limitations/Final Overview
  const allWarnings = [...(Array.isArray(warnings) ? warnings : []), limitations].filter(Boolean);
  const hasSelectiveLimitationsOrFinal =
    includeCoverPage &&
    sections.some((s) => String(s?.heading || '').startsWith('8. ') || String(s?.heading || '').startsWith('9. '));
  if (!hasSelectiveLimitationsOrFinal && (!includeCoverPage || allWarnings.length > 0)) {
    drawSectionHeading('Limitations & Financial Disclaimer', 68);
    if (allWarnings.length > 0) {
      for (const w of allWarnings) {
        drawWrappedText(`• ${w}`, 8.5, [146, 64, 14], 11.5);
      }
    }
    drawWrappedText(
      'Disclaimer: Generated by SAI ANALYSIS for informational and research purposes only. Figures reflect retrieved market/regulatory data at the generation timestamp and do not constitute investment advice.',
      8,
      [100, 116, 139],
      10.5
    );
  } else if (hasSelectiveLimitationsOrFinal) {
    ensureSpace(26);
    drawWrappedText(
      'Disclaimer: Generated by SAI ANALYSIS for informational and research purposes only; does not constitute investment advice.',
      8,
      [100, 116, 139],
      10.5
    );
  }

  // Consistent running headers & footers with page numbers
  const totalPages = doc.getNumberOfPages();
  for (let i = 1; i <= totalPages; i++) {
    doc.setPage(i);
    if (includeCoverPage && i > 1) {
      doc.setFont(pdfFont, 'bold');
      doc.setFontSize(8);
      doc.setTextColor(71, 85, 105);
      doc.text(
        `SAI ANALYSIS  |  ${ticker || companyName || 'EQUITY RESEARCH'}  •  ${String(reportType || title).slice(0, 44)}`,
        margin,
        28
      );
      doc.setDrawColor(203, 213, 225);
      doc.line(margin, 36, pageWidth - margin, 36);
    }
    if (!(includeCoverPage && i === 1)) {
      doc.setDrawColor(203, 213, 225);
      doc.line(margin, pageHeight - 32, pageWidth - margin, pageHeight - 32);
      doc.setFont(pdfFont, 'normal');
      doc.setFontSize(8);
      doc.setTextColor(100, 116, 139);
      doc.text(`SAI ANALYSIS • ${(reportType || title).slice(0, 42)} • ${generatedAt}`, margin, pageHeight - 18);
      doc.text(`Page ${i} of ${totalPages}`, pageWidth - margin - 52, pageHeight - 18);
    }
  }

  const safeTicker = (ticker || 'MARKET').replace(/[^A-Za-z0-9_-]/g, '_');
  const safeSlug = String(title)
    .replace(/[^A-Za-z0-9]+/g, '_')
    .replace(/^_|_$/g, '')
    .slice(0, 45);
  const outName = sanitizePdfFilename(filename || `SAI_ANALYSIS_${safeTicker}_${safeSlug}.pdf`);

  const rawBuffer = doc.output('arraybuffer');
  const bytes = validatePdfBuffer(rawBuffer, totalPages);
  const pdfBlob =
    typeof Blob !== 'undefined' ? new Blob([bytes], { type: 'application/pdf' }) : null;

  if (save) {
    triggerPdfBlobDownload(bytes, outName);
  }

  return {
    filename: outName,
    pageCount: totalPages,
    byteLength: bytes.byteLength,
    blob: pdfBlob,
    hasValidHeader: true,
  };
}
