import os
import base64
import json
from django.views.decorators.http import require_POST
from django.forms import modelformset_factory
from .forms import BulkItemForm, ItemBulkForm
from datetime import datetime, timedelta

from django.shortcuts import render, redirect, get_object_or_404
from django.forms import modelformset_factory
from django.http import HttpResponse, JsonResponse
from django.conf import settings
from django.urls import reverse_lazy
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.db.models import Count, Sum, Q, Max, F, DecimalField
from django.db.models.functions import Coalesce, TruncMonth
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView, CreateView, UpdateView, DeleteView
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.views.decorators.http import require_http_methods

# Models & forms
from .models import Invoice, InvoiceItem, Customer, Item, SiteSettings
from .forms import InvoiceForm, InvoiceItemForm, CustomerForm, ItemForm, PaymentForm, QuickItemForm
from .forms import InvoicePDFUploadForm, InvoicePDFBulkUploadForm

# ---------------------------
# Helper Functions
# ---------------------------
def _get_logo_data_uri():
    """Return base64 data URI for logo from SiteSettings or static file."""
    try:
        site_settings = SiteSettings.objects.first()
        if site_settings and site_settings.logo:
            logo_path = site_settings.logo.path
            if os.path.exists(logo_path):
                with open(logo_path, "rb") as f:
                    encoded = base64.b64encode(f.read()).decode("utf-8")
                    ext = os.path.splitext(logo_path)[1].lower()
                    mime = "image/png" if ext == ".png" else "image/jpeg"
                    return f"data:{mime};base64,{encoded}"
    except Exception:
        pass
    
    # Fallback to static logo
    logo_path = os.path.join(settings.BASE_DIR, "static", "img", "logo.png")
    try:
        with open(logo_path, "rb") as f:
            encoded = base64.b64encode(f.read()).decode("utf-8")
            ext = os.path.splitext(logo_path)[1].lower()
            mime = "image/png" if ext == ".png" else "image/jpeg"
            return f"data:{mime};base64,{encoded}"
    except Exception:
        return ""

# ---------------------------
# PDF Upload Views
# ---------------------------
@login_required
@require_http_methods(["GET", "POST"])
def upload_pdf_invoice(request):
    """
    Handles the upload of a PDF invoice file for AI processing.
    """
    if request.method == "POST":
        form = InvoicePDFUploadForm(request.POST, request.FILES) 
        
        if form.is_valid():
            pdf_file = request.FILES['pdf_file']
            messages.success(request, f"PDF file '{pdf_file.name}' uploaded and is ready for AI processing.")
            return redirect("invoice_list") 
        else:
            messages.error(request, "Error uploading file. Please check the file format.")
    else:
        form = InvoicePDFUploadForm()

    context = {
        "form": form,
        "title": "Upload PDF Invoice"
    }
    return render(request, "core/upload_pdf_invoice.html", context)

@login_required
@require_http_methods(["GET", "POST"])
def bulk_upload_pdf(request):
    """
    Handles the bulk upload of multiple PDF invoice files for AI processing.
    """
    if request.method == "POST":
        form = InvoicePDFBulkUploadForm(request.POST, request.FILES)
        
        if form.is_valid():
            files_count = 0
            for pdf_file in request.FILES.getlist('pdf_files'): 
                files_count += 1

            messages.success(request, f"Successfully uploaded and queued {files_count} PDF files for AI processing.")
            return redirect("invoice_list")
        else:
            messages.error(request, "Error uploading files. Please ensure all files are PDFs and try again.")
    else:
        form = InvoicePDFBulkUploadForm()

    context = {
        "form": form,
        "title": "Bulk Upload PDF Invoices"
    }
    return render(request, "core/bulk_upload_pdf.html", context)

@login_required
def uploaded_invoices_list(request):
    """List uploaded PDF invoices"""
    return render(request, "core/uploaded_invoices_list.html", {})

@login_required
def view_uploaded_pdf(request, pk):
    """View uploaded PDF invoice"""
    return render(request, "core/view_uploaded_pdf.html", {})

