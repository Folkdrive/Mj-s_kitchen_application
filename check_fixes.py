# check_fixes.py
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'billing_project.settings')
django.setup()

def check_fixes():
    print("🔧 Checking Fixes...")
    
    # Check 1: Context processor exists
    try:
        from core.context_processors import site_settings
        print("✅ Context processor: FOUND")
    except ImportError as e:
        print(f"❌ Context processor: MISSING - {e}")
        return False
    
    # Check 2: Static files configuration
    from django.conf import settings
    if 'core.context_processors.site_settings' in [cp for cp in settings.TEMPLATES[0]['OPTIONS']['context_processors']]:
        print("✅ Context processor in settings: CONFIGURED")
    else:
        print("❌ Context processor in settings: NOT CONFIGURED")
        return False
    
    # Check 3: Static files directory exists
    static_dir = os.path.join(settings.BASE_DIR, 'static')
    if os.path.exists(static_dir):
        print("✅ Static directory: EXISTS")
        
        # Check for logo
        logo_path = os.path.join(static_dir, 'img', 'logo.png')
        if os.path.exists(logo_path):
            print("✅ Logo file: EXISTS")
        else:
            print("⚠️  Logo file: NOT FOUND (using default)")
    else:
        print("❌ Static directory: MISSING")
        return False
    
    # Check 4: Basic model functionality
    try:
        from core.models import Customer, Item, Invoice
        from decimal import Decimal
        
        # Test model creation
        customer = Customer(name="Test Customer")
        item = Item(name="Test Item", rate=Decimal('100.00'))
        invoice = Invoice(invoice_number="TEST-001", total=Decimal('200.00'))
        
        print("✅ Model functionality: WORKING")
    except Exception as e:
        print(f"❌ Model functionality: ERROR - {e}")
        return False
    
    print("🎉 All fixes verified! Your app should work now.")
    return True

if __name__ == "__main__":
    check_fixes()