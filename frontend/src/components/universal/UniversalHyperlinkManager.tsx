import React, { useState } from 'react';
import {
  Link2,
  Edit2,
  Trash2,
  Check,
  AlertTriangle,
  CheckCircle2,
} from 'lucide-react';
import type {
  DocumentStructuralModel,
  HyperlinkElement,
  OperationPlan,
  UniversalOperation,
} from '../../types';
import { executeOperationPlan } from '../../services/api';

interface UniversalHyperlinkManagerProps {
  model: DocumentStructuralModel;
  onModelUpdated: (updatedModel: DocumentStructuralModel) => void;
}

export const UniversalHyperlinkManager: React.FC<UniversalHyperlinkManagerProps> = ({
  model,
  onModelUpdated,
}) => {
  const [editingLinkId, setEditingLinkId] = useState<string | null>(null);
  const [editUrl, setEditUrl] = useState<string>('');
  const [editText, setEditText] = useState<string>('');
  const [isProcessing, setIsProcessing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const startEdit = (link: HyperlinkElement) => {
    setEditingLinkId(link.link_id);
    setEditUrl(link.url);
    setEditText(link.text);
    setError(null);
    setSuccess(null);
  };

  const cancelEdit = () => {
    setEditingLinkId(null);
    setEditUrl('');
    setEditText('');
  };

  const saveEdit = async (link: HyperlinkElement) => {
    setError(null);
    setSuccess(null);
    setIsProcessing(true);

    try {
      const op: UniversalOperation = {
        op_id: `op_edit_link_${Date.now()}`,
        op_type: 'link_edit',
        description: `Update hyperlink at ${link.location}`,
        target_element_ids: [link.link_id],
        parameters: {
          link_id: link.link_id,
          r_id: link.r_id,
          new_url: editUrl,
          new_text: editText,
        },
      };

      const plan: OperationPlan = {
        plan_id: `plan_${Date.now()}`,
        session_id: model.session_id,
        user_instruction: `Update hyperlink at ${link.location}`,
        operations: [op],
        preview_items: [],
        affected_counts: {},
        requires_confirmation: false,
        warnings: [],
      };

      const updated = await executeOperationPlan(model.session_id, plan, true);
      onModelUpdated(updated);
      setSuccess(`Hyperlink updated successfully!`);
      setEditingLinkId(null);
    } catch (err: any) {
      setError(err.message || 'Failed to update hyperlink.');
    } finally {
      setIsProcessing(false);
    }
  };

  const removeLink = async (link: HyperlinkElement) => {
    if (!window.confirm(`Remove link destination from "${link.text}"? The displayed text will be preserved.`)) return;

    setError(null);
    setSuccess(null);
    setIsProcessing(true);

    try {
      const op: UniversalOperation = {
        op_id: `op_rem_link_${Date.now()}`,
        op_type: 'link_remove',
        description: `Remove hyperlink at ${link.location}`,
        target_element_ids: [link.link_id],
        parameters: {
          link_id: link.link_id,
          r_id: link.r_id,
        },
      };

      const plan: OperationPlan = {
        plan_id: `plan_${Date.now()}`,
        session_id: model.session_id,
        user_instruction: `Remove hyperlink at ${link.location}`,
        operations: [op],
        preview_items: [],
        affected_counts: {},
        requires_confirmation: false,
        warnings: [],
      };

      const updated = await executeOperationPlan(model.session_id, plan, true);
      onModelUpdated(updated);
      setSuccess(`Hyperlink removed while preserving visible text.`);
    } catch (err: any) {
      setError(err.message || 'Failed to remove hyperlink.');
    } finally {
      setIsProcessing(false);
    }
  };

  if (model.links.length === 0) {
    return (
      <div className="bg-white p-12 rounded-2xl border border-gray-200 text-center text-gray-500">
        <Link2 className="w-10 h-10 mx-auto text-gray-300 mb-2" />
        <p className="text-sm font-semibold text-gray-700">No hyperlinks detected in this document.</p>
        <p className="text-xs text-gray-400 mt-1">Links inside paragraphs and tables will appear here.</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="bg-white p-4 rounded-2xl border border-gray-200 shadow-xs flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-amber-50 text-amber-700 rounded-xl">
            <Link2 className="w-5 h-5" />
          </div>
          <div>
            <div className="text-sm font-bold text-gray-900">
              Hyperlink & Reference Manager ({model.links.length} links)
            </div>
            <div className="text-xs text-gray-500">
              Modify destination URLs or displayed anchor text without breaking formatting.
            </div>
          </div>
        </div>
      </div>

      {error && (
        <div className="p-3 bg-red-50 text-red-700 text-xs border border-red-200 rounded-xl flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          {error}
        </div>
      )}
      {success && (
        <div className="p-3 bg-emerald-50 text-emerald-700 text-xs border border-emerald-200 rounded-xl flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          {success}
        </div>
      )}

      <div className="bg-white rounded-2xl border border-gray-200 shadow-xs overflow-hidden divide-y divide-gray-100">
        {model.links.map((link) => {
          const isEditing = editingLinkId === link.link_id;
          return (
            <div key={link.link_id} className="p-4 hover:bg-gray-50/50 transition-colors">
              {isEditing ? (
                <div className="space-y-3">
                  <div className="text-xs font-semibold text-gray-700">Editing Link at {link.location}</div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div className="space-y-1">
                      <label className="text-[10px] uppercase font-bold text-gray-500">Displayed Anchor Text</label>
                      <input
                        type="text"
                        value={editText}
                        onChange={(e) => setEditText(e.target.value)}
                        className="w-full text-xs bg-gray-50 border border-gray-200 rounded-lg px-2.5 py-1.5 focus:bg-white"
                      />
                    </div>
                    <div className="space-y-1">
                      <label className="text-[10px] uppercase font-bold text-gray-500">Target Destination URL</label>
                      <input
                        type="text"
                        value={editUrl}
                        onChange={(e) => setEditUrl(e.target.value)}
                        className="w-full text-xs bg-gray-50 border border-gray-200 rounded-lg px-2.5 py-1.5 focus:bg-white font-mono"
                      />
                    </div>
                  </div>

                  <div className="flex items-center justify-end gap-2 pt-1">
                    <button
                      onClick={cancelEdit}
                      disabled={isProcessing}
                      className="px-3 py-1 text-xs text-gray-600 hover:bg-gray-100 rounded-lg"
                    >
                      Cancel
                    </button>
                    <button
                      onClick={() => saveEdit(link)}
                      disabled={isProcessing}
                      className="px-3.5 py-1 bg-blue-600 hover:bg-blue-700 text-white font-semibold text-xs rounded-lg flex items-center gap-1"
                    >
                      <Check className="w-3.5 h-3.5" />
                      Save Link
                    </button>
                  </div>
                </div>
              ) : (
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="space-y-1 min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-xs text-blue-700 hover:underline">
                        {link.text}
                      </span>
                      <span className="text-[10px] text-gray-400 font-mono">({link.location})</span>
                    </div>
                    <div className="text-xs text-gray-500 font-mono truncate max-w-md">
                      {link.url}
                    </div>
                  </div>

                  <div className="flex items-center gap-2 self-end sm:self-center">
                    <button
                      onClick={() => startEdit(link)}
                      className="px-2.5 py-1 text-xs text-gray-700 bg-gray-100 hover:bg-blue-50 hover:text-blue-600 rounded-lg flex items-center gap-1 transition-colors"
                    >
                      <Edit2 className="w-3.5 h-3.5" />
                      Edit
                    </button>
                    <button
                      onClick={() => removeLink(link)}
                      className="p-1 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                      title="Remove link and preserve text"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};
