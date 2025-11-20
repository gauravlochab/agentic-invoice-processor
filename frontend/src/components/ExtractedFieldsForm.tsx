/**
 * Editable form for extracted invoice fields.
 * TODO(ai): Implement with validation and confidence badges (Phase 5).
 */
import React from 'react'

export default function ExtractedFieldsForm() {
  return (
    <form className="space-y-4">
      {/* TODO(ai): Add form fields for all invoice data */}
      {/* TODO(ai): Show confidence badges for each field */}
      {/* TODO(ai): Highlight low-confidence fields */}
      <div>
        <label className="block text-sm font-medium mb-1">Vendor Name</label>
        <input type="text" className="w-full px-3 py-2 border rounded" />
      </div>
      <div>
        <label className="block text-sm font-medium mb-1">Invoice Number</label>
        <input type="text" className="w-full px-3 py-2 border rounded" />
      </div>
      <div>
        <label className="block text-sm font-medium mb-1">Total</label>
        <input type="number" className="w-full px-3 py-2 border rounded" />
      </div>
      {/* TODO(ai): Add line items table */}
      {/* TODO(ai): Add all other fields per schema */}
    </form>
  )
}
