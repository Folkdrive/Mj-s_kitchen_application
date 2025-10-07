from django.db import models
from django.utils import timezone
from django.urls import reverse

class Customer(models.Model):
    name = models.CharField(max_length=200)
    email = models.EmailField(blank=True)
    company_name = models.CharField(max_length=200, blank=True)
    address = models.TextField(blank=True)
    gst = models.CharField(max_length=50, blank=True)
    contact_number = models.CharField(max_length=50, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return self.name

    @property
    def total_orders(self):
        return self.invoice_set.count()

    @property
    def total_spent(self):
        return self.invoice_set.aggregate(
            total=models.Sum('total')
        )['total'] or 0


class Item(models.Model):
    name = models.CharField(max_length=200)
    rate = models.DecimalField(max_digits=10, decimal_places=2)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"{self.name} — {self.rate:.2f}"

    @property
    def total_sold(self):
        return InvoiceItem.objects.filter(item=self).aggregate(
            total_quantity=models.Sum('quantity')
        )['total_quantity'] or 0

    @property
    def total_revenue(self):
        return InvoiceItem.objects.filter(item=self).aggregate(
            total_revenue=models.Sum(models.F('unit_price') * models.F('quantity'))
        )['total_revenue'] or 0


class Invoice(models.Model):
    STATUS_CHOICES = [
        ('unpaid', 'Unpaid'),
        ('partially_paid', 'Partially Paid'),
        ('paid', 'Paid'),
        ('cancelled', 'Cancelled'),
        ('draft', 'Draft'),
    ]
    
    PAYMENT_METHOD_CHOICES = [
        ('cash', 'Cash'),
        ('bank_transfer', 'Bank Transfer'),
        ('upi', 'UPI'),
        ('card', 'Credit/Debit Card'),
        ('cheque', 'Cheque'),
        ('other', 'Other'),
    ]
    
    invoice_number = models.CharField(max_length=50, unique=True)
    customer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.SET_NULL)
    invoice_date = models.DateField(default=timezone.localdate)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="unpaid")
    created_at = models.DateTimeField(default=timezone.now)
    
    # Payment fields
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    payment_date = models.DateField(null=True, blank=True)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, blank=True)
    transaction_id = models.CharField(max_length=100, blank=True)
    payment_notes = models.TextField(blank=True)

    def __str__(self):
        return self.invoice_number
    
    def get_absolute_url(self):
        return reverse('invoice_view', args=[str(self.id)])
    
    def update_total(self):
        """Recalculate total from items"""
        from django.db.models import Sum, F
        total = self.items.aggregate(
            total_sum=Sum(
                F('unit_price') * F('quantity'),
                output_field=models.DecimalField()
            )
        )['total_sum'] or 0
        self.total = total
        self.save(update_fields=['total'])
    
    @property
    def balance_due(self):
        return self.total - self.amount_paid
    
    @property
    def payment_status(self):
        if self.status == 'cancelled':
            return 'Cancelled'
        elif self.amount_paid == 0:
            return 'Unpaid'
        elif self.amount_paid >= self.total:
            return 'Paid'
        else:
            return 'Partially Paid'
    
    def update_payment_status(self):
        """Update status based on payment amount"""
        if self.amount_paid == 0:
            self.status = 'unpaid'
        elif self.amount_paid >= self.total:
            self.status = 'paid'
        else:
            self.status = 'partially_paid'
        self.save(update_fields=['status'])


class InvoiceItem(models.Model):
    invoice = models.ForeignKey(Invoice, related_name="items", on_delete=models.CASCADE)
    item = models.ForeignKey(Item, null=True, blank=True, on_delete=models.SET_NULL)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    quantity = models.IntegerField(default=1)
    item_date = models.DateField(default=timezone.localdate, verbose_name="Item Date")
    created_at = models.DateTimeField(default=timezone.now)
    due_date = models.DateField(null=True, blank=True, help_text="Payment due date")

    @property
    def line_total(self):
        return self.unit_price * self.quantity

    def save(self, *args, **kwargs):
        if self.item and not self.unit_price:
            self.unit_price = self.item.rate
        super().save(*args, **kwargs)
        self.invoice.update_total()


class SiteSettings(models.Model):
    company_name = models.CharField(max_length=200, default="Your Company")
    company_address = models.TextField(blank=True)
    company_gst = models.CharField(max_length=50, blank=True)
    logo = models.ImageField(upload_to="company_logos/", blank=True, null=True)
    due_date = models.DateField(null=True, blank=True, help_text="Payment due date")

    def __str__(self):
        return self.company_name

    class Meta:
        verbose_name = "Site settings"
        verbose_name_plural = "Site settings"