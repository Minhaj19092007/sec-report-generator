import React, { useState, useRef } from 'react';
import {
  UploadCloud,
  AlertCircle,
  Sparkles,
  Layers,
  Table,
  Image as ImageIcon,
  Link2,
} from 'lucide-react';
import { uploadUniversalDocument } from '../../services/api';
import type { DocumentStructuralModel } from '../../types';

interface UniversalUploadProps {
  onUploadSuccess: (model: DocumentStructuralModel) => void;
}

export const UniversalUpload: React.FC<UniversalUploadProps> = ({
  onUploadSuccess,
}) => {
  const [isDragging, setIsDragging] = useState<boolean>(false);
  const [isLoading, setIsLoading] = useState<boolean>(false);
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
      await processSelectedFile(e.dataTransfer.files[0]);
    }
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      await processSelectedFile(e.target.files[0]);
    }
  };

  const processSelectedFile = async (file: File) => {
    setError(null);
    const ext = file.name.split('.').pop()?.toLowerCase();
    if (ext !== 'docx') {
      setError(`Unsupported format ".${ext}". Please upload a Microsoft Word (.docx) document.`);
      return;
    }

    if (file.size > 50 * 1024 * 1024) {
      setError('File size exceeds the 50MB limit.');
      return;
    }

    try {
      setIsLoading(true);
      setLoadingStep('Uploading document securely to isolated session...');
      await new Promise((r) => setTimeout(r, 400));
      setLoadingStep('Deep structural analysis: discovering headings, tables, media & links...');

      const model = await uploadUniversalDocument(file);
      setLoadingStep('Building structural document model...');
      await new Promise((r) => setTimeout(r, 300));
      onUploadSuccess(model);
    } catch (err: any) {
      setError(err.message || 'Failed to analyze document.');
    } finally {
      setIsLoading(false);
      setLoadingStep('');
    }
  };

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <div className="text-center space-y-2">
        <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-purple-50 text-purple-700 text-xs font-bold border border-purple-100">
          <Sparkles className="w-3.5 h-3.5" />
          Universal AI Document Automation
        </div>
        <h2 className="text-2xl font-extrabold text-gray-900 tracking-tight">
          Upload Any Word Document
        </h2>
        <p className="text-xs sm:text-sm text-gray-500 max-w-md mx-auto">
          Analyze document structure, execute natural-language editing instructions, automate table row filtering, and replace media with zero loss.
        </p>
      </div>

      <div
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
        className={`border-2 border-dashed rounded-3xl p-8 sm:p-12 text-center cursor-pointer transition-all ${
          isDragging
            ? 'border-purple-500 bg-purple-50/50 scale-[1.01]'
            : 'border-gray-300 hover:border-purple-400 bg-white hover:bg-gray-50/50'
        } shadow-sm`}
      >
        <input
          type="file"
          ref={fileInputRef}
          onChange={handleFileChange}
          accept=".docx,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
          className="hidden"
          disabled={isLoading}
        />

        <div className="flex flex-col items-center justify-center space-y-4">
          <div className="w-16 h-16 rounded-2xl bg-purple-50 text-purple-600 flex items-center justify-center border border-purple-100 shadow-inner">
            {isLoading ? (
              <div className="w-8 h-8 border-3 border-purple-600 border-t-transparent rounded-full animate-spin" />
            ) : (
              <UploadCloud className="w-8 h-8" />
            )}
          </div>

          <div className="space-y-1">
            <h3 className="text-base font-bold text-gray-800">
              {isLoading ? 'Processing Document...' : 'Click to upload or drag & drop'}
            </h3>
            <p className="text-xs text-gray-400">
              Supports Microsoft Word (.docx) documents up to 50MB
            </p>
          </div>

          {isLoading && (
            <div className="text-xs font-semibold text-purple-700 bg-purple-50 px-3.5 py-1.5 rounded-full border border-purple-100 flex items-center gap-2 animate-pulse">
              <Sparkles className="w-3.5 h-3.5" />
              {loadingStep}
            </div>
          )}
        </div>
      </div>

      {error && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-2xl text-xs text-red-700 flex items-start gap-3">
          <AlertCircle className="w-4 h-4 text-red-600 shrink-0 mt-0.5" />
          <div>
            <div className="font-bold">Upload Error</div>
            <div>{error}</div>
          </div>
        </div>
      )}

      {/* Feature Capabilities Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
        <div className="p-3 bg-white rounded-xl border border-gray-200 shadow-2xs space-y-1">
          <Layers className="w-4 h-4 text-purple-600 mx-auto" />
          <div className="text-xs font-bold text-gray-800">Deep Structural Model</div>
          <div className="text-[10px] text-gray-400">Stable element IDs for all blocks</div>
        </div>

        <div className="p-3 bg-white rounded-xl border border-gray-200 shadow-2xs space-y-1">
          <Table className="w-4 h-4 text-blue-600 mx-auto" />
          <div className="text-xs font-bold text-gray-800">Table Automation</div>
          <div className="text-[10px] text-gray-400">Filter, sort, replace & deduplicate</div>
        </div>

        <div className="p-3 bg-white rounded-xl border border-gray-200 shadow-2xs space-y-1">
          <ImageIcon className="w-4 h-4 text-emerald-600 mx-auto" />
          <div className="text-xs font-bold text-gray-800">Image Isolation</div>
          <div className="text-[10px] text-gray-400">Preserves layout and aspect ratio</div>
        </div>

        <div className="p-3 bg-white rounded-xl border border-gray-200 shadow-2xs space-y-1">
          <Link2 className="w-4 h-4 text-amber-600 mx-auto" />
          <div className="text-xs font-bold text-gray-800">Hyperlink Integrity</div>
          <div className="text-[10px] text-gray-400">Edit targets without losing text</div>
        </div>
      </div>
    </div>
  );
};