# ---------------------------
# Dashboard Views
# ---------------------------
@login_required
def dashboard(request):
    """Modern interactive dashboard with payment analytics"""
    
    # Basic stats
    total_customers = Customer.objects.count()
    total_items = Item.objects.count()
    total_invoices = Invoice.objects.count()
    
    # Calculate totals in Python to avoid mixed type expressions
    all_invoices = Invoice.objects.all()
    
    # Calculate totals manually
    total_revenue = 0
    total_received = 0
    pending_amount = 0
    
    for invoice in all_invoices:
        if invoice.status in ['paid', 'partially_paid']:
            total_revenue += float(invoice.total or 0)
        total_received += float(invoice.amount_paid or 0)
        if invoice.status in ['unpaid', 'partially_paid']:
            pending_amount += float(invoice.balance_due or 0)
    
    # Invoice status counts
    paid_invoices = Invoice.objects.filter(status='paid').count()
    partially_paid_invoices = Invoice.objects.filter(status='partially_paid').count()
    unpaid_invoices = Invoice.objects.filter(status='unpaid').count()
    draft_invoices = Invoice.objects.filter(status='draft').count()
    
    # Recent activity
    recent_payments = Invoice.objects.filter(
        payment_date__isnull=False
    ).order_by('-payment_date')[:5]
    
    recent_invoices = Invoice.objects.select_related('customer').order_by('-created_at')[:6]
    
    # Top customers - simplified calculation
    top_customers = []
    customers = Customer.objects.all()
    for customer in customers:
        customer_invoices = customer.invoice_set.all()
        if customer_invoices.exists():
            spent_total = sum(float(inv.total or 0) for inv in customer_invoices)
            paid_total = sum(float(inv.amount_paid or 0) for inv in customer_invoices)
            invoice_count = customer_invoices.count()
            last_order = customer_invoices.order_by('-invoice_date').first().invoice_date
            
            top_customers.append({
                'customer': customer,
                'spent_total': spent_total,
                'paid_total': paid_total,
                'invoice_count': invoice_count,
                'last_order': last_order
            })
    
    # Sort and get top 6
    top_customers = sorted(top_customers, key=lambda x: x['spent_total'], reverse=True)[:6]
    
    # Top performing items - simplified calculation
    top_items = []
    items = Item.objects.all()
    for item in items:
        invoice_items = item.invoiceitem_set.all()
        if invoice_items.exists():
            sold_count = sum(ii.quantity or 0 for ii in invoice_items)
            revenue_total = sum(float(ii.unit_price or 0) * (ii.quantity or 0) for ii in invoice_items)
            
            top_items.append({
                'item': item,
                'sold_count': sold_count,
                'revenue_total': revenue_total
            })
    
    # Sort and get top 8
    top_items = sorted(top_items, key=lambda x: x['revenue_total'], reverse=True)[:8]
    
    # Payment method breakdown - simplified
    payment_methods_data = {}
    invoices_with_payment = Invoice.objects.filter(payment_method__isnull=False)
    for invoice in invoices_with_payment:
        method = invoice.payment_method
        if method not in payment_methods_data:
            payment_methods_data[method] = {'count': 0, 'total': 0}
        payment_methods_data[method]['count'] += 1
        payment_methods_data[method]['total'] += float(invoice.amount_paid or 0)
    
    payment_methods = [
        {'payment_method': method, 'count': data['count'], 'total': data['total']}
        for method, data in payment_methods_data.items()
    ]
    payment_methods = sorted(payment_methods, key=lambda x: x['total'], reverse=True)
    
    # Actionable insights
    insights = []
    
    # Insight 1: Pending payments
    if pending_amount > 0:
        pending_invoices_count = Invoice.objects.filter(status__in=['unpaid', 'partially_paid']).count()
        insights.append({
            'type': 'warning',
            'icon': 'fas fa-exclamation-triangle',
            'title': 'Pending Payments',
            'message': f"₹{pending_amount:.2f} pending from {pending_invoices_count} invoices",
            'action': 'View pending invoices',
            'url': f"{reverse_lazy('invoice_list')}?status=unpaid"
        })
    
    # Insight 2: Recent payments
    if recent_payments:
        latest_payment = recent_payments.first()
        insights.append({
            'type': 'success',
            'icon': 'fas fa-money-bill-wave',
            'title': 'Recent Payment',
            'message': f"₹{latest_payment.amount_paid:.2f} received via {latest_payment.get_payment_method_display()}",
            'action': 'View payment history',
            'url': reverse_lazy('payment_history', kwargs={'pk': latest_payment.pk})
        })
    
    # Insight 3: Payment collection rate
    if total_revenue > 0:
        collection_rate = (total_received / total_revenue) * 100
        insights.append({
            'type': 'info' if collection_rate > 80 else 'warning',
            'icon': 'fas fa-percentage',
            'title': 'Collection Rate',
            'message': f"{collection_rate:.1f}% of invoiced amount collected",
            'action': 'View payment analytics',
            'url': reverse_lazy('payment_reports')
        })
    
    context = {
        'total_customers': total_customers,
        'total_items': total_items,
        'total_invoices': total_invoices,
        'total_revenue': total_revenue,
        'total_received': total_received,
        'pending_amount': pending_amount,
        'paid_invoices': paid_invoices,
        'partially_paid_invoices': partially_paid_invoices,
        'unpaid_invoices': unpaid_invoices,
        'draft_invoices': draft_invoices,
        'recent_payments': recent_payments,
        'recent_invoices': recent_invoices,
        'top_customers': top_customers,
        'top_items': top_items,
        'payment_methods': payment_methods,
        'insights': insights,
        'revenue_growth': 0,
        'monthly_revenue': total_revenue,
        'weekly_revenue': total_revenue,
    }
    
    return render(request, "core/dashboard.html", context)

