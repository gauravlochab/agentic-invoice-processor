import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Document, Page, pdfjs } from 'react-pdf';
import 'react-pdf/dist/Page/AnnotationLayer.css';
import 'react-pdf/dist/Page/TextLayer.css';
import { DocumentInfoCard } from '../components/DocumentInfoCard';
import { InvoiceDetailsCard } from '../components/InvoiceDetailsCard';
import { LineItemsTable } from '../components/LineItemsTable';
import { ContractPreviewCard } from '../components/ContractPreviewCard';
import { Button } from '../components/ui/button';
import { getToken } from '../lib/auth';

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url
).toString();

interface Invoice {
  id: string;
  document_id: string;
  vendor_name: string;
  invoice_number: string;
  invoice_date: string;
  due_date?: string;
  currency: string;
  subtotal: number;
  tax: number;
  total: number;
  purchase_order?: string;
  payment_terms?: string;
  status: string;
  file_key: string;
  raw_text: string;
  line_items?: Array<{
    description: string;
    quantity?: number;
    unit_price?: number;
    amount: number;
  }>;
  contract_id?: string;
  match_score?: number;
  discrepancies?: Array<{
    field: string;
    issue: string;
    severity: string;
    details: string;
  }>;
}

interface Contract {
  id: string;
  vendor_name: string;
  start_date: string;
  end_date: string;
  currency: string;
  pdf_url?: string;
}

interface AccuracyReviewScreenProps {
  invoiceId?: string;
  onApprove?: (id: string) => void;
  onReject?: (id: string, reason: string) => void;
  embedded?: boolean;
}

