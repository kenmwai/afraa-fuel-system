from django.test import TestCase, Client
from django.contrib.auth.models import User
from .models import Tender, Currency, UnitOfMeasure, Airport, Airline, Supplier, VolumeRequirement, Bid
from decimal import Decimal


class AnalysisViewTests(TestCase):
	def setUp(self):
		# Create currencies and units
		self.curr = Currency.objects.create(code='USD', name='US Dollar', exchange_rate_to_usd=1, symbol='$')
		self.uom = UnitOfMeasure.objects.create(code='USG', conversion_to_usg=1)

		# Tender
		self.tender = Tender.objects.create(title='T1', start_date='2025-01-01', end_date='2026-12-31')

		# Create users
		self.admin = User.objects.create_superuser('admin', 'admin@example.com', 'adminpass')
		self.supplier_user = User.objects.create_user('supplier', 'sup@example.com', 'suppass')
		self.supplier = Supplier.objects.create(user=self.supplier_user, name='FuelCo')
		from django.core.files.uploadedfile import SimpleUploadedFile
		from .models import SupplierDocument
		SupplierDocument.objects.create(
			supplier=self.supplier,
			document_type='business_registration',
			file=SimpleUploadedFile('reg.pdf', b'content', content_type='application/pdf'),
			status='APPROVED'
		)
		SupplierDocument.objects.create(
			supplier=self.supplier,
			document_type='insurance',
			file=SimpleUploadedFile('ins.pdf', b'content', content_type='application/pdf'),
			status='APPROVED'
		)


		# Airport and airline
		self.airport = Airport.objects.create(icao_code='XXXX', name='Test Airport', country='Testland')
		self.airline_user = User.objects.create_user('airline', 'air@example.com', 'airpass')
		self.airline = Airline.objects.create(user=self.airline_user, name='TestAir')

		# Volume requirement
		self.vol = VolumeRequirement.objects.create(tender=self.tender, airline=self.airline, airport=self.airport, volume_amount=1000, uom=self.uom, volume_usg=1000)

		# Bid
		self.bid = Bid.objects.create(
			tender=self.tender,
			supplier=self.supplier,
			airport=self.airport,
			airline=self.airline,
			differential_price=Decimal('1.50'),
			reference_price_amount=Decimal('100.00'),
			taxes_total=Decimal('5.00'),
			currency=self.curr,
			exchange_rate=Decimal('1'),
			uom=self.uom,
		)

	def test_analysis_view_requires_superuser(self):
		c = Client()
		c.login(username='supplier', password='suppass')
		resp = c.get(f'/tender/{self.tender.id}/analysis/')
		# Non-superuser should be redirected to dashboard
		self.assertIn(resp.status_code, (302, 301))

	def test_analysis_view_shows_matrix_for_admin(self):
		c = Client()
		c.login(username='admin', password='adminpass')
		resp = c.get(f'/tender/{self.tender.id}/analysis/')
		self.assertEqual(resp.status_code, 200)
		self.assertContains(resp, 'Analysis Matrix')
		# Ensure matrix contains bids and tax/fx/weight fields
		content = resp.content.decode('utf-8')
		self.assertTrue('Net Landed Price' in content or 'total_landed_cost' in content)

	def test_volume_formset_rejects_duplicate_airports(self):
		from procurement.forms import VolumeFormSet
		data = {
			'form-TOTAL_FORMS': '2',
			'form-INITIAL_FORMS': '0',
			'form-MIN_NUM_FORMS': '0',
			'form-MAX_NUM_FORMS': '1000',
			'form-0-airport': self.airport.id,
			'form-0-volume_amount': '1500',
			'form-0-uom': self.uom.id,
			'form-1-airport': self.airport.id, # Duplicate!
			'form-1-volume_amount': '2500',
			'form-1-uom': self.uom.id,
		}
		formset = VolumeFormSet(data=data)
		self.assertFalse(formset.is_valid())
		self.assertTrue(any('You can only submit one volume per location' in str(f.errors) for f in formset.forms))

	def test_reports_insights_view_shows_filtered_insights(self):
		c = Client()
		c.login(username='admin', password='adminpass')
		resp = c.get(f'/tender/{self.tender.id}/reports/')
		self.assertEqual(resp.status_code, 200)
		self.assertContains(resp, 'Reports & Insights Workbench')
		self.assertContains(resp, 'FuelCo')

	def test_custom_currency_conversion_usc_to_usd(self):
		from procurement.services import get_exchange_rate
		# Create USC currency
		usc = Currency.objects.create(code='USC', name='US cents', exchange_rate_to_usd=Decimal('100.000000'), symbol='¢')
		
		# Test USC -> USD exchange rate
		rate_info = get_exchange_rate('USC', 'USD')
		self.assertEqual(rate_info['rate'], Decimal('0.01'))
		self.assertEqual(rate_info['source'], 'local-currency-table')
		
		# Test USD -> USC exchange rate
		rate_info_reverse = get_exchange_rate('USD', 'USC')
		self.assertEqual(rate_info_reverse['rate'], Decimal('100'))
		self.assertEqual(rate_info_reverse['source'], 'local-currency-table')

	def test_volume_formset_ignores_empty_rows(self):
		from procurement.forms import VolumeFormSet
		data = {
			'form-TOTAL_FORMS': '3',
			'form-INITIAL_FORMS': '0',
			'form-MIN_NUM_FORMS': '0',
			'form-MAX_NUM_FORMS': '1000',
			'form-0-airport': self.airport.id,
			'form-0-volume_amount': '1500',
			'form-0-uom': self.uom.id,
			'form-1-airport': '',       # Empty row!
			'form-1-volume_amount': '',  # Empty row!
			'form-1-uom': self.uom.id,
			'form-2-airport': '',       # Another empty row!
			'form-2-volume_amount': '',
			'form-2-uom': self.uom.id,
		}
		formset = VolumeFormSet(data=data)
		self.assertTrue(formset.is_valid())
		forms_to_save = [f for f in formset.forms if f.has_changed() and not formset._should_delete_form(f)]
		self.assertEqual(len(forms_to_save), 1)
		self.assertEqual(forms_to_save[0].cleaned_data['volume_amount'], 1500)

	def test_new_currency_conversion_uses_local_currency_table(self):
		from procurement.services import get_exchange_rate
		# Create a new currency ZAR (1 USD = 18 ZAR)
		zar = Currency.objects.create(code='ZAR', name='South African Rand', exchange_rate_to_usd=Decimal('18.000000'), symbol='R')
		
		# Test ZAR -> USD conversion
		rate_info = get_exchange_rate('ZAR', 'USD')
		self.assertEqual(rate_info['rate'], Decimal('1') / Decimal('18'))
		self.assertEqual(rate_info['source'], 'local-currency-table')
		
		# Test USD -> ZAR conversion
		rate_info_reverse = get_exchange_rate('USD', 'ZAR')
		self.assertEqual(rate_info_reverse['rate'], Decimal('18'))
		self.assertEqual(rate_info_reverse['source'], 'local-currency-table')

	def test_supplier_bid_form_features(self):
		self.tender.current_round = 1
		self.tender.volumes_released = True
		self.tender.save()
		# Create a supplier user
		c = Client()
		c.login(username='supplier', password='suppass')
		
		# GET the bidForm page
		resp = c.get(f'/tender/{self.tender.id}/bids/')
		self.assertEqual(resp.status_code, 200)
		
		# Check context variables
		self.assertIn('airport_totals_map', resp.context)
		self.assertEqual(resp.context['airport_totals_map'][self.airport.id], 1000.0)
		
		# Check template elements
		content = resp.content.decode('utf-8')
		self.assertIn('Sort Locations By:', content)
		self.assertIn('Total Volume:', content)
		self.assertIn('Capacity Offered (%)', content)
		self.assertIn('js-vol-perc-input', content)

	def test_volume_form_dropdown_ordering(self):
		from procurement.forms import VolumeForm
		# Create multiple airports
		Airport.objects.create(icao_code='EGLL', iata_code='LHR', name='London Heathrow', country='UK')
		Airport.objects.create(icao_code='HAAB', iata_code='ADD', name='Addis Ababa', country='Ethiopia')
		Airport.objects.create(icao_code='FAOR', iata_code='JNB', name='Johannesburg', country='South Africa')
		
		form = VolumeForm()
		airports_queryset = form.fields['airport'].queryset
		# Check if the ordering is alphabetically by iata_code
		codes = [a.iata_code for a in airports_queryset if a.iata_code]
		self.assertEqual(codes, sorted(codes))


