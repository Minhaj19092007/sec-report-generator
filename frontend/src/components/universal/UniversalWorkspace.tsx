import React, { useState } from 'react';
import {
  Layers,
  Sparkles,
  Table as TableIcon,
  Image as ImageIcon,
  Link2,
  Eye,
  Undo2,
  Redo2,
  History,
  UploadCloud,
  X,
} from 'lucide-react';
import type {
  DocumentStructuralModel,
  SessionHistoryResponse,
} from '../../types';
import {
  undoUniversalOperation,
  redoUniversalOperation,
  getUniversalHistory,
} from '../../services/api';

import { UniversalExplorer } from './UniversalExplorer';
import { UniversalCommands } from './UniversalCommands';
import { UniversalTableAutomation } from './UniversalTableAutomation';
import { UniversalImageManager } from './UniversalImageManager';
import { UniversalHyperlinkManager } from './UniversalHyperlinkManager';
import { UniversalPreviewWorkspace } from './UniversalPreviewWorkspace';

interface UniversalWorkspaceProps {
  initialModel: DocumentStructuralModel;
  onResetSession: () => void;
}

export const UniversalWorkspace: React.FC<UniversalWorkspaceProps> = ({
  initialModel,
  onResetSession,
}) => {
  const [model, setModel] = useState<DocumentStructuralModel>(initialModel);
  const [activeTab, setActiveTab] = useState<
    'explorer' | 'commands' | 'tables' | 'images' | 'links' | 'preview'
  >('commands');

  const [historyData, setHistoryData] = useState<SessionHistoryResponse | null>(null);
  const [showHistoryModal, setShowHistoryModal] = useState<boolean>(false);
  const [isHistoryLoading, setIsHistoryLoading] = useState<boolean>(false);
  const [isUndoRedoLoading, setIsUndoRedoLoading] = useState<boolean>(false);

  const handleModelUpdated = (updated: DocumentStructuralModel) => {
    setModel(updated);
  };

  const handleUndo = async () => {
    if (!model.can_undo || isUndoRedoLoading) return;
    setIsUndoRedoLoading(true);
    try {
      const updated = await undoUniversalOperation(model.session_id);
      setModel(updated);
    } catch (err) {
      console.error('Undo failed:', err);
    } finally {
      setIsUndoRedoLoading(false);
    }
  };

  const handleRedo = async () => {
    if (!model.can_redo || isUndoRedoLoading) return;
    setIsUndoRedoLoading(true);
    try {
      const updated = await redoUniversalOperation(model.session_id);
      setModel(updated);
    } catch (err) {
      console.error('Redo failed:', err);
    } finally {
      setIsUndoRedoLoading(false);
    }
  };

  const handleOpenHistory = async () => {
    setIsHistoryLoading(true);
    setShowHistoryModal(true);
    try {
      const hist = await getUniversalHistory(model.session_id);
      setHistoryData(hist);
    } catch (err) {
      console.error('History fetch failed:', err);
    } finally {
      setIsHistoryLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Session Top Bar */}
      <div className="bg-white p-4 sm:p-5 rounded-2xl border border-gray-200 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="p-2.5 bg-purple-50 text-purple-700 rounded-xl">
            <Layers className="w-6 h-6" />
          </div>
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h2 className="text-base font-bold text-gray-900 truncate max-w-sm">
                {model.filename}
              </h2>
              <span className="px-2 py-0.5 rounded-full bg-blue-50 text-blue-700 text-xs font-bold border border-blue-100">
                Version v{model.version}
              </span>
              <span className="text-xs text-gray-400">
                ({(model.file_size / 1024).toFixed(1)} KB)
              </span>
            </div>
            <p className="text-xs text-gray-500 mt-0.5">
              Isolated session: <span className="font-mono text-gray-600">{model.session_id}</span> • Original upload is immutable
            </p>
          </div>
        </div>

        {/* Toolbar: Undo, Redo, History, Upload New */}
        <div className="flex items-center gap-2 self-end md:self-center">
          <button
            onClick={handleUndo}
            disabled={!model.can_undo || isUndoRedoLoading}
            className="px-3 py-1.5 text-xs font-semibold rounded-xl border border-gray-200 text-gray-700 hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-1.5 transition-colors"
            title="Undo last change"
          >
            <Undo2 className="w-3.5 h-3.5" />
            Undo
          </button>

          <button
            onClick={handleRedo}
            disabled={!model.can_redo || isUndoRedoLoading}
            className="px-3 py-1.5 text-xs font-semibold rounded-xl border border-gray-200 text-gray-700 hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-1.5 transition-colors"
            title="Redo undone change"
          >
            <Redo2 className="w-3.5 h-3.5" />
            Redo
          </button>

          <button
            onClick={handleOpenHistory}
            className="px-3 py-1.5 text-xs font-semibold rounded-xl border border-gray-200 text-gray-700 hover:bg-gray-50 flex items-center gap-1.5 transition-colors"
            title="View version snapshot history"
          >
            <History className="w-3.5 h-3.5" />
            History
          </button>

          <button
            onClick={onResetSession}
            className="px-3 py-1.5 text-xs font-semibold rounded-xl bg-gray-100 text-gray-600 hover:bg-gray-200 flex items-center gap-1.5 transition-colors ml-2"
          >
            <UploadCloud className="w-3.5 h-3.5" />
            New Document
          </button>
        </div>
      </div>

      {/* Primary Navigation Tabs */}
      <div className="bg-white rounded-2xl border border-gray-200 shadow-xs p-1.5 flex gap-1 overflow-x-auto text-xs font-bold">
        <button
          onClick={() => setActiveTab('commands')}
          className={`px-4 py-2.5 rounded-xl flex items-center gap-2 shrink-0 transition-all ${
            activeTab === 'commands'
              ? 'bg-purple-600 text-white shadow-xs'
              : 'text-gray-600 hover:bg-gray-100 hover:text-gray-900'
          }`}
        >
          <Sparkles className="w-4 h-4" />
          AI Commands & Search
        </button>

        <button
          onClick={() => setActiveTab('tables')}
          className={`px-4 py-2.5 rounded-xl flex items-center gap-2 shrink-0 transition-all ${
            activeTab === 'tables'
              ? 'bg-purple-600 text-white shadow-xs'
              : 'text-gray-600 hover:bg-gray-100 hover:text-gray-900'
          }`}
        >
          <TableIcon className="w-4 h-4" />
          Table Automation ({model.tables.length})
        </button>

        <button
          onClick={() => setActiveTab('images')}
          className={`px-4 py-2.5 rounded-xl flex items-center gap-2 shrink-0 transition-all ${
            activeTab === 'images'
              ? 'bg-purple-600 text-white shadow-xs'
              : 'text-gray-600 hover:bg-gray-100 hover:text-gray-900'
          }`}
        >
          <ImageIcon className="w-4 h-4" />
          Image Manager ({model.images.length})
        </button>

        <button
          onClick={() => setActiveTab('links')}
          className={`px-4 py-2.5 rounded-xl flex items-center gap-2 shrink-0 transition-all ${
            activeTab === 'links'
              ? 'bg-purple-600 text-white shadow-xs'
              : 'text-gray-600 hover:bg-gray-100 hover:text-gray-900'
          }`}
        >
          <Link2 className="w-4 h-4" />
          Hyperlink Manager ({model.links.length})
        </button>

        <button
          onClick={() => setActiveTab('explorer')}
          className={`px-4 py-2.5 rounded-xl flex items-center gap-2 shrink-0 transition-all ${
            activeTab === 'explorer'
              ? 'bg-purple-600 text-white shadow-xs'
              : 'text-gray-600 hover:bg-gray-100 hover:text-gray-900'
          }`}
        >
          <Layers className="w-4 h-4" />
          Document Explorer
        </button>

        <button
          onClick={() => setActiveTab('preview')}
          className={`px-4 py-2.5 rounded-xl flex items-center gap-2 shrink-0 transition-all ml-auto ${
            activeTab === 'preview'
              ? 'bg-blue-600 text-white shadow-xs'
              : 'text-blue-700 bg-blue-50/70 hover:bg-blue-100'
          }`}
        >
          <Eye className="w-4 h-4" />
          Document Preview & Export
        </button>
      </div>

      {/* Main Workspace Body */}
      <div>
        {activeTab === 'commands' && (
          <UniversalCommands
            model={model}
            onModelUpdated={handleModelUpdated}
          />
        )}

        {activeTab === 'tables' && (
          <UniversalTableAutomation
            model={model}
            onModelUpdated={handleModelUpdated}
          />
        )}

        {activeTab === 'images' && (
          <UniversalImageManager
            model={model}
            onModelUpdated={handleModelUpdated}
          />
        )}

        {activeTab === 'links' && (
          <UniversalHyperlinkManager
            model={model}
            onModelUpdated={handleModelUpdated}
          />
        )}

        {activeTab === 'explorer' && (
          <UniversalExplorer
            model={model}
            onModelUpdated={handleModelUpdated}
            onTriggerAction={(_action, elem) => {
              if (elem.type === 'table') setActiveTab('tables');
              else if (elem.type === 'image') setActiveTab('images');
              else if (elem.type === 'hyperlink') setActiveTab('links');
              else setActiveTab('commands');
            }}
          />
        )}

        {activeTab === 'preview' && (
          <UniversalPreviewWorkspace model={model} />
        )}
      </div>

      {/* Version History Modal */}
      {showHistoryModal && (
        <div className="fixed inset-0 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between border-b border-gray-100 pb-3">
              <div className="flex items-center gap-2 font-bold text-gray-900 text-sm">
                <History className="w-4 h-4 text-purple-600" />
                Document Version Snapshot History
              </div>
              <button
                onClick={() => setShowHistoryModal(false)}
                className="p-1 text-gray-400 hover:text-gray-700 rounded-lg"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
              {isHistoryLoading ? (
                <div className="py-8 text-center text-xs text-gray-400">Loading history...</div>
              ) : historyData && historyData.history ? (
                historyData.history.map((item) => (
                  <div
                    key={item.version}
                    className={`p-3 rounded-xl border text-xs flex items-start justify-between gap-3 ${
                      item.version === model.version
                        ? 'border-purple-300 bg-purple-50/50'
                        : 'border-gray-100 bg-gray-50/50'
                    }`}
                  >
                    <div className="space-y-0.5">
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-gray-800">
                          {item.version_id}
                        </span>
                        {item.version === model.version && (
                          <span className="text-[10px] bg-purple-600 text-white font-semibold px-1.5 py-0.2 rounded">
                            Current Active
                          </span>
                        )}
                      </div>
                      <div className="text-gray-600 font-medium">{item.description}</div>
                      <div className="text-[10px] text-gray-400">
                        {new Date(item.timestamp).toLocaleTimeString()} •{' '}
                        {new Date(item.timestamp).toLocaleDateString()}
                      </div>
                    </div>

                    <div className="text-right text-[10px] text-gray-500 font-mono">
                      {Object.entries(item.affected_counts).map(([k, v]) => (
                        <div key={k}>{k.replace('_', ' ')}: {v}</div>
                      ))}
                    </div>
                  </div>
                ))
              ) : (
                <div className="text-center py-6 text-xs text-gray-400">No history available.</div>
              )}
            </div>

            <div className="flex justify-end pt-2 border-t border-gray-100">
              <button
                onClick={() => setShowHistoryModal(false)}
                className="px-4 py-1.5 text-xs font-semibold text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-xl transition-colors"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
