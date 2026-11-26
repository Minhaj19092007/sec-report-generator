import React from 'react';
import {
  AlertTriangle,
  X,
  Edit2,
  Trash2,
  ShieldCheck,
  CheckCircle2,
} from 'lucide-react';
import type { DocumentElement, ElementModification } from '../types';

interface ChangeReviewModalProps {
  elements: DocumentElement[];
  modifications: ElementModification[];
  onConfirm: () => void;
  onEditItem: (elementId: string) => void;
  onRemoveItem: (elementId: string) => void;
  onClose: () => void;
  isApplying: boolean;
}

export const ChangeReviewModal: React.FC<ChangeReviewModalProps> = ({
  elements,
  modifications,
  onConfirm,
  onEditItem,
  onRemoveItem,
  onClose,
  isApplying,
}) => {
  const elemMap = new Map(elements.map((e) => [e.id, e]));

  // Identify any layout warning conditions
  let hasLayoutWarning = false;
  const reviewItems = modifications.map((mod) => {
    const elem = elemMap.get(mod.element_id);
    let newValRepr = '';
    let warning: string | null = null;

    if (mod.replacement_type === 'text' || mod.replacement_type === 'textarea') {
      newValRepr = mod.text_value || '';
      if (elem && Math.abs(newValRepr.length - String(elem.current_value).length) > 250) {
        warning = 'Length difference may shift page breaks.';
        hasLayoutWarning = true;
      }
    } else if (mod.replacement_type === 'date') {
      newValRepr = mod.date_value || '';
    } else if (mod.replacement_type === 'url') {
      newValRepr = mod.url_value || '';
    } else if (mod.replacement_type === 'image') {
      newValRepr = mod.image_base64 ? 'Replacement Image Selected' : 'Original Image Kept';
    } else if (mod.replacement_type === 'table') {
      const rowCount = mod.table_value ? mod.table_value.length : 0;
      const origCount = elem?.table_metadata?.row_count ?? 0;
      newValRepr = `${rowCount} total rows`;
      if (Math.abs(rowCount - origCount) > 10) {
        warning = `Table size changed by ${Math.abs(rowCount - origCount)} rows; page count will reflow.`;
        hasLayoutWarning = true;
      }
    }

    return {
      elem,
      mod,
      newValRepr,
      warning,
    };
  });

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/60 backdrop-blur-xs flex items-center justify-center p-4 overflow-y-auto">
      <div className="bg-white rounded-3xl border border-slate-200 shadow-2xl w-full max-w-4xl max-h-[90vh] flex flex-col overflow-hidden animate-scaleIn">
        {/* Modal Header */}
        <div className="p-6 bg-slate-900 text-white flex items-center justify-between shrink-0">
          <div>
            <div className="flex items-center gap-2 text-teal-400 text-xs font-semibold uppercase tracking-wider">
              <ShieldCheck className="w-4 h-4" /> Pre-Flight Modification Audit
            </div>
            <h2 className="text-xl font-bold mt-1 text-white">Review Proposed Modifications</h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Verify your {modifications.length} changes before they are applied to the Word document.
            </p>
          </div>
          <button
            onClick={onClose}
            className="p-2 text-slate-400 hover:text-white rounded-xl hover:bg-slate-800 transition cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Global Layout Warning Banner if any */}
        {hasLayoutWarning && (
          <div className="p-3.5 bg-amber-50 border-b border-amber-200 text-amber-900 text-xs flex items-center gap-3 shrink-0">
            <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0" />
            <span>
              <strong>Layout Notice:</strong> Some changes involve substantial text or table row modifications
              which may adjust section breaks and page counts in the resulting document.
            </span>
          </div>
        )}

        {/* Changes List */}
        <div className="p-6 overflow-y-auto space-y-4 flex-1">
          {reviewItems.map(({ elem, mod, newValRepr, warning }) => {
            if (!elem) return null;

            return (
              <div
                key={mod.element_id}
                className="bg-slate-50/70 rounded-2xl border border-slate-200/80 p-4 transition hover:bg-slate-50"
              >
                <div className="flex items-center justify-between gap-3 mb-2">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-sm text-slate-900">{elem.label}</span>
                    <span className="text-2xs font-mono px-2 py-0.5 rounded bg-slate-200 text-slate-700">
                      {elem.replacement_type}
                    </span>
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      onClick={() => {
                        onClose();
                        onEditItem(mod.element_id);
                      }}
                      className="p-1.5 text-slate-400 hover:text-teal-700 rounded-lg hover:bg-white transition cursor-pointer"
                      title="Edit this field"
                    >
                      <Edit2 className="w-3.5 h-3.5" />
                    </button>
                    <button
                      onClick={() => onRemoveItem(mod.element_id)}
                      className="p-1.5 text-slate-400 hover:text-rose-600 rounded-lg hover:bg-white transition cursor-pointer"
                      title="Remove from changes"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                {/* Diff View */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                  {/* Current Value */}
                  <div className="p-2.5 rounded-xl bg-white border border-slate-200">
                    <span className="font-semibold text-slate-500 block mb-1">Current Value:</span>
                    {elem.replacement_type === 'image' ? (
                      elem.current_thumbnail ? (
                        <img
                          src={elem.current_thumbnail}
                          alt="Current"
                          className="h-16 object-contain rounded border border-slate-200"
                        />
                      ) : (
                        <span className="text-slate-400">Current image</span>
                      )
                    ) : elem.replacement_type === 'table' ? (
                      <span className="text-slate-700 font-mono">
                        {elem.table_metadata?.row_count} rows
                      </span>
                    ) : (
                      <span className="text-slate-700 font-mono break-words line-clamp-2">
                        {String(elem.current_value)}
                      </span>
                    )}
                  </div>

                  {/* Proposed Value */}
                  <div className="p-2.5 rounded-xl bg-teal-50/50 border border-teal-200">
                    <span className="font-semibold text-teal-800 block mb-1">
                      Replacement Value:
                    </span>
                    {elem.replacement_type === 'image' ? (
                      mod.image_base64 ? (
                        <img
                          src={mod.image_base64}
                          alt="New"
                          className="h-16 object-contain rounded border border-teal-300"
                        />
                      ) : (
                        <span className="text-teal-700 font-medium">Keep original image</span>
                      )
                    ) : (
                      <span className="text-teal-900 font-mono font-medium break-words line-clamp-2">
                        {newValRepr || <span className="text-slate-400 italic">Empty value</span>}
                      </span>
                    )}
                  </div>
                </div>

                {/* Item-level warning */}
                {warning && (
                  <p className="mt-2 text-2xs text-amber-700 flex items-center gap-1.5 font-medium">
                    <AlertTriangle className="w-3 h-3 text-amber-600 shrink-0" />
                    {warning}
                  </p>
                )}
              </div>
            );
          })}
        </div>

        {/* Modal Actions */}
        <div className="p-5 bg-slate-50 border-t border-slate-200 flex flex-col sm:flex-row items-center justify-between gap-3 shrink-0">
          <button
            onClick={onClose}
            disabled={isApplying}
            className="w-full sm:w-auto px-5 py-2.5 rounded-xl border border-slate-300 bg-white hover:bg-slate-100 text-slate-700 text-xs font-bold transition cursor-pointer"
          >
            Go Back & Edit
          </button>

          <button
            onClick={onConfirm}
            disabled={isApplying || modifications.length === 0}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-2.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-sm font-bold shadow-sm transition cursor-pointer disabled:opacity-50"
          >
            {isApplying ? (
              <>
                <div className="w-4 h-4 rounded-full border-2 border-white border-t-transparent animate-spin" />
                <span>Applying Modifications & Validating...</span>
              </>
            ) : (
              <>
                <CheckCircle2 className="w-4 h-4" />
                <span>Confirm & Apply Modifications</span>
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
};