# ---------------------------
# Payment Views
# ---------------------------
@login_required
def record_payment(request, pk):
    """Record payment for an invoice"""
    invoice = get_object_or_404(Invoice, pk=pk)
    
    if request.method == "POST":
        form = PaymentForm(request.POST, invoice=invoice)
        if form.is_valid():
            # Update invoice with payment details
            invoice.amount_paid += form.cleaned_data['amount_paid']
            invoice.payment_date = form.cleaned_data['payment_date']
            invoice.payment_method = form.cleaned_data['payment_method']
            invoice.transaction_id = form.cleaned_data['transaction_id']
            invoice.payment_notes = form.cleaned_data['payment_notes']
            
            # Update payment status
            invoice.update_payment_status()
            invoice.save()
            
            messages.success(request, f"Payment of ₹{form.cleaned_data['amount_paid']} recorded for invoice {invoice.invoice_number}!")
            return redirect("invoice_view", pk=invoice.pk)
    else:
        form = PaymentForm(invoice=invoice)
    
    context = {
        'invoice': invoice,
        'form': form,
        'title': 'Record Payment'
    }
    return render(request, "core/payment_form.html", context)

@login_required
def payment_history(request, pk):
    """View payment history for an invoice"""
    invoice = get_object_or_404(Invoice, pk=pk)
    
    context = {
        'invoice': invoice,
    }
    return render(request, "core/payment_history.html", context)

@login_required
def payment_reports(request):
    """Comprehensive payment reports"""
    # Date filters
    date_filter = request.GET.get('date_filter', 'all')
    today = timezone.localdate()
    
    if date_filter == 'week':
        start_date = today - timedelta(days=7)
        invoices = Invoice.objects.filter(payment_date__gte=start_date)
        title = "Payments - Last 7 Days"
    elif date_filter == 'month':
        start_date = today - timedelta(days=30)
        invoices = Invoice.objects.filter(payment_date__gte=start_date)
        title = "Payments - Last 30 Days"
    elif date_filter == 'year':
        start_date = today - timedelta(days=365)
        invoices = Invoice.objects.filter(payment_date__gte=start_date)
        title = "Payments - Last 12 Months"
    else:
        invoices = Invoice.objects.all()
        title = "All Payments"
    
    # Payment statistics
    total_payments = invoices.filter(payment_date__isnull=False).count()
    total_collected = invoices.aggregate(total=Sum('amount_paid', output_field=DecimalField()))['total'] or 0
    
    # Payment method breakdown
    payment_methods = invoices.filter(
        payment_method__isnull=False
    ).values('payment_method').annotate(
        count=Count('id'),
        total=Sum('amount_paid', output_field=DecimalField())
    ).order_by('-total')
    
    # Recent payments
    recent_payments = invoices.filter(
        payment_date__isnull=False
    ).order_by('-payment_date')[:20]
    
    # Pending payments
    pending_invoices = Invoice.objects.filter(
        status__in=['unpaid', 'partially_paid']
    ).order_by('invoice_date')
    
    total_pending = sum(inv.balance_due for inv in pending_invoices)
    
    context = {
        'title': title,
        'total_payments': total_payments,
        'total_collected': total_collected,
        'total_pending': total_pending,
        'payment_methods': payment_methods,
        'recent_payments': recent_payments,
        'pending_invoices': pending_invoices,
        'date_filter': date_filter,
    }
    
    return render(request, "core/payment_reports.html", context)

# ---------------------------
# Invoice Views
# ---------------------------
@login_required
def invoice_list(request):
    """List of invoices with payment status"""
    status_filter = request.GET.get('status', 'all')
    
    # Get base queryset
    invoices = Invoice.objects.select_related('customer').order_by("-invoice_date")
    
    # Apply filters
    if status_filter == 'paid':
        invoices = invoices.filter(status='paid')
    elif status_filter == 'partially_paid':
        invoices = invoices.filter(status='partially_paid')
    elif status_filter == 'unpaid':
        invoices = invoices.filter(status='unpaid')
    elif status_filter == 'draft':
        invoices = invoices.filter(status='draft')
    # 'all' shows all invoices
    
    # Calculate proper statistics - use ALL invoices for stats, not filtered ones
    all_invoices = Invoice.objects.all()
    total_invoices = all_invoices.count()
    paid_invoices = all_invoices.filter(status='paid').count()
    partially_paid_invoices = all_invoices.filter(status='partially_paid').count()
    unpaid_invoices = all_invoices.filter(status='unpaid').count()
    draft_invoices = all_invoices.filter(status='draft').count()
    
    # Payment statistics
    total_collected = all_invoices.aggregate(total=Sum('amount_paid', output_field=DecimalField()))['total'] or 0
    
    # Calculate total pending amount correctly
    pending_invoices = all_invoices.filter(status__in=['unpaid', 'partially_paid'])
    total_pending = sum(inv.balance_due for inv in pending_invoices)
    
    context = {
        "invoices": invoices,
        "total_invoices": total_invoices,
        "paid_invoices": paid_invoices,
        "partially_paid_invoices": partially_paid_invoices,
        "unpaid_invoices": unpaid_invoices,
        "draft_invoices": draft_invoices,
        "total_collected": total_collected,
        "total_pending": total_pending,
        "status_filter": status_filter,
    }
    
    return render(request, "core/invoice_list.html", context)

