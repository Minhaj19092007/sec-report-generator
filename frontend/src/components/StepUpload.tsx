import React, { useState, useRef } from 'react';
import {
  UploadCloud,
  FileCheck,
  AlertCircle,
  Sparkles,
  FileText,
  FileSpreadsheet,
  Image as ImageIcon,
  CheckCircle2,
  ArrowRight,
} from 'lucide-react';
import { uploadDocument, loadSampleDocument } from '../services/api';
import type { AnalysisResponse } from '../types';

interface StepUploadProps {
  onAnalysisComplete: (analysis: AnalysisResponse) => void;
}

export const StepUpload: React.FC<StepUploadProps> = ({ onAnalysisComplete }) => {
  const [isDragging, setIsDragging] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [loadingStep, setLoadingStep] = useState<string>('');
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = async (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      const file = e.dataTransfer.files[0];
      await processSelectedFile(file);
    }
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      const file = e.target.files[0];
      await processSelectedFile(file);
    }
  };

  const processSelectedFile = async (file: File) => {
    setError(null);

    // Client-side quick check
    const ext = file.name.split('.').pop()?.toLowerCase();
    if (ext !== 'docx' && ext !== 'pdf') {
      setError(`Unsupported format ".${ext}". Please upload a Word (.docx) or PDF document.`);
      return;
    }

    if (file.size > 50 * 1024 * 1024) {
      setError('File size exceeds the 50MB limit.');
      return;
    }

    try {
      setIsLoading(true);
      setLoadingStep('Uploading document securely...');
      await new Promise((r) => setTimeout(r, 400));
      setLoadingStep('Analyzing structure, headings, tables & logos...');
      
      const analysis = await uploadDocument(file);
      setLoadingStep('Completing element categorization...');
      await new Promise((r) => setTimeout(r, 300));
      onAnalysisComplete(analysis);
    } catch (err: any) {
      setError(err.message || 'Failed to analyze document.');
    } finally {
      setIsLoading(false);
      setLoadingStep('');
    }
  };

  const handleLoadSample = async () => {
    setError(null);
    try {
      setIsLoading(true);
      setLoadingStep('Loading official Saveetha SEC sample report...');
      await new Promise((r) => setTimeout(r, 400));
      setLoadingStep('Extracting cover logos, event details & 7 annexures...');
      
      const analysis = await loadSampleDocument();
      setLoadingStep('Analysis ready!');
      await new Promise((r) => setTimeout(r, 300));
      onAnalysisComplete(analysis);
    } catch (err: any) {
      setError(err.message || 'Failed to load sample document.');
    } finally {
      setIsLoading(false);
      setLoadingStep('');
    }
  };

  return (
    <div className="max-w-4xl mx-auto px-4 py-8 sm:py-12">
      {/* Intro Header */}
      <div className="text-center mb-8">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-teal-50 border border-teal-200 text-teal-800 text-xs font-semibold uppercase tracking-wider mb-3">
          <Sparkles className="w-3.5 h-3.5 text-teal-600" /> Saveetha Engineering College Report Studio
        </div>
        <h1 className="text-3xl sm:text-4xl font-extrabold text-slate-900 tracking-tight">
          Upload & Analyze Event Report
        </h1>
        <p className="mt-3 text-base text-slate-600 max-w-2xl mx-auto">
          Upload your event report in DOCX or PDF format. The system automatically detects cover branding,
          event metadata, participant registries, feedback tables, and annexures for selective modification.
        </p>
      </div>

      {/* Error Alert */}
      {error && (
        <div className="mb-6 p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 flex items-start gap-3 shadow-sm animate-fadeIn">
          <AlertCircle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
          <div className="flex-1 text-sm">
            <p className="font-semibold">Unable to process document</p>
            <p className="mt-0.5 text-rose-700">{error}</p>
          </div>
        </div>
      )}

      {/* Main Drag-and-Drop Area */}
      <div
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={() => !isLoading && fileInputRef.current?.click()}
        className={`relative border-2 border-dashed rounded-3xl p-8 sm:p-12 text-center transition-all cursor-pointer bg-white ${
          isDragging
            ? 'border-teal-500 bg-teal-50/50 scale-[1.01] shadow-lg ring-4 ring-teal-100'
            : 'border-slate-300 hover:border-teal-400 hover:shadow-md'
        } ${isLoading ? 'pointer-events-none opacity-85' : ''}`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".docx,.pdf"
          className="hidden"
          onChange={handleFileChange}
        />

        {isLoading ? (
          <div className="py-8 flex flex-col items-center justify-center">
            <div className="relative w-16 h-16 mb-4">
              <div className="w-16 h-16 rounded-full border-4 border-slate-100 border-t-teal-600 animate-spin" />
              <FileCheck className="w-6 h-6 text-teal-600 absolute inset-0 m-auto animate-pulse" />
            </div>
            <h3 className="text-lg font-bold text-slate-900">{loadingStep || 'Processing document...'}</h3>
            <p className="text-sm text-slate-500 mt-1 max-w-sm">
              Deep parsing runs, table structures, relationships, and embedded graphics.
            </p>
            <div className="w-64 bg-slate-100 h-2 rounded-full overflow-hidden mt-4">
              <div className="h-full bg-teal-500 rounded-full animate-pulse w-3/4" />
            </div>
          </div>
        ) : (
          <div className="flex flex-col items-center">
            <div className="w-20 h-20 rounded-2xl bg-teal-50 border border-teal-100 text-teal-600 flex items-center justify-center mb-4 shadow-sm group-hover:scale-105 transition-transform">
              <UploadCloud className="w-10 h-10" />
            </div>
            <h3 className="text-lg sm:text-xl font-bold text-slate-900">
              Drag and drop your event report here
            </h3>
            <p className="text-sm text-slate-500 mt-1.5">
              Supports <strong className="text-slate-700">Word (.docx)</strong> and{' '}
              <strong className="text-slate-700">PDF (.pdf)</strong> up to 50MB
            </p>

            <div className="mt-6">
              <button
                type="button"
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-slate-900 text-white font-medium text-sm hover:bg-slate-800 transition shadow-sm hover:shadow cursor-pointer"
              >
                <FileText className="w-4 h-4 text-teal-400" />
                Browse Files
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Quick Test Card with Official Sample */}
      <div className="mt-6 bg-gradient-to-r from-teal-900/5 via-teal-900/10 to-teal-900/5 border border-teal-200/80 rounded-2xl p-5 flex flex-col sm:flex-row items-center justify-between gap-4 shadow-xs">
        <div className="flex items-center gap-3.5 text-left">
          <div className="w-12 h-12 rounded-xl bg-teal-600 text-white flex items-center justify-center shrink-0 shadow-sm">
            <Sparkles className="w-6 h-6" />
          </div>
          <div>
            <h4 className="font-bold text-slate-900 text-sm sm:text-base">
              Try with Official Sample Document
            </h4>
            <p className="text-xs text-slate-600 mt-0.5">
              "Idea to Complete Electronics Product Development Lifecycle report.docx" (Saveetha SEC)
            </p>
          </div>
        </div>
        <button
          onClick={handleLoadSample}
          disabled={isLoading}
          className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-sm font-semibold transition-all shadow-sm shrink-0 cursor-pointer disabled:opacity-50"
        >
          <span>Load Sample Report</span>
          <ArrowRight className="w-4 h-4" />
        </button>
      </div>

      {/* Feature Pillars */}
      <div className="mt-12 grid grid-cols-1 md:grid-cols-3 gap-5">
        <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
          <div className="w-9 h-9 rounded-lg bg-indigo-50 border border-indigo-100 text-indigo-600 flex items-center justify-center mb-3">
            <ImageIcon className="w-5 h-5" />
          </div>
          <h4 className="font-bold text-slate-900 text-sm">Logo & Photo Targeting</h4>
          <p className="text-xs text-slate-500 mt-1 leading-relaxed">
            Detects cover banners, institution logos, brochures, and individual event photos with aspect-ratio preservation.
          </p>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
          <div className="w-9 h-9 rounded-lg bg-emerald-50 border border-emerald-100 text-emerald-600 flex items-center justify-center mb-3">
            <FileSpreadsheet className="w-5 h-5" />
          </div>
          <h4 className="font-bold text-slate-900 text-sm">Participant & Feedback Tables</h4>
          <p className="text-xs text-slate-500 mt-1 leading-relaxed">
            Full row editing, additions, deletions, and CSV bulk import while preserving register numbers as strings.
          </p>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-xs">
          <div className="w-9 h-9 rounded-lg bg-teal-50 border border-teal-100 text-teal-600 flex items-center justify-center mb-3">
            <CheckCircle2 className="w-5 h-5" />
          </div>
          <h4 className="font-bold text-slate-900 text-sm">Format Preservation</h4>
          <p className="text-xs text-slate-500 mt-1 leading-relaxed">
            Only modifies selected elements in place. Unselected paragraphs, styles, and alignments remain strictly intact.
          </p>
        </div>
      </div>
    </div>
  );
};
