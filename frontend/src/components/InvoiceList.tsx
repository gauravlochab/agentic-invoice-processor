/**
 * Invoice list component with table view.
 * TODO(ai): Implement invoice table with actions (Phase 5-6).
 */
import React from 'react'

export default function InvoiceList() {
  return (
    <div className="overflow-x-auto">
      <table className="min-w-full divide-y divide-gray-200">
        <thead className="bg-gray-50">
          <tr>
            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Vendor</th>
            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Number</th>
            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Date</th>
            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Total</th>
            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Status</th>
            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Assignee</th>
            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Age</th>
            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Actions</th>
          </tr>
        </thead>
        <tbody className="bg-white divide-y divide-gray-200">
          {/* TODO(ai): Map invoices from props/API */}
          <tr>
            <td colSpan={8} className="px-6 py-4 text-center text-gray-500">
              No invoices found
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  )
}
