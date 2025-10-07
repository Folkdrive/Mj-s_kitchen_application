# setup_users.py
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'billing_project.settings')
django.setup()

from django.contrib.auth.models import User

def setup_initial_users():
    """Create initial users for the system"""
    
    # Create admin user
    if not User.objects.filter(username='admin').exists():
        User.objects.create_superuser(
            username='admin',
            email='admin@billingapp.com',
            password='admin123'
        )
        print("✅ Admin user created: admin / admin123")
    else:
        print("✅ Admin user already exists")
    
    # Create staff user
    if not User.objects.filter(username='staff').exists():
        User.objects.create_user(
            username='staff',
            email='staff@billingapp.com',
            password='staff123',
            is_staff=True
        )
        print("✅ Staff user created: staff / staff123")
    else:
        print("✅ Staff user already exists")
    
    print("\n🔐 Users are ready! Use these credentials to login.")
    print("   REMOVE THESE TEST USERS IN PRODUCTION!")

if __name__ == "__main__":
    setup_initial_users()