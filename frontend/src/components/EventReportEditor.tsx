import React, { useState, useEffect, useRef } from 'react';
import { renderAsync } from 'docx-preview';
import {
  Loader2,
  Trash2,
  Image as ImageIcon,
  Pencil,
  Save,
  Download,
  X,
  Check,
  RefreshCw,
  Sparkles,
} from 'lucide-react';
import { PhotoGalleryEditor } from './PhotoGalleryEditor';
import { SDGEditor } from './SDGEditor';
import { getSdgRecommendations } from '../services/api';
import type { PhotoGalleryItem } from '../types';

const PROGRAM_TYPE_SUGGESTIONS = [
  'Seminar (Offline)',
  'Workshop (Offline)',
  'Conference (Offline)',
  'Faculty Development Programme (FDP) (Offline)',
  'Guest Lecture (Offline)',
  'Industrial Visit (Offline)',
  'Webinar (Online)',
  'Hands-on Training (Offline)',
  'Symposium (Offline)',
  'Hackathon (Hybrid)',
];

const Card: React.FC<{ title: string; children: React.ReactNode }> = ({ title, children }) => (
  <div className="w-full bg-white rounded-xl shadow-sm border border-gray-200 p-6 sm:p-7">
    <h2 className="text-lg font-semibold text-gray-900 mb-5 flex items-center gap-2">
      <span className="w-2 h-2 rounded-full bg-blue-600 inline-block" />
      {title}
    </h2>
    {children}
  </div>
);

const Field: React.FC<{ label: string; children: React.ReactNode; hint?: string }> = ({ label, children, hint }) => (
  <div>
    <label className="block text-sm font-medium text-gray-700 mb-2">{label}</label>
    {children}
    {hint && <p className="text-xs text-gray-500 mt-1">{hint}</p>}
  </div>
);

const inputCls =
  'w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition';