class SupplierVerificationTests(TestCase):
    def setUp(self):
        self.curr = Currency.objects.create(code='USD', name='US Dollar', exchange_rate_to_usd=1, symbol='$')
        self.uom = UnitOfMeasure.objects.create(code='USG', conversion_to_usg=1)
        self.tender = Tender.objects.create(title='T1', start_date='2025-01-01', end_date='2026-12-31', current_round=1, volumes_released=True)
        
        self.supplier_user = User.objects.create_user('supplier_test', 'sup_test@example.com', 'suppass')
        self.supplier = Supplier.objects.create(user=self.supplier_user, name='TestSupplier')
        
    def test_supplier_without_docs_is_not_approved(self):
        self.assertFalse(self.supplier.has_uploaded_all_required_docs())
        self.assertFalse(self.supplier.is_approved_to_bid())
        
    def test_supplier_with_pending_docs_is_not_approved(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from procurement.models import SupplierDocument
        
        doc_reg = SupplierDocument.objects.create(
            supplier=self.supplier,
            document_type='business_registration',
            file=SimpleUploadedFile('reg.pdf', b'content', content_type='application/pdf'),
            status='PENDING'
        )
        doc_ins = SupplierDocument.objects.create(
            supplier=self.supplier,
            document_type='insurance',
            file=SimpleUploadedFile('ins.pdf', b'content', content_type='application/pdf'),
            status='PENDING'
        )
        
        self.assertTrue(self.supplier.has_uploaded_all_required_docs())
        self.assertFalse(self.supplier.is_approved_to_bid())
        
    def test_supplier_with_approved_docs_is_approved(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from procurement.models import SupplierDocument
        
        SupplierDocument.objects.create(
            supplier=self.supplier,
            document_type='business_registration',
            file=SimpleUploadedFile('reg.pdf', b'content', content_type='application/pdf'),
            status='APPROVED'
        )
        SupplierDocument.objects.create(
            supplier=self.supplier,
            document_type='insurance',
            file=SimpleUploadedFile('ins.pdf', b'content', content_type='application/pdf'),
            status='APPROVED'
        )
        
        self.assertTrue(self.supplier.has_uploaded_all_required_docs())
        self.assertTrue(self.supplier.is_approved_to_bid())
        
    def test_unverified_supplier_cannot_access_bidding(self):
        c = Client()
        c.login(username='supplier_test', password='suppass')
        
        # Access bid page should redirect to supplier_documents
        resp = c.get(f'/tender/{self.tender.id}/bids/')
        self.assertRedirects(resp, '/supplier/documents/')
        
    def test_verified_supplier_can_access_bidding(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from procurement.models import SupplierDocument
        
        SupplierDocument.objects.create(
            supplier=self.supplier,
            document_type='business_registration',
            file=SimpleUploadedFile('reg.pdf', b'content', content_type='application/pdf'),
            status='APPROVED'
        )
        SupplierDocument.objects.create(
            supplier=self.supplier,
            document_type='insurance',
            file=SimpleUploadedFile('ins.pdf', b'content', content_type='application/pdf'),
            status='APPROVED'
        )
        
        c = Client()
        c.login(username='supplier_test', password='suppass')
        resp = c.get(f'/tender/{self.tender.id}/bids/')
        # Should render bid form successfully (status 200) instead of redirecting
        self.assertEqual(resp.status_code, 200)

    def test_supplier_documents_view_renders_successfully(self):
        c = Client()
        c.login(username='supplier_test', password='suppass')
        resp = c.get('/supplier/documents/')
        self.assertEqual(resp.status_code, 200)


class LegalAndNavigationTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user('pilot_user', 'pilot@afraa.org', 'securepass123')
        self.airline = Airline.objects.create(user=self.user, name='Kenya Airways')

    def test_legal_pages_status_and_content(self):
        # Terms of service
        resp = self.client.get('/terms-of-service/')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Terms of Service')
        self.assertContains(resp, 'AFRAA')

        # Cookie policy
        resp = self.client.get('/cookie-policy/')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Cookie & Local Storage Policy')
        self.assertContains(resp, 'sessionid')

        # Privacy policy
        resp = self.client.get('/privacy-policy/')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Commercial Data & Privacy Policy')

    def test_home_page_contains_legal_links_and_cookie_banner(self):
        resp = self.client.get('/')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, '/terms-of-service/')
        self.assertContains(resp, '/cookie-policy/')
        self.assertContains(resp, '/privacy-policy/')
        self.assertContains(resp, 'afraaCookieBanner')

    def test_profile_view_requires_login(self):
        resp = self.client.get('/profile/')
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(resp.url.startswith('/accounts/login/'))

    def test_profile_view_authenticated_and_updates(self):
        self.client.login(username='pilot_user', password='securepass123')
        resp = self.client.get('/profile/')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'pilot_user')
        self.assertContains(resp, 'Kenya Airways')
        self.assertContains(resp, 'cockpitSidebar')

        # Test updating email and airline name
        post_resp = self.client.post('/profile/', {
            'email': 'new_pilot@afraa.org',
            'company_name': 'Kenya Airways International',
        })
        self.assertRedirects(post_resp, '/profile/')
        self.user.refresh_from_db()
        self.airline.refresh_from_db()
        self.assertEqual(self.user.email, 'new_pilot@afraa.org')
        self.assertEqual(self.airline.name, 'Kenya Airways International')

    def test_settings_view(self):
        self.client.login(username='pilot_user', password='securepass123')
        resp = self.client.get('/settings/')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Portal Settings & System Calibration')
        self.assertContains(resp, 'cockpitSidebar')

    def test_dashboard_renders_vertical_sidebar(self):
        self.client.login(username='pilot_user', password='securepass123')
        resp = self.client.get('/dashboard/')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'id="cockpitSidebar"')
        self.assertContains(resp, 'cockpit-sidebar-header')
        self.assertContains(resp, '/profile/')
        self.assertContains(resp, '/settings/')