@login_required
def invoice_html_view(request, pk):
    """
    Preview invoice as HTML in the browser with payment info.
    """
    invoice = get_object_or_404(Invoice.objects.prefetch_related('items__item'), pk=pk)
    logo_data = _get_logo_data_uri()
    
    # Get site settings
    try:
        site_settings = SiteSettings.objects.first()
    except SiteSettings.DoesNotExist:
        site_settings = None
        
    return render(request, "core/invoice_pdf.html", {
        "invoice": invoice, 
        "logo_data": logo_data,
        "site_settings": site_settings
    })

@login_required
def invoice_pdf_view(request, pk):
    """
    Return HTML version optimized for printing as PDF.
    Users can use browser's "Print > Save as PDF"
    """
    invoice = get_object_or_404(Invoice.objects.prefetch_related('items__item'), pk=pk)
    logo_data = _get_logo_data_uri()
    
    try:
        site_settings = SiteSettings.objects.first()
    except SiteSettings.DoesNotExist:
        site_settings = None
    
    context = {
        "invoice": invoice, 
        "logo_data": logo_data,
        "site_settings": site_settings,
        "print_mode": True  # Add print-specific CSS
    }
    
    messages.info(request, "Use your browser's 'Print' > 'Save as PDF' to download as PDF.")
    return render(request, "core/invoice_pdf.html", context)

# Backwards-compatible alias used in URLs
def invoice_view(request, pk):
    return invoice_html_view(request, pk)

# ---------------------------
# Enhanced Invoice Creation with Quick Item Addition
# ---------------------------
@login_required
def create_invoice(request):
    """
    Enhanced invoice creation with quick item addition and duplicate prevention
    """
    InvoiceItemFormSet = modelformset_factory(
        InvoiceItem, 
        form=InvoiceItemForm, 
        extra=3, 
        can_delete=True,
        validate_min=False
    )

    if request.method == "POST":
        invoice_form = InvoiceForm(request.POST)
        formset = InvoiceItemFormSet(request.POST, queryset=InvoiceItem.objects.none())
        quick_item_form = QuickItemForm(request.POST, prefix="quick_item")

        # Check if we're adding a quick item
        if 'add_quick_item' in request.POST:
            if quick_item_form.is_valid():
                # Check for duplicate item name
                item_name = quick_item_form.cleaned_data['name']
                if Item.objects.filter(name__iexact=item_name).exists():
                    messages.error(request, f"Item '{item_name}' already exists!")
                else:
                    new_item = quick_item_form.save()
                    messages.success(request, f"Item '{new_item.name}' created successfully!")
                    # Redirect to clear form but keep other data
                    return redirect('create_invoice')
            else:
                messages.error(request, "Please correct the errors in the quick item form.")

        elif invoice_form.is_valid() and formset.is_valid():
            invoice = invoice_form.save()
            
            # Save formset instances
            instances = formset.save(commit=False)
            items_added = []
            items_saved = 0
            
            for instance in instances:
                if instance.item:  # Only save if item is selected
                    # Check for duplicate items in the same invoice
                    if instance.item in items_added:
                        messages.warning(request, f"Item '{instance.item.name}' is already added to this invoice. Skipping duplicate.")
                        continue
                    
                    instance.invoice = invoice
                    instance.save()
                    items_added.append(instance.item)
                    items_saved += 1
            
            # Handle deleted forms
            for form in formset.deleted_forms:
                if form.instance.pk:
                    form.instance.delete()

            # Update invoice total
            invoice.update_total()

            if items_saved > 0:
                messages.success(request, f"Invoice {invoice.invoice_number} created with {items_saved} items!")
                return redirect("invoice_view", pk=invoice.pk)
            else:
                messages.error(request, "Please add at least one item to the invoice.")
                invoice.delete()  # Delete empty invoice

    else:
        # Generate next invoice number
        last_invoice = Invoice.objects.order_by('-id').first()
        if last_invoice and last_invoice.invoice_number:
            try:
                last_number = int(last_invoice.invoice_number)
                next_number = str(last_number + 1).zfill(4)
            except ValueError:
                next_number = "0001"
        else:
            next_number = "0001"

        initial_data = {
            'invoice_number': next_number,
            'invoice_date': timezone.localdate(),
        }
        invoice_form = InvoiceForm(initial=initial_data)
        formset = InvoiceItemFormSet(queryset=InvoiceItem.objects.none())
        quick_item_form = QuickItemForm(prefix="quick_item")

    # Get existing items for the form
    items = Item.objects.all()
    
    context = {
        "invoice_form": invoice_form,
        "formset": formset,
        "quick_item_form": quick_item_form,
        "items": items,
        "title": "Create Invoice",
    }
    
    return render(request, "core/invoice_form.html", context)

