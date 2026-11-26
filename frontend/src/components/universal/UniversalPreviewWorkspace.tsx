import React, { useState, useEffect, useRef } from 'react';
import {
  Download,
  FileText,
  Clock,
  RefreshCw,
} from 'lucide-react';
import { renderAsync } from 'docx-preview';
import type { DocumentStructuralModel } from '../../types';
import {
  getUniversalRawDocxUrl,
  getUniversalOriginalDocxUrl,
  getUniversalDownloadUrl,
} from '../../services/api';

interface UniversalPreviewWorkspaceProps {
  model: DocumentStructuralModel;
}

export const UniversalPreviewWorkspace: React.FC<UniversalPreviewWorkspaceProps> = ({
  model,
}) => {
  const [activeTab, setActiveTab] = useState<'working' | 'original'>('working');
  const [isLoadingWorking, setIsLoadingWorking] = useState<boolean>(false);
  const [isLoadingOriginal, setIsLoadingOriginal] = useState<boolean>(false);
  const [renderError, setRenderError] = useState<string | null>(null);

  const workingContainerRef = useRef<HTMLDivElement>(null);
  const originalContainerRef = useRef<HTMLDivElement>(null);

  // Render Working Document
  useEffect(() => {
    let isCancelled = false;

    const renderWorkingDoc = async () => {
      if (!workingContainerRef.current) return;
      setIsLoadingWorking(true);
      setRenderError(null);

      try {
        const url = getUniversalRawDocxUrl(model.session_id);
        const res = await fetch(`${url}?v=${model.version}&t=${Date.now()}`);
        if (!res.ok) throw new Error('Failed to fetch working document binary.');
        const blob = await res.blob();

        if (isCancelled) return;
        workingContainerRef.current.innerHTML = '';
        await renderAsync(blob, workingContainerRef.current, undefined, {
          className: 'docx-preview-content',
          inWrapper: false,
          ignoreWidth: false,
          ignoreHeight: false,
        });
      } catch (err: any) {
        if (!isCancelled) setRenderError(err.message || 'Failed to render document preview.');
      } finally {
        if (!isCancelled) setIsLoadingWorking(false);
      }
    };

    renderWorkingDoc();
    return () => {
      isCancelled = true;
    };
  }, [model.session_id, model.version]);

  // Render Original Document
  useEffect(() => {
    let isCancelled = false;

    const renderOriginalDoc = async () => {
      if (!originalContainerRef.current) return;
      setIsLoadingOriginal(true);

      try {
        const url = getUniversalOriginalDocxUrl(model.session_id);
        const res = await fetch(`${url}?t=${Date.now()}`);
        if (!res.ok) throw new Error('Failed to fetch original document binary.');
        const blob = await res.blob();

        if (isCancelled) return;
        originalContainerRef.current.innerHTML = '';
        await renderAsync(blob, originalContainerRef.current, undefined, {
          className: 'docx-preview-content',
          inWrapper: false,
          ignoreWidth: false,
          ignoreHeight: false,
        });
      } catch (err: any) {
        console.error('Failed to render original preview:', err);
      } finally {
        if (!isCancelled) setIsLoadingOriginal(false);
      }
    };

    renderOriginalDoc();
    return () => {
      isCancelled = true;
    };
  }, [model.session_id]);

  return (
    <div className="space-y-4">
      {/* Top Header & Export Bar */}
      <div className="bg-white p-4 rounded-2xl border border-gray-200 shadow-xs flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex bg-gray-100 p-1 rounded-xl">
            <button
              onClick={() => setActiveTab('working')}
              className={`px-3.5 py-1.5 text-xs font-semibold rounded-lg transition-colors flex items-center gap-1.5 ${
                activeTab === 'working'
                  ? 'bg-white text-gray-900 shadow-xs'
                  : 'text-gray-500 hover:text-gray-900'
              }`}
            >
              <FileText className="w-3.5 h-3.5 text-blue-600" />
              Working Version (v{model.version})
            </button>
            <button
              onClick={() => setActiveTab('original')}
              className={`px-3.5 py-1.5 text-xs font-semibold rounded-lg transition-colors flex items-center gap-1.5 ${
                activeTab === 'original'
                  ? 'bg-white text-gray-900 shadow-xs'
                  : 'text-gray-500 hover:text-gray-900'
              }`}
            >
              <Clock className="w-3.5 h-3.5 text-gray-400" />
              Immutable Original
            </button>
          </div>

          <span className="text-xs text-gray-400 hidden md:inline">
            Fidelity rendering via OpenXML parser
          </span>
        </div>

        <a
          href={getUniversalDownloadUrl(model.session_id)}
          download
          className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs rounded-xl shadow-xs transition-colors flex items-center gap-2 shrink-0 self-end sm:self-center"
        >
          <Download className="w-4 h-4" />
          Download Modified DOCX (v{model.version})
        </a>
      </div>

      {renderError && (
        <div className="p-3 bg-red-50 text-red-700 text-xs rounded-xl border border-red-200">
          {renderError}
        </div>
      )}

      {/* Persistent Containers for Working and Original previews */}
      <div className="bg-gray-100 p-4 sm:p-6 rounded-2xl border border-gray-200 min-h-[500px] flex justify-center overflow-auto shadow-inner">
        <div className="w-full max-w-4xl bg-white shadow-md rounded-xl p-6 sm:p-10">
          {/* Working document container */}
          <div className={activeTab === 'working' ? 'block' : 'hidden'}>
            {isLoadingWorking && (
              <div className="py-16 text-center text-gray-400 flex flex-col items-center gap-2">
                <RefreshCw className="w-6 h-6 animate-spin text-blue-600" />
                <span className="text-xs font-medium">Rendering Working Version (v{model.version})...</span>
              </div>
            )}
            <div ref={workingContainerRef} className="docx-wrapper text-gray-800" />
          </div>

          {/* Original document container */}
          <div className={activeTab === 'original' ? 'block' : 'hidden'}>
            {isLoadingOriginal && (
              <div className="py-16 text-center text-gray-400 flex flex-col items-center gap-2">
                <RefreshCw className="w-6 h-6 animate-spin text-gray-500" />
                <span className="text-xs font-medium">Rendering Original Document...</span>
              </div>
            )}
            <div ref={originalContainerRef} className="docx-wrapper text-gray-800" />
          </div>
        </div>
      </div>
    </div>
  );
};
