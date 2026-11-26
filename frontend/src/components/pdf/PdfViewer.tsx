import React, { useState } from 'react';
import { ExternalLink, Download, RefreshCw, ZoomIn, ZoomOut } from 'lucide-react';
import { getPdfRawUrl, getPdfDownloadUrl } from '../../services/pdfApi';
import type { PdfStructuralModel } from '../../types/pdfTypes';

interface PdfViewerProps {
  model: PdfStructuralModel;
}

export const PdfViewer: React.FC<PdfViewerProps> = ({ model }) => {
  const [refreshKey, setRefreshKey] = useState(0);
  const [zoomLevel, setZoomLevel] = useState(100);

  const rawUrl = `${getPdfRawUrl(model.session_id, `${model.version}_${refreshKey}`)}#zoom=${zoomLevel}`;
  const downloadUrl = getPdfDownloadUrl(model.session_id);

  const handleRefresh = () => {
    setRefreshKey((prev) => prev + 1);
  };

  const handleZoomIn = () => {
    setZoomLevel((prev) => Math.min(prev + 25, 200));
  };

  const handleZoomOut = () => {
    setZoomLevel((prev) => Math.max(prev - 25, 50));
  };

  return (
    <div className="flex flex-col h-full bg-gray-100 rounded-xl border border-gray-200 overflow-hidden shadow-inner">
      {/* Viewer Header / Toolbar */}
      <div className="flex items-center justify-between px-4 py-2.5 bg-white border-b border-gray-200">
        <div className="flex items-center space-x-2 text-xs text-gray-600 font-medium">
          <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse" />
          <span>Active Version: <span className="font-semibold text-gray-900">{model.version_id}</span></span>
          <span className="text-gray-300">|</span>
          <span>{model.page_count} {model.page_count === 1 ? 'Page' : 'Pages'}</span>
        </div>

        <div className="flex items-center space-x-1.5">
          <button
            type="button"
            onClick={handleZoomOut}
            title="Zoom Out"
            className="p-1.5 text-gray-500 hover:text-gray-800 hover:bg-gray-100 rounded-lg transition-colors"
          >
            <ZoomOut className="w-4 h-4" />
          </button>
          <span className="text-xs text-gray-500 font-mono w-12 text-center">{zoomLevel}%</span>
          <button
            type="button"
            onClick={handleZoomIn}
            title="Zoom In"
            className="p-1.5 text-gray-500 hover:text-gray-800 hover:bg-gray-100 rounded-lg transition-colors"
          >
            <ZoomIn className="w-4 h-4" />
          </button>

          <span className="text-gray-300 mx-1">|</span>

          <button
            type="button"
            onClick={handleRefresh}
            title="Reload Preview"
            className="p-1.5 text-gray-500 hover:text-gray-800 hover:bg-gray-100 rounded-lg transition-colors"
          >
            <RefreshCw className="w-4 h-4" />
          </button>

          <a
            href={rawUrl}
            target="_blank"
            rel="noopener noreferrer"
            title="Open in New Tab"
            className="p-1.5 text-gray-500 hover:text-indigo-600 hover:bg-gray-100 rounded-lg transition-colors"
          >
            <ExternalLink className="w-4 h-4" />
          </a>

          <a
            href={downloadUrl}
            download={model.filename}
            title="Download Current PDF"
            className="flex items-center space-x-1 px-3 py-1.5 text-xs font-medium text-white bg-indigo-600 hover:bg-indigo-700 rounded-lg transition-colors shadow-sm ml-2"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Download</span>
          </a>
        </div>
      </div>

      {/* Embedded PDF iframe */}
      <div className="flex-1 w-full h-[650px] relative bg-gray-200">
        <iframe
          key={`${model.session_id}_${model.version}_${refreshKey}`}
          src={rawUrl}
          title={`PDF Preview: ${model.filename}`}
          className="w-full h-full border-0"
        />
      </div>
    </div>
  );
};