class RedesignedUIFlowTests(TestCase):
    def setUp(self):
        self.curr = Currency.objects.create(code='USD', name='US Dollar', exchange_rate_to_usd=1, symbol='$')
        self.uom = UnitOfMeasure.objects.create(code='USG', conversion_to_usg=1)
        self.airport = Airport.objects.create(icao_code='HKJK', iata_code='NBO', name='Jomo Kenyatta', country='Kenya')
        self.tender = Tender.objects.create(
            title='2026 Joint Tender',
            start_date='2025-01-01',
            end_date='2027-12-31',
            current_round=1,
            volumes_released=True,
        )
        self.airline_user = User.objects.create_user('kq_user', 'kq@afraa.org', 'pass12345')
        self.airline = Airline.objects.create(user=self.airline_user, name='Kenya Airways')

        self.supplier_user = User.objects.create_user('sup_user', 'sup@afraa.org', 'pass12345')
        self.supplier = Supplier.objects.create(user=self.supplier_user, name='TotalEnergies', manual_verification_override=True)

        self.admin_user = User.objects.create_superuser('afraa_admin', 'admin@afraa.org', 'admin12345')

    def test_sidebar_and_topbar_have_no_redundant_controls(self):
        c = Client()
        c.login(username='kq_user', password='pass12345')
        resp = c.get('/dashboard/')
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode('utf-8')
        # Single Active Tenders nav item in sidebar, no duplicate Dashboard + Active Tenders
        self.assertIn('Active Tenders', html)
        self.assertNotIn('topbar-theme-toggle', html)
        self.assertEqual(html.count('>Sign Out<'), 1)

    def test_airline_tender_flow_volumes_to_live_rankings(self):
        c = Client()
        c.login(username='kq_user', password='pass12345')

        # 1. Inside tender volumes page, workspace tabs are visible
        vol_resp = c.get(f'/tender/{self.tender.id}/volumes/')
        self.assertEqual(vol_resp.status_code, 200)
        self.assertContains(vol_resp, 'Live Rankings Dashboard')
        self.assertContains(vol_resp, 'Submit Volumes')

        # 2. Submitting volumes saves and routes to live rankings inside the tender
        post_resp = c.post(f'/tender/{self.tender.id}/volumes/', {
            'form-TOTAL_FORMS': '1',
            'form-INITIAL_FORMS': '0',
            'form-MIN_NUM_FORMS': '0',
            'form-MAX_NUM_FORMS': '1000',
            'form-0-airport': self.airport.id,
            'form-0-volume_amount': '50000',
            'form-0-uom': self.uom.id,
        })
        self.assertRedirects(post_resp, f'/tender/{self.tender.id}/airline-dashboard/')

        # 3. Live rankings page displays submitted station and workspace tabs
        rank_resp = c.get(f'/tender/{self.tender.id}/airline-dashboard/')
        self.assertEqual(rank_resp.status_code, 200)
        self.assertContains(rank_resp, 'NBO')
        self.assertContains(rank_resp, '50,000')
        self.assertContains(rank_resp, 'Submit Volumes')

    def test_supplier_tender_flow_and_tabs(self):
        VolumeRequirement.objects.create(
            tender=self.tender,
            airline=self.airline,
            airport=self.airport,
            volume_amount=Decimal('50000'),
            uom=self.uom,
            volume_usg=Decimal('50000'),
        )
        c = Client()
        c.login(username='sup_user', password='pass12345')
        bid_page = c.get(f'/tender/{self.tender.id}/bids/')
        self.assertEqual(bid_page.status_code, 200)
        self.assertContains(bid_page, 'My Live Ranking')
        self.assertContains(bid_page, 'Submit Bid')

        req = VolumeRequirement.objects.get(tender=self.tender, airline=self.airline, airport=self.airport)
        post_resp = c.post(f'/tender/{self.tender.id}/bids/', {
            f'basis_name_{req.id}': 'Platts',
            f'basis_amt_{req.id}': '2.1000',
            f'diff_{req.id}': '0.1500',
            f'curr_{req.id}': 'USD',
            f'uom_{req.id}': 'USG',
            f'vol_perc_{req.id}': '100',
            f'inv_freq_{req.id}': '30',
            f'credit_days_{req.id}': '30',
        })
        self.assertRedirects(post_resp, f'/tender/{self.tender.id}/my-dashboard/')

    def test_admin_console_tabs_render(self):
        c = Client()
        c.login(username='afraa_admin', password='admin12345')
        resp = c.get('/admin-console/')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Tender Volume Releases')
        self.assertContains(resp, 'Currencies &amp; Credit APR')

