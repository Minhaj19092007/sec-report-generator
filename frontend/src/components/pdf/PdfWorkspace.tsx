import React, { useState } from 'react';
import {
  FileText,
  Undo2,
  Redo2,
  Download,
  LayoutGrid,
  Sparkles,
  ShieldCheck,
  Eye,
  Columns2,
  X,
} from 'lucide-react';
import { undoPdf, redoPdf, getPdfDownloadUrl } from '../../services/pdfApi';
import type { PdfStructuralModel } from '../../types/pdfTypes';

import { PdfPageManager } from './PdfPageManager';
import { PdfCommands } from './PdfCommands';
import { PdfMetadataManager } from './PdfMetadataManager';
import { PdfViewer } from './PdfViewer';

interface PdfWorkspaceProps {
  model: PdfStructuralModel;
  onModelUpdated: (updatedModel: PdfStructuralModel) => void;
  onReset: () => void;
}

type TabType = 'pages' | 'commands' | 'metadata' | 'preview';

export const PdfWorkspace: React.FC<PdfWorkspaceProps> = ({
  model,
  onModelUpdated,
  onReset,
}) => {
  const [activeTab, setActiveTab] = useState<TabType>('pages');
  const [isSplitView, setIsSplitView] = useState<boolean>(true);
  const [isUndoRedoLoading, setIsUndoRedoLoading] = useState(false);

  const handleUndo = async () => {
    if (!model.can_undo || isUndoRedoLoading) return;
    try {
      setIsUndoRedoLoading(true);
      const updated = await undoPdf(model.session_id);
      onModelUpdated(updated);
    } catch (err) {
      console.error('Undo failed:', err);
    } finally {
      setIsUndoRedoLoading(false);
    }
  };

  const handleRedo = async () => {
    if (!model.can_redo || isUndoRedoLoading) return;
    try {
      setIsUndoRedoLoading(true);
      const updated = await redoPdf(model.session_id);
      onModelUpdated(updated);
    } catch (err) {
      console.error('Redo failed:', err);
    } finally {
      setIsUndoRedoLoading(false);
    }
  };

  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="flex flex-col min-h-[calc(100vh-80px)] max-w-7xl mx-auto px-4 sm:px-6 py-6 space-y-6">
      {/* Workspace Top Header Bar */}
      <div className="bg-white rounded-2xl p-4 sm:p-5 border border-gray-200 shadow-sm flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        {/* Document Info */}
        <div className="flex items-center space-x-3.5">
          <div className="w-11 h-11 rounded-xl bg-indigo-50 border border-indigo-100 flex items-center justify-center text-indigo-600 flex-shrink-0">
            <FileText className="w-6 h-6" />
          </div>

          <div>
            <div className="flex items-center space-x-2">
              <h1 className="text-base font-bold text-gray-900 truncate max-w-xs sm:max-w-md">
                {model.filename}
              </h1>
              <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded-full bg-indigo-100 text-indigo-700">
                {model.version_id}
              </span>
            </div>

            <div className="flex items-center space-x-3 text-xs text-gray-500 mt-0.5">
              <span>{formatFileSize(model.file_size)}</span>
              <span>•</span>
              <span>{model.page_count} {model.page_count === 1 ? 'Page' : 'Pages'}</span>
              <span>•</span>
              <span className="font-mono text-[11px] text-gray-400">{model.session_id}</span>
            </div>
          </div>
        </div>

        {/* Global Toolbar Actions */}
        <div className="flex items-center space-x-2 self-end md:self-auto">
          {/* Undo Button */}
          <button
            type="button"
            onClick={handleUndo}
            disabled={!model.can_undo || isUndoRedoLoading}
            title="Undo Last Action"
            className="flex items-center space-x-1 px-3 py-1.5 text-xs font-medium text-gray-700 hover:text-indigo-600 bg-gray-50 hover:bg-gray-100 border border-gray-200 rounded-lg transition-colors disabled:opacity-40 disabled:pointer-events-none"
          >
            <Undo2 className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Undo</span>
          </button>

          {/* Redo Button */}
          <button
            type="button"
            onClick={handleRedo}
            disabled={!model.can_redo || isUndoRedoLoading}
            title="Redo Next Action"
            className="flex items-center space-x-1 px-3 py-1.5 text-xs font-medium text-gray-700 hover:text-indigo-600 bg-gray-50 hover:bg-gray-100 border border-gray-200 rounded-lg transition-colors disabled:opacity-40 disabled:pointer-events-none"
          >
            <Redo2 className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Redo</span>
          </button>

          <span className="text-gray-300">|</span>

          {/* Split View Toggle */}
          <button
            type="button"
            onClick={() => setIsSplitView(!isSplitView)}
            title={isSplitView ? 'Switch to Full-Width Tabs' : 'Switch to Side-by-Side Split View'}
            className={`flex items-center space-x-1 px-3 py-1.5 text-xs font-medium rounded-lg border transition-colors ${
              isSplitView
                ? 'bg-indigo-50 border-indigo-200 text-indigo-700'
                : 'bg-gray-50 border-gray-200 text-gray-700 hover:bg-gray-100'
            }`}
          >
            <Columns2 className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Side-by-Side</span>
          </button>

          {/* Download Current PDF */}
          <a
            href={getPdfDownloadUrl(model.session_id)}
            download={model.filename}
            className="flex items-center space-x-1 px-3.5 py-1.5 text-xs font-semibold text-white bg-indigo-600 hover:bg-indigo-700 rounded-lg shadow-sm transition-colors"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Download</span>
          </a>

          {/* Reset / Close Session */}
          <button
            type="button"
            onClick={onReset}
            title="Close this PDF session"
            className="p-1.5 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Tabs Navigation */}
      <div className="flex border-b border-gray-200 gap-2">
        <button
          type="button"
          onClick={() => setActiveTab('pages')}
          className={`flex items-center space-x-2 py-2.5 px-4 text-xs font-semibold rounded-t-xl transition-all border-b-2 ${
            activeTab === 'pages'
              ? 'border-indigo-600 text-indigo-600 bg-white shadow-2xs'
              : 'border-transparent text-gray-500 hover:text-gray-700 hover:bg-gray-50'
          }`}
        >
          <LayoutGrid className="w-4 h-4" />
          <span>Pages & Layout ({model.page_count})</span>
        </button>

        <button
          type="button"
          onClick={() => setActiveTab('commands')}
          className={`flex items-center space-x-2 py-2.5 px-4 text-xs font-semibold rounded-t-xl transition-all border-b-2 ${
            activeTab === 'commands'
              ? 'border-indigo-600 text-indigo-600 bg-white shadow-2xs'
              : 'border-transparent text-gray-500 hover:text-gray-700 hover:bg-gray-50'
          }`}
        >
          <Sparkles className="w-4 h-4" />
          <span>AI Natural Language</span>
        </button>

        <button
          type="button"
          onClick={() => setActiveTab('metadata')}
          className={`flex items-center space-x-2 py-2.5 px-4 text-xs font-semibold rounded-t-xl transition-all border-b-2 ${
            activeTab === 'metadata'
              ? 'border-indigo-600 text-indigo-600 bg-white shadow-2xs'
              : 'border-transparent text-gray-500 hover:text-gray-700 hover:bg-gray-50'
          }`}
        >
          <ShieldCheck className="w-4 h-4" />
          <span>Metadata & Privacy</span>
        </button>

        {!isSplitView && (
          <button
            type="button"
            onClick={() => setActiveTab('preview')}
            className={`flex items-center space-x-2 py-2.5 px-4 text-xs font-semibold rounded-t-xl transition-all border-b-2 ${
              activeTab === 'preview'
                ? 'border-indigo-600 text-indigo-600 bg-white shadow-2xs'
                : 'border-transparent text-gray-500 hover:text-gray-700 hover:bg-gray-50'
            }`}
          >
            <Eye className="w-4 h-4" />
            <span>Interactive Preview</span>
          </button>
        )}
      </div>

      {/* Main Content Area */}
      {isSplitView ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Controls Column (Left, 7 cols) */}
          <div className="lg:col-span-7 space-y-6">
            {activeTab === 'pages' && (
              <PdfPageManager model={model} onModelUpdated={onModelUpdated} />
            )}
            {activeTab === 'commands' && (
              <PdfCommands model={model} onModelUpdated={onModelUpdated} />
            )}
            {activeTab === 'metadata' && (
              <PdfMetadataManager model={model} onModelUpdated={onModelUpdated} />
            )}
          </div>

          {/* Live Preview Column (Right, 5 cols) */}
          <div className="lg:col-span-5 sticky top-6">
            <PdfViewer model={model} />
          </div>
        </div>
      ) : (
        <div className="w-full">
          {activeTab === 'pages' && (
            <PdfPageManager model={model} onModelUpdated={onModelUpdated} />
          )}
          {activeTab === 'commands' && (
            <PdfCommands model={model} onModelUpdated={onModelUpdated} />
          )}
          {activeTab === 'metadata' && (
            <PdfMetadataManager model={model} onModelUpdated={onModelUpdated} />
          )}
          {activeTab === 'preview' && (
            <div className="max-w-4xl mx-auto">
              <PdfViewer model={model} />
            </div>
          )}
        </div>
      )}
    </div>
  );
};