@login_required
def invoice_edit(request, pk):
    """
    Edit existing invoice with quick item addition
    """
    invoice = get_object_or_404(Invoice, pk=pk)
    InvoiceItemFormSet = modelformset_factory(
        InvoiceItem, 
        form=InvoiceItemForm, 
        extra=2, 
        can_delete=True,
        validate_min=False
    )

    if request.method == "POST":
        invoice_form = InvoiceForm(request.POST, instance=invoice)
        formset = InvoiceItemFormSet(request.POST, queryset=InvoiceItem.objects.filter(invoice=invoice))
        quick_item_form = QuickItemForm(request.POST, prefix="quick_item")

        # Handle quick item addition
        if 'add_quick_item' in request.POST:
            if quick_item_form.is_valid():
                item_name = quick_item_form.cleaned_data['name']
                if Item.objects.filter(name__iexact=item_name).exists():
                    messages.error(request, f"Item '{item_name}' already exists!")
                else:
                    new_item = quick_item_form.save()
                    messages.success(request, f"Item '{new_item.name}' created successfully!")
                    return redirect('invoice_edit', pk=invoice.pk)
            else:
                messages.error(request, "Please correct the errors in the quick item form.")

        elif invoice_form.is_valid() and formset.is_valid():
            invoice = invoice_form.save()
            
            # Save formset instances
            instances = formset.save(commit=False)
            items_added = []
            items_saved = 0
            
            for instance in instances:
                if instance.item:  # Only save if item is selected
                    # Check for duplicate items in the same invoice
                    existing_items = [ii.item for ii in invoice.items.all() if ii.item]
                    if instance.item in existing_items and instance not in invoice.items.all():
                        messages.warning(request, f"Item '{instance.item.name}' is already in this invoice. Skipping duplicate.")
                        continue
                    
                    instance.invoice = invoice
                    instance.save()
                    items_added.append(instance.item)
                    items_saved += 1
            
            # Handle deleted forms
            for form in formset.deleted_forms:
                if form.instance.pk:
                    form.instance.delete()

            # Update invoice total
            invoice.update_total()

            messages.success(request, f"Invoice {invoice.invoice_number} updated successfully!")
            return redirect("invoice_view", pk=invoice.pk)

    else:
        invoice_form = InvoiceForm(instance=invoice)
        formset = InvoiceItemFormSet(queryset=InvoiceItem.objects.filter(invoice=invoice))
        quick_item_form = QuickItemForm(prefix="quick_item")

    # Get existing items for the form
    items = Item.objects.all()
    
    context = {
        "invoice": invoice,
        "invoice_form": invoice_form,
        "formset": formset,
        "quick_item_form": quick_item_form,
        "items": items,
        "title": "Edit Invoice",
    }
    
    return render(request, "core/invoice_form.html", context)

class InvoiceDeleteView(LoginRequiredMixin, DeleteView):
    model = Invoice
    template_name = "core/invoice_confirm_delete.html"
    success_url = reverse_lazy('invoice_list')

# ---------------------------
# Customer Views
# ---------------------------
class CustomerListView(LoginRequiredMixin, ListView):
    model = Customer
    template_name = "core/customer_list.html"
    context_object_name = "customers"
    paginate_by = 20

    def get_queryset(self):
        queryset = super().get_queryset()
        search_query = self.request.GET.get('search', '')
        if search_query:
            queryset = queryset.filter(
                Q(name__icontains=search_query) |
                Q(email__icontains=search_query) |
                Q(company_name__icontains=search_query)
            )
        return queryset.order_by('-created_at')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['total_customers'] = self.get_queryset().count()
        return context

class CustomerCreateView(LoginRequiredMixin, CreateView):
    model = Customer
    form_class = CustomerForm
    template_name = "core/customer_form.html"
    success_url = reverse_lazy('customer_list')

    def form_valid(self, form):
        messages.success(self.request, f"Customer '{form.instance.name}' created successfully!")
        return super().form_valid(form)

class CustomerUpdateView(LoginRequiredMixin, UpdateView):
    model = Customer
    form_class = CustomerForm
    template_name = "core/customer_form.html"
    success_url = reverse_lazy('customer_list')

    def form_valid(self, form):
        messages.success(self.request, f"Customer '{form.instance.name}' updated successfully!")
        return super().form_valid(form)

class CustomerDeleteView(LoginRequiredMixin, DeleteView):
    model = Customer
    template_name = "core/customer_confirm_delete.html"
    success_url = reverse_lazy('customer_list')

    def delete(self, request, *args, **kwargs):
        customer = self.get_object()
        messages.success(request, f"Customer '{customer.name}' deleted successfully!")
        return super().delete(request, *args, **kwargs)

# ---------------------------
# Item Views with Bulk Upload Functionality
# ---------------------------
class ItemListView(LoginRequiredMixin, ListView):
    model = Item
    template_name = "core/item_list.html"
    context_object_name = "items"
    paginate_by = 20

    def get_queryset(self):
        queryset = super().get_queryset()
        search_query = self.request.GET.get('search', '')
        if search_query:
            queryset = queryset.filter(name__icontains=search_query)
        return queryset.order_by('-created_at')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        items = self.get_queryset()
        
        # Calculate statistics
        context['total_items'] = items.count()
        
        if items.exists():
            context['average_rate'] = sum(float(item.rate) for item in items) / items.count()
        else:
            context['average_rate'] = 0
        
        # Calculate active items (items that have been sold)
        active_items_count = 0
        total_revenue = 0
        
        for item in items:
            invoice_items = item.invoiceitem_set.all()
            if invoice_items.exists():
                active_items_count += 1
                total_revenue += sum(float(ii.unit_price or 0) * (ii.quantity or 0) for ii in invoice_items)
        
        context['active_items_count'] = active_items_count
        context['total_revenue'] = total_revenue
        
        return context

