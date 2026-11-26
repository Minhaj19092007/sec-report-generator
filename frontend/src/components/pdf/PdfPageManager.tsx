import React, { useState } from 'react';
import {
  RotateCw,
  RotateCcw,
  Trash2,
  ArrowUp,
  ArrowDown,
  PlusSquare,
  AlertTriangle,
  Loader2,
  CheckSquare,
  Square,
  FileText,
} from 'lucide-react';
import { executePdfPlan } from '../../services/pdfApi';
import type { PdfStructuralModel, PdfOperationPlan, PdfOperation } from '../../types/pdfTypes';

interface PdfPageManagerProps {
  model: PdfStructuralModel;
  onModelUpdated: (updatedModel: PdfStructuralModel) => void;
}

export const PdfPageManager: React.FC<PdfPageManagerProps> = ({ model, onModelUpdated }) => {
  const [selectedPages, setSelectedPages] = useState<number[]>([]);
  const [isProcessing, setIsProcessing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Deletion confirmation modal state
  const [deleteTarget, setDeleteTarget] = useState<{ pages: number[]; label: string } | null>(null);

  const togglePageSelection = (pageNum: number) => {
    setSelectedPages((prev) =>
      prev.includes(pageNum) ? prev.filter((p) => p !== pageNum) : [...prev, pageNum].sort((a, b) => a - b)
    );
  };

  const selectAll = () => {
    if (selectedPages.length === model.pages.length) {
      setSelectedPages([]);
    } else {
      setSelectedPages(model.pages.map((p) => p.page_number));
    }
  };

  const runSingleOperation = async (op: PdfOperation, confirmed: boolean = false) => {
    try {
      setIsProcessing(true);
      setError(null);

      const plan: PdfOperationPlan = {
        plan_id: `plan_${Date.now()}`,
        session_id: model.session_id,
        operations: [op],
        preview_items: [],
        affected_counts: {},
        requires_confirmation: op.requires_confirmation || false,
        warnings: [],
      };

      const updated = await executePdfPlan(model.session_id, {
        plan,
        confirmed: confirmed || !op.requires_confirmation,
      });

      setSelectedPages([]);
      onModelUpdated(updated);
    } catch (err: any) {
      setError(err.message || 'Operation failed.');
    } finally {
      setIsProcessing(false);
    }
  };

  // Rotate single or selected pages
  const handleRotate = (pages: number[], angle: number) => {
    const op: PdfOperation = {
      op_id: `rotate_${Date.now()}`,
      op_type: 'page_rotate',
      description: `Rotate page(s) ${pages.join(', ')} by ${angle}°`,
      parameters: { pages, angle },
      is_destructive: false,
      requires_confirmation: false,
    };
    runSingleOperation(op);
  };

  // Reorder page up or down
  const handleMovePage = (pageIndex: number, direction: 'up' | 'down') => {
    const targetIndex = direction === 'up' ? pageIndex - 1 : pageIndex + 1;
    if (targetIndex < 0 || targetIndex >= model.pages.length) return;

    // Create 1-based order
    const order = model.pages.map((p) => p.page_number);
    const temp = order[pageIndex];
    order[pageIndex] = order[targetIndex];
    order[targetIndex] = temp;

    const op: PdfOperation = {
      op_id: `reorder_${Date.now()}`,
      op_type: 'page_reorder',
      description: `Reorder pages to: ${order.join(', ')}`,
      parameters: { order },
      is_destructive: false,
      requires_confirmation: false,
    };
    runSingleOperation(op);
  };

  // Insert Blank Page
  const handleInsertBlank = (position: number) => {
    const op: PdfOperation = {
      op_id: `blank_${Date.now()}`,
      op_type: 'page_insert_blank',
      description: `Insert blank page at position ${position}`,
      parameters: { position },
      is_destructive: false,
      requires_confirmation: false,
    };
    runSingleOperation(op);
  };

  // Confirm delete execution
  const executeDelete = () => {
    if (!deleteTarget) return;

    const op: PdfOperation = {
      op_id: `delete_${Date.now()}`,
      op_type: 'page_delete',
      description: `Delete page(s) ${deleteTarget.pages.join(', ')}`,
      parameters: { pages: deleteTarget.pages },
      is_destructive: true,
      requires_confirmation: true,
    };

    setDeleteTarget(null);
    runSingleOperation(op, true);
  };

  return (
    <div className="space-y-6">
      {/* Action Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-4 p-4 bg-white rounded-xl border border-gray-200 shadow-sm">
        <div className="flex items-center space-x-3">
          <button
            type="button"
            onClick={selectAll}
            className="flex items-center space-x-1.5 text-xs font-medium text-gray-700 hover:text-gray-900 px-2.5 py-1.5 bg-gray-100 hover:bg-gray-200 rounded-lg transition-colors"
          >
            {selectedPages.length === model.pages.length && model.pages.length > 0 ? (
              <CheckSquare className="w-4 h-4 text-indigo-600" />
            ) : (
              <Square className="w-4 h-4 text-gray-400" />
            )}
            <span>Select All ({selectedPages.length} selected)</span>
          </button>

          {selectedPages.length > 0 && (
            <div className="flex items-center space-x-2 pl-2 border-l border-gray-200">
              <button
                type="button"
                onClick={() => handleRotate(selectedPages, 90)}
                disabled={isProcessing}
                className="flex items-center space-x-1 text-xs font-medium text-gray-700 hover:text-indigo-600 px-2.5 py-1.5 bg-gray-50 hover:bg-indigo-50 border border-gray-200 rounded-lg transition-colors"
              >
                <RotateCw className="w-3.5 h-3.5" />
                <span>Rotate +90°</span>
              </button>

              <button
                type="button"
                onClick={() => handleRotate(selectedPages, -90)}
                disabled={isProcessing}
                className="flex items-center space-x-1 text-xs font-medium text-gray-700 hover:text-indigo-600 px-2.5 py-1.5 bg-gray-50 hover:bg-indigo-50 border border-gray-200 rounded-lg transition-colors"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                <span>Rotate -90°</span>
              </button>

              <button
                type="button"
                onClick={() =>
                  setDeleteTarget({
                    pages: selectedPages,
                    label: `selected ${selectedPages.length} page(s) (${selectedPages.join(', ')})`,
                  })
                }
                disabled={isProcessing || selectedPages.length >= model.pages.length}
                className="flex items-center space-x-1 text-xs font-medium text-red-600 hover:text-red-700 px-2.5 py-1.5 bg-red-50 hover:bg-red-100 border border-red-200 rounded-lg transition-colors disabled:opacity-50"
              >
                <Trash2 className="w-3.5 h-3.5" />
                <span>Delete Selected</span>
              </button>
            </div>
          )}
        </div>

        <div className="flex items-center space-x-2">
          <button
            type="button"
            onClick={() => handleInsertBlank(model.pages.length + 1)}
            disabled={isProcessing}
            className="flex items-center space-x-1.5 text-xs font-medium text-indigo-700 hover:text-indigo-800 px-3 py-1.5 bg-indigo-50 hover:bg-indigo-100 border border-indigo-200 rounded-lg transition-colors"
          >
            <PlusSquare className="w-3.5 h-3.5" />
            <span>Append Blank Page</span>
          </button>
        </div>
      </div>

      {/* Global Error Banner */}
      {error && (
        <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700 flex items-center space-x-2">
          <AlertTriangle className="w-4 h-4 text-red-500 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Loading overlay if processing */}
      {isProcessing && (
        <div className="flex items-center justify-center p-6 bg-white/80 rounded-xl border border-gray-200 shadow-sm">
          <Loader2 className="w-6 h-6 animate-spin text-indigo-600 mr-2" />
          <span className="text-sm font-medium text-gray-700">Updating PDF structure...</span>
        </div>
      )}

      {/* Pages Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
        {model.pages.map((page, idx) => {
          const isSelected = selectedPages.includes(page.page_number);
          return (
            <div
              key={`page_${page.page_number}_v${model.version}`}
              className={`flex flex-col bg-white rounded-xl border transition-all duration-150 overflow-hidden ${
                isSelected
                  ? 'border-indigo-500 ring-2 ring-indigo-200 shadow-md'
                  : 'border-gray-200 hover:border-gray-300 shadow-sm'
              }`}
            >
              {/* Card Header */}
              <div className="flex items-center justify-between px-3.5 py-2.5 bg-gray-50 border-b border-gray-200">
                <label className="flex items-center space-x-2 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={isSelected}
                    onChange={() => togglePageSelection(page.page_number)}
                    className="w-4 h-4 text-indigo-600 rounded border-gray-300 focus:ring-indigo-500"
                  />
                  <span className="text-sm font-bold text-gray-800">
                    Page {page.page_number}
                  </span>
                </label>

                <div className="flex items-center space-x-1">
                  {page.rotation > 0 && (
                    <span className="text-[10px] font-mono font-semibold px-1.5 py-0.5 bg-amber-100 text-amber-800 rounded">
                      {page.rotation}°
                    </span>
                  )}
                  <span className="text-[11px] text-gray-500">
                    {Math.round(page.width)} × {Math.round(page.height)} pt
                  </span>
                </div>
              </div>

              {/* Text Preview / Content Thumbnail */}
              <div className="p-3 flex-1 flex flex-col justify-between bg-white text-xs">
                <div className="p-2.5 bg-gray-50 rounded-lg border border-gray-100 font-mono text-gray-600 text-[11px] line-clamp-4 min-h-[72px] leading-relaxed">
                  {page.text_preview ? (
                    page.text_preview
                  ) : (
                    <span className="italic text-gray-400">Blank or image-only page</span>
                  )}
                </div>

                <div className="flex items-center justify-between text-[11px] text-gray-500 mt-3 pt-2 border-t border-gray-100">
                  <div className="flex items-center space-x-2">
                    <span title="Character count" className="flex items-center space-x-0.5">
                      <FileText className="w-3 h-3 text-gray-400" />
                      <span>{page.text_char_count} chars</span>
                    </span>
                    {page.link_count > 0 && (
                      <span className="px-1.5 py-0.5 bg-blue-50 text-blue-700 rounded text-[10px] font-medium">
                        {page.link_count} {page.link_count === 1 ? 'link' : 'links'}
                      </span>
                    )}
                  </div>
                </div>
              </div>

              {/* Card Action Controls */}
              <div className="flex items-center justify-between px-2.5 py-2 bg-gray-50/70 border-t border-gray-200">
                <div className="flex items-center space-x-1">
                  <button
                    type="button"
                    onClick={() => handleRotate([page.page_number], 90)}
                    disabled={isProcessing}
                    title="Rotate 90° Clockwise"
                    className="p-1.5 text-gray-600 hover:text-indigo-600 hover:bg-white rounded border border-transparent hover:border-gray-200 transition-colors"
                  >
                    <RotateCw className="w-3.5 h-3.5" />
                  </button>

                  <button
                    type="button"
                    onClick={() => handleMovePage(idx, 'up')}
                    disabled={isProcessing || idx === 0}
                    title="Move Page Up"
                    className="p-1.5 text-gray-600 hover:text-indigo-600 hover:bg-white rounded border border-transparent hover:border-gray-200 transition-colors disabled:opacity-30"
                  >
                    <ArrowUp className="w-3.5 h-3.5" />
                  </button>

                  <button
                    type="button"
                    onClick={() => handleMovePage(idx, 'down')}
                    disabled={isProcessing || idx === model.pages.length - 1}
                    title="Move Page Down"
                    className="p-1.5 text-gray-600 hover:text-indigo-600 hover:bg-white rounded border border-transparent hover:border-gray-200 transition-colors disabled:opacity-30"
                  >
                    <ArrowDown className="w-3.5 h-3.5" />
                  </button>

                  <button
                    type="button"
                    onClick={() => handleInsertBlank(page.page_number)}
                    disabled={isProcessing}
                    title="Insert Blank Page Before"
                    className="p-1.5 text-gray-600 hover:text-indigo-600 hover:bg-white rounded border border-transparent hover:border-gray-200 transition-colors"
                  >
                    <PlusSquare className="w-3.5 h-3.5" />
                  </button>
                </div>

                <button
                  type="button"
                  onClick={() =>
                    setDeleteTarget({
                      pages: [page.page_number],
                      label: `Page ${page.page_number}`,
                    })
                  }
                  disabled={isProcessing || model.pages.length <= 1}
                  title="Delete Page"
                  className="p-1.5 text-red-500 hover:text-red-700 hover:bg-red-50 rounded border border-transparent hover:border-red-200 transition-colors disabled:opacity-30"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          );
        })}
      </div>

      {/* Delete Confirmation Modal */}
      {deleteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl border border-gray-100 animate-fadeIn">
            <div className="flex items-center space-x-3 text-red-600 mb-3">
              <div className="p-2.5 bg-red-100 rounded-full">
                <AlertTriangle className="w-6 h-6" />
              </div>
              <h3 className="text-lg font-bold text-gray-900">Confirm Page Deletion</h3>
            </div>

            <p className="text-sm text-gray-600 mb-4 leading-relaxed">
              Are you sure you want to permanently remove{' '}
              <span className="font-semibold text-gray-900">{deleteTarget.label}</span> from this PDF document?
            </p>

            <div className="p-3 bg-amber-50 rounded-xl border border-amber-200 text-xs text-amber-800 mb-6">
              <strong>Safety Guard:</strong> You can restore deleted pages at any time using the <em>Undo</em> button in the header toolbar.
            </div>

            <div className="flex items-center justify-end space-x-3">
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                className="px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-100 rounded-xl transition-colors"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={executeDelete}
                className="px-4 py-2 text-sm font-semibold text-white bg-red-600 hover:bg-red-700 rounded-xl transition-colors shadow-sm"
              >
                Yes, Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
