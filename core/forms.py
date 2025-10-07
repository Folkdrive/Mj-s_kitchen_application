from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from .models import Invoice, InvoiceItem, Customer, Item, SiteSettings

class InvoiceForm(forms.ModelForm):
    class Meta:
        model = Invoice
        fields = ['invoice_number', 'customer', 'invoice_date', 'status']
        widgets = {
            'invoice_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'invoice_number': forms.TextInput(attrs={'class': 'form-control'}),
            'customer': forms.Select(attrs={'class': 'form-control'}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }

class InvoiceItemForm(forms.ModelForm):
    class Meta:
        model = InvoiceItem
        fields = ['item', 'unit_price', 'quantity', 'item_date', 'due_date']
        widgets = {
            'item': forms.Select(attrs={'class': 'form-control item-select'}),
            'unit_price': forms.NumberInput(attrs={'class': 'form-control unit-price', 'step': '0.01'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-control quantity', 'min': '1'}),
            'item_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'due_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        }

class QuickItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = ['name', 'rate', 'description']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Item name'}),
            'rate': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': '0.00'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Item description (optional)'}),
        }

class CustomerForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = ['name', 'email', 'company_name', 'address', 'gst', 'contact_number']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'company_name': forms.TextInput(attrs={'class': 'form-control'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'gst': forms.TextInput(attrs={'class': 'form-control'}),
            'contact_number': forms.TextInput(attrs={'class': 'form-control'}),
        }

class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = ['name', 'rate', 'description']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'rate': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

class PaymentForm(forms.Form):
    amount_paid = forms.DecimalField(
        max_digits=12, 
        decimal_places=2,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'})
    )
    payment_date = forms.DateField(
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'})
    )
    payment_method = forms.ChoiceField(
        choices=Invoice.PAYMENT_METHOD_CHOICES,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    transaction_id = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Optional transaction ID'})
    )
    payment_notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Payment notes (optional)'})
    )
    
    def __init__(self, *args, **kwargs):
        self.invoice = kwargs.pop('invoice', None)
        super().__init__(*args, **kwargs)
        
        if self.invoice:
            max_amount = self.invoice.balance_due
            self.fields['amount_paid'].widget.attrs['max'] = str(max_amount)
            self.fields['amount_paid'].help_text = f"Maximum amount: ₹{max_amount:.2f}"
    
    def clean_amount_paid(self):
        amount_paid = self.cleaned_data['amount_paid']
        if self.invoice and amount_paid > self.invoice.balance_due:
            raise ValidationError(f"Payment amount cannot exceed balance due of ₹{self.invoice.balance_due:.2f}")
        return amount_paid

class InvoicePDFUploadForm(forms.Form):
    pdf_file = forms.FileField(
        label="Select PDF Invoice",
        help_text="Upload a PDF invoice file for AI processing",
        widget=forms.FileInput(attrs={'accept': '.pdf', 'class': 'form-control'})
    )

# Custom widget for multiple file uploads
class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True

class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput())
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean
        if isinstance(data, (list, tuple)):
            result = [single_file_clean(d, initial) for d in data]
        else:
            result = single_file_clean(data, initial)
        return result

class InvoicePDFBulkUploadForm(forms.Form):
    pdf_files = MultipleFileField(
        label="Select PDF Invoices",
        help_text="Upload multiple PDF invoice files for AI processing",
        widget=MultipleFileInput(attrs={'accept': '.pdf', 'class': 'form-control'})
    )

class SiteSettingsForm(forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = ['company_name', 'company_address', 'company_gst', 'logo', 'due_date']
        widgets = {
            'company_name': forms.TextInput(attrs={'class': 'form-control'}),
            'company_address': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'company_gst': forms.TextInput(attrs={'class': 'form-control'}),
            'logo': forms.FileInput(attrs={'class': 'form-control'}),
            'due_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        }
        # Add these forms to the existing forms.py

class BulkItemForm(forms.Form):
    items_text = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 10,
            'placeholder': 'Enter items, one per line. Format: "Item Name, Price" or "Item Name - Price" or just "Item Name"\n\nExamples:\nLaptop, 50000\nMouse - 1500\nKeyboard'
        }),
        label='Items List',
        help_text='Enter one item per line. You can specify prices after commas or dashes.'
    )

class ItemBulkForm(forms.ModelForm):
    """Form for bulk item addition in the session"""
    class Meta:
        model = Item
        fields = ['name', 'rate', 'description']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Item name',
                'id': 'bulk-item-name'
            }),
            'rate': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'placeholder': '0.00',
                'id': 'bulk-item-rate'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Item description (optional)',
                'id': 'bulk-item-description'
            }),
        }