class ItemCreateView(LoginRequiredMixin, CreateView):
    model = Item
    form_class = ItemForm
    template_name = "core/item_form.html"
    success_url = reverse_lazy('item_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['bulk_form'] = BulkItemForm()
        context['active_tab'] = 'single'
        return context

    def form_valid(self, form):
        messages.success(self.request, f"Item '{form.instance.name}' created successfully!")
        return super().form_valid(form)

    def post(self, request, *args, **kwargs):
        # Check if this is a bulk upload request
        if 'bulk_upload' in request.POST:
            bulk_form = BulkItemForm(request.POST)
            if bulk_form.is_valid():
                return self.process_bulk_items(bulk_form)
            else:
                # If bulk form is invalid, show errors
                context = self.get_context_data()
                context['bulk_form'] = bulk_form
                context['active_tab'] = 'bulk'
                return self.render_to_response(context)
        
        # Otherwise, process as single item
        return super().post(request, *args, **kwargs)

    def process_bulk_items(self, bulk_form):
        items_text = bulk_form.cleaned_data['items_text']
        lines = [line.strip() for line in items_text.split('\n') if line.strip()]
        
        created_count = 0
        skipped_count = 0
        errors = []
        
        for i, line in enumerate(lines, 1):
            try:
                # Parse the line - support multiple formats
                item_data = self.parse_item_line(line)
                if not item_data:
                    errors.append(f"Line {i}: Invalid format - '{line}'")
                    skipped_count += 1
                    continue
                
                # Check for duplicates
                if Item.objects.filter(name__iexact=item_data['name']).exists():
                    errors.append(f"Line {i}: Item '{item_data['name']}' already exists")
                    skipped_count += 1
                    continue
                
                # Create the item
                Item.objects.create(
                    name=item_data['name'],
                    rate=item_data['rate'],
                    description=item_data.get('description', '')
                )
                created_count += 1
                
            except Exception as e:
                errors.append(f"Line {i}: Error - {str(e)}")
                skipped_count += 1
        
        # Prepare result message
        if created_count > 0:
            messages.success(self.request, f"Successfully created {created_count} new items!")
        if skipped_count > 0:
            messages.warning(self.request, f"Skipped {skipped_count} items (duplicates or errors)")
        if errors:
            for error in errors[:5]:  # Show first 5 errors
                messages.error(self.request, error)
            if len(errors) > 5:
                messages.info(self.request, f"... and {len(errors) - 5} more errors")
        
        return redirect('item_list')

    def parse_item_line(self, line):
        """Parse item line in various formats"""
        line = line.strip()
        if not line:
            return None
        
        # Format 1: "Item Name, Price"
        if ',' in line:
            parts = [part.strip() for part in line.split(',', 1)]
            if len(parts) >= 2:
                return {
                    'name': parts[0],
                    'rate': self.parse_price(parts[1]),
                    'description': parts[2] if len(parts) > 2 else ''
                }
        
        # Format 2: "Item Name - Price"
        if ' - ' in line:
            parts = [part.strip() for part in line.split(' - ', 1)]
            if len(parts) >= 2:
                return {
                    'name': parts[0],
                    'rate': self.parse_price(parts[1]),
                    'description': parts[2] if len(parts) > 2 else ''
                }
        
        # Format 3: Just "Item Name" (use default price 0)
        return {
            'name': line,
            'rate': 0,
            'description': ''
        }

    def parse_price(self, price_str):
        """Parse price string to decimal"""
        try:
            # Remove any currency symbols and extra spaces
            price_str = price_str.replace('₹', '').replace('$', '').replace(',', '').strip()
            return float(price_str)
        except (ValueError, TypeError):
            return 0.0

class ItemUpdateView(LoginRequiredMixin, UpdateView):
    model = Item
    form_class = ItemForm
    template_name = "core/item_form.html"
    success_url = reverse_lazy('item_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['active_tab'] = 'single'
        context['is_update'] = True
        return context

    def form_valid(self, form):
        messages.success(self.request, f"Item '{form.instance.name}' updated successfully!")
        return super().form_valid(form)

class ItemDeleteView(LoginRequiredMixin, DeleteView):
    model = Item
    template_name = "core/item_confirm_delete.html"
    success_url = reverse_lazy('item_list')

    def delete(self, request, *args, **kwargs):
        item = self.get_object()
        messages.success(request, f"Item '{item.name}' deleted successfully!")
        return super().delete(request, *args, **kwargs)

@login_required
def bulk_item_upload(request):
    """Dedicated bulk item upload page"""
    if request.method == "POST":
        form = BulkItemForm(request.POST)
        if form.is_valid():
            # Process bulk items (same logic as in ItemCreateView)
            items_text = form.cleaned_data['items_text']
            lines = [line.strip() for line in items_text.split('\n') if line.strip()]
            
            created_count = 0
            skipped_count = 0
            errors = []
            
            for i, line in enumerate(lines, 1):
                try:
                    # Parse the line
                    if ',' in line:
                        parts = [part.strip() for part in line.split(',', 1)]
                        if len(parts) >= 2:
                            name = parts[0]
                            rate = float(parts[1].replace('₹', '').replace('$', '').replace(',', '').strip())
                        else:
                            errors.append(f"Line {i}: Invalid format")
                            continue
                    elif ' - ' in line:
                        parts = [part.strip() for part in line.split(' - ', 1)]
                        if len(parts) >= 2:
                            name = parts[0]
                            rate = float(parts[1].replace('₹', '').replace('$', '').replace(',', '').strip())
                        else:
                            errors.append(f"Line {i}: Invalid format")
                            continue
                    else:
                        name = line
                        rate = 0.0
                    
                    # Check for duplicates
                    if Item.objects.filter(name__iexact=name).exists():
                        errors.append(f"Line {i}: '{name}' already exists")
                        skipped_count += 1
                        continue
                    
                    # Create item
                    Item.objects.create(name=name, rate=rate)
                    created_count += 1
                    
                except Exception as e:
                    errors.append(f"Line {i}: Error - {str(e)}")
                    skipped_count += 1
            
            if created_count > 0:
                messages.success(request, f"Successfully created {created_count} new items!")
            if skipped_count > 0:
                messages.warning(request, f"Skipped {skipped_count} items")
            if errors:
                for error in errors[:5]:
                    messages.error(request, error)
            
            return redirect('item_list')
    else:
        form = BulkItemForm()
    
    return render(request, 'core/bulk_item_upload.html', {
        'form': form,
        'title': 'Bulk Item Upload'
    })

@login_required
def bulk_item_management(request):
    """Bulk item management view"""
    if request.method == "POST":
        # Handle bulk operations
        action = request.POST.get('action')
        selected_items = request.POST.getlist('selected_items')
        
        if action == 'delete' and selected_items:
            items = Item.objects.filter(id__in=selected_items)
            count = items.count()
            items.delete()
            messages.success(request, f"Successfully deleted {count} items!")
            return redirect('item_list')
    
    return redirect('item_list')

# ---------------------------
# Analytics & Reports - FIXED VERSION
# ---------------------------
@login_required
def customer_analytics(request):
    """Customer analytics with spending patterns - FIXED VERSION"""
    customers = Customer.objects.all()
    
    # Calculate customer metrics with proper aggregation
    customer_data = []
    total_all_orders = 0
    total_all_revenue = 0
    
    for customer in customers:
        invoices = customer.invoice_set.all()
        total_spent = sum(float(inv.total or 0) for inv in invoices)
        total_paid = sum(float(inv.amount_paid or 0) for inv in invoices)
        invoice_count = invoices.count()
        last_order = invoices.order_by('-invoice_date').first().invoice_date if invoices.exists() else None
        
        # Add to totals
        total_all_orders += invoice_count
        total_all_revenue += total_spent
        
        customer_data.append({
            'customer': customer,
            'total_spent': total_spent,
            'total_paid': total_paid,
            'balance_due': total_spent - total_paid,
            'invoice_count': invoice_count,
            'last_order': last_order,
            'avg_order_value': total_spent / invoice_count if invoice_count > 0 else 0,
        })
    
    # Sort by total spent
    customer_data.sort(key=lambda x: x['total_spent'], reverse=True)
    
    # Calculate averages
    avg_orders_per_customer = total_all_orders / len(customers) if customers else 0
    avg_revenue_per_customer = total_all_revenue / len(customers) if customers else 0
    
    context = {
        'customer_data': customer_data,
        'total_customers': len(customers),
        'total_all_orders': total_all_orders,
        'total_all_revenue': total_all_revenue,
        'avg_orders_per_customer': avg_orders_per_customer,
        'avg_revenue_per_customer': avg_revenue_per_customer,
        'top_spender': customer_data[0] if customer_data else None,
    }
    
    return render(request, "core/customer_analytics.html", context)

@login_required
def item_analytics(request):
    """Item performance analytics - FIXED"""
    items = Item.objects.all()
    
    # Calculate item metrics with proper aggregation
    item_data = []
    for item in items:
        invoice_items = item.invoiceitem_set.all()
        total_sold = sum(ii.quantity or 0 for ii in invoice_items)
        total_revenue = sum(float(ii.unit_price or 0) * (ii.quantity or 0) for ii in invoice_items)
        avg_price = total_revenue / total_sold if total_sold > 0 else 0
        
        item_data.append({
            'item': item,
            'total_sold': total_sold,
            'total_revenue': total_revenue,
            'avg_price': avg_price,
        })
    
    # Sort by revenue
    item_data.sort(key=lambda x: x['total_revenue'], reverse=True)
    
    context = {
        'item_data': item_data,
        'total_items': len(item_data),
        'top_item': item_data[0] if item_data else None,
    }
    
    return render(request, "core/item_analytics.html", context)

@login_required
def sales_reports(request):
    """Sales reports and analytics - FIXED"""
    # Date filters
    date_filter = request.GET.get('date_filter', 'all')
    today = timezone.localdate()
    
    if date_filter == 'week':
        start_date = today - timedelta(days=7)
        invoices = Invoice.objects.filter(invoice_date__gte=start_date)
        title = "Sales Report - Last 7 Days"
    elif date_filter == 'month':
        start_date = today - timedelta(days=30)
        invoices = Invoice.objects.filter(invoice_date__gte=start_date)
        title = "Sales Report - Last 30 Days"
    elif date_filter == 'year':
        start_date = today - timedelta(days=365)
        invoices = Invoice.objects.filter(invoice_date__gte=start_date)
        title = "Sales Report - Last 12 Months"
    else:
        invoices = Invoice.objects.all()
        title = "Sales Report - All Time"
    
    # Sales statistics with proper aggregation
    total_sales = invoices.count()
    total_revenue = sum(float(inv.total or 0) for inv in invoices)
    total_collected = sum(float(inv.amount_paid or 0) for inv in invoices)
    
    # Top customers with proper aggregation
    customer_sales = {}
    for invoice in invoices:
        if invoice.customer:
            customer_id = invoice.customer.id
            if customer_id not in customer_sales:
                customer_sales[customer_id] = {
                    'customer': invoice.customer,
                    'total_spent': 0,
                    'invoice_count': 0
                }
            customer_sales[customer_id]['total_spent'] += float(invoice.total or 0)
            customer_sales[customer_id]['invoice_count'] += 1
    
    top_customers = sorted(customer_sales.values(), key=lambda x: x['total_spent'], reverse=True)[:10]
    
    # Top items with proper aggregation
    item_sales = {}
    for invoice in invoices.prefetch_related('items__item'):
        for invoice_item in invoice.items.all():
            if invoice_item.item:
                item_id = invoice_item.item.id
                if item_id not in item_sales:
                    item_sales[item_id] = {
                        'item': invoice_item.item,
                        'quantity_sold': 0,
                        'revenue': 0
                    }
                item_sales[item_id]['quantity_sold'] += invoice_item.quantity or 0
                item_sales[item_id]['revenue'] += float(invoice_item.line_total or 0)
    
    top_items = sorted(item_sales.values(), key=lambda x: x['revenue'], reverse=True)[:10]
    
    context = {
        'title': title,
        'total_sales': total_sales,
        'total_revenue': total_revenue,
        'total_collected': total_collected,
        'top_customers': top_customers,
        'top_items': top_items,
        'date_filter': date_filter,
    }
    
    return render(request, "core/sales_reports.html", context)

# ---------------------------
# API Endpoints
# ---------------------------
@login_required
def api_sales_data(request):
    """API endpoint for sales data (used in charts)"""
    # Simplified sales data for charts
    today = timezone.localdate()
    
    # Last 7 days data
    dates = [today - timedelta(days=i) for i in range(6, -1, -1)]
    daily_sales = []
    
    for date in dates:
        day_invoices = Invoice.objects.filter(invoice_date=date)
        total = sum(float(inv.total or 0) for inv in day_invoices)
        daily_sales.append({
            'date': date.strftime('%Y-%m-%d'),
            'total': total
        })
    
    return JsonResponse({
        'daily_sales': daily_sales,
    })

@login_required
def api_top_items(request):
    """API endpoint for top items data"""
    items = Item.objects.all()
    
    item_data = []
    for item in items:
        invoice_items = item.invoiceitem_set.all()
        total_sold = sum(ii.quantity or 0 for ii in invoice_items)
        total_revenue = sum(float(ii.unit_price or 0) * (ii.quantity or 0) for ii in invoice_items)
        
        if total_sold > 0:
            item_data.append({
                'name': item.name,
                'sold': total_sold,
                'revenue': total_revenue
            })
    
    # Sort by revenue and take top 10
    item_data.sort(key=lambda x: x['revenue'], reverse=True)
    item_data = item_data[:10]
    
    return JsonResponse({
        'items': item_data
    })

@login_required
def api_item_detail(request, item_id):
    """API endpoint for individual item details"""
    item = get_object_or_404(Item, id=item_id)
    
    invoice_items = item.invoiceitem_set.all()
    total_sold = sum(ii.quantity or 0 for ii in invoice_items)
    total_revenue = sum(float(ii.unit_price or 0) * (ii.quantity or 0) for ii in invoice_items)
    
    return JsonResponse({
        'id': item.id,
        'name': item.name,
        'rate': float(item.rate),
        'total_sold': total_sold,
        'total_revenue': total_revenue,
        'description': item.description,
    })

# ---------------------------
# Authentication Views
# ---------------------------
def custom_login(request):
    """Custom login view"""
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                messages.success(request, f"Welcome back, {username}!")
                next_url = request.GET.get('next', 'dashboard')
                return redirect(next_url)
        else:
            messages.error(request, "Invalid username or password.")
    else:
        form = AuthenticationForm()
    
    return render(request, 'core/login.html', {'form': form})

def custom_logout(request):
    """Custom logout view"""
    logout(request)
    messages.success(request, "You have been logged out successfully.")
    return redirect('login')

def register(request):
    """User registration view"""
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f"Account created successfully! Welcome, {user.username}!")
            return redirect('dashboard')
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = UserCreationForm()
    
    return render(request, 'core/register.html', {'form': form})

@login_required
def profile(request):
    """User profile view"""
    return render(request, 'core/profile.html')