const EventReportEditor: React.FC = () => {
  const [f, setF] = useState<any>({
    title: '',
    dept: '',
    date_from: '',
    date_to: '',
    program_type: 'Seminar (Offline)',
    coordinator: '',
    speaker_name: '',
    speaker_desig: '',
    speaker_org: '',
    student_coord: '',
    pos_text: '',
    sdgs: [] as number[],
  });

  const [boucher, setBoucher] = useState<File | null>(null);
  const [boucherPreview, setBoucherPreview] = useState<string | null>(null);
  const [photoItems, setPhotoItems] = useState<PhotoGalleryItem[]>([]);
  const [participants, setParticipants] = useState<File | null>(null);
  const [feedback, setFeedback] = useState<File | null>(null);
  const [days, setDays] = useState<number | null>(null);

  // Faculty and Student Coordinators
  const [faculty, setFaculty] = useState({ name: '', dept: '', phone: '' });
  const [students, setStudents] = useState<{ name: string; regno: string }[]>([]);

  // SDG Editor integration states
  const [committedTitle, setCommittedTitle] = useState<string>('');
  const [titleDerivedSdgs, setTitleDerivedSdgs] = useState<number[]>([]);
  const [sdgParagraph, setSdgParagraph] = useState<string>('');
  const [sdgLoading, setSdgLoading] = useState<boolean>(false);

  const [confirmOpen, setConfirmOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ t: 'ok' | 'err'; m: string } | null>(null);
  const [result, setResult] = useState<{ preview: string; download: string; report_id: string } | null>(null);
  const previewContainerRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const activeReplacingImgIndex = useRef<number | null>(null);

  // In-Place Preview Editing States
  const [isEditingPreview, setIsEditingPreview] = useState<boolean>(false);
  const [isSavingEdits, setIsSavingEdits] = useState<boolean>(false);
  const [deletedTexts, setDeletedTexts] = useState<string[]>([]);
  const [imageReplacements, setImageReplacements] = useState<Record<number, string>>({});
  const [deletedImages, setDeletedImages] = useState<number[]>([]);
  const [selectedImgIndex, setSelectedImgIndex] = useState<number | null>(null);
  const [reloadVersion, setReloadVersion] = useState<number>(0);

  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });

  const calcDays = () => {
    const parse = (s: string) => {
      const m = s.match(/(\d{1,2})[.\-/](\d{1,2})[.\-/](\d{4})/);
      return m ? new Date(+m[3], +m[2] - 1, +m[1]) : null;
    };
    const a = parse(f.date_from);
    const b = parse(f.date_to);
    if (a && b) setDays(Math.max(1, Math.round((b.getTime() - a.getTime()) / 86400000) + 1));
    else setDays(null);
  };

  const handleTitleBlur = async () => {
    const currentTitle = (f.title || '').trim();
    if (currentTitle === committedTitle) return;
    setCommittedTitle(currentTitle);

    if (!currentTitle) {
      setTitleDerivedSdgs([]);
      setF((prev: any) => ({ ...prev, sdgs: [] }));
      return;
    }

    setSdgLoading(true);
    try {
      const resp = await getSdgRecommendations(currentTitle);
      const recNums = (resp.recommendations || [])
        .map((r: any) => r.number ?? r.goal_number)
        .filter((n: any) => typeof n === 'number' && n >= 1 && n <= 17);
      const targetSdgs = recNums.length > 0 ? recNums : [4, 9];
      setTitleDerivedSdgs(targetSdgs);
      setF((prev: any) => ({ ...prev, sdgs: targetSdgs }));
      if (resp.suggested_paragraph && !sdgParagraph) {
        setSdgParagraph(resp.suggested_paragraph);
      }
    } catch (err) {
      console.warn('Failed to fetch SDG recommendations:', err);
    } finally {
      setSdgLoading(false);
    }
  };

  const handleBoucherChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const file = e.target.files[0];
      setBoucher(file);
      setBoucherPreview(URL.createObjectURL(file));
    }
  };

  const clearBoucher = () => {
    setBoucher(null);
    if (boucherPreview) {
      URL.revokeObjectURL(boucherPreview);
      setBoucherPreview(null);
    }
  };

  const submit = async () => {
    setBusy(true);
    setMsg(null);
    setResult(null);
    setIsEditingPreview(false);
    setDeletedTexts([]);
    setImageReplacements({});
    setDeletedImages([]);
    setSelectedImgIndex(null);

    const fd = new FormData();
    Object.entries(f).forEach(([k, v]) => {
      fd.append(k, k === 'sdgs' ? JSON.stringify(v) : String(v ?? ''));
    });

    if (boucher) fd.append('boucher', boucher);
    if (participants) fd.append('participants', participants);
    if (feedback) fd.append('feedback', feedback);

    // Pass structured photo gallery items
    fd.append('photo_items', JSON.stringify(photoItems));
    // Pass custom SDG narrative paragraph if updated
    if (sdgParagraph) fd.append('sdg_paragraph', sdgParagraph);

    // Pass Faculty and Student Coordinators
    fd.append('faculty_name', faculty.name);
    fd.append('faculty_dept', faculty.dept);
    fd.append('faculty_phone', faculty.phone);
    fd.append('student_coordinators', JSON.stringify(students));

    try {
      const r = await fetch('/api/event-report/generate', { method: 'POST', body: fd });
      const d = await r.json();
      if (r.ok) {
        setResult({
          report_id: d.report_id,
          preview: d.preview_url,
          download: d.download_url,
        });
        setMsg({ t: 'ok', m: 'Document generated successfully. Preview below.' });
      } else {
        setMsg({ t: 'err', m: d.detail || 'Failed' });
      }
    } catch {
      setMsg({ t: 'err', m: 'Network error communicating with API.' });
    } finally {
      setBusy(false);
      setConfirmOpen(false);
    }
  };

  // Setup DOM interactivity (text editing, block deletion, image replacement/deletion)
  const setupPreviewInteractivity = () => {
    const container = previewContainerRef.current;
    if (!container) return;

    if (!isEditingPreview) {
      container.classList.remove('preview-edit-active');
      container.querySelectorAll('[contenteditable="true"]').forEach((el) => {
        el.removeAttribute('contenteditable');
      });
      container.querySelectorAll('.preview-block-delete-btn').forEach((btn) => btn.remove());
      container.querySelectorAll('.preview-img-overlay').forEach((ov) => ov.remove());
      container.querySelectorAll('.img-selected').forEach((im) => im.classList.remove('img-selected'));
      return;
    }

    container.classList.add('preview-edit-active');

    // 1. Make text elements editable
    const textNodes = container.querySelectorAll<HTMLElement>(
      'p, td, th, h1, h2, h3, h4, h5, h6, li, span'
    );
    textNodes.forEach((node) => {
      // Only make nodes with direct or meaningful text content editable
      const text = node.innerText?.trim();
      if (text && !node.classList.contains('preview-block-delete-btn')) {
        node.setAttribute('contenteditable', 'true');
        node.setAttribute('spellcheck', 'false');
        if (!node.getAttribute('data-orig-text')) {
          node.setAttribute('data-orig-text', text);
        }
        node.classList.add('preview-editable-node');
      }
    });

    // 2. Attach delete button to block-level elements (paragraphs, table rows, headings)
    const blocks = container.querySelectorAll<HTMLElement>('p, tr, h1, h2, h3, h4, h5, h6');
    blocks.forEach((block) => {
      if (block.querySelector(':scope > .preview-block-delete-btn')) return;
      if (block.closest('.preview-img-overlay')) return;

      const delBtn = document.createElement('button');
      delBtn.type = 'button';
      delBtn.className = 'preview-block-delete-btn';
      delBtn.title = 'Delete this section or row';
      delBtn.innerHTML = '✕';
      delBtn.onclick = (e) => {
        e.stopPropagation();
        e.preventDefault();
        const origText = block.getAttribute('data-orig-text') || block.innerText.trim();
        if (origText) {
          setDeletedTexts((prev) => [...prev, origText]);
        }
        block.style.transition = 'all 0.25s ease-out';
        block.style.opacity = '0';
        block.style.transform = 'translateX(-12px)';
        setTimeout(() => block.remove(), 250);
      };

      if (window.getComputedStyle(block).position === 'static') {
        block.style.position = 'relative';
      }
      block.appendChild(delBtn);
    });

    // 3. Make images interactive (double-click replace, click select, corner buttons)
    const imgs = container.querySelectorAll<HTMLImageElement>('img');
    imgs.forEach((img, idx) => {
      img.setAttribute('data-img-index', String(idx));
      img.classList.add('preview-editable-img');

      // Double-click to replace with file chooser
      img.ondblclick = (e) => {
        e.stopPropagation();
        e.preventDefault();
        activeReplacingImgIndex.current = idx;
        fileInputRef.current?.click();
      };

      // Click to select (for keyboard Delete)
      img.onclick = (e) => {
        e.stopPropagation();
        container.querySelectorAll('img.img-selected').forEach((im) => im.classList.remove('img-selected'));
        img.classList.add('img-selected');
        setSelectedImgIndex(idx);
      };

      // Floating action overlay on corner of image
      const parent = img.parentElement;
      if (parent && !parent.querySelector(':scope > .preview-img-overlay')) {
        if (window.getComputedStyle(parent).position === 'static') {
          parent.style.position = 'relative';
        }

        const overlay = document.createElement('div');
        overlay.className = 'preview-img-overlay';
        overlay.innerHTML = `
          <button type="button" class="preview-img-action-btn replace-btn" title="Double click image or click here to choose replacement file">Choose File</button>
          <button type="button" class="preview-img-action-btn delete-btn" title="Delete this logo/image">✕</button>
        `;

        const repBtn = overlay.querySelector('.replace-btn') as HTMLElement;
        if (repBtn) {
          repBtn.onclick = (e) => {
            e.stopPropagation();
            activeReplacingImgIndex.current = idx;
            fileInputRef.current?.click();
          };
        }

        const delBtn = overlay.querySelector('.delete-btn') as HTMLElement;
        if (delBtn) {
          delBtn.onclick = (e) => {
            e.stopPropagation();
            setDeletedImages((prev) => [...prev, idx]);
            img.style.transition = 'all 0.25s ease-out';
            img.style.opacity = '0';
            img.style.transform = 'scale(0.85)';
            setTimeout(() => {
              img.remove();
              overlay.remove();
            }, 250);
            if (selectedImgIndex === idx) setSelectedImgIndex(null);
          };
        }

        parent.appendChild(overlay);
      }
    });
  };

  // Keyboard Delete / Backspace for selected image
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (!isEditingPreview) return;
      if ((e.key === 'Delete' || e.key === 'Backspace') && selectedImgIndex !== null) {
        // If user is actively typing in a contenteditable text element, do not delete the image
        if (document.activeElement && document.activeElement.getAttribute('contenteditable') === 'true') {
          return;
        }
        e.preventDefault();
        const targetImg = previewContainerRef.current?.querySelector<HTMLImageElement>(
          `img[data-img-index="${selectedImgIndex}"]`
        );
        if (targetImg) {
          setDeletedImages((prev) => [...prev, selectedImgIndex]);
          targetImg.style.transition = 'all 0.25s ease-out';
          targetImg.style.opacity = '0';
          targetImg.style.transform = 'scale(0.85)';
          const parent = targetImg.parentElement;
          setTimeout(() => {
            targetImg.remove();
            parent?.querySelector('.preview-img-overlay')?.remove();
          }, 250);
          setSelectedImgIndex(null);
        }
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isEditingPreview, selectedImgIndex]);

  // Handle image replacement from file input
  const handleImageFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    const targetIdx = activeReplacingImgIndex.current;
    if (!file || targetIdx === null) return;

    const reader = new FileReader();
    reader.onload = (ev) => {
      const base64 = ev.target?.result as string;
      if (base64) {
        // Update DOM preview image immediately
        const targetImg = previewContainerRef.current?.querySelector<HTMLImageElement>(
          `img[data-img-index="${targetIdx}"]`
        );
        if (targetImg) {
          targetImg.src = base64;
          targetImg.classList.add('ring-4', 'ring-emerald-400');
          setTimeout(() => targetImg.classList.remove('ring-4', 'ring-emerald-400'), 1500);
        }
        // Save in state
        setImageReplacements((prev) => ({ ...prev, [targetIdx]: base64 }));
      }
    };
    reader.readAsDataURL(file);

    // Reset file input so same file can be re-selected if needed
    e.target.value = '';
  };

  // Save & Apply in-place preview edits to document
  const handleSavePreviewEdits = async () => {
    if (!result?.report_id) return;
    setIsSavingEdits(true);

    try {
      const container = previewContainerRef.current;
      const textReplacements: { original: string; updated: string }[] = [];

      if (container) {
        const editableNodes = container.querySelectorAll<HTMLElement>('[data-orig-text]');
        editableNodes.forEach((node) => {
          const orig = node.getAttribute('data-orig-text') || '';
          const curr = node.innerText || '';
          if (orig.trim() && curr.trim() !== orig.trim()) {
            textReplacements.push({ original: orig.trim(), updated: curr.trim() });
          }
        });
      }

      const imgReplList = Object.entries(imageReplacements).map(([idx, b64]) => ({
        index: Number(idx),
        base64: b64,
      }));

      const payload = {
        report_id: result.report_id,
        text_replacements: textReplacements,
        deleted_texts: deletedTexts,
        image_replacements: imgReplList,
        deleted_images: deletedImages,
      };

      const resp = await fetch('/api/event-report/apply-preview-edits', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });

      const data = await resp.json();
      if (resp.ok) {
        setResult({
          report_id: data.report_id,
          preview: data.preview_url,
          download: data.download_url,
        });
        setIsEditingPreview(false);
        setDeletedTexts([]);
        setImageReplacements({});
        setDeletedImages([]);
        setSelectedImgIndex(null);
        setReloadVersion((v) => v + 1);
        setMsg({
          t: 'ok',
          m: 'All custom edits applied successfully! Your updated document is ready for download below.',
        });
      } else {
        setMsg({ t: 'err', m: data.detail || 'Failed to save edits' });
      }
    } catch {
      setMsg({ t: 'err', m: 'Failed to apply preview edits. Is the backend running?' });
    } finally {
      setIsSavingEdits(false);
    }
  };

  // Discard preview edits and re-render original doc
  const handleDiscardPreviewEdits = () => {
    setIsEditingPreview(false);
    setDeletedTexts([]);
    setImageReplacements({});
    setDeletedImages([]);
    setSelectedImgIndex(null);
    setReloadVersion((v) => v + 1);
  };

  // Render docx-preview if result is available
  useEffect(() => {
    if (!result?.download || !previewContainerRef.current) return;
    let isCancelled = false;

    const loadDocx = async () => {
      try {
        const resp = await fetch(result.download);
        const blob = await resp.blob();
        if (!isCancelled && previewContainerRef.current) {
          previewContainerRef.current.innerHTML = '';
          await renderAsync(blob, previewContainerRef.current, undefined, {
            className: 'docx-preview-rendered',
            inWrapper: true,
            ignoreWidth: false,
            ignoreHeight: false,
            breakPages: true,
          });
          setupPreviewInteractivity();
        }
      } catch (err) {
        console.error('Error rendering docx preview:', err);
      }
    };

    loadDocx();
    return () => {
      isCancelled = true;
    };
  }, [result, reloadVersion]);

  // Re-run interactivity setup when isEditingPreview changes
  useEffect(() => {
    if (result && previewContainerRef.current) {
      setupPreviewInteractivity();
    }
  }, [isEditingPreview]);

  return (
    <div className="min-h-screen bg-gray-50 py-8 px-4 sm:px-6 lg:px-8">
      <div className="max-w-4xl mx-auto">
        <div className="flex flex-col items-center justify-center text-center mb-8">
          <div className="flex items-center justify-center gap-4 sm:gap-5">
            <img
              src="/sec_logo.png"
              alt="Saveetha Engineering College Logo"
              className="w-16 h-16 sm:w-20 sm:h-20 object-contain drop-shadow-md select-none shrink-0"
            />
            <div className="text-left">
              <h1 className="text-2xl sm:text-3xl lg:text-4xl font-black text-gray-900 tracking-tight">
                SEC Event Report Editor
              </h1>
              <p className="mt-1 text-xs sm:text-sm text-gray-600 font-medium">
                Saveetha Engineering College · CHENNAI–602105
              </p>
            </div>
          </div>
        </div>

        <div className="space-y-6">
          <Card title="Event Identity">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <Field label="Title of the Event" hint="Blurring triggers automatic SDG recommendations">
                <input
                  className={inputCls}
                  value={f.title}
                  onChange={set('title')}
                  onBlur={handleTitleBlur}
                  placeholder="e.g. Robotics Workshop"
                />
              </Field>
              <Field label="Department">
                <input
                  className={inputCls}
                  value={f.dept}
                  onChange={set('dept')}
                  placeholder="e.g. Computer Science & Engineering"
                />
              </Field>
              <Field label="Program Type" hint="Select from standard options or type custom">
                <input
                  list="program-type-options"
                  className={inputCls}
                  value={f.program_type}
                  onChange={set('program_type')}
                  placeholder="e.g. Seminar (Offline)"
                />
                <datalist id="program-type-options">
                  {PROGRAM_TYPE_SUGGESTIONS.map((opt) => (
                    <option key={opt} value={opt} />
                  ))}
                </datalist>
              </Field>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Date From">
                  <input
                    className={inputCls}
                    value={f.date_from}
                    onChange={(e) => set('date_from')(e)}
                    onBlur={calcDays}
                    placeholder="DD.MM.YYYY"
                  />
                </Field>
                <Field label="Date To">
                  <input
                    className={inputCls}
                    value={f.date_to}
                    onChange={set('date_to')}
                    onBlur={calcDays}
                    placeholder="DD.MM.YYYY"
                  />
                </Field>
              </div>
              <Field label="No of Days (auto)" hint="Calculated from date range">
                <input
                  className={inputCls + ' bg-gray-100 font-semibold text-blue-700'}
                  value={days !== null ? `${days} Days` : '—'}
                  readOnly
                />
              </Field>
            </div>
          </Card>

          <Card title="People">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <Field label="Event Coordinator">
                <input
                  className={inputCls}
                  value={f.coordinator}
                  onChange={set('coordinator')}
                  placeholder="Dr. ..."
                />
              </Field>
              <Field label="Speaker Name">
                <input
                  className={inputCls}
                  value={f.speaker_name}
                  onChange={set('speaker_name')}
                  placeholder="Resource Person Name"
                />
              </Field>
              <Field label="Speaker Designation">
                <input
                  className={inputCls}
                  value={f.speaker_desig}
                  onChange={set('speaker_desig')}
                  placeholder="e.g. Senior Embedded Engineer"
                />
              </Field>
              <Field label="Speaker Organization">
                <input
                  className={inputCls}
                  value={f.speaker_org}
                  onChange={set('speaker_org')}
                  placeholder="e.g. PHYTEC Embedded Pvt Ltd"
                />
              </Field>

              {/* Faculty Coordinator */}
              <Field label="Faculty Coordinator — Name">
                <input
                  className={inputCls}
                  value={faculty.name}
                  onChange={(e) => setFaculty({ ...faculty, name: e.target.value })}
                  placeholder="e.g. Dr. M. Yuvaraj"
                />
              </Field>
              <Field label="Faculty Coordinator — Department">
                <input
                  className={inputCls}
                  value={faculty.dept}
                  onChange={(e) => setFaculty({ ...faculty, dept: e.target.value })}
                  placeholder="e.g. Department of Mechanical Engineering"
                />
              </Field>
              <Field label="Faculty Coordinator — Phone">
                <input
                  className={inputCls}
                  value={faculty.phone}
                  onChange={(e) => setFaculty({ ...faculty, phone: e.target.value })}
                  placeholder="e.g. 9750426069"
                />
              </Field>

              {/* Student Coordinators (add one-by-one) */}
              <div className="md:col-span-2">
                <label className="block text-sm font-medium text-gray-700 mb-2">Student Coordinators</label>
                {students.map((s, i) => (
                  <div key={i} className="grid grid-cols-2 gap-2 mb-2">
                    <input
                      className={inputCls}
                      placeholder="Name"
                      value={s.name}
                      onChange={(e) => {
                        const c = [...students];
                        c[i] = { ...c[i], name: e.target.value };
                        setStudents(c);
                      }}
                    />
                    <div className="flex gap-2">
                      <input
                        className={inputCls}
                        placeholder="Register No"
                        value={s.regno}
                        onChange={(e) => {
                          const c = [...students];
                          c[i] = { ...c[i], regno: e.target.value };
                          setStudents(c);
                        }}
                      />
                      <button
                        type="button"
                        onClick={() => setStudents(students.filter((_, x) => x !== i))}
                        className="px-3 rounded-lg border border-red-300 text-red-600 hover:bg-red-50 transition"
                      >
                        ✕
                      </button>
                    </div>
                  </div>
                ))}
                <button
                  type="button"
                  onClick={() => setStudents([...students, { name: '', regno: '' }])}
                  className="px-3 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-semibold hover:bg-blue-700 transition"
                >
                  + Add Student Coordinator
                </button>
              </div>
            </div>
          </Card>

          <Card title="Media (Boucher & Photographs)">
            <div className="space-y-6">
              {/* Boucher upload */}
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Event Boucher (Annexure II)
                </label>
                <p className="text-xs text-gray-500 mb-3">
                  Replaces Annexure II boucher image, automatically center-aligned.
                </p>
                {boucherPreview ? (
                  <div className="flex items-center gap-4 p-3 bg-gray-50 border border-gray-200 rounded-lg max-w-md">
                    <img
                      src={boucherPreview}
                      alt="Boucher Preview"
                      className="w-16 h-16 object-cover rounded border border-gray-300"
                    />
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-gray-800 truncate">{boucher?.name}</p>
                      <p className="text-xs text-gray-500">
                        {boucher ? `${Math.round(boucher.size / 1024)} KB` : ''}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={clearBoucher}
                      className="p-1.5 text-gray-400 hover:text-red-600 rounded hover:bg-gray-200 transition"
                      title="Remove boucher"
                    >
                      <Trash2 className="w-5 h-5" />
                    </button>
                  </div>
                ) : (
                  <label className="flex items-center justify-center gap-2 px-4 py-3 border-2 border-dashed border-gray-300 rounded-lg cursor-pointer hover:border-blue-500 hover:bg-blue-50/30 transition text-sm text-gray-600 max-w-md">
                    <ImageIcon className="w-5 h-5 text-gray-400" />
                    <span>Upload Boucher Image</span>
                    <input
                      type="file"
                      accept="image/*"
                      onChange={handleBoucherChange}
                      className="hidden"
                    />
                  </label>
                )}
              </div>

              {/* Photo Gallery Editor */}
              <div className="pt-4 border-t border-gray-200">
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Event Photographs (Annexure IV)
                </label>
                <p className="text-xs text-gray-500 mb-4">
                  Add unlimited event photos with optional captions. Reorder or remove as needed.
                </p>
                <PhotoGalleryEditor
                  initialPhotos={photoItems}
                  onChange={(items) => setPhotoItems(items)}
                />
              </div>
            </div>
          </Card>

          <Card title="Participants & Feedback">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <Field label="List of Participants (Excel/CSV)" hint="Columns: SL.No, NAME, REGISTER NO">
                <input
                  type="file"
                  accept=".xlsx,.xls,.csv"
                  onChange={(e) => setParticipants(e.target.files?.[0] || null)}
                  className={inputCls}
                />
              </Field>
              <Field label="Participants Feedback (Excel/CSV)" hint="Columns: SL.No, NAME, Feedback">
                <input
                  type="file"
                  accept=".xlsx,.xls,.csv"
                  onChange={(e) => setFeedback(e.target.files?.[0] || null)}
                  className={inputCls}
                />
              </Field>
            </div>
          </Card>

          <Card title="Sustainable Development Goals (SDG) & Outcomes">
            {sdgLoading && (
              <div className="flex items-center gap-2 text-sm text-blue-600 mb-4 bg-blue-50 p-2.5 rounded-lg border border-blue-200">
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Recommending SDGs based on title...</span>
              </div>
            )}
            <div className="mb-6">
              <SDGEditor
                key={committedTitle}
                initialTitle={committedTitle}
                initialSelectedSdgs={titleDerivedSdgs}
                initialParagraph={sdgParagraph}
                onChange={(d) => {
                  setF((prev: any) => ({ ...prev, sdgs: d.selectedSdgs }));
                  setSdgParagraph(d.sdgParagraph);
                }}
              />
            </div>

            <div className="pt-4 border-t border-gray-200">
              <Field label="Program Outcomes (POs)" hint="One per line">
                <textarea
                  className={inputCls}
                  rows={4}
                  value={f.pos_text}
                  onChange={set('pos_text')}
                  placeholder={
                    'PO1: Engineering Knowledge - applied embedded system design principles\nPO2: Problem Analysis - identified sensor interfacing issues'
                  }
                />
              </Field>
            </div>
          </Card>

          <div className="flex flex-col items-center gap-3">
            <button
              onClick={() => setConfirmOpen(true)}
              disabled={busy || !f.title}
              className="px-8 py-3 rounded-lg font-semibold text-white bg-blue-600 hover:bg-blue-700 shadow-md disabled:bg-gray-400 disabled:cursor-not-allowed transition"
            >
              {busy ? 'Processing...' : 'Review & Generate Report'}
            </button>
            {msg && (
              <div
                className={`p-3 rounded-lg text-sm w-full text-center border ${
                  msg.t === 'ok'
                    ? 'bg-green-50 text-green-800 border-green-200'
                    : 'bg-red-50 text-red-800 border-red-200'
                }`}
              >
                {msg.m}
              </div>
            )}
          </div>

          {result && (
            <Card title="Document Preview & Interactive Customisation">
              {/* Hidden file input for replacing logos/images in preview */}
              <input
                type="file"
                ref={fileInputRef}
                onChange={handleImageFileChange}
                accept="image/*"
                className="hidden"
              />

              {/* Scoped styles for in-place preview editing & delete overlays */}
              <style>{`
                .preview-edit-active .preview-editable-node:hover {
                  outline: 1.5px dashed #0284c7 !important;
                  background-color: rgba(2, 132, 199, 0.05) !important;
                  border-radius: 3px;
                  cursor: text;
                }
                .preview-edit-active .preview-editable-node:focus {
                  outline: 2px solid #0284c7 !important;
                  background-color: rgba(2, 132, 199, 0.08) !important;
                  border-radius: 3px;
                }
                .preview-edit-active p, .preview-edit-active tr, .preview-edit-active h1, .preview-edit-active h2, .preview-edit-active h3, .preview-edit-active h4, .preview-edit-active h5, .preview-edit-active h6 {
                  position: relative;
                }
                .preview-block-delete-btn {
                  display: none;
                  position: absolute;
                  right: -8px;
                  top: 50%;
                  transform: translateY(-50%);
                  background: #ef4444;
                  color: white;
                  border: 2px solid white;
                  border-radius: 50%;
                  width: 22px;
                  height: 22px;
                  font-size: 11px;
                  font-weight: 900;
                  cursor: pointer;
                  align-items: center;
                  justify-content: center;
                  box-shadow: 0 2px 6px rgba(0,0,0,0.3);
                  z-index: 30;
                  transition: all 0.15s ease;
                }
                .preview-edit-active p:hover > .preview-block-delete-btn,
                .preview-edit-active tr:hover > .preview-block-delete-btn,
                .preview-edit-active h1:hover > .preview-block-delete-btn,
                .preview-edit-active h2:hover > .preview-block-delete-btn,
                .preview-edit-active h3:hover > .preview-block-delete-btn,
                .preview-edit-active h4:hover > .preview-block-delete-btn {
                  display: inline-flex;
                }
                .preview-block-delete-btn:hover {
                  background: #b91c1c;
                  transform: translateY(-50%) scale(1.15);
                }
                .preview-edit-active img {
                  cursor: pointer;
                  transition: all 0.2s ease;
                  border-radius: 4px;
                }
                .preview-edit-active img:hover {
                  outline: 2.5px dashed #0284c7 !important;
                  box-shadow: 0 4px 12px rgba(2, 132, 199, 0.25);
                }
                .preview-edit-active img.img-selected {
                  outline: 3.5px solid #2563eb !important;
                  box-shadow: 0 0 16px rgba(37, 99, 235, 0.5) !important;
                }
                .preview-img-overlay {
                  position: absolute;
                  top: 8px;
                  right: 8px;
                  display: flex;
                  gap: 5px;
                  z-index: 25;
                  background: rgba(15, 23, 42, 0.88);
                  backdrop-filter: blur(4px);
                  padding: 4px 8px;
                  border-radius: 7px;
                  border: 1px solid rgba(255,255,255,0.25);
                  box-shadow: 0 4px 12px rgba(0,0,0,0.35);
                  opacity: 0.9;
                  transition: opacity 0.2s ease;
                }
                .preview-img-overlay:hover {
                  opacity: 1;
                }
                .preview-img-action-btn {
                  font-size: 11px;
                  font-weight: 700;
                  padding: 3px 8px;
                  border-radius: 5px;
                  border: none;
                  cursor: pointer;
                  color: white;
                  transition: all 0.15s ease;
                }
                .preview-img-action-btn.replace-btn {
                  background: #0284c7;
                }
                .preview-img-action-btn.replace-btn:hover {
                  background: #0369a1;
                }
                .preview-img-action-btn.delete-btn {
                  background: #ef4444;
                }
                .preview-img-action-btn.delete-btn:hover {
                  background: #b91c1c;
                }
              `}</style>

              {/* Action Toolbar above preview */}
              <div className="flex flex-wrap items-center justify-between gap-3 mb-4 pb-4 border-b border-gray-100">
                <div className="flex items-center gap-3">
                  <span className="text-sm font-bold text-gray-800">Document Status:</span>
                  {isEditingPreview ? (
                    <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-amber-100 text-amber-800 border border-amber-300 shadow-xs animate-pulse">
                      <span className="w-2 h-2 rounded-full bg-amber-500"></span>
                      Preview Editing Active
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                      <span className="w-2 h-2 rounded-full bg-emerald-500"></span>
                      Ready to Export
                    </span>
                  )}
                </div>

                <div className="flex items-center gap-2.5">
                  {!isEditingPreview ? (
                    <>
                      <button
                        type="button"
                        onClick={() => setIsEditingPreview(true)}
                        className="inline-flex items-center px-4 py-2 rounded-lg font-bold text-xs sm:text-sm text-amber-900 bg-amber-50 border border-amber-300 hover:bg-amber-100 hover:border-amber-400 transition shadow-xs cursor-pointer gap-2"
                        title="Click to edit text, delete sections, or replace images directly in the preview"
                      >
                        <Pencil className="w-4 h-4 text-amber-600" />
                        <span>Edit Preview</span>
                      </button>

                      <a
                        href={result.download}
                        download
                        className="inline-flex items-center px-5 py-2 rounded-lg font-bold text-xs sm:text-sm text-white bg-green-600 hover:bg-green-700 transition shadow-sm gap-2"
                      >
                        <Download className="w-4 h-4" />
                        <span>Download .docx</span>
                      </a>
                    </>
                  ) : (
                    <>
                      <button
                        type="button"
                        onClick={handleDiscardPreviewEdits}
                        disabled={isSavingEdits}
                        className="inline-flex items-center px-4 py-2 rounded-lg font-semibold text-xs sm:text-sm text-gray-700 bg-white border border-gray-300 hover:bg-gray-100 transition shadow-xs cursor-pointer gap-1.5"
                      >
                        <X className="w-4 h-4 text-gray-500" />
                        <span>Discard</span>
                      </button>

                      <button
                        type="button"
                        onClick={handleSavePreviewEdits}
                        disabled={isSavingEdits}
                        className="inline-flex items-center px-5 py-2 rounded-lg font-bold text-xs sm:text-sm text-white bg-gradient-to-r from-teal-500 to-emerald-600 hover:from-teal-600 hover:to-emerald-700 transition shadow-md shadow-teal-500/20 cursor-pointer gap-2 disabled:opacity-50"
                      >
                        {isSavingEdits ? (
                          <>
                            <Loader2 className="w-4 h-4 animate-spin" />
                            <span>Applying Changes...</span>
                          </>
                        ) : (
                          <>
                            <Save className="w-4 h-4" />
                            <span>Save &amp; Apply Edits</span>
                          </>
                        )}
                      </button>
                    </>
                  )}
                </div>
              </div>

              {/* Help & Instruction Banner when Preview Editing is Active */}
              {isEditingPreview && (
                <div className="mb-4 p-4 bg-gradient-to-r from-amber-50 via-teal-50/50 to-indigo-50/40 border border-amber-200/90 rounded-xl text-xs text-slate-700 shadow-xs">
                  <div className="font-bold text-slate-900 mb-2 flex items-center gap-1.5 text-sm">
                    <Sparkles className="w-4 h-4 text-amber-600" />
                    <span>In-Place Preview Editing Active — Customise anything below:</span>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-2.5 text-[11px] text-slate-600">
                    <div className="flex items-start gap-2 bg-white/80 p-2.5 rounded-lg border border-amber-100 shadow-2xs">
                      <span className="font-bold text-blue-600 text-sm">✎</span>
                      <div>
                        <b className="text-slate-800">Edit Any Text:</b> Click anywhere (college name, Chief Patron, Advisory Committee, dates, table cells) and type.
                      </div>
                    </div>
                    <div className="flex items-start gap-2 bg-white/80 p-2.5 rounded-lg border border-amber-100 shadow-2xs">
                      <span className="font-bold text-red-600 text-sm">✕</span>
                      <div>
                        <b className="text-slate-800">Delete Section / Row:</b> Click the red ✕ button on any paragraph or table row to delete it.
                      </div>
                    </div>
                    <div className="flex items-start gap-2 bg-white/80 p-2.5 rounded-lg border border-amber-100 shadow-2xs">
                      <span className="font-bold text-emerald-600 text-sm">🖼</span>
                      <div>
                        <b className="text-slate-800">Replace Image / Logo:</b> Double-click any image or logo (or click &quot;Choose File&quot;) to replace it.
                      </div>
                    </div>
                    <div className="flex items-start gap-2 bg-white/80 p-2.5 rounded-lg border border-amber-100 shadow-2xs">
                      <span className="font-bold text-indigo-600 text-sm">⌫</span>
                      <div>
                        <b className="text-slate-800">Delete Image:</b> Click on any image and press <kbd className="px-1 py-0.5 bg-gray-100 rounded border border-gray-300 font-mono text-[10px]">Delete</kbd> or click its ✕ corner button.
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {/* Rendered Document Preview Container */}
              <div
                ref={previewContainerRef}
                className="w-full min-h-[550px] max-h-[850px] overflow-y-auto border border-gray-200 rounded-xl p-4 bg-gray-100 shadow-inner relative"
              >
                <p className="text-center text-sm text-gray-500 py-10">Loading document preview...</p>
              </div>
            </Card>
          )}
        </div>
      </div>

      {confirmOpen && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl max-w-md w-full p-6 shadow-xl">
            <h3 className="text-lg font-semibold mb-2 text-gray-900">Confirm Generation</h3>
            <div className="text-sm text-gray-600 mb-4 space-y-1">
              <p>
                Title: <b>{f.title}</b>
              </p>
              <p>
                Department: <b>{f.dept || '—'}</b>
              </p>
              <p>
                Date: {f.date_from || '—'} → {f.date_to || '—'} ({days !== null ? `${days} days` : '—'})
              </p>
              <p>
                Type: {f.program_type} · SDGs: {f.sdgs.length > 0 ? f.sdgs.join(', ') : 'none'}
              </p>
              <p>
                Speaker: {f.speaker_name || '—'}
              </p>
              <p>
                Faculty Coord: {faculty.name || '—'} · Student Coords: {students.length}
              </p>
              <p>
                Photos: {photoItems.length} · Boucher: {boucher ? 'yes' : 'no'}
              </p>
              <p>
                Participants: {participants ? 'yes' : 'no'} · Feedback: {feedback ? 'yes' : 'no'}
              </p>
            </div>
            <div className="flex gap-3 justify-end">
              <button
                onClick={() => setConfirmOpen(false)}
                className="px-4 py-2 rounded-lg border border-gray-300 text-gray-700 hover:bg-gray-50 transition"
              >
                Cancel
              </button>
              <button
                onClick={submit}
                disabled={busy}
                className="px-4 py-2 rounded-lg bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-60 transition"
              >
                {busy ? 'Generating…' : 'Confirm & Generate'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default EventReportEditor;
