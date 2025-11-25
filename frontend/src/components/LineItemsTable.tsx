import React, { useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { Edit2, Save, X, Plus, Trash2 } from 'lucide-react';

interface LineItem {
  description: string;
  quantity?: number;
  unit_price?: number;
  amount: number;
}

interface LineItemsTableProps {
  lineItems: LineItem[];
  onSave: (updatedLineItems: LineItem[]) => void;
}

export const LineItemsTable: React.FC<LineItemsTableProps> = ({
  lineItems,
  onSave
}) => {
  const [isEditing, setIsEditing] = useState(false);
  const [items, setItems] = useState<LineItem[]>(lineItems);

  const handleEdit = () => {
    setIsEditing(true);
  };

  const handleCancel = () => {
    setItems(lineItems);
    setIsEditing(false);
  };

  const handleSave = () => {
    onSave(items);
    setIsEditing(false);
  };

  const handleItemChange = (index: number, field: keyof LineItem, value: string | number) => {
    const updatedItems = [...items];
    updatedItems[index] = { ...updatedItems[index], [field]: value };
    setItems(updatedItems);
  };

  const handleAddItem = () => {
    setItems([...items, { description: '', quantity: 0, unit_price: 0, amount: 0 }]);
  };

  const handleDeleteItem = (index: number) => {
    const updatedItems = items.filter((_, i) => i !== index);
    setItems(updatedItems);
  };

  return (
    <Card className="mb-4">
      <CardHeader className="flex flex-row items-center justify-between">
        <CardTitle>Line Items</CardTitle>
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
                onClick={handleAddItem}
                className="flex items-center gap-2"
              >
                <Plus className="h-4 w-4" />
                Add Item
              </Button>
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
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className="w-[40%]">Description</TableHead>
              <TableHead className="w-[15%]">Quantity</TableHead>
              <TableHead className="w-[15%]">Unit Price</TableHead>
              <TableHead className="w-[15%]">Amount</TableHead>
              {isEditing && <TableHead className="w-[15%]">Actions</TableHead>}
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.map((item, index) => (
              <TableRow key={index}>
                <TableCell>
                  {isEditing ? (
                    <Input
                      value={item.description}
                      onChange={(e) => handleItemChange(index, 'description', e.target.value)}
                      placeholder="Item description"
                    />
                  ) : (
                    <span className="text-sm">{item.description}</span>
                  )}
                </TableCell>
                <TableCell>
                  {isEditing ? (
                    <Input
                      type="number"
                      value={item.quantity || ''}
                      onChange={(e) => handleItemChange(index, 'quantity', parseFloat(e.target.value) || 0)}
                      placeholder="0"
                    />
                  ) : (
                    <span className="text-sm">{item.quantity || '-'}</span>
                  )}
                </TableCell>
                <TableCell>
                  {isEditing ? (
                    <Input
                      type="number"
                      step="0.01"
                      value={item.unit_price || ''}
                      onChange={(e) => handleItemChange(index, 'unit_price', parseFloat(e.target.value) || 0)}
                      placeholder="0.00"
                    />
                  ) : (
                    <span className="text-sm">{item.unit_price ? `$${item.unit_price.toFixed(2)}` : '-'}</span>
                  )}
                </TableCell>
                <TableCell>
                  {isEditing ? (
                    <Input
                      type="number"
                      step="0.01"
                      value={item.amount}
                      onChange={(e) => handleItemChange(index, 'amount', parseFloat(e.target.value) || 0)}
                      placeholder="0.00"
                    />
                  ) : (
                    <span className="text-sm font-semibold">${item.amount.toFixed(2)}</span>
                  )}
                </TableCell>
                {isEditing && (
                  <TableCell>
                    <Button
                      size="sm"
                      variant="destructive"
                      onClick={() => handleDeleteItem(index)}
                      className="flex items-center gap-1"
                    >
                      <Trash2 className="h-3 w-3" />
                    </Button>
                  </TableCell>
                )}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
};
