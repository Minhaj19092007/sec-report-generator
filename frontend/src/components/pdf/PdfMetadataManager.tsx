import React, { useState, useEffect } from 'react';
import { ShieldCheck, Save, Trash2, Check, AlertCircle, Loader2 } from 'lucide-react';
import { executePdfPlan } from '../../services/pdfApi';
import type { PdfStructuralModel, PdfOperationPlan, PdfOperation } from '../../types/pdfTypes';

interface PdfMetadataManagerProps {
  model: PdfStructuralModel;
  onModelUpdated: (updatedModel: PdfStructuralModel) => void;
}

export const PdfMetadataManager: React.FC<PdfMetadataManagerProps> = ({ model, onModelUpdated }) => {
  const [title, setTitle] = useState(model.metadata?.title || '');
  const [author, setAuthor] = useState(model.metadata?.author || '');
  const [subject, setSubject] = useState(model.metadata?.subject || '');
  const [keywords, setKeywords] = useState(model.metadata?.keywords || '');

  const [isSaving, setIsSaving] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [showClearConfirm, setShowClearConfirm] = useState(false);

  useEffect(() => {
    setTitle(model.metadata?.title || '');
    setAuthor(model.metadata?.author || '');
    setSubject(model.metadata?.subject || '');
    setKeywords(model.metadata?.keywords || '');
  }, [model.metadata]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSaving(true);
    setErrorMessage(null);
    setSuccessMessage(null);

    try {
      const op: PdfOperation = {
        op_id: `meta_${Date.now()}`,
        op_type: 'metadata_update',
        description: 'Update document metadata',
        parameters: {
          title: title.trim() || undefined,
          author: author.trim() || undefined,
          subject: subject.trim() || undefined,
          keywords: keywords.trim() || undefined,
        },
        is_destructive: false,
        requires_confirmation: false,
      };

      const plan: PdfOperationPlan = {
        plan_id: `plan_${Date.now()}`,
        session_id: model.session_id,
        operations: [op],
        preview_items: [],
        affected_counts: {},
        requires_confirmation: false,
        warnings: [],
      };

      const updated = await executePdfPlan(model.session_id, {
        plan,
        confirmed: true,
      });

      onModelUpdated(updated);
      setSuccessMessage('Document metadata saved successfully!');
      setTimeout(() => setSuccessMessage(null), 4000);
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to update metadata.');
    } finally {
      setIsSaving(false);
    }
  };

  const handleClearMetadata = async () => {
    setIsSaving(true);
    setErrorMessage(null);
    setSuccessMessage(null);
    setShowClearConfirm(false);

    try {
      const op: PdfOperation = {
        op_id: `clear_meta_${Date.now()}`,
        op_type: 'metadata_clear',
        description: 'Sanitize and clear all document metadata',
        parameters: {},
        is_destructive: false,
        requires_confirmation: false,
      };

      const plan: PdfOperationPlan = {
        plan_id: `plan_${Date.now()}`,
        session_id: model.session_id,
        operations: [op],
        preview_items: [],
        affected_counts: {},
        requires_confirmation: false,
        warnings: [],
      };

      const updated = await executePdfPlan(model.session_id, {
        plan,
        confirmed: true,
      });

      onModelUpdated(updated);
      setTitle('');
      setAuthor('');
      setSubject('');
      setKeywords('');
      setSuccessMessage('All metadata has been sanitized and cleared!');
      setTimeout(() => setSuccessMessage(null), 4000);
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to clear metadata.');
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      {/* Overview Card */}
      <div className="bg-white rounded-2xl p-6 border border-gray-200 shadow-sm">
        <div className="flex items-center justify-between pb-4 border-b border-gray-100">
          <div>
            <h2 className="text-lg font-bold text-gray-900 flex items-center space-x-2">
              <ShieldCheck className="w-5 h-5 text-indigo-600" />
              <span>Document Metadata & Privacy</span>
            </h2>
            <p className="text-xs text-gray-500 mt-0.5">
              Inspect, modify, or redact metadata properties attached to this PDF file.
            </p>
          </div>

          <button
            type="button"
            onClick={() => setShowClearConfirm(true)}
            disabled={isSaving}
            className="flex items-center space-x-1.5 px-3 py-1.5 text-xs font-medium text-red-600 hover:text-red-700 bg-red-50 hover:bg-red-100 border border-red-200 rounded-lg transition-colors disabled:opacity-50"
          >
            <Trash2 className="w-3.5 h-3.5" />
            <span>Sanitize / Clear All</span>
          </button>
        </div>

        {/* Notifications */}
        {successMessage && (
          <div className="mt-4 p-3 bg-emerald-50 border border-emerald-200 rounded-xl flex items-center space-x-2 text-xs text-emerald-800">
            <Check className="w-4 h-4 text-emerald-600 flex-shrink-0" />
            <span>{successMessage}</span>
          </div>
        )}

        {errorMessage && (
          <div className="mt-4 p-3 bg-red-50 border border-red-200 rounded-xl flex items-center space-x-2 text-xs text-red-800">
            <AlertCircle className="w-4 h-4 text-red-600 flex-shrink-0" />
            <span>{errorMessage}</span>
          </div>
        )}

        {/* Editable Form */}
        <form onSubmit={handleSave} className="mt-6 space-y-4">
          <div>
            <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
              Document Title
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Annual Departmental Review"
              className="w-full px-3.5 py-2 text-sm bg-gray-50 border border-gray-200 rounded-xl focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 transition-all"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                Author
              </label>
              <input
                type="text"
                value={author}
                onChange={(e) => setAuthor(e.target.value)}
                placeholder="e.g. Dr. Jane Doe"
                className="w-full px-3.5 py-2 text-sm bg-gray-50 border border-gray-200 rounded-xl focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 transition-all"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
                Subject
              </label>
              <input
                type="text"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="e.g. Academic Research & Innovation"
                className="w-full px-3.5 py-2 text-sm bg-gray-50 border border-gray-200 rounded-xl focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 transition-all"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
              Keywords (comma-separated)
            </label>
            <input
              type="text"
              value={keywords}
              onChange={(e) => setKeywords(e.target.value)}
              placeholder="e.g. report, electronics, engineering, 2026"
              className="w-full px-3.5 py-2 text-sm bg-gray-50 border border-gray-200 rounded-xl focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 transition-all"
            />
          </div>

          {/* Read-Only System Metadata */}
          <div className="mt-6 pt-5 border-t border-gray-100">
            <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-3">
              Read-Only Producer Information
            </h3>
            <div className="grid grid-cols-2 gap-3 text-xs bg-gray-50 p-4 rounded-xl border border-gray-100">
              <div>
                <span className="text-gray-400">Creator: </span>
                <span className="font-mono text-gray-700">{model.metadata?.creator || 'None'}</span>
              </div>
              <div>
                <span className="text-gray-400">Producer: </span>
                <span className="font-mono text-gray-700">{model.metadata?.producer || 'None'}</span>
              </div>
              <div>
                <span className="text-gray-400">Creation Date: </span>
                <span className="font-mono text-gray-700">{model.metadata?.creation_date || 'Unknown'}</span>
              </div>
              <div>
                <span className="text-gray-400">Modified Date: </span>
                <span className="font-mono text-gray-700">{model.metadata?.modification_date || 'Unknown'}</span>
              </div>
            </div>
          </div>

          {/* Submit Action */}
          <div className="pt-4 flex justify-end">
            <button
              type="submit"
              disabled={isSaving}
              className="flex items-center space-x-2 px-5 py-2.5 text-sm font-semibold text-white bg-indigo-600 hover:bg-indigo-700 rounded-xl transition-colors shadow-sm disabled:opacity-50"
            >
              {isSaving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
              <span>Save Metadata</span>
            </button>
          </div>
        </form>
      </div>

      {/* Confirmation Modal for Clear */}
      {showClearConfirm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl border border-gray-100 animate-fadeIn">
            <div className="flex items-center space-x-3 text-red-600 mb-3">
              <div className="p-2.5 bg-red-100 rounded-full">
                <Trash2 className="w-6 h-6" />
              </div>
              <h3 className="text-lg font-bold text-gray-900">Sanitize All Metadata?</h3>
            </div>

            <p className="text-sm text-gray-600 mb-4 leading-relaxed">
              This action will erase the title, author, subject, keywords, creator, and producer from the PDF file.
            </p>

            <div className="flex items-center justify-end space-x-3">
              <button
                type="button"
                onClick={() => setShowClearConfirm(false)}
                className="px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-100 rounded-xl transition-colors"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleClearMetadata}
                className="px-4 py-2 text-sm font-semibold text-white bg-red-600 hover:bg-red-700 rounded-xl transition-colors shadow-sm"
              >
                Yes, Sanitize Metadata
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
