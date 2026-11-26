import React, { useState } from 'react';
import {
  Table as TableIcon,
  Trash2,
  Filter,
  Replace,
  Copy,
  ArrowUpDown,
  Plus,
  AlertTriangle,
  CheckCircle2,
} from 'lucide-react';
import type { DocumentStructuralModel, TableStructure, OperationPlan, UniversalOperation } from '../../types';
import { executeOperationPlan } from '../../services/api';

interface UniversalTableAutomationProps {
  model: DocumentStructuralModel;
  onModelUpdated: (updatedModel: DocumentStructuralModel) => void;
}

export const UniversalTableAutomation: React.FC<UniversalTableAutomationProps> = ({
  model,
  onModelUpdated,
}) => {
  const [selectedTableIdx, setSelectedTableIdx] = useState<number>(0);
  const [activeTab, setActiveTab] = useState<'filter' | 'replace' | 'dedup' | 'sort' | 'add_row'>('filter');

  // Filter state
  const [filterCol, setFilterCol] = useState<string>('');
  const [filterOp, setFilterOp] = useState<string>('equals');
  const [filterVal, setFilterVal] = useState<string>('');

  // Replace state
  const [replaceCol, setReplaceCol] = useState<string>('');
  const [findText, setFindText] = useState<string>('');
  const [replaceText, setReplaceText] = useState<string>('');

  // Dedup state
  const [dedupCol, setDedupCol] = useState<string>('');

  // Sort state
  const [sortCol, setSortCol] = useState<string>('');
  const [sortAsc, setSortAsc] = useState<boolean>(true);

  // Add row state
  const [newRowValues, setNewRowValues] = useState<Record<string, string>>({});

  // Loading & feedback
  const [isProcessing, setIsProcessing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const currentTable: TableStructure | undefined = model.tables[selectedTableIdx];

  const headers = currentTable?.headers || [];
  const rows = currentTable?.rows || [];

  const runOperation = async (op: UniversalOperation, desc: string) => {
    setError(null);
    setSuccess(null);
    setIsProcessing(true);

    try {
      const plan: OperationPlan = {
        plan_id: `plan_${Date.now()}`,
        session_id: model.session_id,
        user_instruction: desc,
        operations: [op],
        preview_items: [],
        affected_counts: {},
        requires_confirmation: false,
        warnings: [],
      };

      const updated = await executeOperationPlan(model.session_id, plan, true);
      onModelUpdated(updated);
      setSuccess(`Operation completed: ${desc}`);
    } catch (err: any) {
      setError(err.message || 'Operation failed.');
    } finally {
      setIsProcessing(false);
    }
  };

  const handleFilterDelete = (keepOnly = false) => {
    if (!currentTable) return;
    const colToUse = filterCol || headers[0] || '0';
    const op: UniversalOperation = {
      op_id: `op_del_${Date.now()}`,
      op_type: keepOnly ? 'table_keep_rows' : 'table_delete_rows',
      description: `${keepOnly ? 'Keep only' : 'Delete'} rows where ${colToUse} ${filterOp} '${filterVal}'`,
      target_element_ids: [currentTable.table_id],
      parameters: {
        table_index: selectedTableIdx,
        condition: {
          column: colToUse,
          operator: filterOp,
          value: filterVal,
          case_sensitive: false,
        },
      },
      is_destructive: true,
      requires_confirmation: true,
    };
    runOperation(op, op.description);
  };

  const handleColumnReplace = () => {
    if (!currentTable || !findText) return;
    const colToUse = replaceCol || headers[0] || '0';
    const op: UniversalOperation = {
      op_id: `op_rep_${Date.now()}`,
      op_type: 'table_replace_column',
      description: `Replace '${findText}' with '${replaceText}' in column ${colToUse}`,
      target_element_ids: [currentTable.table_id],
      parameters: {
        table_index: selectedTableIdx,
        column: colToUse,
        find_value: findText,
        replace_value: replaceText,
        case_sensitive: false,
      },
    };
    runOperation(op, op.description);
  };

  const handleDeduplicate = () => {
    if (!currentTable) return;
    const colToUse = dedupCol || headers[0] || '0';
    let colIdx = headers.indexOf(colToUse);
    if (colIdx === -1) colIdx = 0;

    const seen = new Set<string>();
    const dupIndices: number[] = [];

    rows.forEach((r, idx) => {
      const val = (r[colIdx] || '').trim().toLowerCase();
      if (val) {
        if (seen.has(val)) {
          dupIndices.push(idx + 1); // 1-based data row in table
        } else {
          seen.add(val);
        }
      }
    });

    if (dupIndices.length === 0) {
      setSuccess(`No duplicate records found based on column '${colToUse}'.`);
      return;
    }

    const op: UniversalOperation = {
      op_id: `op_dedup_${Date.now()}`,
      op_type: 'table_delete_rows',
      description: `Remove ${dupIndices.length} duplicate rows based on '${colToUse}'`,
      target_element_ids: [currentTable.table_id],
      parameters: {
        table_index: selectedTableIdx,
        row_indices: dupIndices,
      },
      is_destructive: true,
      requires_confirmation: true,
    };
    runOperation(op, op.description);
  };

  const handleSort = () => {
    if (!currentTable) return;
    const colToUse = sortCol || headers[0] || '0';
    const op: UniversalOperation = {
      op_id: `op_sort_${Date.now()}`,
      op_type: 'table_sort',
      description: `Sort table by '${colToUse}' (${sortAsc ? 'Ascending' : 'Descending'})`,
      target_element_ids: [currentTable.table_id],
      parameters: {
        table_index: selectedTableIdx,
        column: colToUse,
        ascending: sortAsc,
      },
    };
    runOperation(op, op.description);
  };

  const handleAddRow = () => {
    if (!currentTable) return;
    const rowVals = headers.map((h, i) => newRowValues[h] || newRowValues[i] || '');
    const op: UniversalOperation = {
      op_id: `op_add_${Date.now()}`,
      op_type: 'table_add_row',
      description: `Add new row to table`,
      target_element_ids: [currentTable.table_id],
      parameters: {
        table_index: selectedTableIdx,
        values: rowVals,
      },
    };
    runOperation(op, op.description);
    setNewRowValues({});
  };

  if (model.tables.length === 0) {
    return (
      <div className="bg-white p-12 rounded-2xl border border-gray-200 text-center text-gray-500">
        <TableIcon className="w-10 h-10 mx-auto text-gray-300 mb-2" />
        <p className="text-sm font-semibold text-gray-700">No tables detected in this document.</p>
        <p className="text-xs text-gray-400 mt-1">Upload a document containing tables to use Table Automation.</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Table Selector & Overview Header */}
      <div className="bg-white p-4 rounded-2xl border border-gray-200 shadow-xs flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-blue-50 text-blue-700 rounded-xl">
            <TableIcon className="w-5 h-5" />
          </div>
          <div>
            <div className="text-sm font-bold text-gray-900">
              {currentTable?.location} ({currentTable?.row_count} total rows, {currentTable?.col_count} columns)
            </div>
            <div className="text-xs text-gray-500">
              {currentTable?.has_merged_cells ? 'Merged cells detected' : 'Standard rectangular grid'}
            </div>
          </div>
        </div>

        {model.tables.length > 1 && (
          <div className="flex items-center gap-2">
            <span className="text-xs text-gray-500 font-medium">Select Table:</span>
            <select
              value={selectedTableIdx}
              onChange={(e) => setSelectedTableIdx(Number(e.target.value))}
              className="text-xs bg-gray-50 border border-gray-200 rounded-lg px-2.5 py-1.5 font-medium text-gray-700"
            >
              {model.tables.map((t, idx) => (
                <option key={t.table_id} value={idx}>
                  {t.location} ({t.row_count} rows)
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {/* Operation Tabs */}
      <div className="bg-white rounded-2xl border border-gray-200 shadow-xs overflow-hidden">
        <div className="flex border-b border-gray-100 overflow-x-auto text-xs font-semibold">
          <button
            onClick={() => setActiveTab('filter')}
            className={`px-4 py-3 border-b-2 flex items-center gap-1.5 shrink-0 transition-colors ${
              activeTab === 'filter'
                ? 'border-blue-600 text-blue-600 bg-blue-50/40'
                : 'border-transparent text-gray-600 hover:text-gray-900'
            }`}
          >
            <Filter className="w-3.5 h-3.5" />
            Filter & Delete Rows
          </button>

          <button
            onClick={() => setActiveTab('replace')}
            className={`px-4 py-3 border-b-2 flex items-center gap-1.5 shrink-0 transition-colors ${
              activeTab === 'replace'
                ? 'border-blue-600 text-blue-600 bg-blue-50/40'
                : 'border-transparent text-gray-600 hover:text-gray-900'
            }`}
          >
            <Replace className="w-3.5 h-3.5" />
            Column Bulk Replace
          </button>

          <button
            onClick={() => setActiveTab('dedup')}
            className={`px-4 py-3 border-b-2 flex items-center gap-1.5 shrink-0 transition-colors ${
              activeTab === 'dedup'
                ? 'border-blue-600 text-blue-600 bg-blue-50/40'
                : 'border-transparent text-gray-600 hover:text-gray-900'
            }`}
          >
            <Copy className="w-3.5 h-3.5" />
            Deduplicate
          </button>

          <button
            onClick={() => setActiveTab('sort')}
            className={`px-4 py-3 border-b-2 flex items-center gap-1.5 shrink-0 transition-colors ${
              activeTab === 'sort'
                ? 'border-blue-600 text-blue-600 bg-blue-50/40'
                : 'border-transparent text-gray-600 hover:text-gray-900'
            }`}
          >
            <ArrowUpDown className="w-3.5 h-3.5" />
            Sort Table
          </button>

          <button
            onClick={() => setActiveTab('add_row')}
            className={`px-4 py-3 border-b-2 flex items-center gap-1.5 shrink-0 transition-colors ${
              activeTab === 'add_row'
                ? 'border-blue-600 text-blue-600 bg-blue-50/40'
                : 'border-transparent text-gray-600 hover:text-gray-900'
            }`}
          >
            <Plus className="w-3.5 h-3.5" />
            Add Row
          </button>
        </div>

        {/* Tab Controls Panel */}
        <div className="p-4 bg-gray-50/50">
          {activeTab === 'filter' && (
            <div className="flex flex-col sm:flex-row gap-2 items-center flex-wrap">
              <span className="text-xs text-gray-500 font-medium">Where column</span>
              <select
                value={filterCol}
                onChange={(e) => setFilterCol(e.target.value)}
                className="text-xs bg-white border border-gray-200 rounded-lg px-2.5 py-1.5 text-gray-800"
              >
                {headers.map((h, i) => (
                  <option key={i} value={h || `${i}`}>
                    {h || `Column ${i + 1}`}
                  </option>
                ))}
              </select>

              <select
                value={filterOp}
                onChange={(e) => setFilterOp(e.target.value)}
                className="text-xs bg-white border border-gray-200 rounded-lg px-2.5 py-1.5 text-gray-800"
              >
                <option value="equals">Equals (==)</option>
                <option value="not_equals">Does Not Equal (!=)</option>
                <option value="contains">Contains</option>
                <option value="not_contains">Does Not Contain</option>
                <option value="starts_with">Starts With</option>
                <option value="is_empty">Is Empty</option>
                <option value="is_not_empty">Is Not Empty</option>
                <option value="greater_than">Greater Than (&gt;)</option>
                <option value="less_than">Less Than (&lt;)</option>
              </select>

              {!['is_empty', 'is_not_empty'].includes(filterOp) && (
                <input
                  type="text"
                  value={filterVal}
                  onChange={(e) => setFilterVal(e.target.value)}
                  placeholder="Value..."
                  className="text-xs bg-white border border-gray-200 rounded-lg px-2.5 py-1.5 text-gray-800 w-36"
                />
              )}

              <div className="flex items-center gap-2 ml-auto">
                <button
                  onClick={() => handleFilterDelete(false)}
                  disabled={isProcessing}
                  className="px-3.5 py-1.5 bg-red-600 hover:bg-red-700 text-white font-semibold text-xs rounded-lg transition-colors flex items-center gap-1.5"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  Delete Matching Rows
                </button>
                <button
                  onClick={() => handleFilterDelete(true)}
                  disabled={isProcessing}
                  className="px-3.5 py-1.5 bg-gray-700 hover:bg-gray-800 text-white font-semibold text-xs rounded-lg transition-colors"
                >
                  Keep Matching Only
                </button>
              </div>
            </div>
          )}

          {activeTab === 'replace' && (
            <div className="flex flex-col sm:flex-row gap-2 items-center flex-wrap">
              <span className="text-xs text-gray-500 font-medium">In column</span>
              <select
                value={replaceCol}
                onChange={(e) => setReplaceCol(e.target.value)}
                className="text-xs bg-white border border-gray-200 rounded-lg px-2.5 py-1.5 text-gray-800"
              >
                {headers.map((h, i) => (
                  <option key={i} value={h || `${i}`}>
                    {h || `Column ${i + 1}`}
                  </option>
                ))}
              </select>

              <span className="text-xs text-gray-500 font-medium">replace</span>
              <input
                type="text"
                value={findText}
                onChange={(e) => setFindText(e.target.value)}
                placeholder="Find value..."
                className="text-xs bg-white border border-gray-200 rounded-lg px-2.5 py-1.5 text-gray-800 w-36"
              />

              <span className="text-xs text-gray-500 font-medium">with</span>
              <input
                type="text"
                value={replaceText}
                onChange={(e) => setReplaceText(e.target.value)}
                placeholder="Replace with..."
                className="text-xs bg-white border border-gray-200 rounded-lg px-2.5 py-1.5 text-gray-800 w-36"
              />

              <button
                onClick={handleColumnReplace}
                disabled={isProcessing || !findText}
                className="px-4 py-1.5 bg-blue-600 hover:bg-blue-700 text-white font-semibold text-xs rounded-lg transition-colors ml-auto"
              >
                Replace in Column
              </button>
            </div>
          )}

          {activeTab === 'dedup' && (
            <div className="flex flex-col sm:flex-row gap-3 items-center">
              <span className="text-xs text-gray-500 font-medium">Check duplicates based on column:</span>
              <select
                value={dedupCol}
                onChange={(e) => setDedupCol(e.target.value)}
                className="text-xs bg-white border border-gray-200 rounded-lg px-2.5 py-1.5 text-gray-800"
              >
                {headers.map((h, i) => (
                  <option key={i} value={h || `${i}`}>
                    {h || `Column ${i + 1}`}
                  </option>
                ))}
              </select>

              <button
                onClick={handleDeduplicate}
                disabled={isProcessing}
                className="px-4 py-1.5 bg-purple-600 hover:bg-purple-700 text-white font-semibold text-xs rounded-lg transition-colors ml-auto flex items-center gap-1.5"
              >
                <Copy className="w-3.5 h-3.5" />
                Find & Remove Duplicates
              </button>
            </div>
          )}

          {activeTab === 'sort' && (
            <div className="flex flex-col sm:flex-row gap-3 items-center">
              <span className="text-xs text-gray-500 font-medium">Sort by column:</span>
              <select
                value={sortCol}
                onChange={(e) => setSortCol(e.target.value)}
                className="text-xs bg-white border border-gray-200 rounded-lg px-2.5 py-1.5 text-gray-800"
              >
                {headers.map((h, i) => (
                  <option key={i} value={h || `${i}`}>
                    {h || `Column ${i + 1}`}
                  </option>
                ))}
              </select>

              <select
                value={sortAsc ? 'asc' : 'desc'}
                onChange={(e) => setSortAsc(e.target.value === 'asc')}
                className="text-xs bg-white border border-gray-200 rounded-lg px-2.5 py-1.5 text-gray-800"
              >
                <option value="asc">Ascending (A → Z)</option>
                <option value="desc">Descending (Z → A)</option>
              </select>

              <button
                onClick={handleSort}
                disabled={isProcessing}
                className="px-4 py-1.5 bg-blue-600 hover:bg-blue-700 text-white font-semibold text-xs rounded-lg transition-colors ml-auto flex items-center gap-1.5"
              >
                <ArrowUpDown className="w-3.5 h-3.5" />
                Sort Table Rows
              </button>
            </div>
          )}

          {activeTab === 'add_row' && (
            <div className="space-y-3">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                {headers.map((h, i) => (
                  <div key={i} className="space-y-1">
                    <label className="text-[10px] font-semibold text-gray-500 uppercase">{h || `Col ${i + 1}`}</label>
                    <input
                      type="text"
                      value={newRowValues[h] || newRowValues[i] || ''}
                      onChange={(e) => setNewRowValues({ ...newRowValues, [h || i]: e.target.value })}
                      placeholder={`Enter ${h}...`}
                      className="w-full text-xs bg-white border border-gray-200 rounded-lg px-2 py-1.5"
                    />
                  </div>
                ))}
              </div>
              <div className="flex justify-end">
                <button
                  onClick={handleAddRow}
                  disabled={isProcessing}
                  className="px-4 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs rounded-lg transition-colors flex items-center gap-1.5"
                >
                  <Plus className="w-3.5 h-3.5" />
                  Append Row to Table
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Feedback message */}
        {error && (
          <div className="p-3 bg-red-50 text-red-700 text-xs border-t border-red-200 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            {error}
          </div>
        )}
        {success && (
          <div className="p-3 bg-emerald-50 text-emerald-700 text-xs border-t border-emerald-200 flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            {success}
          </div>
        )}

        {/* Table Data Grid */}
        <div className="overflow-x-auto max-h-96">
          <table className="w-full text-xs text-left border-collapse">
            <thead className="bg-gray-100/80 sticky top-0 border-b border-gray-200 text-gray-700 font-bold z-10">
              <tr>
                <th className="px-3 py-2 w-12 text-center text-gray-400 font-mono">#</th>
                {headers.map((h, i) => (
                  <th key={i} className="px-3.5 py-2 whitespace-nowrap">
                    {h || `Column ${i + 1}`}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100 font-mono">
              {rows.length === 0 ? (
                <tr>
                  <td colSpan={headers.length + 1} className="p-6 text-center text-gray-400">
                    No data rows in this table.
                  </td>
                </tr>
              ) : (
                rows.map((row, rIdx) => (
                  <tr key={rIdx} className="hover:bg-blue-50/30 transition-colors">
                    <td className="px-3 py-1.5 text-center text-[10px] text-gray-400">
                      {rIdx + 1}
                    </td>
                    {row.map((cell, cIdx) => (
                      <td key={cIdx} className="px-3.5 py-1.5 text-gray-800 whitespace-nowrap max-w-xs truncate">
                        {cell}
                      </td>
                    ))}
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
