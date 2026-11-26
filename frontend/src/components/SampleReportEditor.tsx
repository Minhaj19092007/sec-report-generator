import React, { useState } from 'react';

const SampleReportEditor: React.FC = () => {
  const [selectedImageIndex, setSelectedImageIndex] = useState<number>(0);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isProcessing, setIsProcessing] = useState(false);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [message, setMessage] = useState<{ type: 'success' | 'error', text: string } | null>(null);
  const [downloadUrl, setDownloadUrl] = useState<string | null>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const file = e.target.files[0];
      setSelectedFile(file);
      setPreviewUrl(URL.createObjectURL(file));
      setMessage(null);
      setDownloadUrl(null);
    }
  };

  const handleReplace = async () => {
    if (!selectedFile) {
      setMessage({ type: 'error', text: 'Please select an image first.' });
      return;
    }

    setIsProcessing(true);
    setMessage({ type: 'success', text: 'Processing document...' });

    const formData = new FormData();
    formData.append('file', selectedFile);

    try {
      const response = await fetch(`http://localhost:8000/api/sample-report/replace-image?image_index=${selectedImageIndex}`, {
        method: 'POST',
        body: formData,
      });

      const data = await response.json();
      if (response.ok) {
        setMessage({ type: 'success', text: data.message });
        setDownloadUrl(`http://localhost:8000${data.download_url}`);
      } else {
        setMessage({ type: 'error', text: data.detail || 'An unknown error occurred.' });
      }
    } catch (error) {
      setMessage({ type: 'error', text: 'Network error. Ensure the backend is running on port 8000.' });
    } finally {
      setIsProcessing(false);
    }
  };

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col items-center py-8 px-4 sm:px-6 lg:px-8">
      <div className="w-full max-w-4xl text-center mb-8">
        <h1 className="text-3xl font-bold text-gray-900">Sample Report Editor</h1>
        <p className="mt-2 text-gray-600">
          Target: <span className="font-semibold text-blue-600">Idea to Complete Electronics Product Development Lifecycle report.docx</span>
        </p>
      </div>

      <div className="w-full max-w-4xl bg-white rounded-xl shadow-lg overflow-hidden border border-gray-100">
        <div className="p-6 sm:p-8">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-8">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Target Image Index (0-based)
              </label>
              <input
                type="number"
                min="0"
                value={selectedImageIndex}
                onChange={(e) => setSelectedImageIndex(Math.max(0, parseInt(e.target.value) || 0))}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 transition outline-none"
                placeholder="e.g., 0, 1, 2"
              />
              <p className="text-xs text-gray-500 mt-1">Enter the sequential index of the image to replace.</p>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                New Image Upload
              </label>
              <input
                type="file"
                accept="image/png, image/jpeg, image/jpg"
                onChange={handleFileChange}
                className="w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-semibold file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100 transition cursor-pointer"
              />
            </div>
          </div>

          {previewUrl && (
            <div className="mb-8 border-2 border-dashed border-blue-200 rounded-lg p-6 bg-blue-50/50">
              <p className="text-center text-sm font-semibold text-blue-800 mb-4">
                New Image Preview (Backend will force Center Alignment in DOCX)
              </p>
              <div className="flex justify-center items-center w-full min-h-[200px] bg-white rounded-lg shadow-sm p-4">
                <img 
                  src={previewUrl} 
                  alt="Preview" 
                  className="max-w-full max-h-[400px] object-contain"
                />
              </div>
            </div>
          )}

          <div className="flex flex-col items-center gap-4">
            <button
              onClick={handleReplace}
              disabled={isProcessing || !selectedFile}
              className={`w-full sm:w-auto px-8 py-3 rounded-lg font-semibold text-white transition shadow-md ${
                isProcessing || !selectedFile 
                  ? 'bg-gray-400 cursor-not-allowed shadow-none' 
                  : 'bg-blue-600 hover:bg-blue-700 hover:shadow-lg'
              }`}
            >
              {isProcessing ? 'Processing Document...' : 'Replace & Center-Align Image'}
            </button>
            
            {message && (
              <div className={`p-4 rounded-lg text-sm w-full text-center border ${
                message.type === 'success' 
                  ? 'bg-green-50 text-green-800 border-green-200' 
                  : 'bg-red-50 text-red-800 border-red-200'
              }`}>
                {message.text}
              </div>
            )}

            {downloadUrl && message?.type === 'success' && (
              <a 
                href={downloadUrl} 
                download
                className="inline-flex items-center px-6 py-2 rounded-lg font-medium text-green-700 bg-green-100 hover:bg-green-200 transition border border-green-300"
              >
                <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"></path></svg>
                Download Edited Document
              </a>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default SampleReportEditor;
