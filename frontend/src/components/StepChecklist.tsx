import React, { useState, useMemo } from 'react';
import {
  CheckSquare,
  Square,
  Search,
  ChevronDown,
  ChevronRight,
  FileText,
  Image as ImageIcon,
  Table as TableIcon,
  Link as LinkIcon,
  HelpCircle,
  Sparkles,
  ArrowRight,
  CheckCircle2,
  Info,
  AlertTriangle,
  Layers,
  Activity,
  Sliders,
  FileCheck,
  Shield,
} from 'lucide-react';
import type { AnalysisResponse, DocumentElement } from '../types';

interface StepChecklistProps {
  analysis: AnalysisResponse;
  selectedIds: string[];
  onToggleElement: (id: string) => void;
  onSelectCategory: (category: string, selectAll: boolean) => void;
  onSelectAll: () => void;
  onDeselectAll: () => void;
  onContinue: () => void;
}

const CATEGORY_CONFIG: Record<string, { label: string; icon: any; color: string }> = {
  DOCUMENT_BRANDING: {
    label: 'Document Branding & Logos',
    icon: ImageIcon,
    color: 'border-indigo-200 text-indigo-700 bg-indigo-50',
  },
  COVER_PAGE: {
    label: 'Cover Page & Institution Details',
    icon: FileText,
    color: 'border-slate-200 text-slate-700 bg-slate-50',
  },
  EVENT_DETAILS: {
    label: 'Event Details (12 Fields)',
    icon: FileText,
    color: 'border-blue-200 text-blue-700 bg-blue-50',
  },
  ANNEXURE_I: {
    label: 'Annexure I: Resource Person Details Table',
    icon: TableIcon,
    color: 'border-emerald-200 text-emerald-700 bg-emerald-50',
  },
  ANNEXURE_II: {
    label: 'Annexure II: Event Brochure / Poster',
    icon: ImageIcon,
    color: 'border-violet-200 text-violet-700 bg-violet-50',
  },
  ANNEXURE_III: {
    label: 'Annexure III: Participants Registration Details Table',
    icon: TableIcon,
    color: 'border-teal-200 text-teal-700 bg-teal-50',
  },
  ANNEXURE_IV: {
    label: 'Annexure IV: Unlimited Photograph Gallery',
    icon: ImageIcon,
    color: 'border-amber-200 text-amber-700 bg-amber-50',
  },
  ANNEXURE_V: {
    label: 'Annexure V: Participant Feedback Table',
    icon: TableIcon,
    color: 'border-cyan-200 text-cyan-700 bg-cyan-50',
  },
  ANNEXURE_VI: {
    label: 'Annexure VI: Video & Photos Drive Link Table',
    icon: LinkIcon,
    color: 'border-rose-200 text-rose-700 bg-rose-50',
  },
  ANNEXURE_VII: {
    label: 'Annexure VII: SDG Badges & Committees',
    icon: Sparkles,
    color: 'border-purple-200 text-purple-700 bg-purple-50',
  },
  OTHER_ELEMENTS: {
    label: 'Other Detected Elements',
    icon: HelpCircle,
    color: 'border-slate-200 text-slate-700 bg-slate-50',
  },
  DOCUMENT_METADATA: {
    label: 'Document Metadata & Headers',
    icon: FileText,
    color: 'border-slate-200 text-slate-700 bg-slate-50',
  },
  DOCUMENT_CONTENT: {
    label: 'Document Content & Questions',
    icon: FileText,
    color: 'border-amber-200 text-amber-800 bg-amber-50',
  },
  UNCLASSIFIED_REVIEW: {
    label: 'Unclassified / Needs Review Content',
    icon: HelpCircle,
    color: 'border-orange-200 text-orange-800 bg-orange-50',
  },
};

