# core/tests.py
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from django.utils import timezone
from decimal import Decimal
from .models import Customer, Item, Invoice, InvoiceItem

class BasicTests(TestCase):
    def setUp(self):
        """Set up test data that runs before each test"""
        self.client = Client()
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )
        
        # Create test customer
        self.customer = Customer.objects.create(
            name="Test Customer",
            email="test@example.com",
            company_name="Test Company"
        )
        
        # Create test item
        self.item = Item.objects.create(
            name="Test Item",
            rate=Decimal('100.00'),
            description="Test description"
        )
        
        # Create test invoice
        self.invoice = Invoice.objects.create(
            invoice_number="INV-0001",
            customer=self.customer,
            invoice_date=timezone.localdate(),
            total=Decimal('200.00'),
            status='unpaid'
        )
        
        # Create invoice item
        self.invoice_item = InvoiceItem.objects.create(
            invoice=self.invoice,
            item=self.item,
            unit_price=Decimal('100.00'),
            quantity=2
        )

    def test_home_page_status(self):
        """Test that home page returns 302 status code (redirect to login)"""
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 302)  # Redirects to login

    def test_login_page(self):
        """Test login page accessibility"""
        response = self.client.get('/login/')
        self.assertEqual(response.status_code, 200)

    def test_customer_creation(self):
        """Test customer model creation"""
        customer = Customer.objects.get(name="Test Customer")
        self.assertEqual(customer.email, "test@example.com")
        self.assertEqual(customer.company_name, "Test Company")

    def test_item_creation(self):
        """Test item model creation"""
        item = Item.objects.get(name="Test Item")
        self.assertEqual(item.rate, Decimal('100.00'))
        self.assertEqual(item.description, "Test description")

    def test_invoice_creation(self):
        """Test invoice model creation"""
        invoice = Invoice.objects.get(invoice_number="INV-0001")
        self.assertEqual(invoice.total, Decimal('200.00'))
        self.assertEqual(invoice.status, 'unpaid')
        self.assertEqual(invoice.customer.name, "Test Customer")

    def test_invoice_balance_due(self):
        """Test invoice balance due calculation"""
        # Test initial balance
        self.assertEqual(self.invoice.balance_due, Decimal('200.00'))
        
        # Test after partial payment (use Decimal for amount)
        self.invoice.amount_paid = Decimal('50.00')
        self.invoice.save()
        self.assertEqual(self.invoice.balance_due, Decimal('150.00'))

    def test_invoice_item_line_total(self):
        """Test invoice item line total calculation"""
        self.assertEqual(self.invoice_item.line_total, Decimal('200.00'))

    def test_customer_list_view_authenticated(self):
        """Test customer list view when authenticated"""
        # Login first
        self.client.login(username='testuser', password='testpass123')
        response = self.client.get(reverse('customer_list'))
        self.assertEqual(response.status_code, 200)

    def test_item_list_view_authenticated(self):
        """Test item list view when authenticated"""
        self.client.login(username='testuser', password='testpass123')
        response = self.client.get(reverse('item_list'))
        self.assertEqual(response.status_code, 200)

    def test_invoice_list_view_authenticated(self):
        """Test invoice list view when authenticated"""
        self.client.login(username='testuser', password='testpass123')
        response = self.client.get(reverse('invoice_list'))
        self.assertEqual(response.status_code, 200)

class ModelTests(TestCase):
    def test_customer_string_representation(self):
        """Test customer string representation"""
        customer = Customer.objects.create(name="John Doe")
        self.assertEqual(str(customer), "John Doe")

    def test_item_string_representation(self):
        """Test item string representation"""
        item = Item.objects.create(name="Test Product", rate=Decimal('50.00'))
        self.assertEqual(str(item), "Test Product — 50.00")

    def test_invoice_string_representation(self):
        """Test invoice string representation"""
        invoice = Invoice.objects.create(invoice_number="INV-1001")
        self.assertEqual(str(invoice), "INV-1001")

    def test_invoice_update_total(self):
        """Test invoice total update"""
        customer = Customer.objects.create(name="Test Customer")
        invoice = Invoice.objects.create(
            invoice_number="INV-0001",
            customer=customer,
            total=Decimal('0.00')
        )
        
        item = Item.objects.create(name="Test Item", rate=Decimal('100.00'))
        InvoiceItem.objects.create(
            invoice=invoice,
            item=item,
            unit_price=Decimal('100.00'),
            quantity=2
        )
        
        # The save method should automatically update the total
        self.assertEqual(invoice.total, Decimal('200.00'))

class ViewTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )
        self.customer = Customer.objects.create(name="Test Customer")
        self.item = Item.objects.create(name="Test Item", rate=Decimal('100.00'))

    def test_dashboard_authenticated(self):
        """Test dashboard access when authenticated"""
        self.client.login(username='testuser', password='testpass123')
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)

    def test_create_invoice_view_authenticated(self):
        """Test create invoice view when authenticated"""
        self.client.login(username='testuser', password='testpass123')
        response = self.client.get(reverse('create_invoice'))
        self.assertEqual(response.status_code, 200)

    def test_invoice_pdf_view_authenticated(self):
        """Test invoice PDF view when authenticated"""
        invoice = Invoice.objects.create(
            invoice_number="INV-0001",
            customer=self.customer,
            total=Decimal('100.00')
        )
        self.client.login(username='testuser', password='testpass123')
        response = self.client.get(reverse('invoice_pdf', args=[invoice.pk]))
        self.assertEqual(response.status_code, 200)

    def test_protected_views_redirect_when_not_authenticated(self):
        """Test that protected views redirect to login when not authenticated"""
        protected_urls = [
            reverse('dashboard'),
            reverse('invoice_list'),
            reverse('customer_list'),
            reverse('item_list'),
            reverse('create_invoice'),
        ]
        
        for url in protected_urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)  # Redirect
            self.assertTrue('/login/' in response.url)  # Redirect to login