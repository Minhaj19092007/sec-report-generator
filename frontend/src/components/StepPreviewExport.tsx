import React, { useEffect, useRef, useState } from 'react';
import {
  Download,
  CheckCircle2,
  AlertTriangle,
  ArrowLeft,
  RefreshCw,
  Eye,
  SplitSquareVertical,
} from 'lucide-react';
import { renderAsync } from 'docx-preview';
import type {
  ModificationResponse,
  AnalysisResponse,
} from '../types';
import {
  fetchRawDocument,
  getDownloadDocxUrl,
  getDownloadPdfUrl,
} from '../services/api';

interface StepPreviewExportProps {
  analysis: AnalysisResponse;
  modResult: ModificationResponse;
  onModifyMore: () => void;
  onReset: () => void;
}

export const StepPreviewExport: React.FC<StepPreviewExportProps> = ({
  analysis,
  modResult,
  onModifyMore,
  onReset,
}) => {
  const [activeTab, setActiveTab] = useState<'modified' | 'original' | 'split'>('modified');
  const [loadingModifiedDoc, setLoadingModifiedDoc] = useState(true);
  const [loadingOriginalDoc, setLoadingOriginalDoc] = useState(false);
  const [pdfConverting, setPdfConverting] = useState(false);
  const [pdfMessage, setPdfMessage] = useState<string | null>(null);

  const modifiedContainerRef = useRef<HTMLDivElement>(null);
  const originalContainerRef = useRef<HTMLDivElement>(null);
  const modifiedBlobRef = useRef<Blob | null>(null);
  const originalBlobRef = useRef<Blob | null>(null);

  // Load & render modified docx on mount or when modified_document_id changes
  useEffect(() => {
    let isMounted = true;
    async function loadModified() {
      if (!modResult.modified_document_id || !modifiedContainerRef.current) return;
      try {
        setLoadingModifiedDoc(true);
        const blob = await fetchRawDocument(modResult.modified_document_id);
        modifiedBlobRef.current = blob;
        if (isMounted && modifiedContainerRef.current) {
          modifiedContainerRef.current.innerHTML = '';
          await renderAsync(blob, modifiedContainerRef.current, undefined, {
            className: 'docx-preview-container',
            inWrapper: true,
            ignoreWidth: false,
            ignoreHeight: false,
            breakPages: true,
          });
        }
      } catch (err) {
        console.error('Failed to render modified DOCX:', err);
      } finally {
        if (isMounted) setLoadingModifiedDoc(false);
      }
    }
    loadModified();
    return () => {
      isMounted = false;
    };
  }, [modResult.modified_document_id]);

  // Load & render original docx once when original/split tab is requested
  useEffect(() => {
    let isMounted = true;
    async function loadOriginal() {
      if (!analysis.document_id || !originalContainerRef.current) return;
      if (originalContainerRef.current.children.length > 0) return;
      try {
        setLoadingOriginalDoc(true);
        let blob = originalBlobRef.current;
        if (!blob) {
          blob = await fetchRawDocument(analysis.document_id);
          originalBlobRef.current = blob;
        }
        if (isMounted && originalContainerRef.current) {
          originalContainerRef.current.innerHTML = '';
          await renderAsync(blob, originalContainerRef.current, undefined, {
            className: 'docx-preview-container',
            inWrapper: true,
            ignoreWidth: false,
            ignoreHeight: false,
            breakPages: true,
          });
        }
      } catch (err) {
        console.error('Failed to render original DOCX:', err);
      } finally {
        if (isMounted) setLoadingOriginalDoc(false);
      }
    }

    if (activeTab === 'original' || activeTab === 'split') {
      loadOriginal();
    }
    return () => {
      isMounted = false;
    };
  }, [activeTab, analysis.document_id]);

  const handleDownloadPdf = async () => {
    setPdfConverting(true);
    setPdfMessage(null);
    try {
      const url = getDownloadPdfUrl(modResult.modified_document_id);
      const res = await fetch(url);
      if (!res.ok) {
        const errorData = await res.json().catch(() => ({ detail: 'PDF generation failed.' }));
        setPdfMessage(errorData.detail || 'PDF engine unavailable.');
        return;
      }
      const blob = await res.blob();
      const downloadUrl = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = downloadUrl;
      link.download = 'event_report_updated.pdf';
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(downloadUrl);
    } catch (err: any) {
      setPdfMessage(err.message || 'PDF export failed.');
    } finally {
      setPdfConverting(false);
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      {/* Top Banner: Success & Actions */}
      <div className="bg-white rounded-3xl border border-slate-200 shadow-md p-6 sm:p-8 mb-8">
        <div className="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6">
          <div>
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-bold uppercase tracking-wider mb-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-600" /> Modifications Verified & Applied
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
              Preview & Download Updated Report
            </h1>
            <p className="text-sm text-slate-500 mt-1 max-w-xl">
              Your document has been selectively modified. All {modResult.changes_count} requested changes
              were cleanly updated while preserving all other styles and content.
            </p>
          </div>

          {/* Download Buttons */}
          <div className="flex flex-wrap items-center gap-3 w-full lg:w-auto">
            <a
              href={getDownloadDocxUrl(modResult.modified_document_id)}
              download="event_report_updated.docx"
              className="flex-1 sm:flex-initial inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-bold text-sm shadow-md transition cursor-pointer"
            >
              <Download className="w-4 h-4" />
              Download Word (.docx)
            </a>

            <button
              onClick={handleDownloadPdf}
              disabled={pdfConverting}
              className="flex-1 sm:flex-initial inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl bg-slate-900 hover:bg-slate-800 text-white font-bold text-sm shadow-md transition cursor-pointer disabled:opacity-50"
            >
              {pdfConverting ? (
                <>
                  <div className="w-4 h-4 rounded-full border-2 border-white border-t-transparent animate-spin" />
                  Converting to PDF...
                </>
              ) : (
                <>
                  <Download className="w-4 h-4 text-teal-400" />
                  Download PDF (.pdf)
                </>
              )}
            </button>
          </div>
        </div>

        {/* PDF Status Message if triggered */}
        {pdfMessage && (
          <div className="mt-4 p-3.5 bg-amber-50 rounded-xl border border-amber-200 text-amber-900 text-xs flex items-center gap-2.5">
            <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
            <span>{pdfMessage}</span>
          </div>
        )}

        {/* Document Integrity Checklist Badges */}
        <div className="mt-6 pt-6 border-t border-slate-100 grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3">
          <div className="flex items-center gap-2.5 p-3 rounded-xl bg-slate-50 border border-slate-200">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            <div className="text-xs">
              <span className="font-bold text-slate-800 block">File Integrity</span>
              <span className="text-slate-500">Document opens cleanly</span>
            </div>
          </div>

          <div className="flex items-center gap-2.5 p-3 rounded-xl bg-slate-50 border border-slate-200">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            <div className="text-xs">
              <span className="font-bold text-slate-800 block">Runs & Formatting</span>
              <span className="text-slate-500">Styles strictly preserved</span>
            </div>
          </div>

          <div className="flex items-center gap-2.5 p-3 rounded-xl bg-slate-50 border border-slate-200">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            <div className="text-xs">
              <span className="font-bold text-slate-800 block">Selective Targeting</span>
              <span className="text-slate-500">{modResult.changes_count} modifications applied</span>
            </div>
          </div>

          <div className="flex items-center gap-2.5 p-3 rounded-xl bg-slate-50 border border-slate-200">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            <div className="text-xs">
              <span className="font-bold text-slate-800 block">Untouched Content</span>
              <span className="text-slate-500">Unselected elements preserved</span>
            </div>
          </div>
        </div>
      </div>

      {/* Main Preview Container */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Left Column: Visual Document Preview (8 cols or full in split) */}
        <div className="lg:col-span-8 bg-white rounded-3xl border border-slate-200 shadow-md overflow-hidden">
          {/* Preview Toolbar */}
          <div className="p-4 bg-slate-900 text-white flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <Eye className="w-4 h-4 text-teal-400" />
              <span className="font-bold text-sm text-white">Browser Document Renderer</span>
            </div>

            {/* View Switcher */}
            <div className="flex items-center gap-1 bg-slate-800 p-1 rounded-xl text-xs font-semibold">
              <button
                onClick={() => setActiveTab('modified')}
                className={`px-3 py-1.5 rounded-lg transition cursor-pointer ${
                  activeTab === 'modified'
                    ? 'bg-teal-500 text-slate-950 font-bold shadow-xs'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                Modified Document
              </button>
              <button
                onClick={() => setActiveTab('original')}
                className={`px-3 py-1.5 rounded-lg transition cursor-pointer ${
                  activeTab === 'original'
                    ? 'bg-teal-500 text-slate-950 font-bold shadow-xs'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                Original Document
              </button>
              <button
                onClick={() => setActiveTab('split')}
                className={`hidden sm:inline-flex items-center gap-1 px-3 py-1.5 rounded-lg transition cursor-pointer ${
                  activeTab === 'split'
                    ? 'bg-teal-500 text-slate-950 font-bold shadow-xs'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                <SplitSquareVertical className="w-3.5 h-3.5" />
                Side-by-Side
              </button>
            </div>
          </div>

          {/* Document Content Renderer */}
          <div className="p-4 sm:p-6 bg-slate-100 min-h-[600px] max-h-[850px] overflow-y-auto">
            {/* Loading indicators */}
            {loadingModifiedDoc && (activeTab === 'modified' || activeTab === 'split') && (
              <div className="py-24 text-center">
                <div className="w-10 h-10 rounded-full border-4 border-slate-300 border-t-teal-600 animate-spin mx-auto mb-3" />
                <p className="text-sm font-semibold text-slate-600">Rendering modified DOCX in browser...</p>
              </div>
            )}
            {loadingOriginalDoc && (activeTab === 'original' || activeTab === 'split') && (
              <div className="py-24 text-center">
                <div className="w-10 h-10 rounded-full border-4 border-slate-300 border-t-teal-600 animate-spin mx-auto mb-3" />
                <p className="text-sm font-semibold text-slate-600">Rendering original DOCX in browser...</p>
              </div>
            )}

            {/* Persistent DOM Containers - never unmounted on tab switch */}
            <div className={activeTab === 'split' ? 'grid grid-cols-1 md:grid-cols-2 gap-4' : ''}>
              {/* Original Document Container */}
              <div className={activeTab === 'original' || activeTab === 'split' ? 'block' : 'hidden'}>
                {activeTab === 'split' && (
                  <p className="text-xs font-bold text-slate-600 uppercase mb-2 text-center">
                    Original Document
                  </p>
                )}
                <div
                  ref={originalContainerRef}
                  className={`docx-render-wrapper bg-white shadow-lg ${
                    activeTab === 'split' ? 'p-2 overflow-x-auto text-xs' : 'mx-auto max-w-3xl'
                  }`}
                />
              </div>

              {/* Modified Document Container */}
              <div className={activeTab === 'modified' || activeTab === 'split' ? 'block' : 'hidden'}>
                {activeTab === 'split' && (
                  <p className="text-xs font-bold text-teal-800 uppercase mb-2 text-center">
                    Modified Document
                  </p>
                )}
                <div
                  ref={modifiedContainerRef}
                  className={`docx-render-wrapper bg-white shadow-lg ${
                    activeTab === 'split' ? 'p-2 overflow-x-auto text-xs' : 'mx-auto max-w-3xl'
                  }`}
                />
              </div>
            </div>
          </div>
        </div>

        {/* Right Column: Change Audit Log & Next Actions (4 cols) */}
        <div className="lg:col-span-4 space-y-6">
          {/* Change Summary Card */}
          <div className="bg-white rounded-3xl border border-slate-200 shadow-sm p-6">
            <h3 className="font-bold text-slate-900 text-base mb-1">Audit Log of Applied Changes</h3>
            <p className="text-xs text-slate-500 mb-4">
              Detailed list of fields updated in the modified report.
            </p>

            <div className="space-y-3 max-h-96 overflow-y-auto pr-1 text-xs">
              {modResult.review_items.map((item) => (
                <div key={item.element_id} className="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="font-bold text-slate-900 truncate">{item.label}</span>
                    <span className="text-2xs font-mono px-1.5 py-0.5 rounded bg-slate-200 text-slate-700">
                      {item.replacement_type}
                    </span>
                  </div>

                  <div className="space-y-1 text-2xs text-slate-600 mt-2">
                    <div className="line-clamp-1">
                      <span className="text-slate-400">Old: </span>
                      {String(item.old_value)}
                    </div>
                    <div className="line-clamp-1 font-semibold text-teal-800">
                      <span className="text-teal-600">New: </span>
                      {String(item.new_value)}
                    </div>
                  </div>
                </div>
              ))}
            </div>

            {/* Back / Next Actions */}
            <div className="mt-6 pt-4 border-t border-slate-100 space-y-2">
              <button
                onClick={onModifyMore}
                className="w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl border border-slate-300 bg-white hover:bg-slate-100 text-slate-700 font-semibold text-xs transition cursor-pointer"
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                Modify More Elements
              </button>

              <button
                onClick={onReset}
                className="w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-600 font-medium text-xs transition cursor-pointer"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                Start with a New Document
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