export const StepChecklist: React.FC<StepChecklistProps> = ({
  analysis,
  selectedIds,
  onToggleElement,
  onSelectCategory,
  onSelectAll,
  onDeselectAll,
  onContinue,
}) => {
  // Dual-view mode: 'view_b' = AI-Organised, 'view_a' = Complete Extracted Content
  const [activeView, setActiveView] = useState<'view_b' | 'view_a'>('view_b');
  const [showDiagnostics, setShowDiagnostics] = useState<boolean>(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [collapsedCategories, setCollapsedCategories] = useState<Record<string, boolean>>({});

  // View A filters
  const [viewAFilter, setViewAFilter] = useState<'all' | 'paragraph' | 'table_cell' | 'header_footer' | 'textbox'>('all');
  const [hideEmptySegments, setHideEmptySegments] = useState<boolean>(true);

  const toggleCategoryCollapse = (cat: string) => {
    setCollapsedCategories((prev) => ({
      ...prev,
      [cat]: !prev[cat],
    }));
  };

  // Curated document elements for View B (Structured View)
  const viewBElements = useMemo(() => {
    return analysis.elements;
  }, [analysis.elements]);

  // Combine elements (classified + unclassified) for cross-view ID mapping
  const allElements = useMemo(() => {
    const list = [...analysis.elements];
    if (analysis.unclassified_elements && analysis.unclassified_elements.length > 0) {
      list.push(...analysis.unclassified_elements);
    }
    return list;
  }, [analysis.elements, analysis.unclassified_elements]);

  // Map segment ID -> DocumentElement ID for easy cross-view selection
  const segmentToElementMap = useMemo(() => {
    const map = new Map<string, string>();
    for (const elem of allElements) {
      if (elem.source_segment_id) {
        map.set(elem.source_segment_id, elem.id);
      }
      if (elem.id.startsWith('unclassified_')) {
        const segId = elem.id.replace('unclassified_', '');
        map.set(segId, elem.id);
      }
    }
    return map;
  }, [allElements]);

  // Filter elements by search query (View B - Structured Fields)
  const filteredElements = useMemo(() => {
    if (!searchTerm.trim()) return viewBElements;
    const q = searchTerm.toLowerCase();
    return viewBElements.filter(
      (e) =>
        e.label.toLowerCase().includes(q) ||
        e.id.toLowerCase().includes(q) ||
        String(e.current_value).toLowerCase().includes(q) ||
        e.category.toLowerCase().includes(q) ||
        e.location.toLowerCase().includes(q)
    );
  }, [viewBElements, searchTerm]);

  // Clean structured categories for View B (strictly excluding UNCLASSIFIED_REVIEW and OTHER_ELEMENTS)
  const activeCategories = useMemo(() => {
    return analysis.categories.filter(
      (cat) => cat !== 'UNCLASSIFIED_REVIEW' && cat !== 'OTHER_ELEMENTS'
    );
  }, [analysis.categories]);

  // Group elements by category
  const elementsByCategory = useMemo(() => {
    const map: Record<string, DocumentElement[]> = {};
    for (const cat of activeCategories) {
      map[cat] = [];
    }
    for (const elem of filteredElements) {
      if (!map[elem.category]) map[elem.category] = [];
      map[elem.category].push(elem);
    }
    return map;
  }, [activeCategories, filteredElements]);

  // Filter segments (View A)
  const filteredSegments = useMemo(() => {
    const segments = analysis.extracted_segments || [];
    return segments.filter((seg) => {
      if (hideEmptySegments && (seg.is_empty || !seg.normalized_text.trim())) {
        return false;
      }
      if (viewAFilter === 'paragraph') {
        if (seg.element_type !== 'paragraph') return false;
      } else if (viewAFilter === 'table_cell') {
        if (!seg.element_type.includes('table')) return false;
      } else if (viewAFilter === 'header_footer') {
        if (!seg.element_type.includes('header') && !seg.element_type.includes('footer')) return false;
      } else if (viewAFilter === 'textbox') {
        if (!seg.element_type.includes('textbox')) return false;
      }
      if (searchTerm.trim()) {
        const q = searchTerm.toLowerCase();
        return (
          seg.segment_id.toLowerCase().includes(q) ||
          seg.raw_text.toLowerCase().includes(q) ||
          seg.source_location.readable_location.toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [analysis.extracted_segments, hideEmptySegments, viewAFilter, searchTerm]);

  const selectedSet = useMemo(() => new Set(selectedIds), [selectedIds]);

  const diagnostics = analysis.diagnostics;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      {/* Page Header */}
      <div className="mb-6">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 text-teal-700 font-semibold text-xs tracking-wider uppercase mb-1">
              <CheckCircle2 className="w-4 h-4 text-teal-600" /> Comprehensive Analysis Complete
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
              Document Structure & Content
            </h1>
            <p className="text-sm text-slate-500 mt-1">
              Select elements to modify using either AI-Organised fields (View B) or Complete Raw Extracted Content (View A).
            </p>
          </div>

          {/* Quick Selection Actions */}
          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={() => setShowDiagnostics((prev) => !prev)}
              className={`inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-lg border transition cursor-pointer ${
                showDiagnostics
                  ? 'bg-indigo-50 border-indigo-300 text-indigo-700'
                  : 'bg-white border-slate-200 hover:bg-slate-50 text-slate-700'
              }`}
            >
              <Activity className="w-3.5 h-3.5 text-indigo-600" />
              <span>Diagnostics Manifest</span>
              {diagnostics && (
                <span className="w-2 h-2 rounded-full bg-emerald-500" />
              )}
            </button>
            <button
              onClick={onSelectAll}
              className="text-xs font-semibold px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 transition cursor-pointer"
            >
              Select All ({viewBElements.filter((e) => e.is_editable).length})
            </button>
            <button
              onClick={onDeselectAll}
              className="text-xs font-semibold px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 transition cursor-pointer"
            >
              Deselect All
            </button>
          </div>
        </div>

        {/* View Switcher Tabs */}
        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3">
          <div className="inline-flex p-1 rounded-xl bg-slate-100 border border-slate-200">
            <button
              onClick={() => setActiveView('view_b')}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-bold transition cursor-pointer ${
                activeView === 'view_b'
                  ? 'bg-white text-slate-900 shadow-2xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Sparkles className="w-3.5 h-3.5 text-teal-600" />
              <span>Structured Event Fields</span>
              <span className="px-1.5 py-0.5 rounded-full text-[10px] bg-teal-50 text-teal-700 font-bold border border-teal-200">
                {viewBElements.length}
              </span>
            </button>
            <button
              onClick={() => setActiveView('view_a')}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-bold transition cursor-pointer ${
                activeView === 'view_a'
                  ? 'bg-white text-slate-900 shadow-2xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Layers className="w-3.5 h-3.5 text-indigo-600" />
              <span>Complete Extracted Content (100%)</span>
              {analysis.extracted_segments && (
                <span className="px-1.5 py-0.5 rounded-full text-[10px] bg-indigo-50 text-indigo-700 font-bold border border-indigo-200">
                  {analysis.extracted_segments.length} segments
                </span>
              )}
            </button>
          </div>

          <div className="text-xs text-slate-500 flex items-center gap-2">
            <Shield className="w-4 h-4 text-emerald-600" />
            <span>Format Preservation Engine Active</span>
          </div>
        </div>

        {/* Diagnostics & Coverage Manifest Banner */}
        {showDiagnostics && diagnostics && (
          <div className="mt-4 p-5 rounded-2xl bg-linear-to-r from-slate-900 to-indigo-950 text-white shadow-md border border-slate-800">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-800">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-lg bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                  <FileCheck className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="font-bold text-sm tracking-tight text-white flex items-center gap-2">
                    Extraction Diagnostics & Coverage Manifest
                    <span className="text-[10px] font-extrabold uppercase px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-400 border border-emerald-500/40">
                      {diagnostics.extraction_status}
                    </span>
                  </h3>
                  <p className="text-xs text-slate-400 mt-0.5">
                    {diagnostics.coverage_summary || 'Extracted 100% of document content across body, tables, headers, footers, and textboxes.'}
                  </p>
                </div>
              </div>
              <button
                onClick={() => setShowDiagnostics(false)}
                className="text-xs text-slate-400 hover:text-white px-2.5 py-1 rounded-md bg-slate-800 hover:bg-slate-700 transition cursor-pointer self-start sm:self-auto"
              >
                Close Manifest
              </button>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3 mt-4 text-xs">
              <div className="p-2.5 rounded-xl bg-slate-800/60 border border-slate-700/60">
                <span className="text-slate-400 block text-[11px]">Total Paragraphs</span>
                <span className="text-base font-bold text-white mt-0.5 block">{diagnostics.total_paragraphs_discovered}</span>
                <span className="text-[10px] text-emerald-400">{diagnostics.text_bearing_paragraphs} text-bearing</span>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-800/60 border border-slate-700/60">
                <span className="text-slate-400 block text-[11px]">Extracted Segments</span>
                <span className="text-base font-bold text-white mt-0.5 block">{diagnostics.total_segments_extracted}</span>
                <span className="text-[10px] text-indigo-300">100% indexed</span>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-800/60 border border-slate-700/60">
                <span className="text-slate-400 block text-[11px]">Tables & Cells</span>
                <span className="text-base font-bold text-white mt-0.5 block">{diagnostics.tables_count} tbls</span>
                <span className="text-[10px] text-slate-300">{diagnostics.table_cells_count} cells ({diagnostics.table_rows_count} rows)</span>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-800/60 border border-slate-700/60">
                <span className="text-slate-400 block text-[11px]">Nested Tables</span>
                <span className="text-base font-bold text-white mt-0.5 block">{diagnostics.nested_tables_count}</span>
                <span className="text-[10px] text-slate-300">in table cells</span>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-800/60 border border-slate-700/60">
                <span className="text-slate-400 block text-[11px]">Headers & Footers</span>
                <span className="text-base font-bold text-white mt-0.5 block">{diagnostics.headers_count + diagnostics.footers_count}</span>
                <span className="text-[10px] text-slate-300">{diagnostics.headers_count} hdr / {diagnostics.footers_count} ftr</span>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-800/60 border border-slate-700/60">
                <span className="text-slate-400 block text-[11px]">Textboxes & Shapes</span>
                <span className="text-base font-bold text-white mt-0.5 block">{diagnostics.textboxes_count}</span>
                <span className="text-[10px] text-slate-300">drawing shapes</span>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-800/60 border border-slate-700/60">
                <span className="text-slate-400 block text-[11px]">Hyperlinks</span>
                <span className="text-base font-bold text-white mt-0.5 block">{diagnostics.hyperlinks_count}</span>
                <span className="text-[10px] text-teal-300">live URLs</span>
              </div>
            </div>
          </div>
        )}

        {/* Summary Metric Cards */}
        <div className="mt-4 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          <div className="bg-white p-3.5 rounded-xl border border-slate-200 shadow-2xs">
            <p className="text-xs text-slate-500 font-medium">Classified Fields</p>
            <p className="text-xl font-bold text-slate-900 mt-1">{analysis.elements.length}</p>
          </div>
          <div className="bg-white p-3.5 rounded-xl border border-teal-200 bg-teal-50/20 shadow-2xs">
            <p className="text-xs text-teal-700 font-medium">Editable Fields</p>
            <p className="text-xl font-bold text-teal-900 mt-1">{analysis.summary.editable_elements}</p>
          </div>
          <div className="bg-white p-3.5 rounded-xl border border-slate-200 shadow-2xs">
            <p className="text-xs text-slate-500 font-medium">Needs Confirmation</p>
            <p className="text-xl font-bold text-slate-900 mt-1">
              {analysis.summary.needs_confirmation_count || 0}
            </p>
          </div>
          <div className="bg-white p-3.5 rounded-xl border border-slate-200 shadow-2xs">
            <p className="text-xs text-slate-500 font-medium">Images Detected</p>
            <p className="text-xl font-bold text-slate-900 mt-1">{analysis.summary.images_count}</p>
          </div>
          <div className="bg-white p-3.5 rounded-xl border border-slate-200 shadow-2xs">
            <p className="text-xs text-slate-500 font-medium">Tables Detected</p>
            <p className="text-xl font-bold text-slate-900 mt-1">{analysis.summary.tables_count}</p>
          </div>
          <div className="bg-white p-3.5 rounded-xl border border-indigo-200 bg-indigo-50/20 shadow-2xs">
            <p className="text-xs text-indigo-700 font-medium">Extracted Segments</p>
            <p className="text-xl font-bold text-indigo-900 mt-1">
              {analysis.extracted_segments?.length || analysis.summary.total_elements}
            </p>
          </div>
        </div>
      </div>

      {/* Main Layout: Checklist on left, Sticky Action Panel on right */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Left Column: Search & Content (View B or View A) */}
        <div className="lg:col-span-8 space-y-6">
          {/* Document Notice Alert Banner if non-event or unsupported structure */}
          {analysis.unsupported_notes && analysis.unsupported_notes.length > 0 && (
            <div className="p-4 rounded-xl border border-amber-300 bg-amber-50/90 text-amber-900 text-sm space-y-1.5 shadow-2xs">
              <div className="flex items-center gap-2 font-bold text-amber-900">
                <AlertTriangle className="w-4 h-4 text-amber-700 shrink-0" />
                Document Structure Notice
              </div>
              <ul className="list-disc list-inside text-xs text-amber-800 space-y-1">
                {analysis.unsupported_notes.map((note, idx) => (
                  <li key={idx}>{note}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Search Bar */}
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder={
                activeView === 'view_b'
                  ? 'Search elements by name, category, location, or value...'
                  : 'Search raw segments by text, segment ID, or location...'
              }
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full pl-10 pr-16 py-2.5 rounded-xl border border-slate-200 bg-white text-sm text-slate-800 placeholder-slate-400 focus:outline-hidden focus:ring-2 focus:ring-teal-500/30 focus:border-teal-500 shadow-2xs transition"
            />
            {searchTerm && (
              <button
                onClick={() => setSearchTerm('')}
                className="text-xs text-slate-400 hover:text-slate-600 absolute right-3.5 top-1/2 -translate-y-1/2 cursor-pointer font-medium"
              >
                Clear
              </button>
            )}
          </div>

          {/* ======================================================== */}
          {/* VIEW B: AI-ORGANISED CONTENT & UNCLASSIFIED / REVIEW     */}
          {/* ======================================================== */}
          {activeView === 'view_b' && (
            <div className="space-y-4">
              {activeCategories.map((catKey) => {
                const catElements = elementsByCategory[catKey] || [];
                if (catElements.length === 0) return null;

                const config = CATEGORY_CONFIG[catKey] || {
                  label: catKey,
                  icon: FileText,
                  color: 'border-slate-200 text-slate-700 bg-slate-50',
                };
                const IconComp = config.icon;
                const isCollapsed = !!collapsedCategories[catKey];
                const selectedInCat = catElements.filter((e) => selectedSet.has(e.id)).length;
                const allInCatSelected =
                  catElements.length > 0 && selectedInCat === catElements.length;

                return (
                  <div
                    key={catKey}
                    className="bg-white rounded-2xl border border-slate-200/90 shadow-2xs overflow-hidden transition"
                  >
                    {/* Category Header */}
                    <div className="px-5 py-3.5 bg-slate-50/70 border-b border-slate-200 flex items-center justify-between">
                      <button
                        onClick={() => toggleCategoryCollapse(catKey)}
                        className="flex items-center gap-2.5 text-left font-bold text-slate-900 text-sm hover:text-teal-700 transition cursor-pointer"
                      >
                        {isCollapsed ? (
                          <ChevronRight className="w-4 h-4 text-slate-400" />
                        ) : (
                          <ChevronDown className="w-4 h-4 text-slate-400" />
                        )}
                        <div className={`p-1 rounded-md border ${config.color}`}>
                          <IconComp className="w-3.5 h-3.5" />
                        </div>
                        <span>{config.label}</span>
                        <span className="text-xs font-normal text-slate-400">
                          ({selectedInCat}/{catElements.length})
                        </span>
                        {catKey === 'UNCLASSIFIED_REVIEW' && (
                          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-orange-100 text-orange-800 border border-orange-200">
                            Narrative Content
                          </span>
                        )}
                      </button>

                      {/* Category Selection Toggle */}
                      <div className="flex items-center gap-2">
                        <button
                          onClick={() => onSelectCategory(catKey, !allInCatSelected)}
                          className="text-xs font-medium text-teal-700 hover:text-teal-800 hover:underline px-2 py-1 rounded cursor-pointer"
                        >
                          {allInCatSelected ? 'Deselect Category' : 'Select Category'}
                        </button>
                      </div>
                    </div>

                    {/* Category Items */}
                    {!isCollapsed && (
                      <div className="divide-y divide-slate-100">
                        {catElements.map((elem) => {
                          const isSelected = selectedSet.has(elem.id);

                          return (
                            <div
                              key={elem.id}
                              onClick={() => onToggleElement(elem.id)}
                              className={`p-4 flex items-start gap-3.5 transition cursor-pointer ${
                                isSelected
                                  ? 'bg-teal-50/30 hover:bg-teal-50/50'
                                  : 'hover:bg-slate-50/80'
                              }`}
                            >
                              {/* Checkbox Icon */}
                              <div className="mt-0.5 text-teal-600 shrink-0">
                                {isSelected ? (
                                  <CheckSquare className="w-5 h-5 fill-teal-600 text-white" />
                                ) : (
                                  <Square className="w-5 h-5 text-slate-300" />
                                )}
                              </div>

                              {/* Element Details & Value Preview */}
                              <div className="flex-1 min-w-0">
                                <div className="flex flex-wrap items-center gap-2">
                                  <span className="font-semibold text-sm text-slate-900">
                                    {elem.label}
                                  </span>
                                  <span className="text-xs px-2 py-0.5 rounded-full bg-slate-100 text-slate-500 font-mono">
                                    {elem.replacement_type}
                                  </span>
                                  {elem.source_segment_id && (
                                    <span className="text-[10px] px-1.5 py-0.5 rounded-md bg-indigo-50 text-indigo-700 border border-indigo-200 font-mono">
                                      {elem.source_segment_id}
                                    </span>
                                  )}
                                  {elem.confidence === 'Needs confirmation' && (
                                    <span className="text-xs px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 font-medium">
                                      Needs confirmation
                                    </span>
                                  )}
                                  {elem.confidence_reason && (
                                    <span className="text-xs text-slate-400 italic">
                                      ({elem.confidence_reason})
                                    </span>
                                  )}
                                </div>

                                <p className="text-xs text-slate-400 mt-0.5">{elem.location}</p>

                                {/* Value Preview (Text, Table summary, or Thumbnail) */}
                                <div className="mt-2 text-xs text-slate-600 bg-slate-50/90 rounded-lg p-2.5 border border-slate-100">
                                  {elem.replacement_type === 'image' && elem.current_thumbnail ? (
                                    <div className="flex items-center gap-3">
                                      <img
                                        src={elem.current_thumbnail}
                                        alt={elem.label}
                                        className="w-14 h-14 object-contain rounded border border-slate-200 bg-white"
                                      />
                                      <div className="text-xs text-slate-500">
                                        <p className="font-medium text-slate-700">Embedded Image</p>
                                        {elem.image_metadata && (
                                          <p>
                                            {elem.image_metadata.width}x{elem.image_metadata.height}px •{' '}
                                            {elem.image_metadata.format}
                                          </p>
                                        )}
                                      </div>
                                    </div>
                                  ) : elem.replacement_type === 'table' ? (
                                    <div>
                                      <div className="flex items-center justify-between">
                                        <p className="font-semibold text-teal-800 flex items-center gap-1.5">
                                          <TableIcon className="w-3.5 h-3.5 text-teal-600" />
                                          Table structure detected ({elem.table_metadata?.row_count ?? 0} data rows)
                                        </p>
                                        <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-teal-100 text-teal-800 border border-teal-200">
                                          Table Editor & CSV Import Ready
                                        </span>
                                      </div>
                                      <p className="text-slate-500 mt-1 font-mono text-xs">
                                        Columns: {elem.table_metadata?.headers?.join(', ') || 'SL.No., NAME, DATA'}
                                      </p>
                                    </div>
                                  ) : (
                                    <p className="font-mono text-slate-700 break-words line-clamp-3 whitespace-pre-wrap">
                                      {String(elem.current_value)}
                                    </p>
                                  )}
                                </div>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>
                );
              })}

            </div>
          )}

          {/* ======================================================== */}
          {/* VIEW A: COMPLETE EXTRACTED CONTENT (100% COVERAGE)      */}
          {/* ======================================================== */}
          {activeView === 'view_a' && (
            <div className="space-y-4">
              {/* View A Filter Bar */}
              <div className="p-3.5 rounded-xl bg-white border border-slate-200 flex flex-wrap items-center justify-between gap-3 shadow-2xs">
                <div className="flex flex-wrap items-center gap-1.5 text-xs">
                  <span className="text-slate-400 font-medium mr-1 flex items-center gap-1">
                    <Sliders className="w-3.5 h-3.5" /> Filter by:
                  </span>
                  {(['all', 'paragraph', 'table_cell', 'header_footer', 'textbox'] as const).map((ft) => (
                    <button
                      key={ft}
                      onClick={() => setViewAFilter(ft)}
                      className={`px-2.5 py-1 rounded-md font-semibold capitalize transition cursor-pointer ${
                        viewAFilter === ft
                          ? 'bg-indigo-600 text-white'
                          : 'bg-slate-100 hover:bg-slate-200 text-slate-600'
                      }`}
                    >
                      {ft.replace('_', ' ')}
                    </button>
                  ))}
                </div>

                <label className="flex items-center gap-2 text-xs text-slate-600 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={hideEmptySegments}
                    onChange={(e) => setHideEmptySegments(e.target.checked)}
                    className="rounded text-teal-600 focus:ring-teal-500"
                  />
                  <span>Hide Empty Paragraphs</span>
                </label>
              </div>

              {/* Segments Stream */}
              <div className="space-y-3">
                {filteredSegments.length === 0 ? (
                  <div className="p-8 text-center bg-white rounded-xl border border-slate-200 text-slate-500">
                    <p className="text-sm font-medium">No extracted segments matched your filters.</p>
                  </div>
                ) : (
                  filteredSegments.map((seg, idx) => {
                    const mappedElemId = segmentToElementMap.get(seg.segment_id) || `unclassified_${seg.segment_id}`;
                    const isSelected = selectedSet.has(mappedElemId);

                    return (
                      <div
                        key={seg.segment_id}
                        onClick={() => onToggleElement(mappedElemId)}
                        className={`p-4 rounded-xl border transition cursor-pointer ${
                          isSelected
                            ? 'bg-teal-50/40 border-teal-300 shadow-2xs'
                            : 'bg-white border-slate-200 hover:border-slate-300'
                        }`}
                      >
                        <div className="flex items-start gap-3">
                          {/* Selection Checkbox */}
                          <div className="mt-1 text-teal-600 shrink-0">
                            {isSelected ? (
                              <CheckSquare className="w-5 h-5 fill-teal-600 text-white" />
                            ) : (
                              <Square className="w-5 h-5 text-slate-300" />
                            )}
                          </div>

                          <div className="flex-1 min-w-0">
                            {/* Segment Metadata Header */}
                            <div className="flex flex-wrap items-center gap-2 mb-2">
                              <span className="font-mono text-xs font-bold text-slate-700 bg-slate-100 px-2 py-0.5 rounded">
                                #{idx + 1} {seg.segment_id}
                              </span>
                              <span className="text-xs font-semibold text-slate-800">
                                {seg.source_location.readable_location}
                              </span>
                              <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded bg-slate-100 text-slate-600">
                                {seg.element_type}
                              </span>

                              {/* Formatting Chips */}
                              {seg.formatting.is_bold && (
                                <span className="text-[10px] font-bold px-1.5 py-0.2 rounded bg-amber-100 text-amber-800">
                                  B
                                </span>
                              )}
                              {seg.formatting.is_italic && (
                                <span className="text-[10px] italic font-serif px-1.5 py-0.2 rounded bg-blue-100 text-blue-800">
                                  I
                                </span>
                              )}
                              {seg.formatting.is_underline && (
                                <span className="text-[10px] underline px-1.5 py-0.2 rounded bg-purple-100 text-purple-800">
                                  U
                                </span>
                              )}
                              {seg.formatting.font_name && (
                                <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-slate-100 text-slate-600">
                                  {seg.formatting.font_name}
                                  {seg.formatting.font_size_pt ? ` ${seg.formatting.font_size_pt}pt` : ''}
                                </span>
                              )}
                              {seg.formatting.is_hyperlink && (
                                <span className="text-[10px] flex items-center gap-1 px-1.5 py-0.2 rounded bg-teal-100 text-teal-800">
                                  <LinkIcon className="w-3 h-3" /> Link
                                </span>
                              )}
                            </div>

                            {/* Raw Segment Text Box */}
                            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs font-mono text-slate-800 whitespace-pre-wrap break-words leading-relaxed">
                              {seg.raw_text || <span className="text-slate-400 italic">(empty line)</span>}
                            </div>

                            {/* Segment Stats Footer */}
                            <div className="mt-2 flex items-center gap-3 text-[11px] text-slate-400">
                              <span>{seg.raw_text.length} chars</span>
                              <span>•</span>
                              <span>{seg.raw_text.trim().split(/\s+/).filter(Boolean).length} words</span>
                              <span>•</span>
                              <span>{seg.runs.length} runs</span>
                              {seg.source_location.xpath && (
                                <>
                                  <span>•</span>
                                  <span className="truncate max-w-xs text-[10px] text-slate-400 font-mono">
                                    {seg.source_location.xpath}
                                  </span>
                                </>
                              )}
                            </div>
                          </div>
                        </div>
                      </div>
                    );
                  })
                )}
              </div>
            </div>
          )}
        </div>

        {/* Right Column: Sticky Summary & Action Panel */}
        <div className="lg:col-span-4 sticky top-24 space-y-4">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-md p-6">
            <h3 className="font-bold text-slate-900 text-base flex items-center justify-between">
              <span>Modification Selection</span>
              <span className="text-xs px-2.5 py-1 rounded-full bg-teal-50 text-teal-800 font-bold border border-teal-200">
                {selectedIds.length} Selected
              </span>
            </h3>

            <p className="text-xs text-slate-500 mt-2 leading-relaxed">
              Only checked elements will be presented in the replacement editor. All other
              document contents remain strictly untouched and preserved.
            </p>

            <div className="my-4 border-t border-slate-100" />

            {/* Category breakdown of selections */}
            <div className="space-y-2 text-xs">
              {activeCategories.map((catKey) => {
                const count = (elementsByCategory[catKey] || []).filter((e) =>
                  selectedSet.has(e.id)
                ).length;
                if (count === 0) return null;
                const config = CATEGORY_CONFIG[catKey];
                return (
                  <div key={catKey} className="flex items-center justify-between text-slate-600">
                    <span className="truncate pr-2">{config?.label || catKey}</span>
                    <span className="font-semibold text-slate-900">{count}</span>
                  </div>
                );
              })}
              {selectedIds.length === 0 && (
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-slate-500 text-center">
                  <Info className="w-4 h-4 mx-auto mb-1 text-slate-400" />
                  Select at least one element to begin editing.
                </div>
              )}
            </div>

            <div className="mt-6">
              <button
                onClick={onContinue}
                disabled={selectedIds.length === 0}
                className="w-full inline-flex items-center justify-center gap-2 py-3 px-4 rounded-xl font-bold text-sm text-white bg-teal-600 hover:bg-teal-700 disabled:opacity-50 disabled:pointer-events-none transition shadow-sm cursor-pointer"
              >
                <span>Continue to Replace ({selectedIds.length})</span>
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
