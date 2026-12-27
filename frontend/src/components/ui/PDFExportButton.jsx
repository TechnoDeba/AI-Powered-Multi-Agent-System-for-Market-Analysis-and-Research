import React, { useState } from 'react';
import { FileDown, Loader2 } from 'lucide-react';
import { generatePDFReport } from '../../utils/pdfReportGenerator';

export default function PDFExportButton({
  buildReport,
  disabled = false,
  label = 'Export PDF',
  className = '',
  onSuccess = null,
  onError = null,
  showInlineStatus = true,
}) {
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  const handleExport = async () => {
    if (disabled || exporting) return;
    setExporting(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const payload = typeof buildReport === 'function' ? await buildReport() : buildReport;
      if (!payload) {
        const msg = 'No data available to export.';
        setError(msg);
        if (typeof onError === 'function') onError(new Error(msg));
        return;
      }
      const result = await generatePDFReport(payload);
      const kb = Math.max(1, Math.round((result?.byteLength || 0) / 1024));
      const okText = `Downloaded ${result?.filename || 'report.pdf'} (${result?.pageCount || 1} pages, ${kb} KB)`;
      setSuccessMsg(okText);
      if (typeof onSuccess === 'function') onSuccess(result, okText);
    } catch (err) {
      const msg = err?.message || 'PDF export failed.';
      setError(msg);
      if (typeof onError === 'function') onError(err);
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="inline-flex flex-col items-end gap-1">
      <button
        type="button"
        onClick={handleExport}
        disabled={disabled || exporting}
        className={`btn-secondary text-xs px-3 py-1.5 text-blue-700 hover:text-blue-800 ${className}`}
        title={disabled ? 'Data not yet loaded' : 'Download PDF report'}
      >
        {exporting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileDown className="h-3.5 w-3.5" />}
        <span>{exporting ? 'Generating PDF...' : label}</span>
      </button>
      {showInlineStatus && error && (
        <span className="text-[11px] font-medium text-red-700 bg-red-50 border border-red-200 rounded px-2 py-0.5" role="alert">
          {error}
        </span>
      )}
      {showInlineStatus && !error && successMsg && (
        <span className="text-[11px] font-medium text-teal-800 bg-teal-50 border border-teal-200 rounded px-2 py-0.5" role="status">
          {successMsg}
        </span>
      )}
    </div>
  );
}
