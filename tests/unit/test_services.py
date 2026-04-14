"""
Unit tests for service layer.
Tests UserService and BusinessService.
"""
import pytest
from decimal import Decimal

from rvlib.services.user_service import UserService
from rvlib.services.business_service import BusinessService
from rvlib.models import User, Business


@pytest.mark.unit
class TestUserService:
    """Tests for UserService"""

    def test_create_user(self, db_session):
        """Test creating a user through the service"""
        service = UserService(db_session)

        user = service.create_user('+2349011111111', tier_code='FREE')

        assert user is not None
        assert user.user_id is not None
        assert user.whatsapp_phone_number == 'whatsapp:+2349011111111'
        assert user.status == 'pending_verification'

    def test_create_user_normalizes_phone(self, db_session):
        """Test that phone number is normalized with whatsapp: prefix"""
        service = UserService(db_session)

        # Test with prefix
        user1 = service.create_user('whatsapp:+2349011111111')
        assert user1.whatsapp_phone_number == 'whatsapp:+2349011111111'

        # Test without prefix
        user2 = service.create_user('+2349022222222')
        assert user2.whatsapp_phone_number == 'whatsapp:+2349022222222'

    def test_get_user_by_phone(self, db_session, test_user):
        """Test retrieving user by phone number"""
        service = UserService(db_session)

        # Test with whatsapp: prefix
        user = service.get_user_by_phone('whatsapp:+2347012345678')
        assert user is not None
        assert user.user_id == test_user.user_id

        # Test without prefix (should still find)
        user2 = service.get_user_by_phone('+2347012345678')
        assert user2 is not None
        assert user2.user_id == test_user.user_id

    def test_update_user_name(self, db_session, test_user):
        """Test updating user name"""
        service = UserService(db_session)

        updated_user = service.update_user_name(
            test_user.user_id,
            'John',
            'Updated'
        )

        assert updated_user.first_name == 'John'
        assert updated_user.last_name == 'Updated'
        assert updated_user.status == 'name_captured'

    def test_create_business(self, db_session, test_user):
        """Test creating a business through UserService"""
        service = UserService(db_session)

        business = service.create_business(
            test_user.user_id,
            'My New Business',
            category_code='retail',
            primary_currency='NGN'
        )

        assert business is not None
        assert business.business_name == 'My New Business'
        assert business.owner_id == test_user.user_id
        assert business.primary_currency == 'NGN'

        # Verify user status updated
        db_session.refresh(test_user)
        assert test_user.status == 'active'

    def test_get_user_businesses(self, db_session, test_user, test_business):
        """Test retrieving user's businesses"""
        service = UserService(db_session)

        businesses = service.get_user_businesses(test_user.user_id)

        assert len(businesses) >= 1
        assert any(b.business_id == test_business.business_id for b in businesses)

    def test_get_user_onboarding_stage(self, db_session):
        """Test onboarding stage detection"""
        service = UserService(db_session)

        # Stage 1: New user
        result = service.get_user_onboarding_stage('+2349099999999')
        assert result['stage'] == 'new_user'
        assert result['user'] is None

        # Stage 2: User exists but no name
        user = service.create_user('+2349088888888')
        result = service.get_user_onboarding_stage('+2349088888888')
        assert result['stage'] == 'needs_name'
        assert result['user'] is not None

        # Stage 3: User has name but no business
        service.update_user_name(user.user_id, 'Test', 'Name')
        result = service.get_user_onboarding_stage('whatsapp:+2349088888888')
        assert result['stage'] == 'needs_business'

        # Stage 4: Fully onboarded
        service.create_business(user.user_id, 'Test Biz')
        result = service.get_user_onboarding_stage('+2349088888888')
        assert result['stage'] == 'active'
        assert len(result['businesses']) >= 1


