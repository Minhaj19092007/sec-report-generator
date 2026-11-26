import React, { useState, useEffect } from 'react';
import {
  Sparkles,
  Check,
  RefreshCw,
  AlertCircle,
  Award,
  Layers,
  FileText,
  Loader2,
  ChevronDown,
  ChevronUp,
  CheckCircle2,
} from 'lucide-react';
import type { SDGGoalInfo, SDGRecommendationItem } from '../types';
import {
  getSdgGoals,
  getSdgRecommendations,
  generateSdgParagraph,
} from '../services/api';

const DEFAULT_OFFICIAL_SDGS: SDGGoalInfo[] = [
  { number: 1, name: 'Goal 1: No Poverty', short_name: 'No Poverty', color_hex: '#E5243B', icon_path: '/assets/sdg_logos/sdg_01.png', description: 'End poverty in all its forms everywhere.' },
  { number: 2, name: 'Goal 2: Zero Hunger', short_name: 'Zero Hunger', color_hex: '#DDA63A', icon_path: '/assets/sdg_logos/sdg_02.png', description: 'End hunger and achieve food security.' },
  { number: 3, name: 'Goal 3: Good Health and Well-being', short_name: 'Good Health', color_hex: '#4C9F38', icon_path: '/assets/sdg_logos/sdg_03.png', description: 'Ensure healthy lives for all.' },
  { number: 4, name: 'Goal 4: Quality Education', short_name: 'Quality Education', color_hex: '#C5192D', icon_path: '/assets/sdg_logos/sdg_04.png', description: 'Ensure inclusive and equitable quality education.' },
  { number: 5, name: 'Goal 5: Gender Equality', short_name: 'Gender Equality', color_hex: '#FF3A21', icon_path: '/assets/sdg_logos/sdg_05.png', description: 'Achieve gender equality.' },
  { number: 6, name: 'Goal 6: Clean Water and Sanitation', short_name: 'Clean Water', color_hex: '#26BDE2', icon_path: '/assets/sdg_logos/sdg_06.png', description: 'Ensure availability of water and sanitation.' },
  { number: 7, name: 'Goal 7: Affordable and Clean Energy', short_name: 'Clean Energy', color_hex: '#FCC30B', icon_path: '/assets/sdg_logos/sdg_07.png', description: 'Ensure access to clean energy.' },
  { number: 8, name: 'Goal 8: Decent Work and Economic Growth', short_name: 'Decent Work', color_hex: '#A21942', icon_path: '/assets/sdg_logos/sdg_08.png', description: 'Promote sustained and inclusive economic growth.' },
  { number: 9, name: 'Goal 9: Industry, Innovation and Infrastructure', short_name: 'Industry & Innovation', color_hex: '#FD6925', icon_path: '/assets/sdg_logos/sdg_09.png', description: 'Foster innovation and sustainable industrialization.' },
  { number: 10, name: 'Goal 10: Reduced Inequalities', short_name: 'Reduced Inequalities', color_hex: '#DD1367', icon_path: '/assets/sdg_logos/sdg_10.png', description: 'Reduce inequality within and among countries.' },
  { number: 11, name: 'Goal 11: Sustainable Cities and Communities', short_name: 'Sustainable Cities', color_hex: '#FD9D24', icon_path: '/assets/sdg_logos/sdg_11.png', description: 'Make cities inclusive, safe and sustainable.' },
  { number: 12, name: 'Goal 12: Responsible Consumption and Production', short_name: 'Responsible Consumption', color_hex: '#BF8B2E', icon_path: '/assets/sdg_logos/sdg_12.png', description: 'Ensure sustainable consumption patterns.' },
  { number: 13, name: 'Goal 13: Climate Action', short_name: 'Climate Action', color_hex: '#3F7E44', icon_path: '/assets/sdg_logos/sdg_13.png', description: 'Take urgent action to combat climate change.' },
  { number: 14, name: 'Goal 14: Life Below Water', short_name: 'Life Below Water', color_hex: '#0A97D9', icon_path: '/assets/sdg_logos/sdg_14.png', description: 'Conserve marine resources.' },
  { number: 15, name: 'Goal 15: Life on Land', short_name: 'Life on Land', color_hex: '#56C02B', icon_path: '/assets/sdg_logos/sdg_15.png', description: 'Protect terrestrial ecosystems.' },
  { number: 16, name: 'Goal 16: Peace, Justice and Strong Institutions', short_name: 'Peace & Justice', color_hex: '#00689D', icon_path: '/assets/sdg_logos/sdg_16.png', description: 'Promote peaceful and inclusive societies.' },
  { number: 17, name: 'Goal 17: Partnerships for the Goals', short_name: 'Partnerships', color_hex: '#19486A', icon_path: '/assets/sdg_logos/sdg_17.png', description: 'Revitalize global partnerships.' },
];

