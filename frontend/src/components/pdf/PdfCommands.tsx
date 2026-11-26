import React, { useState } from 'react';
import {
  Sparkles,
  Send,
  AlertTriangle,
  CheckCircle2,
  ArrowRight,
  Loader2,
} from 'lucide-react';
import { interpretPdfCommand, executePdfPlan } from '../../services/pdfApi';
import type { PdfStructuralModel, PdfOperationPlan } from '../../types/pdfTypes';

interface PdfCommandsProps {
  model: PdfStructuralModel;
  onModelUpdated: (updatedModel: PdfStructuralModel) => void;
}

const EXAMPLE_COMMANDS = [
  'Rotate all pages by 90 degrees clockwise',
  'Rotate page 1 by 180 degrees',
  'Delete page 2',
  'Insert a blank page at position 2',
  'Update title to Annual Engineering Summary',
  'Sanitize and clear all metadata',
  'Remove all hyperlinks',
];

export const PdfCommands: React.FC<PdfCommandsProps> = ({ model, onModelUpdated }) => {
  const [commandText, setCommandText] = useState('');
  const [isInterpreting, setIsInterpreting] = useState(false);
  const [isExecuting, setIsExecuting] = useState(false);
  const [plan, setPlan] = useState<PdfOperationPlan | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const handleInterpret = async (cmdToRun?: string) => {
    const text = (cmdToRun !== undefined ? cmdToRun : commandText).trim();
    if (!text) return;

    setError(null);
    setSuccessMsg(null);
    setPlan(null);
    setIsInterpreting(true);

    try {
      const generatedPlan = await interpretPdfCommand(model.session_id, {
        command: text,
      });
      setPlan(generatedPlan);
      if (generatedPlan.operations.length === 0) {
        setError(
          generatedPlan.warnings[0] ||
            'Could not understand this command. Please try one of the suggested formats below.'
        );
      }
    } catch (err: any) {
      setError(err.message || 'Failed to interpret command.');
    } finally {
      setIsInterpreting(false);
    }
  };

  const handleExecute = async () => {
    if (!plan) return;

    setError(null);
    setIsExecuting(true);

    try {
      const updated = await executePdfPlan(model.session_id, {
        plan,
        confirmed: true,
      });

      onModelUpdated(updated);
      setSuccessMsg(`Successfully executed: "${plan.user_instruction || 'PDF operation'}"`);
      setPlan(null);
      setCommandText('');
      setTimeout(() => setSuccessMsg(null), 4000);
    } catch (err: any) {
      setError(err.message || 'Failed to execute operation plan.');
    } finally {
      setIsExecuting(false);
    }
  };

  const handleCancelPlan = () => {
    setPlan(null);
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Command Input Card */}
      <div className="bg-white rounded-2xl p-6 border border-gray-200 shadow-sm">
        <div className="flex items-center space-x-2.5 mb-2">
          <div className="p-2 bg-indigo-50 text-indigo-600 rounded-lg">
            <Sparkles className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-gray-900">Natural-Language PDF Commands</h2>
            <p className="text-xs text-gray-500">
              Instruct the system in plain English to rotate, delete, insert pages, sanitize metadata, or adjust links.
            </p>
          </div>
        </div>

        {/* Input box */}
        <div className="mt-4 flex gap-2">
          <div className="relative flex-1">
            <input
              type="text"
              value={commandText}
              onChange={(e) => setCommandText(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && !isInterpreting && handleInterpret()}
              placeholder="e.g. Rotate all pages 90 degrees clockwise or Delete page 2..."
              disabled={isInterpreting || isExecuting}
              className="w-full px-4 py-3 text-sm bg-gray-50 border border-gray-200 rounded-xl focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 transition-all"
            />
          </div>

          <button
            type="button"
            onClick={() => handleInterpret()}
            disabled={isInterpreting || isExecuting || !commandText.trim()}
            className="flex items-center space-x-2 px-5 py-3 text-sm font-semibold text-white bg-indigo-600 hover:bg-indigo-700 rounded-xl transition-colors shadow-sm disabled:opacity-50"
          >
            {isInterpreting ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Send className="w-4 h-4" />
            )}
            <span>Analyze</span>
          </button>
        </div>

        {/* Example Chips */}
        <div className="mt-4">
          <p className="text-[11px] font-semibold text-gray-400 uppercase tracking-wider mb-2">
            Suggested Actions:
          </p>
          <div className="flex flex-wrap gap-1.5">
            {EXAMPLE_COMMANDS.map((example, i) => (
              <button
                key={i}
                type="button"
                onClick={() => {
                  setCommandText(example);
                  handleInterpret(example);
                }}
                disabled={isInterpreting || isExecuting}
                className="text-xs text-gray-600 hover:text-indigo-600 bg-gray-50 hover:bg-indigo-50/70 border border-gray-200 hover:border-indigo-200 px-3 py-1.5 rounded-lg transition-colors"
              >
                {example}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Notifications */}
      {successMsg && (
        <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-xl flex items-center space-x-3 text-sm text-emerald-800 animate-fadeIn">
          <CheckCircle2 className="w-5 h-5 text-emerald-600 flex-shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      {error && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-xl flex items-start space-x-3 text-sm text-red-800 animate-fadeIn">
          <AlertTriangle className="w-5 h-5 text-red-600 flex-shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">Unable to Process Command</p>
            <p className="mt-0.5 text-xs text-red-700">{error}</p>
          </div>
        </div>
      )}

      {/* Operation Plan Preview Card */}
      {plan && plan.operations.length > 0 && (
        <div className="bg-white rounded-2xl p-6 border-2 border-indigo-100 shadow-md animate-fadeIn space-y-5">
          <div className="flex items-center justify-between border-b border-gray-100 pb-3">
            <div>
              <span className="text-[11px] font-mono font-bold text-indigo-600 uppercase tracking-wider bg-indigo-50 px-2 py-0.5 rounded">
                Proposed Action Plan
              </span>
              <h3 className="text-base font-bold text-gray-900 mt-1">
                {plan.user_instruction || 'PDF Operations'}
              </h3>
            </div>

            <div className="flex items-center space-x-2">
              <span className="text-xs font-medium text-gray-500">
                {plan.operations.length} {plan.operations.length === 1 ? 'operation' : 'operations'}
              </span>
            </div>
          </div>

          {/* Destructive Warning Confirmation Banner */}
          {plan.requires_confirmation && (
            <div className="p-4 bg-amber-50 border border-amber-200 rounded-xl flex items-start space-x-3 text-xs text-amber-900">
              <AlertTriangle className="w-5 h-5 text-amber-600 flex-shrink-0 mt-0.5" />
              <div>
                <p className="font-bold">Confirmation Required</p>
                <p className="mt-0.5">{plan.confirmation_message || 'This operation will permanently modify pages. Confirm below to proceed.'}</p>
              </div>
            </div>
          )}

          {/* Operations List */}
          <div className="space-y-2.5">
            <h4 className="text-xs font-semibold text-gray-700 uppercase tracking-wider">
              Planned Steps:
            </h4>
            {plan.operations.map((op, idx) => (
              <div
                key={op.op_id || idx}
                className="flex items-center justify-between p-3 bg-gray-50 rounded-xl border border-gray-200 text-xs"
              >
                <div className="flex items-center space-x-2.5">
                  <span className="w-5 h-5 rounded-full bg-indigo-100 text-indigo-700 flex items-center justify-center font-bold text-[10px]">
                    {idx + 1}
                  </span>
                  <div>
                    <span className="font-semibold text-gray-900">{op.description}</span>
                    <span className="ml-2 text-[10px] font-mono text-gray-500">({op.op_type})</span>
                  </div>
                </div>

                {op.is_destructive && (
                  <span className="text-[10px] font-semibold text-red-600 bg-red-50 border border-red-200 px-2 py-0.5 rounded">
                    Destructive
                  </span>
                )}
              </div>
            ))}
          </div>

          {/* Preview Items (Before vs After) */}
          {plan.preview_items.length > 0 && (
            <div className="space-y-2">
              <h4 className="text-xs font-semibold text-gray-700 uppercase tracking-wider">
                Predicted State Changes:
              </h4>
              <div className="grid grid-cols-1 gap-2">
                {plan.preview_items.map((item, idx) => (
                  <div
                    key={idx}
                    className="p-3 bg-indigo-50/40 rounded-xl border border-indigo-100 text-xs flex items-center justify-between"
                  >
                    <div>
                      <span className="font-medium text-gray-800">{item.location}</span>
                      <span className="text-gray-400 ml-1">({item.element_type})</span>
                    </div>

                    <div className="flex items-center space-x-2 font-mono text-[11px]">
                      <span className="text-gray-500 line-through">
                        {typeof item.before === 'object' ? JSON.stringify(item.before) : String(item.before)}
                      </span>
                      <ArrowRight className="w-3.5 h-3.5 text-indigo-500" />
                      <span className="font-bold text-indigo-700">
                        {typeof item.after === 'object' ? JSON.stringify(item.after) : String(item.after)}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Action buttons */}
          <div className="pt-3 border-t border-gray-100 flex items-center justify-end space-x-3">
            <button
              type="button"
              onClick={handleCancelPlan}
              disabled={isExecuting}
              className="px-4 py-2 text-xs font-semibold text-gray-600 hover:text-gray-800 hover:bg-gray-100 rounded-xl transition-colors"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={handleExecute}
              disabled={isExecuting}
              className={`flex items-center space-x-2 px-5 py-2 text-xs font-semibold text-white rounded-xl shadow-sm transition-colors ${
                plan.requires_confirmation
                  ? 'bg-amber-600 hover:bg-amber-700'
                  : 'bg-indigo-600 hover:bg-indigo-700'
              }`}
            >
              {isExecuting ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <CheckCircle2 className="w-3.5 h-3.5" />
              )}
              <span>{plan.requires_confirmation ? 'Confirm & Apply Changes' : 'Apply Changes'}</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
