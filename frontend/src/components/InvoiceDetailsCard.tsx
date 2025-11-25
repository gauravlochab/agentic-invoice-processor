import React, { useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Edit2, Save, X } from 'lucide-react';

interface InvoiceDetailsCardProps {
  invoiceData: {
    vendor_name: string;
    invoice_number: string;
    invoice_date: string;
    due_date?: string;
    currency: string;
    subtotal: string;
    tax: string;
    total: string;
  };
  onSave: (updatedData: any) => void;
}

export const InvoiceDetailsCard: React.FC<InvoiceDetailsCardProps> = ({
  invoiceData,
  onSave
}) => {
  const [isEditing, setIsEditing] = useState(false);
  const [formData, setFormData] = useState(invoiceData);

  const handleEdit = () => {
    setIsEditing(true);
  };

  const handleCancel = () => {
    setFormData(invoiceData);
    setIsEditing(false);
  };

  const handleSave = () => {
    onSave(formData);
    setIsEditing(false);
  };

  const handleChange = (field: string, value: string) => {
    setFormData(prev => ({ ...prev, [field]: value }));
  };

  return (
    <Card className="mb-4">
      <CardHeader className="flex flex-row items-center justify-between">
        <CardTitle>Invoice Details</CardTitle>
        <div className="flex gap-2">
          {!isEditing ? (
            <Button
              size="sm"
              variant="outline"
              onClick={handleEdit}
              className="flex items-center gap-2"
            >
              <Edit2 className="h-4 w-4" />
              Edit
            </Button>
          ) : (
            <>
              <Button
                size="sm"
                variant="outline"
                onClick={handleCancel}
                className="flex items-center gap-2"
              >
                <X className="h-4 w-4" />
                Cancel
              </Button>
              <Button
                size="sm"
                onClick={handleSave}
                className="flex items-center gap-2"
              >
                <Save className="h-4 w-4" />
                Save
              </Button>
            </>
          )}
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid grid-cols-2 gap-4">
          <div>
            <Label htmlFor="vendor_name">Vendor Name</Label>
            {isEditing ? (
              <Input
                id="vendor_name"
                value={formData.vendor_name}
                onChange={(e) => handleChange('vendor_name', e.target.value)}
                className="mt-1"
              />
            ) : (
              <p className="mt-1 text-sm">{formData.vendor_name}</p>
            )}
          </div>

          <div>
            <Label htmlFor="invoice_number">Invoice Number</Label>
            {isEditing ? (
              <Input
                id="invoice_number"
                value={formData.invoice_number}
                onChange={(e) => handleChange('invoice_number', e.target.value)}
                className="mt-1"
              />
            ) : (
              <p className="mt-1 text-sm">{formData.invoice_number}</p>
            )}
          </div>

          <div>
            <Label htmlFor="invoice_date">Invoice Date</Label>
            {isEditing ? (
              <Input
                id="invoice_date"
                type="date"
                value={formData.invoice_date}
                onChange={(e) => handleChange('invoice_date', e.target.value)}
                className="mt-1"
              />
            ) : (
              <p className="mt-1 text-sm">{formData.invoice_date}</p>
            )}
          </div>

          <div>
            <Label htmlFor="due_date">Due Date</Label>
            {isEditing ? (
              <Input
                id="due_date"
                type="date"
                value={formData.due_date || ''}
                onChange={(e) => handleChange('due_date', e.target.value)}
                className="mt-1"
              />
            ) : (
              <p className="mt-1 text-sm">{formData.due_date || 'N/A'}</p>
            )}
          </div>

          <div>
            <Label htmlFor="currency">Currency</Label>
            {isEditing ? (
              <Input
                id="currency"
                value={formData.currency}
                onChange={(e) => handleChange('currency', e.target.value)}
                className="mt-1"
              />
            ) : (
              <p className="mt-1 text-sm">{formData.currency}</p>
            )}
          </div>

          <div>
            <Label htmlFor="subtotal">Subtotal</Label>
            {isEditing ? (
              <Input
                id="subtotal"
                type="number"
                step="0.01"
                value={formData.subtotal}
                onChange={(e) => handleChange('subtotal', e.target.value)}
                className="mt-1"
              />
            ) : (
              <p className="mt-1 text-sm">{formData.subtotal}</p>
            )}
          </div>

          <div>
            <Label htmlFor="tax">Tax</Label>
            {isEditing ? (
              <Input
                id="tax"
                type="number"
                step="0.01"
                value={formData.tax}
                onChange={(e) => handleChange('tax', e.target.value)}
                className="mt-1"
              />
            ) : (
              <p className="mt-1 text-sm">{formData.tax}</p>
            )}
          </div>

          <div>
            <Label htmlFor="total">Total</Label>
            {isEditing ? (
              <Input
                id="total"
                type="number"
                step="0.01"
                value={formData.total}
                onChange={(e) => handleChange('total', e.target.value)}
                className="mt-1"
              />
            ) : (
              <p className="mt-1 text-sm font-semibold">{formData.total}</p>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
};