interface SDGEditorProps {
  initialTitle?: string;
  initialSelectedSdgs?: number[];
  initialParagraph?: string;
  onChange: (data: {
    selectedSdgs: number[];
    eventTitle: string;
    sdgParagraph: string;
  }) => void;
}

export const SDGEditor: React.FC<SDGEditorProps> = ({
  initialTitle = '',
  initialSelectedSdgs = [4, 9],
  initialParagraph = '',
  onChange,
}) => {
  const [eventTitle, setEventTitle] = useState<string>(initialTitle || '');
  const [selectedSdgs, setSelectedSdgs] = useState<number[]>(
    Array.isArray(initialSelectedSdgs) ? initialSelectedSdgs : [4, 9]
  );
  const [paragraph, setParagraph] = useState<string>(initialParagraph || '');
  const [allGoals, setAllGoals] = useState<SDGGoalInfo[]>(DEFAULT_OFFICIAL_SDGS);
  const [recommendations, setRecommendations] = useState<SDGRecommendationItem[]>([]);
  const [providerMessage, setProviderMessage] = useState<string>('');
  const [isLoadingRecs, setIsLoadingRecs] = useState<boolean>(false);
  const [isGeneratingPara, setIsGeneratingPara] = useState<boolean>(false);
  const [isApplyingReplace, setIsApplyingReplace] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [showAllGoals, setShowAllGoals] = useState<boolean>(true);

  // Load official SDGs list on mount with fallback
  useEffect(() => {
    let isMounted = true;
    getSdgGoals()
      .then((goals: SDGGoalInfo[]) => {
        if (isMounted && Array.isArray(goals) && goals.length > 0) {
          setAllGoals(goals);
        }
      })
      .catch((err: any) => {
        console.warn('Using default SDG goals list:', err);
      });
    return () => {
      isMounted = false;
    };
  }, []);

  // Sync state changes upward to parent form safely
  const notifyChange = (
    newSdgs: number[],
    newTitle: string,
    newPara: string
  ) => {
    try {
      onChange({
        selectedSdgs: Array.isArray(newSdgs) ? newSdgs : [],
        eventTitle: newTitle || '',
        sdgParagraph: newPara || '',
      });
    } catch (err: any) {
      console.error('Error notifying parent of SDG change:', err);
    }
  };

  const handleTitleChange = (newTitle: string) => {
    setEventTitle(newTitle);
    notifyChange(selectedSdgs, newTitle, paragraph);
  };

  const handleToggleSdg = (sdgNum: number) => {
    try {
      const current = Array.isArray(selectedSdgs) ? selectedSdgs : [];
      const updated = current.includes(sdgNum)
        ? current.filter((n) => n !== sdgNum)
        : [...current, sdgNum].sort((a, b) => a - b);
      setSelectedSdgs(updated);
      setSuccessMessage(null);
      notifyChange(updated, eventTitle, paragraph);
    } catch (err: any) {
      console.error('Toggle SDG error:', err);
      setErrorMessage('Failed to update SDG selection.');
    }
  };

  const handleParagraphChange = (newPara: string) => {
    setParagraph(newPara);
    notifyChange(selectedSdgs, eventTitle, newPara);
  };

  const handleFetchRecommendations = async () => {
    if (!eventTitle.trim()) {
      setErrorMessage('Please confirm or enter an Event Title first.');
      return;
    }
    setErrorMessage(null);
    setSuccessMessage(null);
    setIsLoadingRecs(true);

    try {
      const res = await getSdgRecommendations(eventTitle.trim());
      const recs = Array.isArray(res?.recommendations) ? res.recommendations : [];
      setRecommendations(recs);

      // Auto-select recommended goals
      const recNumbers = recs.map((r: SDGRecommendationItem) => r.number);
      if (recNumbers.length > 0) {
        setSelectedSdgs(recNumbers);
      }
      notifyChange(recNumbers.length > 0 ? recNumbers : selectedSdgs, eventTitle, paragraph);
    } catch (err: any) {
      console.error('Fetch recommendations error:', err);
      setErrorMessage(err.message || 'Failed to fetch recommendations.');
    } finally {
      setIsLoadingRecs(false);
    }
  };

  // Explicit Replace / Apply handler to ensure state synchronization
  const handleReplace = async () => {
    setIsApplyingReplace(true);
    setErrorMessage(null);
    setSuccessMessage(null);

    try {
      if (!selectedSdgs || selectedSdgs.length === 0) {
        throw new Error('Please select at least one SDG to replace/apply.');
      }
      notifyChange(selectedSdgs, eventTitle, paragraph);
      setSuccessMessage('SDG replacement values applied successfully.');
    } catch (err: any) {
      console.error('SDG Replace Error:', err);
      setErrorMessage(err.message || 'Failed to apply SDG replacement.');
    } finally {
      setIsApplyingReplace(false);
    }
  };

  // Safe slicing for logo layouts
  const safeSelected = Array.isArray(selectedSdgs) ? selectedSdgs : [];
  const topRowSdgs = safeSelected.slice(0, 3);
  const remainingSdgs = safeSelected.slice(3);
  const safeAllGoals = Array.isArray(allGoals) && allGoals.length > 0 ? allGoals : DEFAULT_OFFICIAL_SDGS;
  const safeRecs = Array.isArray(recommendations) ? recommendations : [];

  return (
    <div className="space-y-5 bg-slate-50/70 p-5 rounded-2xl border border-slate-200">
      {errorMessage && (
        <div className="p-3 bg-red-50 border border-red-200 rounded-xl text-xs text-red-700 flex items-start gap-2">
          <AlertCircle className="w-4 h-4 text-red-600 shrink-0 mt-0.5" />
          <span>{errorMessage}</span>
        </div>
      )}

      {successMessage && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-xl text-xs text-emerald-800 flex items-start gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
          <span>{successMessage}</span>
        </div>
      )}

      {/* Step 1: Event Title Confirmation & Sync */}
      <div className="bg-white p-4 rounded-xl border border-slate-200 space-y-2">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <label className="text-xs font-bold text-slate-700 flex items-center gap-1.5">
            <Award className="w-3.5 h-3.5 text-teal-600" />
            Confirmed Event Title (Used for SDG Recommendation &amp; Annexure VII Heading)
          </label>
          <button
            type="button"
            onClick={handleFetchRecommendations}
            disabled={isLoadingRecs || !eventTitle.trim()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold shadow-xs transition disabled:opacity-50 cursor-pointer self-start sm:self-auto"
          >
            {isLoadingRecs ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Sparkles className="w-3.5 h-3.5" />
            )}
            <span>Get Recommendations</span>
          </button>
        </div>
        <input
          type="text"
          value={eventTitle}
          onChange={(e) => handleTitleChange(e.target.value)}
          placeholder="Enter event title to match relevant SDGs..."
          className="w-full text-xs font-semibold px-3 py-2 rounded-lg border border-slate-200 focus:border-teal-500 focus:ring-1 focus:ring-teal-500 outline-hidden bg-slate-50/50"
        />
      </div>

      {/* Recommendations Cards (if returned) */}
      {safeRecs.length > 0 && (
        <div className="bg-emerald-50/50 p-4 rounded-xl border border-emerald-200 space-y-2.5">
          <div className="flex items-center justify-between text-xs font-bold text-emerald-950">
            <span className="flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5 text-emerald-600" />
              Recommended Goals for This Event ({safeRecs.length})
            </span>
            <span className="text-[11px] text-emerald-700 font-normal">
              Click goals below to customize selection
            </span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {safeRecs.map((rec) => {
              const isSelected = safeSelected.includes(rec.number);
              return (
                <div
                  key={rec.number}
                  onClick={() => handleToggleSdg(rec.number)}
                  className={`p-2.5 rounded-lg border text-xs cursor-pointer transition flex items-start gap-2.5 ${
                    isSelected
                      ? 'bg-white border-emerald-500 shadow-2xs'
                      : 'bg-white/70 border-emerald-200 opacity-80 hover:opacity-100'
                  }`}
                >
                  <div className="w-5 h-5 rounded-full bg-emerald-100 text-emerald-800 font-bold text-[11px] flex items-center justify-center shrink-0">
                    {rec.number}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-1">
                      <span className="font-bold text-slate-900 truncate">
                        {rec.name}
                      </span>
                      <span
                        className={`text-[10px] px-1.5 py-0.5 rounded-full font-semibold ${
                          rec.confidence === 'Strong'
                            ? 'bg-emerald-100 text-emerald-800'
                            : 'bg-amber-100 text-amber-800'
                        }`}
                      >
                        {rec.confidence}
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-500 line-clamp-2 mt-0.5">
                      {rec.reason}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Step 2: Official 17 UN SDG Logo Grid */}
      <div className="bg-white p-4 rounded-xl border border-slate-200 space-y-3">
        <div className="flex items-center justify-between">
          <div className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
            <Layers className="w-3.5 h-3.5 text-teal-600" />
            Official UN SDG Selection ({safeSelected.length} Selected)
          </div>
          <button
            type="button"
            onClick={() => setShowAllGoals(!showAllGoals)}
            className="text-xs text-teal-700 hover:text-teal-800 font-medium flex items-center gap-1 cursor-pointer"
          >
            <span>{showAllGoals ? 'Collapse All 17 Goals' : 'Show All 17 Goals'}</span>
            {showAllGoals ? (
              <ChevronUp className="w-3.5 h-3.5" />
            ) : (
              <ChevronDown className="w-3.5 h-3.5" />
            )}
          </button>
        </div>

        {/* Selected Logo Layout Preview */}
        {safeSelected.length > 0 && (
          <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 space-y-2">
            <div className="text-[11px] font-semibold text-slate-600">
              Document Logo Layout Preview (Top row: 3 logos max; subsequent rows for remaining):
            </div>

            {/* Top row */}
            <div className="flex items-center justify-center gap-3 py-1 flex-wrap">
              {topRowSdgs.map((sdgNum) => (
                <div
                  key={sdgNum}
                  className="w-16 h-16 rounded-lg overflow-hidden border border-slate-300 shadow-2xs relative group bg-white"
                >
                  <img
                    src={`/assets/sdg_logos/sdg_${String(sdgNum).padStart(2, '0')}.png`}
                    alt={`SDG ${sdgNum}`}
                    className="w-full h-full object-cover"
                  />
                  <button
                    type="button"
                    onClick={() => handleToggleSdg(sdgNum)}
                    className="absolute top-0 right-0 bg-red-600 text-white rounded-bl p-0.5 text-[9px] opacity-0 group-hover:opacity-100 transition cursor-pointer"
                    title="Remove"
                  >
                    ✕
                  </button>
                </div>
              ))}
            </div>

            {/* Extra row (if >3) */}
            {remainingSdgs.length > 0 && (
              <div className="flex items-center justify-center gap-3 pt-1 border-t border-slate-200 flex-wrap">
                {remainingSdgs.map((sdgNum) => (
                  <div
                    key={sdgNum}
                    className="w-16 h-16 rounded-lg overflow-hidden border border-slate-300 shadow-2xs relative group bg-white"
                  >
                    <img
                      src={`/assets/sdg_logos/sdg_${String(sdgNum).padStart(2, '0')}.png`}
                      alt={`SDG ${sdgNum}`}
                      className="w-full h-full object-cover"
                    />
                    <button
                      type="button"
                      onClick={() => handleToggleSdg(sdgNum)}
                      className="absolute top-0 right-0 bg-red-600 text-white rounded-bl p-0.5 text-[9px] opacity-0 group-hover:opacity-100 transition cursor-pointer"
                      title="Remove"
                    >
                      ✕
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* 17 Goals Interactive Selection */}
        {showAllGoals && (
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-2 max-h-72 overflow-y-auto p-1">
            {safeAllGoals.map((goal) => {
              const isSelected = safeSelected.includes(goal.number);
              return (
                <div
                  key={goal.number}
                  onClick={() => handleToggleSdg(goal.number)}
                  className={`p-2 rounded-xl border text-center cursor-pointer transition relative flex flex-col items-center gap-1.5 ${
                    isSelected
                      ? 'border-emerald-600 bg-emerald-50/70 shadow-xs ring-1 ring-emerald-500'
                      : 'border-slate-200 hover:border-slate-300 bg-white'
                  }`}
                >
                  <div className="w-12 h-12 rounded-md overflow-hidden bg-slate-100 shrink-0">
                    <img
                      src={goal.icon_path}
                      alt={goal.name}
                      className="w-full h-full object-cover"
                    />
                  </div>
                  <div className="text-[10px] font-bold text-slate-800 line-clamp-2">
                    {goal.short_name}
                  </div>
                  {isSelected && (
                    <div className="absolute top-1 right-1 w-4 h-4 rounded-full bg-emerald-600 text-white flex items-center justify-center text-[10px]">
                      ✓
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* About Event Paragraph Input */}
      <div className="bg-white p-4 rounded-xl border border-slate-200 space-y-2.5">
        <label className="text-xs font-bold text-slate-700 flex items-center gap-1.5">
          <FileText className="w-3.5 h-3.5 text-teal-600" />
          About Event -
        </label>
        <textarea
          rows={6}
          value={paragraph}
          onChange={(e) => handleParagraphChange(e.target.value)}
          placeholder="Write a detailed paragraph about the event..."
          className="w-full text-xs leading-relaxed px-3 py-2 rounded-lg border border-slate-200 focus:border-teal-500 focus:ring-1 focus:ring-teal-500 outline-hidden bg-slate-50/50"
        />
        <div className="flex items-center justify-between text-[11px] text-slate-400">
          <span>{(paragraph || '').length} characters</span>
          <span className="text-emerald-700 font-medium">
            Chief Patron &amp; Committee members strictly preserved
          </span>
        </div>
      </div>
    </div>
  );
};
