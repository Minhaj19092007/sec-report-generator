import React, { useState } from 'react';
import {
  Sparkles,
  ArrowRight,
  AlertTriangle,
  CheckCircle2,
} from 'lucide-react';
import type {
  DocumentStructuralModel,
  OperationPlan,
} from '../../types';
import { interpretUniversalCommand, executeOperationPlan } from '../../services/api';

interface UniversalCommandsProps {
  model: DocumentStructuralModel;
  onModelUpdated: (updatedModel: DocumentStructuralModel) => void;
}

export const UniversalCommands: React.FC<UniversalCommandsProps> = ({
  model,
  onModelUpdated,
}) => {
  const [command, setCommand] = useState<string>('');
  const [selectedTableId, setSelectedTableId] = useState<string>(
    model.tables[0]?.table_id || ''
  );
  const [isInterpreting, setIsInterpreting] = useState<boolean>(false);
  const [isExecuting, setIsExecuting] = useState<boolean>(false);
  const [currentPlan, setCurrentPlan] = useState<OperationPlan | null>(null);
  const [userConfirmed, setUserConfirmed] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const suggestionChips = [
    'Remove all table rows where Place is Chennai',
    'Replace Chennai with Madurai in Place column',
    'Replace Chennai with Madurai everywhere in this document',
    'Remove duplicate records based on Register Number',
    'Sort this table by Name alphabetically',
    'Change the hyperlink destination to https://engineering.saveetha.com',
  ];

  const handleInterpret = async (cmdToRun?: string) => {
    const text = (cmdToRun || command).trim();
    if (!text) return;

    setError(null);
    setSuccessMsg(null);
    setIsInterpreting(true);
    setUserConfirmed(false);

    try {
      const plan = await interpretUniversalCommand(
        model.session_id,
        text,
        undefined,
        selectedTableId || undefined
      );
      setCurrentPlan(plan);
    } catch (err: any) {
      setError(err.message || 'Failed to interpret command.');
      setCurrentPlan(null);
    } finally {
      setIsInterpreting(false);
    }
  };

  const handleExecute = async () => {
    if (!currentPlan) return;
    if (currentPlan.requires_confirmation && !userConfirmed) {
      setError('Please check the confirmation box before applying destructive changes.');
      return;
    }

    setError(null);
    setIsExecuting(true);

    try {
      const updated = await executeOperationPlan(
        model.session_id,
        currentPlan,
        userConfirmed
      );
      onModelUpdated(updated);
      setSuccessMsg(`Successfully executed: ${currentPlan.user_instruction || 'Document modification'}!`);
      setCurrentPlan(null);
      setCommand('');
    } catch (err: any) {
      setError(err.message || 'Execution failed.');
    } finally {
      setIsExecuting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Natural Language Command Bar */}
      <div className="bg-white p-5 rounded-2xl border border-gray-200 shadow-xs space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-gray-900 font-semibold text-sm">
            <Sparkles className="w-4 h-4 text-purple-600" />
            AI Document Automation Assistant
          </div>
          {model.tables.length > 0 && (
            <div className="flex items-center gap-2">
              <span className="text-xs text-gray-500 font-medium">Target Table:</span>
              <select
                value={selectedTableId}
                onChange={(e) => setSelectedTableId(e.target.value)}
                className="text-xs bg-gray-50 border border-gray-200 rounded-lg px-2.5 py-1 text-gray-700 font-medium focus:outline-none focus:ring-1 focus:ring-blue-500"
              >
                {model.tables.map((t) => (
                  <option key={t.table_id} value={t.table_id}>
                    {t.location} ({t.row_count} rows)
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>

        <div className="flex flex-col sm:flex-row gap-2">
          <input
            type="text"
            value={command}
            onChange={(e) => setCommand(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleInterpret()}
            placeholder="Describe what you want to change (e.g. 'Remove all table rows where Place is Chennai')..."
            className="flex-1 px-4 py-2.5 text-xs sm:text-sm bg-gray-50 border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-purple-500 focus:bg-white text-gray-900 placeholder:text-gray-400"
          />
          <button
            onClick={() => handleInterpret()}
            disabled={isInterpreting || !command.trim()}
            className="px-5 py-2.5 bg-purple-600 hover:bg-purple-700 disabled:opacity-50 text-white font-semibold text-xs rounded-xl flex items-center justify-center gap-2 shadow-xs transition-colors shrink-0"
          >
            {isInterpreting ? (
              <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
            ) : (
              <>
                Interpret
                <ArrowRight className="w-4 h-4" />
              </>
            )}
          </button>
        </div>

        {/* Suggestion Chips */}
        <div className="space-y-1.5">
          <div className="text-[11px] font-semibold text-gray-400 uppercase tracking-wider">
            Quick Command Examples:
          </div>
          <div className="flex flex-wrap gap-1.5">
            {suggestionChips.map((chip, idx) => (
              <button
                key={idx}
                onClick={() => {
                  setCommand(chip);
                  handleInterpret(chip);
                }}
                className="text-xs px-2.5 py-1 bg-purple-50 hover:bg-purple-100 text-purple-700 rounded-lg border border-purple-100 transition-colors text-left"
              >
                {chip}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Status Messages */}
      {error && (
        <div className="p-3.5 bg-red-50 border border-red-200 rounded-xl text-xs text-red-700 flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {successMsg && (
        <div className="p-3.5 bg-emerald-50 border border-emerald-200 rounded-xl text-xs text-emerald-700 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      {/* Generated Operation Plan Review */}
      {currentPlan && (
        <div className="bg-white rounded-2xl border border-gray-200 shadow-xs overflow-hidden space-y-4 p-5">
          <div className="flex items-center justify-between border-b border-gray-100 pb-3">
            <div>
              <div className="text-sm font-bold text-gray-900 flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                Validated Operation Plan
              </div>
              <div className="text-xs text-gray-500 mt-0.5">
                Instruction: "{currentPlan.user_instruction}"
              </div>
            </div>

            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold px-2 py-0.5 rounded-full bg-blue-50 text-blue-700 border border-blue-100">
                {currentPlan.preview_items.length} affected element(s)
              </span>
            </div>
          </div>

          {/* Affected Elements Preview Table */}
          <div className="border border-gray-200 rounded-xl overflow-hidden">
            <table className="w-full text-xs text-left">
              <thead className="bg-gray-50 border-b border-gray-200 text-gray-600 font-semibold">
                <tr>
                  <th className="px-3.5 py-2">Location</th>
                  <th className="px-3.5 py-2">Current Value</th>
                  <th className="px-3.5 py-2">Proposed Action / Value</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {currentPlan.preview_items.length === 0 ? (
                  <tr>
                    <td colSpan={3} className="px-3.5 py-4 text-center text-gray-400">
                      No matching targets found for this condition.
                    </td>
                  </tr>
                ) : (
                  currentPlan.preview_items.map((item, idx) => (
                    <tr key={idx} className="hover:bg-gray-50/60">
                      <td className="px-3.5 py-2 font-mono text-[11px] text-gray-500 whitespace-nowrap">
                        {item.location}
                      </td>
                      <td className="px-3.5 py-2 text-gray-700 max-w-xs truncate font-mono">
                        {item.before}
                      </td>
                      <td className="px-3.5 py-2 font-medium max-w-xs truncate font-mono text-blue-700">
                        {item.after}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {/* Destructive Warning & Confirmation */}
          {currentPlan.requires_confirmation && (
            <div className="p-3.5 bg-amber-50 border border-amber-200 rounded-xl flex items-start gap-3 text-xs text-amber-800">
              <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
              <div className="space-y-1.5 flex-1">
                <div className="font-semibold">Destructive Operation Confirmation</div>
                <div>{currentPlan.confirmation_message || 'This operation will modify multiple records.'}</div>
                <label className="flex items-center gap-2 pt-1 font-medium cursor-pointer">
                  <input
                    type="checkbox"
                    checked={userConfirmed}
                    onChange={(e) => setUserConfirmed(e.target.checked)}
                    className="rounded text-purple-600 focus:ring-purple-500"
                  />
                  I review and approve these document changes.
                </label>
              </div>
            </div>
          )}

          {/* Action Buttons */}
          <div className="flex items-center justify-end gap-2 pt-2">
            <button
              onClick={() => setCurrentPlan(null)}
              className="px-4 py-2 text-xs font-semibold text-gray-600 hover:bg-gray-100 rounded-xl transition-colors"
            >
              Cancel
            </button>
            <button
              onClick={handleExecute}
              disabled={
                isExecuting ||
                currentPlan.preview_items.length === 0 ||
                (currentPlan.requires_confirmation && !userConfirmed)
              }
              className="px-5 py-2 bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white font-semibold text-xs rounded-xl shadow-xs transition-colors flex items-center gap-1.5"
            >
              {isExecuting ? (
                <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
              ) : (
                <>
                  <CheckCircle2 className="w-4 h-4" />
                  Apply & Commit Modification
                </>
              )}
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
