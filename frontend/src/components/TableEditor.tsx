import React, { useState, useRef } from 'react';
import {
  Plus,
  Trash2,
  Upload,
  Download,
  Search,
  AlertCircle,
  FileSpreadsheet,
} from 'lucide-react';
import { parseCsvFile } from '../services/api';

interface TableEditorProps {
  initialData: any[][];
  headers: string[];
  onChange: (newData: any[][]) => void;
  tableName: string;
}

export const TableEditor: React.FC<TableEditorProps> = ({
  initialData,
  headers,
  onChange,
  tableName,
}) => {
  // initialData may have header row at index 0 or purely data rows
  const hasHeaderRow =
    initialData.length > 0 &&
    initialData[0].length === headers.length &&
    initialData[0].every((val, idx) => String(val).toLowerCase() === headers[idx].toLowerCase());

  const initialRows = hasHeaderRow ? initialData.slice(1) : initialData;

  const [rows, setRows] = useState<string[][]>(() =>
    initialRows.map((r) => r.map((c) => String(c)))
  );
  const [searchTerm, setSearchTerm] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const [csvError, setCsvError] = useState<string | null>(null);
  const [showConfirmReplace, setShowConfirmReplace] = useState(false);
  const [pendingCsvRows, setPendingCsvRows] = useState<string[][] | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const rowsPerPage = 15;

  const handleCellChange = (rowIndex: number, colIndex: number, value: string) => {
    const updated = [...rows];
    updated[rowIndex] = [...updated[rowIndex]];
    // Ensure register number or serial number preserved as string
    updated[rowIndex][colIndex] = value;
    setRows(updated);
    // Push with header
    onChange([headers, ...updated]);
  };

  const handleAddRow = () => {
    const newRow = headers.map((_, i) => {
      if (i === 0) return String(rows.length + 1);
      return '';
    });
    const updated = [...rows, newRow];
    setRows(updated);
    onChange([headers, ...updated]);
    // Navigate to last page
    setCurrentPage(Math.ceil(updated.length / rowsPerPage));
  };

  const handleDeleteRow = (index: number) => {
    const updated = rows.filter((_, i) => i !== index);
    // Re-index serial number if column 0 is SL.No.
    if (headers[0]?.toLowerCase().includes('sl')) {
      updated.forEach((r, idx) => {
        r[0] = String(idx + 1);
      });
    }
    setRows(updated);
    onChange([headers, ...updated]);
  };

  const handleCsvUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    setCsvError(null);
    if (!e.target.files || e.target.files.length === 0) return;
    const file = e.target.files[0];

    try {
      const res = await parseCsvFile(file);
      if (res.data.length === 0) {
        setCsvError('Uploaded CSV is empty.');
        return;
      }
      
      // Determine if CSV includes headers
      const firstRow = res.data[0];
      const csvHasHeaders = firstRow.some((col: string) =>
        headers.some((h) => h.toLowerCase() === col.toLowerCase())
      );

      const parsedDataRows = csvHasHeaders ? res.data.slice(1) : res.data;
      if (parsedDataRows.length === 0) {
        setCsvError('No data rows found in uploaded CSV.');
        return;
      }

      setPendingCsvRows(parsedDataRows);
      setShowConfirmReplace(true);
    } catch (err: any) {
      setCsvError(err.message || 'Failed to parse CSV file.');
    } finally {
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const applyPendingCsv = () => {
    if (pendingCsvRows) {
      // Ensure each row has exactly the same number of columns as headers
      const normalizedRows = pendingCsvRows.map((r) => {
        const row = [...r];
        while (row.length < headers.length) row.push('');
        return row.slice(0, headers.length);
      });
      setRows(normalizedRows);
      onChange([headers, ...normalizedRows]);
      setShowConfirmReplace(false);
      setPendingCsvRows(null);
      setCurrentPage(1);
    }
  };

  const handleExportCsv = () => {
    const allData = [headers, ...rows];
    const csvContent =
      'data:text/csv;charset=utf-8,' +
      allData.map((row) => row.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(',')).join('\n');
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement('a');
    link.setAttribute('href', encodedUri);
    link.setAttribute('download', `${tableName.toLowerCase().replace(/[^a-z0-9]/g, '_')}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  // Search filter
  const filteredRows = rows
    .map((r, originalIdx) => ({ r, originalIdx }))
    .filter(({ r }) =>
      r.some((cell) => cell.toLowerCase().includes(searchTerm.toLowerCase()))
    );

  const totalPages = Math.max(1, Math.ceil(filteredRows.length / rowsPerPage));
  const displayedRows = filteredRows.slice(
    (currentPage - 1) * rowsPerPage,
    currentPage * rowsPerPage
  );

  return (
    <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden shadow-xs">
      {/* Table Toolbar */}
      <div className="p-4 bg-slate-50 border-b border-slate-200 flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <FileSpreadsheet className="w-5 h-5 text-teal-600" />
          <span className="font-bold text-sm text-slate-800">{tableName}</span>
          <span className="text-xs px-2 py-0.5 rounded-full bg-slate-200 text-slate-700 font-mono font-medium">
            {rows.length} rows
          </span>
        </div>

        {/* Actions */}
        <div className="flex flex-wrap items-center gap-2">
          {/* Search in table */}
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Search table..."
              value={searchTerm}
              onChange={(e) => {
                setSearchTerm(e.target.value);
                setCurrentPage(1);
              }}
              className="pl-8 pr-3 py-1.5 text-xs rounded-lg border border-slate-300 bg-white focus:outline-hidden focus:ring-1 focus:ring-teal-500 w-36 sm:w-48"
            />
          </div>

          <button
            onClick={handleAddRow}
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold transition cursor-pointer shadow-2xs"
          >
            <Plus className="w-3.5 h-3.5" />
            Add Row
          </button>

          <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-50 hover:bg-emerald-100 text-emerald-800 text-xs font-bold transition cursor-pointer border border-emerald-300 shadow-2xs">
            <Upload className="w-3.5 h-3.5 text-emerald-600" />
            Import CSV File
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv,text/csv"
              className="hidden"
              onChange={handleCsvUpload}
            />
          </label>

          <button
            onClick={handleExportCsv}
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold transition cursor-pointer border border-slate-300"
            title="Download CSV backup"
          >
            <Download className="w-3.5 h-3.5" />
            Export CSV
          </button>
        </div>
      </div>

      {/* CSV Error */}
      {csvError && (
        <div className="p-3 bg-rose-50 border-b border-rose-200 text-rose-800 text-xs flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{csvError}</span>
        </div>
      )}

      {/* Replace Confirmation Modal/Banner */}
      {showConfirmReplace && pendingCsvRows && (
        <div className="p-4 bg-amber-50 border-b border-amber-200 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs text-amber-900">
            <AlertCircle className="w-4 h-4 text-amber-600 shrink-0" />
            <span>
              Replace current <strong>{rows.length} rows</strong> with{' '}
              <strong>{pendingCsvRows.length} rows</strong> from uploaded CSV?
            </span>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => {
                setShowConfirmReplace(false);
                setPendingCsvRows(null);
              }}
              className="px-3 py-1 rounded bg-slate-200 hover:bg-slate-300 text-slate-700 text-xs font-medium cursor-pointer"
            >
              Cancel
            </button>
            <button
              onClick={applyPendingCsv}
              className="px-3 py-1 rounded bg-amber-600 hover:bg-amber-700 text-white text-xs font-bold cursor-pointer"
            >
              Confirm Replacement
            </button>
          </div>
        </div>
      )}

      {/* Table Container */}
      <div className="overflow-x-auto max-h-96">
        <table className="w-full text-left text-xs border-collapse">
          <thead className="bg-slate-100 text-slate-700 font-bold sticky top-0 border-b border-slate-200 z-10">
            <tr>
              {headers.map((h, i) => (
                <th key={i} className="p-2.5 font-semibold">
                  {h}
                </th>
              ))}
              <th className="p-2.5 w-12 text-center">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {displayedRows.length === 0 ? (
              <tr>
                <td colSpan={headers.length + 1} className="p-6 text-center text-slate-400">
                  No matching rows found.
                </td>
              </tr>
            ) : (
              displayedRows.map(({ r, originalIdx }) => (
                <tr key={originalIdx} className="hover:bg-slate-50/80">
                  {r.map((cellValue, colIdx) => (
                    <td key={colIdx} className="p-1.5">
                      <input
                        type="text"
                        value={cellValue}
                        onChange={(e) =>
                          handleCellChange(originalIdx, colIdx, e.target.value)
                        }
                        className="w-full px-2 py-1.5 rounded border border-transparent hover:border-slate-300 focus:border-teal-500 focus:bg-white text-xs text-slate-800 transition"
                      />
                    </td>
                  ))}
                  <td className="p-1.5 text-center">
                    <button
                      onClick={() => handleDeleteRow(originalIdx)}
                      className="p-1 text-slate-400 hover:text-rose-600 rounded transition cursor-pointer"
                      title="Delete row"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Table Pagination */}
      {totalPages > 1 && (
        <div className="p-3 bg-slate-50 border-t border-slate-200 flex items-center justify-between text-xs text-slate-500">
          <span>
            Showing {(currentPage - 1) * rowsPerPage + 1} to{' '}
            {Math.min(currentPage * rowsPerPage, filteredRows.length)} of {filteredRows.length} rows
          </span>
          <div className="flex items-center gap-1">
            <button
              onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
              disabled={currentPage === 1}
              className="px-2.5 py-1 rounded border border-slate-200 bg-white disabled:opacity-40 cursor-pointer"
            >
              Prev
            </button>
            <span className="px-2 font-medium">
              {currentPage} / {totalPages}
            </span>
            <button
              onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
              disabled={currentPage === totalPages}
              className="px-2.5 py-1 rounded border border-slate-200 bg-white disabled:opacity-40 cursor-pointer"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
