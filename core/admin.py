from django.contrib import admin
from .models import Customer, Item, Invoice, InvoiceItem, SiteSettings

@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ['name', 'email', 'company_name', 'contact_number', 'created_at']
    search_fields = ['name', 'email', 'company_name']
    list_filter = ['created_at']

@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ['name', 'rate', 'created_at']
    search_fields = ['name']
    list_filter = ['created_at']

class InvoiceItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 1

@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ['invoice_number', 'customer', 'invoice_date', 'total', 'status', 'amount_paid', 'payment_status']
    list_filter = ['status', 'invoice_date', 'payment_method']
    search_fields = ['invoice_number', 'customer__name']
    inlines = [InvoiceItemInline]
    
    def payment_status(self, obj):
        return obj.payment_status
    payment_status.short_description = 'Payment Status'

@admin.register(InvoiceItem)
class InvoiceItemAdmin(admin.ModelAdmin):
    list_display = ['invoice', 'item', 'unit_price', 'quantity', 'line_total']
    list_filter = ['item_date']
    search_fields = ['invoice__invoice_number', 'item__name']

@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = ['company_name', 'company_gst']