@pytest.mark.unit
class TestBusinessService:
    """Tests for BusinessService"""

    def test_get_next_invoice_number(self, db_session, test_business):
        """Test invoice number generation"""
        service = BusinessService(db_session)

        invoice_number = service.get_next_invoice_number(test_business.business_id)

        # Should be INV-{code}-{number}
        assert invoice_number.startswith('INV-')
        assert test_business.business_code in invoice_number
        assert invoice_number == f'INV-{test_business.business_code}-0001'

        # Check counter incremented
        db_session.refresh(test_business)
        assert test_business.current_invoice_number == 2

    def test_get_next_invoice_number_increments(self, db_session, test_business):
        """Test that invoice numbers increment correctly"""
        service = BusinessService(db_session)

        # Get three invoice numbers
        inv1 = service.get_next_invoice_number(test_business.business_id)
        inv2 = service.get_next_invoice_number(test_business.business_id)
        inv3 = service.get_next_invoice_number(test_business.business_id)

        assert inv1 == f'INV-{test_business.business_code}-0001'
        assert inv2 == f'INV-{test_business.business_code}-0002'
        assert inv3 == f'INV-{test_business.business_code}-0003'

    def test_get_next_receipt_number(self, db_session, test_business):
        """Test receipt number generation"""
        service = BusinessService(db_session)

        receipt_number = service.get_next_receipt_number(test_business.business_id)

        # Should be RCP-{code}-{number}
        assert receipt_number.startswith('RCP-')
        assert test_business.business_code in receipt_number
        assert receipt_number == f'RCP-{test_business.business_code}-0001'

        # Check counter incremented
        db_session.refresh(test_business)
        assert test_business.current_receipt_number == 2

    def test_reset_invoice_number(self, db_session, test_business):
        """Test resetting invoice start number"""
        service = BusinessService(db_session)

        # Reset to start from 100
        result = service.reset_invoice_number(test_business.business_id, start_from=100)

        assert result is True
        db_session.refresh(test_business)
        assert test_business.current_invoice_number == 100

        # Next invoice should be 100
        invoice_number = service.get_next_invoice_number(test_business.business_id)
        assert invoice_number == f'INV-{test_business.business_code}-0100'

    def test_business_not_found_error(self, db_session):
        """Test error handling when business not found"""
        from uuid import UUID
        service = BusinessService(db_session)

        # Use UUID object, not string
        fake_uuid = UUID('00000000-0000-0000-0000-000000000000')
        with pytest.raises(ValueError, match="Business not found"):
            service.get_next_invoice_number(fake_uuid)


@pytest.mark.unit
class TestServiceIntegration:
    """
    Integration tests between services.
    Tests realistic workflows that span multiple services.
    """

    def test_complete_user_onboarding_flow(self, db_session):
        """Test the complete user onboarding flow"""
        user_service = UserService(db_session)
        business_service = BusinessService(db_session)

        # Step 1: Create user
        user = user_service.create_user('+2349077777777')
        assert user.status == 'pending_verification'

        # Step 2: Update name
        user = user_service.update_user_name(user.user_id, 'Jane', 'Doe')
        assert user.status == 'name_captured'

        # Step 3: Create business
        business = user_service.create_business(
            user.user_id,
            'Jane\'s Store',
            category_code='retail'
        )
        assert business is not None

        # Step 4: Verify user is active
        db_session.refresh(user)
        assert user.status == 'active'

        # Step 5: Get invoice number
        invoice_num = business_service.get_next_invoice_number(business.business_id)
        assert invoice_num.startswith('INV-')

    def test_multi_business_user(self, db_session):
        """Test user with multiple businesses"""
        user_service = UserService(db_session)

        # Create user
        user = user_service.create_user('+2349066666666')
        user_service.update_user_name(user.user_id, 'Multi', 'Business')

        # Create multiple businesses
        biz1 = user_service.create_business(user.user_id, 'Business One', category_code='retail')
        biz2 = user_service.create_business(user.user_id, 'Business Two', category_code='services')

        # Verify both businesses exist
        businesses = user_service.get_user_businesses(user.user_id)
        assert len(businesses) == 2

        # Verify each has independent counters
        business_service = BusinessService(db_session)
        inv1 = business_service.get_next_invoice_number(biz1.business_id)
        inv2 = business_service.get_next_invoice_number(biz2.business_id)

        assert biz1.business_code in inv1
        assert biz2.business_code in inv2
        assert inv1 != inv2
