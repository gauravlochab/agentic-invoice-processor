/**
 * Upload Invoice Dialog with Apolis design.
 */
import React, { useState } from 'react'
import { invoicesApi } from '../lib/api'
import { UploadProgressBar, UploadStage } from './UploadProgressBar'

interface UploadDialogProps {
  isOpen: boolean
  onClose: () => void
  onSuccess: () => void
}

export default function UploadDialog({ isOpen, onClose, onSuccess }: UploadDialogProps) {
  const [file, setFile] = useState<File | null>(null)
  const [uploading, setUploading] = useState(false)
  const [uploadStage, setUploadStage] = useState<UploadStage>('uploading')
  const [uploadProgress, setUploadProgress] = useState(0)
  const [error, setError] = useState('')

  if (!isOpen) return null

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0])
      setError('')
    }
  }

  const handleUpload = async () => {
    if (!file) {
      setError('Please select a file')
      return
    }

    try {
      setUploading(true)
      setError('')
      
      // Stage 1: Uploading file (0-30%)
      setUploadStage('uploading')
      setUploadProgress(10)
      
      // Simulate upload progress
      const uploadProgressInterval = setInterval(() => {
        setUploadProgress(prev => Math.min(prev + 5, 30))
      }, 200)
      
      await invoicesApi.upload(file)
      clearInterval(uploadProgressInterval)
      
      // Stage 2: Processing (30-60%)
      setUploadStage('processing')
      setUploadProgress(40)
      await new Promise(resolve => setTimeout(resolve, 500))
      setUploadProgress(60)
      
      // Stage 3: Extracting (60-100%)
      setUploadStage('extracting')
      setUploadProgress(75)
      await new Promise(resolve => setTimeout(resolve, 500))
      setUploadProgress(90)
      await new Promise(resolve => setTimeout(resolve, 300))
      
      // Complete
      setUploadStage('complete')
      setUploadProgress(100)
      await new Promise(resolve => setTimeout(resolve, 500))
      
      // Success!
      onSuccess()
      onClose()
      setFile(null)
    } catch (err: any) {
      setUploadStage('error')
      setError(err.message || 'Upload failed')
    } finally {
      setUploading(false)
    }
  }

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 animate-fade-in">
      <div className="bg-white rounded-lg shadow-strong max-w-md w-full mx-4 animate-scale-in">
        {/* Header */}
        <div className="bg-gradient-to-r from-primary-600 to-primary-500 px-6 py-4 rounded-t-lg">
          <h3 className="text-lg font-semibold text-white">Upload Invoice</h3>
          <p className="text-sm text-primary-50">Upload a PDF or image invoice for processing</p>
        </div>

        {/* Body */}
        <div className="p-6">
          {/* Upload Progress Bar */}
          {uploading && (
            <div className="mb-4">
              <UploadProgressBar
                stage={uploadStage}
                progress={uploadProgress}
                message={
                  uploadStage === 'uploading' ? 'Uploading file to server...' :
                  uploadStage === 'processing' ? 'Processing document...' :
                  uploadStage === 'extracting' ? 'Extracting invoice data...' :
                  uploadStage === 'complete' ? 'Upload complete!' :
                  'Upload failed'
                }
                fileName={file?.name}
                error={error}
              />
            </div>
          )}

          {error && !uploading && (
            <div className="mb-4 bg-red-100 border border-red-200 text-red-800 px-4 py-3 rounded-lg text-sm">
              {error}
            </div>
          )}

          <div className="mb-4">
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Select Invoice File
            </label>
            <input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg"
              onChange={handleFileChange}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500 file:mr-4 file:py-2 file:px-4 file:rounded-full file:border-0 file:text-sm file:font-semibold file:bg-primary-50 file:text-primary-700 hover:file:bg-primary-100"
            />
            {file && (
              <p className="mt-2 text-sm text-gray-600">
                Selected: {file.name} ({(file.size / 1024).toFixed(2)} KB)
              </p>
            )}
          </div>

          <div className="text-sm text-gray-500 mb-4">
            <p className="font-medium mb-1">Supported formats:</p>
            <ul className="list-disc list-inside space-y-1">
              <li>PDF documents</li>
              <li>Images (PNG, JPG, JPEG)</li>
            </ul>
          </div>

          {/* Actions */}
          <div className="flex gap-3">
            <button
              onClick={handleUpload}
              disabled={!file || uploading}
              className="flex-1 bg-gradient-to-r from-primary-600 to-primary-500 text-white font-semibold py-3 rounded-lg shadow-md hover:shadow-lg hover:scale-105 transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:scale-100"
            >
              {uploading ? (
                <span className="flex items-center justify-center gap-2">
                  <svg className="animate-spin h-5 w-5" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
                  </svg>
                  Uploading...
                </span>
              ) : (
                '📤 Upload'
              )}
            </button>
            <button
              onClick={onClose}
              disabled={uploading}
              className="px-6 py-3 border border-gray-300 rounded-lg hover:bg-gray-50 transition-all font-medium disabled:opacity-50"
            >
              Cancel
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
