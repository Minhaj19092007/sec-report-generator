import React, { useState, useMemo } from 'react';
import {
  FileText,
  Heading,
  Table as TableIcon,
  Image as ImageIcon,
  Link2,
  Search,
  Filter,
  Edit3,
  Replace,
  Trash2,
  PlusCircle,
  X,
  CheckCircle2,
  AlertTriangle,
  Loader2,
} from 'lucide-react';
import type {
  DocumentStructuralModel,
  UniversalElement,
  OperationPlan,
} from '../../types';
import { previewOperationPlan, executeOperationPlan } from '../../services/api';

interface UniversalExplorerProps {
  model: DocumentStructuralModel;
  onModelUpdated?: (updatedModel: DocumentStructuralModel) => void;
  onTriggerAction?: (actionType: string, element: UniversalElement) => void;
}

export const UniversalExplorer: React.FC<UniversalExplorerProps> = ({
  model,
  onModelUpdated,
  onTriggerAction,
}) => {
  const [filterType, setFilterType] = useState<string>('all');
  const [searchQuery, setSearchQuery] = useState<string>('');

  // Active Modals
  const [editingElement, setEditingElement] = useState<UniversalElement | null>(null);
  const [editTextValue, setEditTextValue] = useState<string>('');

  const [replacingElement, setReplacingElement] = useState<UniversalElement | null>(null);
  const [findText, setFindText] = useState<string>('');
  const [replaceText, setReplaceText] = useState<string>('');
  const [replaceScope, setReplaceScope] = useState<'element' | 'document'>('element');
  const [previewPlanResult, setPreviewPlanResult] = useState<OperationPlan | null>(null);
  const [isPreviewingReplace, setIsPreviewingReplace] = useState<boolean>(false);

  const [deletingElement, setDeletingElement] = useState<UniversalElement | null>(null);

  const [insertingElement, setInsertingElement] = useState<UniversalElement | null>(null);
  const [insertPosition, setInsertPosition] = useState<'before' | 'after'>('after');
  const [insertText, setInsertText] = useState<string>('');

  // Loading & Error States
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const filteredElements = useMemo(() => {
    return model.elements.filter((elem) => {
      if (filterType !== 'all' && elem.type !== filterType) {
        return false;
      }
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const labelMatch = elem.label.toLowerCase().includes(q);
        const locMatch = elem.location.toLowerCase().includes(q);
        const contentStr =
          typeof elem.content === 'string'
            ? elem.content.toLowerCase()
            : JSON.stringify(elem.content).toLowerCase();
        return labelMatch || locMatch || contentStr.includes(q);
      }
      return true;
    });
  }, [model.elements, filterType, searchQuery]);

  const getIcon = (type: string) => {
    switch (type) {
      case 'heading':
        return <Heading className="w-4 h-4 text-purple-600" />;
      case 'table':
        return <TableIcon className="w-4 h-4 text-blue-600" />;
      case 'image':
        return <ImageIcon className="w-4 h-4 text-emerald-600" />;
      case 'hyperlink':
        return <Link2 className="w-4 h-4 text-amber-600" />;
      default:
        return <FileText className="w-4 h-4 text-gray-500" />;
    }
  };

  // -------------------------------------------------------------------------
  // ACTION HANDLERS
  // -------------------------------------------------------------------------
  const handleActionClick = (action: string, elem: UniversalElement) => {
    setErrorMessage(null);
    setStatusMessage(null);

    if (action === 'edit_text') {
      setEditingElement(elem);
      setEditTextValue(typeof elem.content === 'string' ? elem.content : '');
    } else if (action === 'replace_text') {
      setReplacingElement(elem);
      setFindText('');
      setReplaceText('');
      setReplaceScope('element');
      setPreviewPlanResult(null);
    } else if (action === 'delete_paragraph') {
      setDeletingElement(elem);
    } else if (action === 'insert_paragraph') {
      setInsertingElement(elem);
      setInsertPosition('after');
      setInsertText('');
    } else {
      // Delegate tables, images, hyperlinks to workspace
      onTriggerAction?.(action, elem);
    }
  };

  // 1. Save Direct Edit
  const handleSaveDirectEdit = async () => {
    if (!editingElement) return;
    setIsSubmitting(true);
    setErrorMessage(null);

    const plan: OperationPlan = {
      plan_id: `plan_${Date.now()}`,
      session_id: model.session_id,
      user_instruction: `Direct edit of ${editingElement.label}`,
      operations: [
        {
          op_id: 'op_0',
          op_type: 'text_edit_paragraph',
          description: `Update text in ${editingElement.label}`,
          target_element_ids: [editingElement.id],
          parameters: {
            element_id: editingElement.id,
            new_text: editTextValue,
          },
          is_destructive: false,
          requires_confirmation: false,
        },
      ],
      preview_items: [],
      affected_counts: {},
      requires_confirmation: false,
      warnings: [],
    };

    try {
      const updatedModel = await executeOperationPlan(model.session_id, plan, false);
      if (onModelUpdated) onModelUpdated(updatedModel);
      setEditingElement(null);
      setStatusMessage('Paragraph updated successfully.');
      setTimeout(() => setStatusMessage(null), 3500);
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to update paragraph.');
    } finally {
      setIsSubmitting(false);
    }
  };

  // 2. Preview Replace
  const handlePreviewReplace = async () => {
    if (!replacingElement || !findText.trim()) return;
    setIsPreviewingReplace(true);
    setErrorMessage(null);

    const plan: OperationPlan = {
      plan_id: `plan_prev_${Date.now()}`,
      session_id: model.session_id,
      user_instruction: `Replace '${findText}' with '${replaceText}'`,
      operations: [
        {
          op_id: 'op_0',
          op_type: 'text_replace',
          description: `Replace '${findText}' with '${replaceText}' (${replaceScope})`,
          target_element_ids: replaceScope === 'element' ? [replacingElement.id] : [],
          parameters: {
            find_text: findText,
            replace_text: replaceText,
            scope: replaceScope,
            target_element_id: replaceScope === 'element' ? replacingElement.id : undefined,
            case_sensitive: false,
          },
          is_destructive: false,
          requires_confirmation: false,
        },
      ],
      preview_items: [],
      affected_counts: {},
      requires_confirmation: false,
      warnings: [],
    };

    try {
      const previewed = await previewOperationPlan(model.session_id, plan);
      setPreviewPlanResult(previewed);
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to calculate replacement matches.');
    } finally {
      setIsPreviewingReplace(false);
    }
  };

  // 3. Apply Replace
  const handleApplyReplace = async () => {
    if (!replacingElement || !findText.trim()) return;
    setIsSubmitting(true);
    setErrorMessage(null);

    const planToRun: OperationPlan = previewPlanResult || {
      plan_id: `plan_${Date.now()}`,
      session_id: model.session_id,
      user_instruction: `Replace '${findText}' with '${replaceText}'`,
      operations: [
        {
          op_id: 'op_0',
          op_type: 'text_replace',
          description: `Replace '${findText}' with '${replaceText}' (${replaceScope})`,
          target_element_ids: replaceScope === 'element' ? [replacingElement.id] : [],
          parameters: {
            find_text: findText,
            replace_text: replaceText,
            scope: replaceScope,
            target_element_id: replaceScope === 'element' ? replacingElement.id : undefined,
            case_sensitive: false,
          },
          is_destructive: false,
          requires_confirmation: false,
        },
      ],
      preview_items: [],
      affected_counts: {},
      requires_confirmation: false,
      warnings: [],
    };

    try {
      const updatedModel = await executeOperationPlan(model.session_id, planToRun, true);
      if (onModelUpdated) onModelUpdated(updatedModel);
      setReplacingElement(null);
      setPreviewPlanResult(null);
      setStatusMessage('Text replacement applied successfully.');
      setTimeout(() => setStatusMessage(null), 3500);
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to execute text replacement.');
    } finally {
      setIsSubmitting(false);
    }
  };

  // 4. Confirm Delete
  const handleConfirmDelete = async () => {
    if (!deletingElement) return;
    setIsSubmitting(true);
    setErrorMessage(null);

    const plan: OperationPlan = {
      plan_id: `plan_${Date.now()}`,
      session_id: model.session_id,
      user_instruction: `Delete ${deletingElement.label}`,
      operations: [
        {
          op_id: 'op_0',
          op_type: 'text_delete_paragraph',
          description: `Delete ${deletingElement.label}`,
          target_element_ids: [deletingElement.id],
          parameters: {
            element_id: deletingElement.id,
          },
          is_destructive: true,
          requires_confirmation: true,
        },
      ],
      preview_items: [],
      affected_counts: {},
      requires_confirmation: true,
      confirmation_message: `Are you sure you want to delete ${deletingElement.label}?`,
      warnings: [],
    };

    try {
      const updatedModel = await executeOperationPlan(model.session_id, plan, true);
      if (onModelUpdated) onModelUpdated(updatedModel);
      setDeletingElement(null);
      setStatusMessage('Paragraph deleted successfully.');
      setTimeout(() => setStatusMessage(null), 3500);
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to delete paragraph.');
    } finally {
      setIsSubmitting(false);
    }
  };

  // 5. Confirm Insert
  const handleConfirmInsert = async () => {
    if (!insertingElement || !insertText.trim()) return;
    setIsSubmitting(true);
    setErrorMessage(null);

    const plan: OperationPlan = {
      plan_id: `plan_${Date.now()}`,
      session_id: model.session_id,
      user_instruction: `Insert paragraph ${insertPosition} ${insertingElement.label}`,
      operations: [
        {
          op_id: 'op_0',
          op_type: 'text_insert_paragraph',
          description: `Insert paragraph ${insertPosition} ${insertingElement.label}`,
          target_element_ids: [insertingElement.id],
          parameters: {
            reference_element_id: insertingElement.id,
            position: insertPosition,
            text: insertText.trim(),
          },
          is_destructive: false,
          requires_confirmation: false,
        },
      ],
      preview_items: [],
      affected_counts: {},
      requires_confirmation: false,
      warnings: [],
    };

    try {
      const updatedModel = await executeOperationPlan(model.session_id, plan, false);
      if (onModelUpdated) onModelUpdated(updatedModel);
      setInsertingElement(null);
      setStatusMessage('Paragraph inserted successfully.');
      setTimeout(() => setStatusMessage(null), 3500);
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to insert paragraph.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Toast Notification */}
      {statusMessage && (
        <div className="p-3.5 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-xl text-xs flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          <span>{statusMessage}</span>
        </div>
      )}

      {/* Structural Metrics Cards */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        <div className="bg-white p-3.5 rounded-xl border border-gray-200 shadow-xs flex items-center gap-3">
          <div className="p-2 bg-purple-50 text-purple-700 rounded-lg">
            <Heading className="w-5 h-5" />
          </div>
          <div>
            <div className="text-xl font-bold text-gray-900">{model.summary.total_headings || 0}</div>
            <div className="text-xs text-gray-500">Headings</div>
          </div>
        </div>

        <div className="bg-white p-3.5 rounded-xl border border-gray-200 shadow-xs flex items-center gap-3">
          <div className="p-2 bg-gray-50 text-gray-700 rounded-lg">
            <FileText className="w-5 h-5" />
          </div>
          <div>
            <div className="text-xl font-bold text-gray-900">{model.summary.total_paragraphs || 0}</div>
            <div className="text-xs text-gray-500">Paragraphs</div>
          </div>
        </div>

        <div className="bg-white p-3.5 rounded-xl border border-gray-200 shadow-xs flex items-center gap-3">
          <div className="p-2 bg-blue-50 text-blue-700 rounded-lg">
            <TableIcon className="w-5 h-5" />
          </div>
          <div>
            <div className="text-xl font-bold text-gray-900">{model.summary.total_tables || 0}</div>
            <div className="text-xs text-gray-500">Tables</div>
          </div>
        </div>

        <div className="bg-white p-3.5 rounded-xl border border-gray-200 shadow-xs flex items-center gap-3">
          <div className="p-2 bg-emerald-50 text-emerald-700 rounded-lg">
            <ImageIcon className="w-5 h-5" />
          </div>
          <div>
            <div className="text-xl font-bold text-gray-900">{model.summary.total_images || 0}</div>
            <div className="text-xs text-gray-500">Images</div>
          </div>
        </div>

        <div className="bg-white p-3.5 rounded-xl border border-gray-200 shadow-xs flex items-center gap-3">
          <div className="p-2 bg-amber-50 text-amber-700 rounded-lg">
            <Link2 className="w-5 h-5" />
          </div>
          <div>
            <div className="text-xl font-bold text-gray-900">{model.summary.total_links || 0}</div>
            <div className="text-xs text-gray-500">Hyperlinks</div>
          </div>
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div className="flex flex-col sm:flex-row gap-3 items-center justify-between bg-white p-3.5 rounded-xl border border-gray-200 shadow-xs">
        <div className="flex items-center gap-2 flex-wrap w-full sm:w-auto">
          <Filter className="w-4 h-4 text-gray-400" />
          {['all', 'heading', 'paragraph', 'table', 'image', 'hyperlink'].map((type) => (
            <button
              key={type}
              onClick={() => setFilterType(type)}
              className={`px-3 py-1.5 text-xs font-semibold rounded-lg capitalize transition-colors ${
                filterType === type
                  ? 'bg-blue-600 text-white shadow-xs'
                  : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
              }`}
            >
              {type === 'all' ? `All (${model.elements.length})` : `${type}s`}
            </button>
          ))}
        </div>

        <div className="relative w-full sm:w-72">
          <Search className="w-4 h-4 text-gray-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search structural elements..."
            className="w-full pl-9 pr-3 py-1.5 text-xs bg-gray-50 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:bg-white"
          />
        </div>
      </div>

      {/* Elements List */}
      <div className="bg-white rounded-xl border border-gray-200 shadow-xs overflow-hidden divide-y divide-gray-100">
        {filteredElements.length === 0 ? (
          <div className="p-8 text-center text-gray-400 text-sm">
            No document elements match your search or filter.
          </div>
        ) : (
          filteredElements.map((elem) => (
            <div
              key={elem.id}
              className="p-3.5 hover:bg-gray-50/80 transition-colors flex flex-col sm:flex-row sm:items-center justify-between gap-3"
            >
              <div className="flex items-start gap-3 flex-1 min-w-0">
                <div className="p-2 bg-gray-50 rounded-lg border border-gray-100 shrink-0 mt-0.5">
                  {getIcon(elem.type)}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-semibold text-xs text-gray-900 truncate">
                      {elem.label}
                    </span>
                    <span className="text-[10px] uppercase font-mono px-1.5 py-0.5 rounded bg-gray-100 text-gray-600">
                      {elem.type}
                    </span>
                    <span className="text-[10px] text-gray-400 font-mono">
                      {elem.id} • {elem.location}
                    </span>
                  </div>

                  {typeof elem.content === 'string' && (
                    <p className="text-xs text-gray-700 mt-1 line-clamp-2 font-serif bg-slate-50/60 p-1.5 rounded border border-slate-100">
                      {elem.content}
                    </p>
                  )}

                  {elem.type === 'table' && elem.metadata?.headers && (
                    <div className="flex items-center gap-1.5 mt-1.5 flex-wrap">
                      <span className="text-[11px] text-gray-500 font-medium">Columns:</span>
                      {elem.metadata.headers.map((h: string, idx: number) => (
                        <span
                          key={idx}
                          className="text-[10px] bg-blue-50 text-blue-700 px-1.5 py-0.5 rounded border border-blue-100"
                        >
                          {h || `Col ${idx + 1}`}
                        </span>
                      ))}
                    </div>
                  )}

                  {elem.formatting && (
                    <div className="flex items-center gap-2 mt-1 text-[10px] text-gray-400">
                      {elem.formatting.font_name && <span>Font: {elem.formatting.font_name}</span>}
                      {elem.formatting.font_size_pt && <span>{elem.formatting.font_size_pt}pt</span>}
                      {elem.formatting.is_bold && <span className="font-bold text-gray-600">Bold</span>}
                      {elem.formatting.is_italic && <span className="italic text-gray-600">Italic</span>}
                    </div>
                  )}
                </div>
              </div>

              {/* Action Buttons */}
              <div className="flex items-center gap-1.5 shrink-0 self-end sm:self-center flex-wrap">
                {elem.capabilities.map((cap) => {
                  let buttonColor = 'bg-gray-100 hover:bg-gray-200 text-gray-700';
                  let icon = null;

                  if (cap === 'edit_text') {
                    buttonColor = 'bg-purple-50 hover:bg-purple-100 text-purple-700 border border-purple-200';
                    icon = <Edit3 className="w-3 h-3" />;
                  } else if (cap === 'replace_text') {
                    buttonColor = 'bg-blue-50 hover:bg-blue-100 text-blue-700 border border-blue-200';
                    icon = <Replace className="w-3 h-3" />;
                  } else if (cap === 'delete_paragraph') {
                    buttonColor = 'bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200';
                    icon = <Trash2 className="w-3 h-3" />;
                  } else if (cap === 'insert_paragraph') {
                    buttonColor = 'bg-emerald-50 hover:bg-emerald-100 text-emerald-700 border border-emerald-200';
                    icon = <PlusCircle className="w-3 h-3" />;
                  }

                  return (
                    <button
                      key={cap}
                      onClick={() => handleActionClick(cap, elem)}
                      className={`px-2 py-1 text-[11px] font-medium rounded-lg flex items-center gap-1 transition-all cursor-pointer ${buttonColor}`}
                    >
                      {icon}
                      <span>{cap.replace(/_/g, ' ')}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          ))
        )}
      </div>

      {/* ================================================================= */}
      {/* 1. DIRECT EDIT TEXT MODAL                                         */}
      {/* ================================================================= */}
      {editingElement && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-xl w-full p-6 shadow-2xl border border-gray-200 space-y-4">
            <div className="flex items-center justify-between border-b pb-3">
              <div>
                <h3 className="text-base font-bold text-gray-900 flex items-center gap-2">
                  <Edit3 className="w-4 h-4 text-purple-600" />
                  Direct Edit: {editingElement.label}
                </h3>
                <p className="text-xs text-gray-500 font-mono mt-0.5">
                  ID: {editingElement.id} • {editingElement.location}
                </p>
              </div>
              <button
                onClick={() => setEditingElement(null)}
                className="text-gray-400 hover:text-gray-600 p-1 rounded-lg"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {errorMessage && (
              <div className="p-3 bg-rose-50 border border-rose-200 text-rose-800 rounded-xl text-xs flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
                <span>{errorMessage}</span>
              </div>
            )}

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-gray-700">Paragraph Content</label>
              <textarea
                value={editTextValue}
                onChange={(e) => setEditTextValue(e.target.value)}
                rows={5}
                className="w-full text-xs p-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-purple-500 focus:outline-none font-serif leading-relaxed"
                placeholder="Enter new text for this paragraph..."
              />
              <p className="text-[11px] text-gray-400 italic">
                Preserves original paragraph style and run-level formatting.
              </p>
            </div>

            <div className="flex justify-end gap-2.5 pt-2 border-t">
              <button
                onClick={() => setEditingElement(null)}
                disabled={isSubmitting}
                className="px-4 py-2 text-xs font-medium text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-xl cursor-pointer"
              >
                Cancel
              </button>
              <button
                onClick={handleSaveDirectEdit}
                disabled={isSubmitting}
                className="px-4 py-2 text-xs font-semibold text-white bg-purple-600 hover:bg-purple-700 rounded-xl flex items-center gap-1.5 shadow-sm cursor-pointer disabled:opacity-50"
              >
                {isSubmitting && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                Save Changes
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ================================================================= */}
      {/* 2. TARGETED TEXT REPLACEMENT MODAL                                */}
      {/* ================================================================= */}
      {replacingElement && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-xl w-full p-6 shadow-2xl border border-gray-200 space-y-4">
            <div className="flex items-center justify-between border-b pb-3">
              <div>
                <h3 className="text-base font-bold text-gray-900 flex items-center gap-2">
                  <Replace className="w-4 h-4 text-blue-600" />
                  Targeted Text Replacement
                </h3>
                <p className="text-xs text-gray-500 font-mono mt-0.5">
                  Target: {replacingElement.label} ({replacingElement.id})
                </p>
              </div>
              <button
                onClick={() => setReplacingElement(null)}
                className="text-gray-400 hover:text-gray-600 p-1 rounded-lg"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {errorMessage && (
              <div className="p-3 bg-rose-50 border border-rose-200 text-rose-800 rounded-xl text-xs flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
                <span>{errorMessage}</span>
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="space-y-1">
                <label className="text-xs font-semibold text-gray-700">Find Text</label>
                <input
                  type="text"
                  value={findText}
                  onChange={(e) => {
                    setFindText(e.target.value);
                    setPreviewPlanResult(null);
                  }}
                  placeholder="Text to locate..."
                  className="w-full text-xs p-2.5 border border-gray-300 rounded-xl focus:ring-2 focus:ring-blue-500 focus:outline-none"
                />
              </div>

              <div className="space-y-1">
                <label className="text-xs font-semibold text-gray-700">Replacement Text</label>
                <input
                  type="text"
                  value={replaceText}
                  onChange={(e) => {
                    setReplaceText(e.target.value);
                    setPreviewPlanResult(null);
                  }}
                  placeholder="Substitute text..."
                  className="w-full text-xs p-2.5 border border-gray-300 rounded-xl focus:ring-2 focus:ring-blue-500 focus:outline-none"
                />
              </div>
            </div>

            <div className="space-y-1">
              <label className="text-xs font-semibold text-gray-700">Replacement Scope</label>
              <div className="flex items-center gap-3">
                <label className="flex items-center gap-2 text-xs text-gray-700 cursor-pointer">
                  <input
                    type="radio"
                    name="scope"
                    value="element"
                    checked={replaceScope === 'element'}
                    onChange={() => {
                      setReplaceScope('element');
                      setPreviewPlanResult(null);
                    }}
                    className="text-blue-600 focus:ring-blue-500"
                  />
                  <span>Only in this element ({replacingElement.id})</span>
                </label>
                <label className="flex items-center gap-2 text-xs text-gray-700 cursor-pointer">
                  <input
                    type="radio"
                    name="scope"
                    value="document"
                    checked={replaceScope === 'document'}
                    onChange={() => {
                      setReplaceScope('document');
                      setPreviewPlanResult(null);
                    }}
                    className="text-blue-600 focus:ring-blue-500"
                  />
                  <span>Across entire document</span>
                </label>
              </div>
            </div>

            {/* Live Preview / Match Count Display */}
            {previewPlanResult && (
              <div className="p-3 bg-blue-50 border border-blue-200 rounded-xl space-y-2 text-xs">
                <div className="flex items-center justify-between font-semibold text-blue-900">
                  <span>Match Count & Proposed Changes</span>
                  <span className="bg-blue-200 text-blue-800 px-2 py-0.5 rounded-full text-[11px]">
                    {previewPlanResult.preview_items.length} occurrence(s) found
                  </span>
                </div>
                {previewPlanResult.preview_items.map((item, idx) => (
                  <div key={idx} className="bg-white p-2 rounded-lg border border-blue-100 text-[11px] space-y-0.5">
                    <div className="font-mono text-gray-500">{item.location}</div>
                    <div className="text-rose-600 line-through truncate">{String(item.before)}</div>
                    <div className="text-emerald-700 font-medium truncate">{String(item.after)}</div>
                  </div>
                ))}
              </div>
            )}

            <div className="flex justify-between items-center pt-2 border-t">
              <button
                type="button"
                onClick={handlePreviewReplace}
                disabled={isPreviewingReplace || !findText.trim()}
                className="px-3 py-1.5 text-xs font-medium text-blue-700 bg-blue-50 hover:bg-blue-100 rounded-lg flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
              >
                {isPreviewingReplace && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                Check Matches
              </button>

              <div className="flex items-center gap-2">
                <button
                  onClick={() => setReplacingElement(null)}
                  disabled={isSubmitting}
                  className="px-4 py-2 text-xs font-medium text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-xl cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  onClick={handleApplyReplace}
                  disabled={isSubmitting || !findText.trim()}
                  className="px-4 py-2 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-xl flex items-center gap-1.5 shadow-sm cursor-pointer disabled:opacity-50"
                >
                  {isSubmitting && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  Apply Replacement
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ================================================================= */}
      {/* 3. DELETE PARAGRAPH CONFIRMATION MODAL                            */}
      {/* ================================================================= */}
      {deletingElement && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl border border-gray-200 space-y-4">
            <div className="flex items-center gap-3 text-rose-600 border-b pb-3">
              <div className="p-2 bg-rose-50 rounded-xl">
                <Trash2 className="w-6 h-6" />
              </div>
              <div>
                <h3 className="text-base font-bold text-gray-900">Delete Paragraph</h3>
                <p className="text-xs text-gray-500 font-mono">
                  {deletingElement.id} • {deletingElement.location}
                </p>
              </div>
            </div>

            {errorMessage && (
              <div className="p-3 bg-rose-50 border border-rose-200 text-rose-800 rounded-xl text-xs flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
                <span>{errorMessage}</span>
              </div>
            )}

            <p className="text-xs text-gray-600">
              Are you sure you want to delete this paragraph? This operation removes the element from the document.
            </p>

            {typeof deletingElement.content === 'string' && (
              <div className="p-3 bg-gray-50 rounded-xl border border-gray-200 text-xs text-gray-700 font-serif italic max-h-32 overflow-y-auto">
                "{deletingElement.content}"
              </div>
            )}

            <div className="flex justify-end gap-2.5 pt-2 border-t">
              <button
                onClick={() => setDeletingElement(null)}
                disabled={isSubmitting}
                className="px-4 py-2 text-xs font-medium text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-xl cursor-pointer"
              >
                Cancel
              </button>
              <button
                onClick={handleConfirmDelete}
                disabled={isSubmitting}
                className="px-4 py-2 text-xs font-semibold text-white bg-rose-600 hover:bg-rose-700 rounded-xl flex items-center gap-1.5 shadow-sm cursor-pointer disabled:opacity-50"
              >
                {isSubmitting && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                Confirm Delete
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ================================================================= */}
      {/* 4. INSERT PARAGRAPH MODAL                                         */}
      {/* ================================================================= */}
      {insertingElement && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-xl w-full p-6 shadow-2xl border border-gray-200 space-y-4">
            <div className="flex items-center justify-between border-b pb-3">
              <div>
                <h3 className="text-base font-bold text-gray-900 flex items-center gap-2">
                  <PlusCircle className="w-4 h-4 text-emerald-600" />
                  Insert New Paragraph
                </h3>
                <p className="text-xs text-gray-500 font-mono mt-0.5">
                  Adjacent to: {insertingElement.label} ({insertingElement.id})
                </p>
              </div>
              <button
                onClick={() => setInsertingElement(null)}
                className="text-gray-400 hover:text-gray-600 p-1 rounded-lg"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {errorMessage && (
              <div className="p-3 bg-rose-50 border border-rose-200 text-rose-800 rounded-xl text-xs flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
                <span>{errorMessage}</span>
              </div>
            )}

            <div className="space-y-1">
              <label className="text-xs font-semibold text-gray-700">Insertion Position</label>
              <div className="flex items-center gap-4">
                <label className="flex items-center gap-2 text-xs text-gray-700 cursor-pointer">
                  <input
                    type="radio"
                    name="insertPos"
                    value="before"
                    checked={insertPosition === 'before'}
                    onChange={() => setInsertPosition('before')}
                    className="text-emerald-600 focus:ring-emerald-500"
                  />
                  <span>Insert Before this paragraph</span>
                </label>
                <label className="flex items-center gap-2 text-xs text-gray-700 cursor-pointer">
                  <input
                    type="radio"
                    name="insertPos"
                    value="after"
                    checked={insertPosition === 'after'}
                    onChange={() => setInsertPosition('after')}
                    className="text-emerald-600 focus:ring-emerald-500"
                  />
                  <span>Insert After this paragraph</span>
                </label>
              </div>
            </div>

            <div className="space-y-1">
              <label className="text-xs font-semibold text-gray-700">Paragraph Content</label>
              <textarea
                value={insertText}
                onChange={(e) => setInsertText(e.target.value)}
                rows={4}
                className="w-full text-xs p-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-emerald-500 focus:outline-none font-serif leading-relaxed"
                placeholder="Type the text of the new paragraph..."
              />
              <p className="text-[11px] text-gray-400 italic">
                The new paragraph automatically inherits the paragraph style and formatting of the target paragraph.
              </p>
            </div>

            <div className="flex justify-end gap-2.5 pt-2 border-t">
              <button
                onClick={() => setInsertingElement(null)}
                disabled={isSubmitting}
                className="px-4 py-2 text-xs font-medium text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-xl cursor-pointer"
              >
                Cancel
              </button>
              <button
                onClick={handleConfirmInsert}
                disabled={isSubmitting || !insertText.trim()}
                className="px-4 py-2 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-700 rounded-xl flex items-center gap-1.5 shadow-sm cursor-pointer disabled:opacity-50"
              >
                {isSubmitting && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                Insert Paragraph
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
