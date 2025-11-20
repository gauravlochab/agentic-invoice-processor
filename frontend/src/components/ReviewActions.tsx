/**
 * Review action buttons component.
 * TODO(ai): Implement approve/reject/escalate actions (Phase 5-6).
 */
import React from 'react'

export default function ReviewActions() {
  return (
    <div className="flex gap-3 mt-6">
      {/* TODO(ai): Show different actions based on stage (accuracy/compliance/senior) */}
      <button className="px-4 py-2 bg-green-600 text-white rounded hover:bg-green-700">
        Approve
      </button>
      <button className="px-4 py-2 bg-red-600 text-white rounded hover:bg-red-700">
        Reject
      </button>
      <button className="px-4 py-2 bg-yellow-600 text-white rounded hover:bg-yellow-700">
        Escalate
      </button>
      <button className="px-4 py-2 bg-gray-600 text-white rounded hover:bg-gray-700">
        Return to Extraction
      </button>
      {/* TODO(ai): Add confirmation modals */}
      {/* TODO(ai): Add comment/reason input */}
    </div>
  )
}