export const AccuracyReviewScreen: React.FC<AccuracyReviewScreenProps> = ({
  invoiceId: propInvoiceId,
  onApprove: propOnApprove,
  onReject: propOnReject,
  embedded = false
}) => {
  const { id: urlId } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const id = propInvoiceId || urlId;
  const [invoice, setInvoice] = useState<Invoice | null>(null);
  const [contract, setContract] = useState<Contract | null>(null);
  const [pdfUrl, setPdfUrl] = useState<string | null>(null);
  const [pageNumber, setPageNumber] = useState(1);
  const [numPages, setNumPages] = useState<number | null>(null);
  const [scale, setScale] = useState(1.0);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [approving, setApproving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchInvoice = async () => {
      try {
        const token = getToken();
        const response = await fetch(`/api/v1/invoices/${id}`, {
          headers: { 'Authorization': `Bearer ${token}` }
        });
        if (!response.ok) throw new Error('Failed to fetch invoice');
        const data = await response.json();
        setInvoice(data);

        if (data.file_key) {
          const pdfResponse = await fetch(`/api/v1/invoices/documents/${data.file_key}/url`, {
            headers: { 'Authorization': `Bearer ${token}` }
          });
          if (!pdfResponse.ok) throw new Error('Failed to fetch PDF URL');
          const pdfData = await pdfResponse.json();
          setPdfUrl(pdfData.url);
        }

        if (data.contract_id) {
          const contractResponse = await fetch(`/api/v1/contracts/${data.contract_id}`, {
            headers: { 'Authorization': `Bearer ${token}` }
          });
          if (contractResponse.ok) {
            const contractData = await contractResponse.json();
            setContract(contractData);
          }
        }

        setLoading(false);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load invoice');
        setLoading(false);
      }
    };
    if (id) fetchInvoice();
  }, [id]);

  const onDocumentLoadSuccess = ({ numPages }: { numPages: number }) => {
    setNumPages(numPages);
  };

  const handleInvoiceDetailsSave = async (updatedData: any) => {
    try {
      const token = getToken();
      const response = await fetch(`/api/v1/invoices/${id}/save-corrections`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({ corrections: updatedData, comment: 'Invoice details updated' })
      });
      if (!response.ok) throw new Error('Failed to save changes');
      const updatedResponse = await fetch(`/api/v1/invoices/${id}`, {
        headers: { 'Authorization': `Bearer ${token}` }
      });
      const updatedInvoice = await updatedResponse.json();
      setInvoice(updatedInvoice);
      alert('Changes saved successfully!');
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to save changes');
    }
  };

  const handleLineItemsSave = async (updatedLineItems: any[]) => {
    try {
      const token = getToken();
      const response = await fetch(`/api/v1/invoices/${id}/save-corrections`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({ corrections: { line_items: updatedLineItems }, comment: 'Line items updated' })
      });
      if (!response.ok) throw new Error('Failed to save line items');
      const updatedResponse = await fetch(`/api/v1/invoices/${id}`, {
        headers: { 'Authorization': `Bearer ${token}` }
      });
      const updatedInvoice = await updatedResponse.json();
      setInvoice(updatedInvoice);
      alert('Line items saved successfully!');
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to save line items');
    }
  };

  const handleApprove = async () => {
    setApproving(true);
    try {
      // If embedded mode with prop callback, use that
      if (embedded && propOnApprove && id) {
        propOnApprove(id);
        return;
      }
      
      // Otherwise use default API call
      const token = getToken();
      const response = await fetch(`/api/v1/invoices/${id}/accuracy/approve`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({ comment: 'Approved at accuracy review' })
      });
      if (!response.ok) throw new Error('Failed to approve invoice');
      alert('Invoice approved! Moving to compliance review.');
      navigate('/inbox');
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to approve invoice');
    } finally {
      setApproving(false);
    }
  };

  if (loading) {
    return <div className="flex items-center justify-center min-h-screen"><div className="text-xl">Loading invoice...</div></div>;
  }

  if (error || !invoice) {
    return <div className="flex items-center justify-center min-h-screen"><div className="text-xl text-red-600">{error || 'Invoice not found'}</div></div>;
  }

  const invoiceDetailsData = {
    vendor_name: invoice.vendor_name,
    invoice_number: invoice.invoice_number,
    invoice_date: invoice.invoice_date,
    due_date: invoice.due_date,
    currency: invoice.currency,
    subtotal: (invoice.subtotal ?? 0).toString(),
    tax: (invoice.tax ?? 0).toString(),
    total: (invoice.total ?? 0).toString()
  };

  return (
    <div className="flex flex-col h-screen">
      <div className="bg-white border-b px-6 py-4">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold">Accuracy Review</h1>
            <p className="text-gray-600">Invoice ID: {invoice.id.slice(0, 8)}...</p>
          </div>
          <div className="flex items-center gap-2">
            <span className="badge-premium-warning">PENDING ACCURACY</span>
          </div>
        </div>
      </div>
      <div className="flex-1 flex overflow-hidden">
        <div className="w-1/2 border-r flex flex-col bg-gray-50">
          <div className="p-4 bg-white border-b">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold">Original Invoice</h2>
              <div className="flex items-center gap-2">
                <button onClick={() => setScale(Math.max(0.5, scale - 0.25))} className="px-3 py-1 bg-gray-200 hover:bg-gray-300 rounded" disabled={scale <= 0.5}>−</button>
                <span className="text-sm font-medium w-16 text-center">{Math.round(scale * 100)}%</span>
                <button onClick={() => setScale(Math.min(2.0, scale + 0.25))} className="px-3 py-1 bg-gray-200 hover:bg-gray-300 rounded" disabled={scale >= 2.0}>+</button>
              </div>
            </div>
          </div>
          <div className="flex-1 overflow-auto p-4 flex justify-center">
            {pdfUrl ? (
              <Document file={pdfUrl} onLoadSuccess={onDocumentLoadSuccess} loading={<div>Loading PDF...</div>} error={<div>Failed to load PDF</div>}>
                <Page pageNumber={pageNumber} scale={scale} renderTextLayer={true} renderAnnotationLayer={true} />
              </Document>
            ) : (
              <div className="text-gray-500">No PDF available</div>
            )}
          </div>
          {numPages && numPages > 1 && (
            <div className="p-4 bg-white border-t flex items-center justify-center gap-4">
              <button onClick={() => setPageNumber(Math.max(1, pageNumber - 1))} className="px-4 py-2 bg-gray-200 hover:bg-gray-300 rounded" disabled={pageNumber <= 1}>Previous</button>
              <span className="text-sm">Page {pageNumber} of {numPages}</span>
              <button onClick={() => setPageNumber(Math.min(numPages, pageNumber + 1))} className="px-4 py-2 bg-gray-200 hover:bg-gray-300 rounded" disabled={pageNumber >= numPages}>Next</button>
            </div>
          )}
        </div>
        <div className="w-1/2 flex flex-col">
          <div className="p-4 bg-white border-b">
            <h2 className="text-lg font-semibold">Invoice Data & Contract Match</h2>
            <p className="text-sm text-gray-600">Review and edit extracted information</p>
          </div>
          <div className="flex-1 overflow-auto p-6 space-y-4">
            <DocumentInfoCard documentId={invoice.document_id} fileName={invoice.file_key} extractedText={invoice.raw_text} />
            <InvoiceDetailsCard invoiceData={invoiceDetailsData} onSave={handleInvoiceDetailsSave} />
            {invoice.line_items && invoice.line_items.length > 0 && (
              <LineItemsTable lineItems={invoice.line_items} onSave={handleLineItemsSave} />
            )}
            <ContractPreviewCard
              contractData={contract ? { id: contract.id, vendor_name: contract.vendor_name, start_date: contract.start_date, end_date: contract.end_date, currency: contract.currency, pdf_url: contract.pdf_url } : undefined}
              matchScore={invoice.match_score}
              discrepancies={invoice.discrepancies}
            />
          </div>
          <div className="p-6 bg-white border-t space-y-3">
            <Button onClick={handleApprove} disabled={approving} className="w-full bg-green-600 hover:bg-green-700" size="lg">
              {approving ? 'Approving...' : 'Approve & Move to Compliance'}
            </Button>
            <Button onClick={() => navigate('/inbox')} variant="outline" className="w-full" size="lg">
              Cancel
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
};
