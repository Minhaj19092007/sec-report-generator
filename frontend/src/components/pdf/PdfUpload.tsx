import React, { useState, useRef } from 'react';
import { Upload, FileText, AlertCircle, Loader2 } from 'lucide-react';
import { uploadPdfDocument } from '../../services/pdfApi';
import type { PdfStructuralModel } from '../../types/pdfTypes';

interface PdfUploadProps {
  onUploadSuccess: (model: PdfStructuralModel) => void;
}

export const PdfUpload: React.FC<PdfUploadProps> = ({ onUploadSuccess }) => {
  const [isDragging, setIsDragging] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const processFile = async (file: File) => {
    setErrorMessage(null);

    // Explicit check for DOCX rejection to guide user
    if (file.name.toLowerCase().endsWith('.docx') || file.name.toLowerCase().endsWith('.doc')) {
      setErrorMessage(
        'DOCX files cannot be processed in PDF Automation mode. Please switch to the Universal Platform or Report Mode tabs above to process Word documents.'
      );
      return;
    }

    if (!file.name.toLowerCase().endsWith('.pdf') && file.type !== 'application/pdf') {
      setErrorMessage('Please upload a valid PDF document (.pdf).');
      return;
    }

    try {
      setIsLoading(true);
      const model = await uploadPdfDocument(file);
      onUploadSuccess(model);
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to upload and analyze PDF.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      processFile(e.dataTransfer.files[0]);
    }
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => {
    setIsDragging(false);
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      processFile(e.target.files[0]);
    }
  };

  return (
    <div className="max-w-4xl mx-auto py-12 px-4 sm:px-6">
      <div className="text-center mb-8">
        <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-indigo-50 text-indigo-600 mb-4 shadow-sm border border-indigo-100">
          <FileText className="w-8 h-8" />
        </div>
        <h1 className="text-3xl font-bold text-gray-900 tracking-tight">
          Universal PDF Automation
        </h1>
        <p className="mt-2 text-base text-gray-600 max-w-xl mx-auto">
          Upload any PDF document for isolated structural analysis, visual page management, 
          AI-assisted operations, metadata sanitization, and verified version control.
        </p>
      </div>

      <div
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onClick={() => !isLoading && fileInputRef.current?.click()}
        className={`relative border-2 border-dashed rounded-2xl p-12 text-center cursor-pointer transition-all duration-200 ${
          isDragging
            ? 'border-indigo-500 bg-indigo-50/50 scale-[1.01]'
            : 'border-gray-300 hover:border-indigo-400 bg-white hover:bg-gray-50/50'
        } ${isLoading ? 'pointer-events-none opacity-70' : 'shadow-sm'}`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,application/pdf"
          onChange={handleFileChange}
          className="hidden"
          disabled={isLoading}
        />

        <div className="flex flex-col items-center justify-center space-y-4">
          <div className="w-14 h-14 rounded-full bg-indigo-50 flex items-center justify-center text-indigo-600">
            {isLoading ? (
              <Loader2 className="w-7 h-7 animate-spin" />
            ) : (
              <Upload className="w-7 h-7" />
            )}
          </div>

          <div>
            <p className="text-lg font-semibold text-gray-800">
              {isLoading ? 'Analyzing PDF structure...' : 'Click to upload or drag & drop PDF'}
            </p>
            <p className="text-sm text-gray-500 mt-1">
              Supports standard and complex PDF documents up to 50MB
            </p>
          </div>

          <div className="flex items-center space-x-2 text-xs text-gray-400 bg-gray-100/80 px-3 py-1.5 rounded-full">
            <span>Isolated Sandbox</span>
            <span>•</span>
            <span>Preserves Original Binary</span>
            <span>•</span>
            <span>Undo / Redo Protected</span>
          </div>
        </div>
      </div>

      {errorMessage && (
        <div className="mt-6 p-4 rounded-xl bg-red-50 border border-red-200 flex items-start space-x-3 text-red-700 animate-fadeIn">
          <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5 text-red-500" />
          <div className="text-sm">
            <p className="font-semibold">Upload Error</p>
            <p className="mt-0.5">{errorMessage}</p>
          </div>
        </div>
      )}
    </div>
  );
};
